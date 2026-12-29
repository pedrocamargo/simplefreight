import copy
import sqlite3
from contextlib import closing

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest
from region import SEGMENTS

VEHICLE = ["segment", "base_zone_id", "number"]


def run(model):
    model.run()
    return model.tours, model.trips


def by_vehicle(tours, trips):
    """Origin, destination and departure of the trips of each vehicle"""
    trips = trips.join(tours.set_index("tour_id")[["base_zone_id", "number"]], on="tour_id")
    columns = ["origin_id", "destination_id", "departure_time"]
    return {
        key: list(map(tuple, rows))
        for key, rows in trips.groupby(VEHICLE, observed=True)[columns].apply(lambda frame: frame.to_numpy()).items()
    }


def changed(before, after):
    return {key for key in before.keys() | after.keys() if before.get(key) != after.get(key)}


def test_threads_do_not_change_results(make_model):
    one, many = run(make_model(threads=1)), run(make_model(threads=0))
    for a, b in zip(one, many, strict=True):
        pd.testing.assert_frame_equal(a, b)


def test_tours_and_trips_agree(model):
    tours, trips = run(model)
    assert set(tours["segment"]) == set(SEGMENTS)
    grouped = trips.groupby("tour_id")
    assert (grouped["origin_id"].first() == tours["origin_id"]).all()
    assert (grouped["destination_id"].last() == tours["end_zone_id"]).all()
    assert (grouped.size() == tours["stops"] + 1).all()
    np.testing.assert_allclose(grouped["km"].sum(), tours["km"], rtol=1e-5)
    # Each trip leaves from where the one before it arrived, once the stop is over
    same = trips["tour_id"].eq(trips["tour_id"].shift(-1)).to_numpy()[:-1]
    assert (trips["destination_id"].to_numpy()[:-1] == trips["origin_id"].to_numpy()[1:])[same].all()
    arrival = trips["departure_time"] + trips["minutes"] / 60
    stay = (trips["departure_time"].to_numpy()[1:] - arrival.to_numpy()[:-1])[same]
    minutes = trips["segment"].map({name: s["stop_minutes"] for name, s in SEGMENTS.items()}).astype(float)
    np.testing.assert_allclose(60 * stay, minutes.to_numpy()[:-1][same], atol=1e-3)
    # The matrices hold every trip
    total = sum(np.asarray(model.trip_matrices(p.name)[c]) for p in model.periods for c in model.settings.classes)
    pairs = pd.crosstab(trips["origin_id"], trips["destination_id"])
    pairs = pairs.reindex(index=model.zone_ids, columns=model.zone_ids, fill_value=0)
    np.testing.assert_array_equal(total, pairs)


def test_vehicle_days_follow_the_rates_and_growth_only_adds(model):
    before = run(model)
    jobs = pd.read_csv(model.settings.path.parent / "zones.csv")["jobs"].sum()
    trades = before[0]["segment"] == "trades"
    assert trades.sum() == pytest.approx(0.05 * jobs, rel=0.02)
    model.settings.segments["trades"]["vehicle_days"]["jobs"] = 0.06
    before, after = by_vehicle(*before), by_vehicle(*run(model))
    assert len(after) > len(before)
    assert not changed(before, after) & before.keys()


def test_closed_zone_changes_only_the_vehicles_that_used_it(model):
    before = run(model)
    zone = before[1].query("segment == 'trades'")["destination_id"].mode()[0]
    model.set_zone_rules(pd.DataFrame({"zone_id": [zone], "class": "lcv", "period": "am", "closed": 1}))
    after = run(model)
    there = after[1].query("destination_id == @zone and period == 'am' and segment == 'trades'")
    assert (after[0].set_index("tour_id").loc[there["tour_id"], "end_zone_id"] == zone).all()
    stops = before[1][before[1]["tour_id"].eq(before[1]["tour_id"].shift(-1))]  # all trips but the last ones
    used = stops.query("destination_id == @zone and period == 'am' and segment == 'trades'")["tour_id"]
    used = set(before[0].loc[before[0]["tour_id"].isin(used), VEHICLE].itertuples(index=False, name=None))
    assert used and changed(by_vehicle(*before), by_vehicle(*after)) == used


