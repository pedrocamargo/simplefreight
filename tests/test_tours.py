import copy
import sqlite3
from contextlib import closing

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest
from region import CLASSES, PARCELS, SEGMENTS, ban, set_skims

from simplefreight import FreightModel

VEHICLE = ["segment", "firm_id", "base_zone_id", "carrier", "number"]


def run(model):
    model.run()
    vehicles = model.vehicles.set_index("vehicle_id")[["carrier", "number"]]
    vehicles["carrier"] = vehicles["carrier"].astype(object).fillna("")
    return model.tours.join(vehicles, "vehicle_id"), model.trips


def read(model, name):
    return pd.read_parquet(model.settings.path.parent / f"{name}.parquet")


def stops_of(trips):
    return trips[trips.duplicated("tour_id", keep="last")]  # all the trips but the last of each tour


def by_vehicle(tours, trips):
    """Origin, destination and departure of the trips of each vehicle"""
    trips = trips.join(tours.set_index("tour_id")[VEHICLE[1:]], on="tour_id")
    columns = ["origin_id", "destination_id", "customer_id", "departure_time"]
    return {
        key: list(map(tuple, rows))
        for key, rows in trips.groupby(VEHICLE, observed=True)[columns].apply(lambda frame: frame.to_numpy()).items()
    }


def changed(before, after):
    return {key for key in before.keys() | after.keys() if before.get(key) != after.get(key)}


@pytest.mark.parametrize("bans", [{}, ban(range(10, 130, 10), fuel="combustion")])
def test_threads_do_not_change_results(make_model, bans):
    one, many = (run(make_model(threads=threads, bans=bans)) for threads in (1, 0))
    for a, b in zip(one, many, strict=True):
        pd.testing.assert_frame_equal(a, b)


def test_tours_and_trips_agree(model):
    tours, trips = run(model)
    assert set(tours["segment"]) == {*SEGMENTS, "parcels"}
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
    sections = model.settings.segments
    minutes = trips["segment"].map({name: s["stop_minutes"] for name, s in sections.items()}).astype(float)
    np.testing.assert_allclose(60 * stay, minutes.to_numpy()[:-1][same], atol=1e-3)
    # The matrices hold every trip
    total = sum(np.asarray(model.trip_matrices(p.name)[c]) for p in model.periods for c in model.settings.classes)
    pairs = pd.crosstab(trips["origin_id"], trips["destination_id"])
    pairs = pairs.reindex(index=model.zone_ids, columns=model.zone_ids, fill_value=0)
    np.testing.assert_array_equal(total, pairs)


def test_vehicles_go_out_by_industry_and_growth_only_adds(model):
    before = run(model)
    industry = read(model, "firms").set_index("firm_id")["industry"]
    vehicles = model.vehicles.query("assignment_class == 'lcv' and firm_id > 0")
    vehicles = vehicles.assign(industry=industry.loc[vehicles["firm_id"]].to_numpy())
    shares = vehicles.groupby("industry")["tours"].mean()
    assert shares.to_dict() == pytest.approx({"construction": 0.7, "office": 0.5, "wholesale": 0}, abs=0.02)
    by_zone = vehicles[vehicles["industry"] == "construction"].groupby("base_zone_id")["tours"].agg(["sum", "size"])
    assert (by_zone["sum"] - 0.7 * by_zone["size"]).abs().max() < 1
    model.settings.segments["trades"]["goes_out"]["construction"] = 0.8
    before, after = by_vehicle(*before), by_vehicle(*run(model))
    assert len(after) > len(before)
    assert not changed(before, after) & before.keys()


def test_stops_are_at_customers_of_the_zone(model):
    trips = stops_of(run(model)[1])
    firms, households = read(model, "firms").set_index("firm_id"), read(model, "households").set_index("household_id")
    to_firms = trips[trips["customer"] == "firm"]
    assert (firms["zone_id"].loc[to_firms["customer_id"]].to_numpy() == to_firms["destination_id"]).all()
    to_households = trips[trips["customer"] == "household"]
    assert (
        households["home_zone_id"].loc[to_households["customer_id"]].to_numpy() == to_households["destination_id"]
    ).all()
    assert len(to_firms) + len(to_households) == len(trips)
    industry = firms["industry"].loc[to_firms["customer_id"]].to_numpy()
    seen = to_firms.assign(industry=industry).groupby("segment", observed=True)["industry"].agg(set).to_dict()
    assert seen == {
        "trades": {"office", "retail"},
        "deliveries": {"retail", "construction"},
        "parcels": {"office", "retail"},
    }
    assert set(to_households["segment"]) == {"trades", "parcels"}
    # Larger households get more parcels, in proportion to their persons
    got = to_households[to_households["segment"] == "parcels"]["customer_id"].map(households["persons"])
    rate = got.value_counts() / households["persons"].value_counts()
    assert (rate / rate.index).to_numpy() == pytest.approx(0.05, abs=0.01)