def test_daily_charge_is_paid_once_and_moves_only_those_who_would_pay(model):
    before = run(model)
    area = model.zone_ids[:15]
    model.set_zone_rules(pd.DataFrame({"zone_id": area, "class": "lcv", "period": "all", "daily_charge": 12.0}))
    after = run(model)
    tours, trips = after
    inside = trips["destination_id"].isin(area) | trips["origin_id"].isin(area)
    pays = tours["tour_id"].isin(trips.loc[inside & (trips["assignment_class"] == "lcv"), "tour_id"])
    np.testing.assert_array_equal(tours["daily_charge"], np.where(pays, 12.0, 0.0))
    # Those that start or end the day inside pay anyway, so the charge doesn't change what they do
    entered = before[0]["tour_id"].isin(before[1].loc[before[1]["destination_id"].isin(area), "tour_id"])
    resident = before[0]["origin_id"].isin(area) | before[0]["end_zone_id"].isin(area)
    could = before[0][entered & ~resident & (before[0]["segment"] == "trades")]
    moved = changed(by_vehicle(*before), by_vehicle(*after))
    assert moved and moved <= set(could[VEHICLE].itertuples(index=False, name=None))
    assert pays.sum() < (entered | resident)[before[0]["segment"] == "trades"].sum()


def test_planned_tours_keep_their_limits_and_serve_every_stop(model):
    section = model.settings.segments["deliveries"]
    tours, trips = run(model)
    tours, trips = (table[table["segment"] == "deliveries"] for table in (tours, trips))
    expected = 40 * pd.read_csv(model.settings.path.parent / "zones.csv")["depots"].sum()
    assert tours["stops"].sum() == expected
    assert tours["stops"].between(1, section["max_stops"]).all()
    free_flow = model.skims.free_flow("rigid")
    at = {zone: i for i, zone in enumerate(model.zone_ids)}
    minutes = free_flow[trips["origin_id"].map(at), trips["destination_id"].map(at)]
    minutes = pd.Series(minutes, trips["tour_id"]).groupby(level=0).sum()
    minutes += 25 * tours.set_index("tour_id")["stops"]
    limit = 60 * section["max_hours"]
    assert 0.98 * limit < minutes.max() <= limit + 1e-3  # reached, and not passed
    # Joined into far fewer tours, and shorter ones, than a tour per stop
    assert len(tours) < expected / 5
    assert set(np.floor(tours["start_time"])) == {5, 6, 10}


def test_zones_can_be_those_of_a_project(make_model, tmp_path):
    from_file = make_model()
    from_file.run()
    with closing(sqlite3.connect(tmp_path / "project_database.sqlite")) as database:
        pd.read_csv(tmp_path / "zones.csv").assign(name="a").to_sql("zones", database, index=False)
    from_project = make_model(zones={"database": "project_database.sqlite", "table": "zones"})
    from_project.run()
    pd.testing.assert_frame_equal(from_project.tours, from_file.tours)
    with pytest.raises(ValueError, match="no table 'zone'"):
        make_model(zones={"database": "project_database.sqlite", "table": "zone"})


def test_planned_tours_reach_closed_zones_when_they_are_open(model):
    def stops(tours, trips):
        return trips[trips["tour_id"].eq(trips["tour_id"].shift(-1)) & (trips["assignment_class"] == "rigid")]

    before = run(model)
    area = model.zone_ids[::2]
    closed = {"zone_id": np.repeat(area, 2), "class": "rigid", "period": ["am", "midday"] * len(area), "closed": 1}
    model.set_zone_rules(pd.DataFrame(closed))
    tours, trips = run(model)
    there = stops(tours, trips).query("destination_id in @area")
    assert len(there) and set(there["period"]) <= {"night", "pm"}
    # The same stops, each made once, in more tours
    pd.testing.assert_series_equal(
        *(stops(*tables)["destination_id"].value_counts().sort_index() for tables in (before, (tours, trips)))
    )
    assert (tours["assignment_class"] == "rigid").sum() > (before[0]["assignment_class"] == "rigid").sum()