def test_a_ban_changes_only_the_vehicles_that_used_the_zone(make_model):
    model = make_model(segments=SEGMENTS)
    before = run(model)
    zone = before[1].query("segment == 'trades'")["destination_id"].mode()[0]
    model.settings.bans = ban([zone], ["lcv"], periods=["am"])
    after = run(model)
    there = (
        "(destination_id == @zone or trip_id == 1 and origin_id == @zone) and period == 'am' and segment == 'trades'"
    )
    assert not len(after[1].query(there))
    used = before[1].query(there)["tour_id"]
    used = set(before[0].loc[before[0]["tour_id"].isin(used), VEHICLE].itertuples(index=False, name=None))
    assert used and changed(by_vehicle(*before), by_vehicle(*after)) == used


def test_daily_charge_is_paid_once_and_moves_only_those_who_would_pay(make_model):
    model = make_model(segments=SEGMENTS)
    before = run(model)
    area = model.zone_ids[:15]
    model.settings.charges = {"cordon": {"zones": area.tolist(), "vehicles": ["lcv"], "price": 12.0}}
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


def test_vehicles_with_nowhere_to_stop_stay_where_they_are(make_model, reopen):
    model = make_model(segments=SEGMENTS)
    base = model.zone_ids[3]
    firms = read(model, "firms")
    firms["lcv"] = np.where(firms["zone_id"] == base, 3, 0)
    firms.to_parquet(model.settings.path.parent / "firms.parquet")
    model = reopen()
    model.settings.bans = ban(model.zone_ids[model.zone_ids != base], ["lcv"])
    del model.settings.segments["trades"]["driver_home"]
    tours, trips = run(model)
    trades = trips[trips["segment"] == "trades"]
    assert len(trades) and set(trades["destination_id"]) == {base}
    model.settings.segments["trades"]["customers"] |= {"households": {"constant": 0}, "firms": {"retail": 0}}
    tours, _ = run(model)
    assert "trades" not in set(tours["segment"]) and model.vehicles["tours"].sum() == len(tours)


def test_no_vehicle_moves_in_or_out_while_it_is_banned_everywhere(model):
    model.settings.bans = ban(model.zone_ids, periods=["am"])
    tours, trips = run(model)
    assert (tours["stops"] > 0).all() and (trips["period"] != "am").all()
    assert trips["tour_id"].max() == len(tours) - 1


def test_depots_serve_their_territories(model):
    zones = pd.read_csv(model.settings.path.parent / "zones.csv", index_col="zone_id")
    households, firms = read(model, "households"), read(model, "firms")
    expected = 0.05 * households.groupby("home_zone_id")["persons"].sum()
    parcels = firms["industry"].map(PARCELS["parcels"]["firms"]).fillna(0) * firms["jobs"] ** 0.5
    expected += parcels.groupby(firms["zone_id"]).sum()

    def stops():
        tours, trips = run(model)
        tours = tours[tours["segment"] == "parcels"].set_index("tour_id")
        assert tours["stops"].max() <= PARCELS["max_stops"]
        return stops_of(trips[trips["segment"] == "parcels"]).join(tours[["base_zone_id", "carrier"]], "tour_id")

    made = stops()
    for column, share in PARCELS["carriers"].items():
        own = made[made["carrier"] == f"parcels: {column}"]
        assert (own["base_zone_id"] == own["destination_id"].map(zones[column])).all()
        by_zone = own["destination_id"].value_counts().reindex(zones.index, fill_value=0)
        assert ((by_zone - share * expected).abs() < 1).all()
    # Growth adds parcels, and a closed zone loses only its own
    by_zone = made["destination_id"].value_counts().reindex(zones.index, fill_value=0)
    model.settings.segments["parcels"]["parcels"]["households"]["persons"] = 0.06
    grown = stops()["destination_id"].value_counts().reindex(zones.index, fill_value=0)
    assert (grown >= by_zone).all() and grown.sum() > by_zone.sum()
    model.settings.bans = ban([30])
    closed = stops()["destination_id"].value_counts().reindex(zones.index, fill_value=0)
    pd.testing.assert_series_equal(closed, grown.where(grown.index != 30, 0))
    undone = model.undone.query("segment == 'parcels'")
    assert set(undone["zone_id"]) == {30} and len(undone) == grown[30] and set(undone["reason"]) == {"banned"}


def test_settings_that_make_no_sense_are_refused(make_model):
    def parcels(**changes):
        return {"segments": {"parcels": PARCELS | changes}}

    for changes, message in [
        (parcels(carriers={"x": 1}), "'x' has no zone_id for zone 10"),
        (parcels(carriers={"mail": 1}), "no numeric column 'mail'"),
        (parcels(chain="tours"), "expected services, goods, parcels"),
        ({"segments": {"trades": SEGMENTS["trades"] | {"deliveries": {}}}}, "unknown key 'deliveries'"),
        ({"households": None}, "the settings name no households"),
        ({"segments": {"lcv": SEGMENTS["trades"]}}, "also the name of a class"),
        ({"firms": "zones.csv"}, "missing column 'firm_id'"),
    ]:
        with pytest.raises(ValueError, match=message):
            make_model(**changes).run()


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


def test_planned_tours_reach_zones_outside_the_hours_of_their_ban(model):
    def stops(tours, trips):
        return stops_of(trips[trips["assignment_class"] == "rigid"])

    before = run(model)
    area = model.zone_ids[::2]
    model.settings.bans = ban(area, ["rigid"], periods=["am", "midday"])
    tours, trips = run(model)
    there = stops(tours, trips).query("destination_id in @area")
    assert len(there) and set(there["period"]) <= {"night", "pm"}
    # The same deliveries, each made once, in more tours, for which the vehicles wait
    was, now = (stops(*tables)["destination_id"].value_counts().sort_index() for tables in (before, (tours, trips)))
    pd.testing.assert_series_equal(now, was)
    assert there.join(tours.set_index("tour_id")["start_time"], "tour_id")["start_time"].max() > 16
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
    segments, classes = copy.deepcopy(SEGMENTS), copy.deepcopy(CLASSES)
    trades = segments["trades"]
    del trades["driver_home"]
    trades |= {"goes_out": {"construction": 1}, "start_hours": {9: 0.25, 12: 0.75}}
    make_model(segments=segments)  # writes the region
    model = make_model(segments=segments, classes=classes)
    path = model.settings.path
    firms, households = read(model, "firms"), read(model, "households")
    base = model.zone_ids[5]
    builder = firms.index[firms["industry"] == "construction"][0]
    firms.loc[builder, "zone_id"] = base
    firms["lcv"] = np.where(firms.index == builder, 20_000, 0)
    firms.to_parquet(path.parent / "firms.parquet")
    model = FreightModel(path)
    set_skims(model)
    tours, trips = run(model)
    time = model.skims.road("lcv", "midday")[0].astype(float)

    def check(rows, weight):
        share = rows["destination_id"].value_counts(normalize=True).reindex(model.zone_ids, fill_value=0)
        expected = weight / weight.sum()
        error = np.sqrt(expected * (1 - expected) / len(rows))
        assert np.abs((share.to_numpy() - expected) / error).max() < 4

    def in_zones(weight):
        return weight.groupby(firms["zone_id"]).sum().reindex(model.zone_ids, fill_value=0).to_numpy()

    # The first stop of the builder's vehicles, by the weight of the customers, the leg to it and the leg back
    trades = tours[tours["segment"] == "trades"]
    first = trips[trips["tour_id"].isin(trades["tour_id"])].groupby("tour_id").nth(0)
    weight = in_zones(firms["jobs"] * firms["industry"].isin(["office", "retail"]))
    homes = households["home_zone_id"].value_counts().reindex(model.zone_ids, fill_value=0).to_numpy()
    check(first, (weight + homes) * np.exp(-0.06 * time[5] - 0.02 * time[:, 5]))
    assert (first["customer"] == "household").mean() == pytest.approx(
        ((homes / (weight + homes))[(first["destination_id"] / 10 - 1).astype(int)]).mean(), abs=0.012
    )
    assert (first["departure_time"] < 10).mean() == pytest.approx(0.25, abs=0.012)
    # Those that go on after it
    worked = (first["minutes"] + 50) / 60
    go_on = 1 / (1 + np.exp(-(1.8 - 0.2 * worked)))
    assert (trades["stops"] > 1).mean() == pytest.approx(go_on.mean(), abs=0.012)


def test_outputs_are_laid_out_as_those_of_simpletour(model, tmp_path):
    tours, trips = run(model)
    model.write_outputs(tmp_path, iteration=2, summary=True)
    assert pq.read_schema(tmp_path / "vehicle_tours_iter_02.parquet").metadata[b"seed"] == b"1"
    pd.testing.assert_frame_equal(pd.read_parquet(tmp_path / "vehicle_trips_iter_02.parquet"), trips)
    pd.testing.assert_frame_equal(pd.read_parquet(tmp_path / "vehicles_iter_02.parquet"), model.vehicles)
    assert not (tmp_path / "vehicle_undone_iter_02.parquet").exists()  # there are none
    assert (trips["hour"] == trips["departure_time"] // 1 % 24).all()
    ends = trips.groupby("tour_id").agg(first=("hour", "first"), last=("hour", "last"), trips=("trip_id", "last"))
    assert (ends.to_numpy() == np.column_stack([tours["out_hour"], tours["ret_hour"], tours["stops"] + 1])).all()

    summary = pd.read_parquet(tmp_path / "vehicle_summary_iter_02.parquet")
    by_segment = summary.groupby("segment", observed=True)[["tours", "vehicle_km", "charges_paid"]].sum()
    totals = model.totals()[["tours", "km", "daily_charges"]]
    np.testing.assert_allclose(by_segment.to_numpy(), totals.to_numpy())
    by_period = trips.groupby(["segment", "period"], observed=False)["weight"].sum()
    np.testing.assert_allclose(summary["trips"], by_period)