def test_replications_cut_the_noise_of_the_matrices(make_model):
    def spread(replications):
        cores = []
        for seed in range(6):
            model = make_model(seed=seed, replications=replications)
            model.run()
            cores.append(np.asarray(model.trip_matrices("midday")["lcv"]))
        return np.std(cores, axis=0).mean(), np.sum(cores)

    (one, total), (eight, total_eight) = spread(1), spread(8)
    assert eight < 0.5 * one
    assert total_eight == pytest.approx(total, rel=0.03)


def test_choices_follow_the_model(make_model):
    segments = copy.deepcopy(SEGMENTS)
    trades, deliveries = segments["trades"], segments["deliveries"]
    del trades["driver_home"]
    trades |= {"vehicle_days": {"depots": 20_000}, "start_hours": {9: 0.25, 12: 0.75}}
    deliveries["stops"] = {"depots": 20_000}
    model = make_model(segments=segments)
    tours, trips = run(model)
    zones = pd.read_csv(model.settings.path.parent / "zones.csv")
    depot = int(np.flatnonzero(zones["depots"])[0])
    time = model.skims.road("lcv", "midday")[0].astype(float)

    def check(rows, weight):
        share = rows["destination_id"].value_counts(normalize=True).reindex(model.zone_ids, fill_value=0)
        expected = weight / weight.sum()
        error = np.sqrt(expected * (1 - expected) / len(rows))
        assert np.abs((share.to_numpy() - expected) / error).max() < 4

    # The first stop of vehicles from one zone, by size, the leg to it and the leg back
    trades = tours[(tours["segment"] == "trades") & (tours["base_zone_id"] == model.zone_ids[depot])]
    first = trips[trips["tour_id"].isin(trades["tour_id"])].groupby("tour_id").nth(0)
    size = zones["households"] + 0.3 * zones["jobs"]
    check(first, (size * np.exp(-0.06 * time[depot] - 0.02 * time[:, depot])).to_numpy())
    assert (first["departure_time"] < 10).mean() == pytest.approx(0.25, abs=0.012)
    # Those that go on after it
    worked = (first["minutes"] + 50) / 60
    go_on = 1 / (1 + np.exp(-(1.8 - 0.2 * worked)))
    assert (trades["stops"] > 1).mean() == pytest.approx(go_on.mean(), abs=0.012)
    # The stops of planned tours, from the depot
    rigid = tours[(tours["assignment_class"] == "rigid") & (tours["base_zone_id"] == model.zone_ids[depot])]
    stops = trips[trips["tour_id"].isin(rigid["tour_id"]) & trips["tour_id"].eq(trips["tour_id"].shift(-1))]
    out = model.skims.free_flow("rigid").astype(float)
    reach = out[depot] + out[:, depot] + 25 <= 480
    check(stops, (zones["jobs"] * np.exp(-0.03 * out[depot]) * reach).to_numpy())


def test_outputs_are_laid_out_as_those_of_simpletour(model, tmp_path):
    tours, trips = run(model)
    model.write_outputs(tmp_path, iteration=2, summary=True)
    assert pq.read_schema(tmp_path / "vehicle_tours_iter_02.parquet").metadata[b"seed"] == b"1"
    pd.testing.assert_frame_equal(pd.read_parquet(tmp_path / "vehicle_trips_iter_02.parquet"), trips)
    assert (trips["hour"] == trips["departure_time"] // 1 % 24).all()
    ends = trips.groupby("tour_id").agg(first=("hour", "first"), last=("hour", "last"), trips=("trip_id", "last"))
    assert (ends.to_numpy() == np.column_stack([tours["out_hour"], tours["ret_hour"], tours["stops"] + 1])).all()

    summary = pd.read_parquet(tmp_path / "vehicle_summary_iter_02.parquet")
    by_segment = summary.groupby("segment", observed=True)[["tours", "vehicle_km", "charges_paid"]].sum()
    totals = model.totals()[["vehicle_days", "km", "daily_charges"]]
    np.testing.assert_allclose(by_segment.to_numpy(), totals.to_numpy())
    by_period = trips.groupby(["segment", "period"], observed=False)["weight"].sum()
    np.testing.assert_allclose(summary["trips"], by_period)
