"""Goods: deliveries that customers receive, which choose a supplier, and the trucks that this sends out."""

import copy

import numpy as np
import pandas as pd
import pytest
from region import CLASSES, SEGMENTS, ban, set_skims, write_region

from simplefreight import FreightModel

GOODS = SEGMENTS["deliveries"]
SHARES = {1: 0.4, 3: 0.3, 6: 0.2, 12: 0.1}
LIMITS = {"electric": 0.5, "range": 60, "max_hours": 10}


@pytest.fixture
def make(tmp_path):
    """Makes a model of a segment of goods, or of `segments`, with changes to the class rigid and the firms"""

    def make(firms=None, rigid=None, segments=None, classes=None, **goods) -> FreightModel:
        segments = segments or {"deliveries": copy.deepcopy(GOODS) | goods}
        classes = (classes or {}) | {"rigid": copy.deepcopy(CLASSES["rigid"]) | {"electric": 0} | (rigid or {})}
        path = write_region(tmp_path, segments=segments, classes=classes)
        if firms is not None:
            table = pd.read_parquet(tmp_path / "firms.parquet")
            firms(table)
            table.to_parquet(tmp_path / "firms.parquet")
        model = FreightModel(path)
        set_skims(model)
        return model

    return make


def firms_of(model):
    return pd.read_parquet(model.settings.path.parent / "firms.parquet").set_index("firm_id")


def stops(model):
    trips = model.trips
    made = trips[trips.duplicated("tour_id", keep="last")]
    return made.join(model.tours.set_index("tour_id")[["firm_id", "base_zone_id", "vehicle_id", "electric"]], "tour_id")


def assert_shares(seen, expected):
    """The counts are what shares proportional to `expected` give, but for chance"""
    share, n = expected / expected.sum(), seen.sum()
    assert np.abs((seen - n * share) / np.sqrt(n * share * (1 - share) + 1e-9)).max() < 4.5


def test_firms_receive_their_deliveries_whoever_has_trucks(make):
    model = make()
    model.run()
    made, firms = stops(model), firms_of(model)
    receives = GOODS["receives"]
    expected = firms["industry"].map(receives["firms"]).fillna(0) * firms["jobs"] ** receives["jobs_power"]
    by_zone = made["destination_id"].value_counts().reindex(model.zone_ids, fill_value=0)
    assert ((by_zone - expected.groupby(firms["zone_id"]).sum()).abs() < 1).all() and not len(model.undone)
    assert set(firms["industry"].loc[made["firm_id"]]) == {"wholesale", "retail"}
    # More trucks don't bring more
    more = make(rigid={"vehicles": {"wholesale": 1, "retail": 0.1}})
    more.run()
    assert len(more.vehicles) > 1.9 * len(model.vehicles)
    columns = ["destination_id", "customer_id"]
    pd.testing.assert_series_equal(
        stops(more).value_counts(columns).sort_index(), made.value_counts(columns).sort_index()
    )


def test_tours_stay_within_their_limits(make):
    model = make()
    model.run()
    tours, trips = model.tours, model.trips
    assert tours["stops"].between(1, GOODS["max_stops"]).all()
    at = {zone: i for i, zone in enumerate(model.zone_ids)}
    minutes = model.skims.free_flow("rigid")[trips["origin_id"].map(at), trips["destination_id"].map(at)]
    minutes = pd.Series(minutes, trips["tour_id"]).groupby(level=0).sum() + 25 * tours["stops"]
    limit = 60 * GOODS["max_hours"]
    assert 0.9 * limit < minutes.max() <= limit + 1e-3  # near it, and not passed
    assert set(np.floor(tours["start_time"])) == {5, 6, 10}


@pytest.mark.parametrize("power", [0.5, 1.0])
def test_deliveries_choose_suppliers_by_industry_trucks_and_time(make, power):
    draws = np.random.default_rng(1)

    def firms(table):  # who receives is all in one zone, and suppliers have trucks enough for any day
        table.loc[table["industry"] == "retail", "zone_id"] = 60
        table["rigid"] = np.where(
            table["industry"].isin(["wholesale", "construction"]), draws.choice([0, 60, 240], len(table)), 0
        )

    suppliers = {"firms": {"wholesale": 1, "construction": 0.3}, "vehicles_power": power, "time": -0.04}
    model = make(firms, receives={"firms": {"retail": 60}, "jobs_power": 0}, suppliers=suppliers, start_hours={5: 1})
    model.run()
    made, firms = stops(model), firms_of(model)
    assert set(made["destination_id"]) == {60} and len(made) > 40_000 and not len(model.undone)
    at = np.searchsorted(model.zone_ids, firms["zone_id"])
    time = model.skims.free_flow("rigid").astype(float)[at, 5]
    weight = firms["industry"].map(suppliers["firms"]).fillna(0) * firms["rigid"] ** power * np.exp(-0.04 * time)
    seen = made["firm_id"].value_counts().reindex(firms.index, fill_value=0)
    assert_shares(seen.groupby(firms["zone_id"]).sum(), weight.groupby(firms["zone_id"]).sum())
    assert_shares(seen[weight > 0], weight[weight > 0])


def test_suppliers_of_a_zone_have_near_clients_and_long_rounds_more_of_them(make):
    model = make(max_stops=SHARES, rigid={"vehicles": {"wholesale": 2, "retail": 0.3}})
    model.run()
    most = model.tours.groupby("firm_id")["stops"].max()
    assert set(SHARES) <= set(most) and most.max() == 12
    made, time = stops(model), model.skims.free_flow("rigid")
    to = np.searchsorted(model.zone_ids, made["destination_id"])

    def apart(owner):  # the mean minutes between the clients of the same owner
        return np.mean(
            [time[np.ix_(to[rows], to[rows])].mean() for rows in made.groupby(owner).indices.values() if len(rows) > 5]
        )

    assert apart("firm_id") < 0.8 * apart("base_zone_id")
    # Firms with rounds of 12 stops bring more than those of 1 with as many trucks
    trucks, brought = model.vehicles.groupby("firm_id").size(), model.tours.groupby("firm_id")["stops"].sum()
    assert (brought / trucks)[most.index[most > 6]].mean() > 3 * (brought / trucks)[most.index[most == 1]].mean()


@pytest.mark.parametrize("tours_a_day", [1, 2.5])
def test_firms_send_out_the_trucks_that_their_tours_need(make, tours_a_day):
    model = make(rigid={"tours_a_day": tours_a_day, "vehicles": {"wholesale": 2}}, max_stops=4, max_hours=4)
    model.run()
    tours = model.tours.groupby("firm_id").size()
    owned, out = model.vehicles.groupby("firm_id").size(), model.vehicles.query("tours > 0").groupby("firm_id").size()
    wanted = (tours / tours_a_day).clip(lower=1)
    few = wanted + 1 <= owned[tours.index]  # and otherwise all of them go out
    assert few.sum() > 40 and (out - wanted)[few].min() > -1
    assert out[few].sum() == pytest.approx(wanted[few].sum(), rel=0.1 if tours_a_day == 1 else 0.25)
    assert not len(model.undone)


def test_trucks_go_out_again_once_they_are_back_and_what_they_cannot_make_goes_to_others(make):
    def many(rate):
        model = make(receives={"firms": {"retail": rate}, "jobs_power": 0.5})
        model.run()
        tours = model.tours.sort_values(["vehicle_id", "start_time"])
        same = tours["vehicle_id"].eq(tours["vehicle_id"].shift()).to_numpy()[1:]
        assert (tours["start_time"].to_numpy()[1:] >= tours["end_time"].to_numpy()[:-1] - 1e-9)[same].all()
        hours = (tours["end_time"] - tours["start_time"]).groupby(tours["vehicle_id"]).agg(["sum", "size"])
        assert hours.loc[hours["size"] > 1, "sum"].max() <= CLASSES["rigid"]["max_hours"]
        assert tours.groupby("vehicle_id")["start_time"].agg(np.ptp).max() < 24
        firms = firms_of(model)
        wanted = rate * (firms["jobs"] ** 0.5)[firms["industry"] == "retail"].sum()
        assert len(stops(model)) + len(model.undone) == pytest.approx(wanted, abs=30)
        return model, hours

    model, _ = many(2.5)
    assert not len(model.undone)  # there is time for all, though not at the first choice of each
    trucks = model.vehicles.groupby("firm_id").size()
    busy = model.vehicles.groupby("firm_id")["hours"].sum() / trucks
    assert (busy > 7).any() and (busy < 7).any()
    model, hours = many(12)
    undone = model.undone
    assert len(undone) and set(undone["reason"]) == {"vehicles"} and (undone["base_zone_id"] == -1).all()
    assert (model.vehicles["tours"] > 0).mean() > 0.95 and hours["sum"].mean() > 6


def test_the_fleet_grows_as_far_as_it_may_when_trucks_are_too_few(make, caplog):
    def day(most):
        def firms(table):  # those of the wholesalers are known
            table["rigid"] = np.where(table["industry"] == "wholesale", 2, np.nan)

        caplog.clear()
        receives = {"firms": {"retail": 8}, "jobs_power": 0.5}
        model = make(firms, rigid={"max_growth": most, "electric": 0.4}, receives=receives)
        model.run()
        return (
            model,
            model.vehicles.set_index(["firm_id", "number"]),
            [record.getMessage() for record in caplog.records],
        )

    model, before, warned = day(1)
    assert set(model.undone["reason"]) == {"vehicles"} and not before["added"].any()
    assert len(warned) == 1 and warned[0].startswith(f"{len(model.undone)} deliveries find no vehicle")
    some, larger, warned = day(1.3)
    assert len(larger) == pytest.approx(1.3 * len(before), rel=0.02) and 0 < len(some.undone) < len(model.undone)
    assert len(warned) == 2 and f"with {len(larger) - len(before)} more" in warned[0]
    enough, whole, warned = day(20)
    assert not len(enough.undone) and len(warned) == 1 and whole["added"].mean() < 0.9
    assert enough.totals("class")["added"]["rigid"] == whole["added"].sum()
    for vehicles in (larger, whole):  # all firms with trucks get more, and keep those that they had
        own = vehicles[~vehicles["added"]]
        pd.testing.assert_series_equal(own["electric"].sort_index(), before["electric"].sort_index())
        assert set(vehicles.index.get_level_values(0)) == set(before.index.get_level_values(0))
    assert set(larger.index) <= set(whole.index)


def test_vehicles_added_for_goods_change_no_service(make, caplog):
    def tours(most):
        van = {"lcv": copy.deepcopy(CLASSES["lcv"]) | {"max_growth": most}}
        heavy = copy.deepcopy(GOODS) | {"vehicles": ["lcv"], "receives": {"firms": {"retail": 6}, "jobs_power": 0.5}}
        model = make(classes=van, segments={"trades": copy.deepcopy(SEGMENTS["trades"]), "deliveries": heavy})
        model.run()
        return model, model.tours.query("segment == 'trades'").drop(columns="vehicle_id")

    (model, before), (larger, after) = tours(1), tours(10)
    assert len(model.undone) and not len(larger.undone) and larger.vehicles["added"].any()
    pd.testing.assert_frame_equal(before, after)


def test_deliveries_too_far_for_a_tour_call_for_no_vehicles(make, caplog):
    def one(table):  # firm has all the trucks, in the first zone
        table["rigid"] = 1000 * (table.index == table.query("industry == 'wholesale'")["zone_id"].idxmin())

    model = make(one, rigid={"max_growth": 5}, max_hours=1)
    model.run()
    assert set(model.undone["reason"]) == {"far"} and not model.vehicles["added"].any() and not caplog.records
    assert set(model.undone["zone_id"]).isdisjoint(model.trips["destination_id"])


def test_a_firm_uses_the_type_of_truck_that_may_go_there(make):
    def firms(table):
        table["lcv"], table["rigid"] = (np.where(table["industry"] == "wholesale", n, 0) for n in (2, 3))

    van = {"lcv": {"vehicles": {"wholesale": 1}, "jobs_power": 0.5}}
    model = make(firms, classes=van, vehicles=["rigid", "lcv"], max_stops={"rigid": 12, "lcv": 5})
    model.run()
    before = stops(model)
    assert set(before["assignment_class"]) == {"rigid"}
    area = [zone for zone in model.zone_ids[:12].tolist()]

    def firms_outside(table):
        firms(table)
        table.loc[table["zone_id"].isin(area), "rigid"] = 0

    model = make(firms_outside, classes=van, vehicles=["rigid", "lcv"], max_stops={"rigid": 12, "lcv": 5})
    model.settings.bans = ban(area, ["rigid"])
    model.run()
    after = stops(model)
    vans, own_rigid = after["assignment_class"] == "lcv", ~after["base_zone_id"].isin(area)
    assert not len(model.undone) and len(after) == len(before)
    assert vans[after["destination_id"].isin(area)].all()
    assert not vans[~after["destination_id"].isin(area) & own_rigid].any()
    assert model.tours.groupby("assignment_class", observed=True)["stops"].max().to_dict() == {"lcv": 5, "rigid": 12}
    summary = model.summary().set_index(["segment", "assignment_class", "period"])["tours"]
    by_class = model.tours.groupby("assignment_class", observed=True).size()
    assert summary.groupby("assignment_class", observed=True).sum().to_dict() == by_class.to_dict()


def test_deliveries_where_trucks_are_banned_find_a_supplier_that_may_go(make):
    model = make(rigid={"electric": 0.3})
    model.run()
    before = stops(model)
    area = model.zone_ids[:12]
    model.settings.bans = ban(area, ["rigid"], fuel="combustion")
    model.run()
    after = stops(model)
    inside = after["destination_id"].isin(area)
    assert after.loc[inside, "electric"].all() and not len(model.undone)
    assert inside.sum() == before["destination_id"].isin(area).sum()
    model.settings.classes["rigid"]["electric"] = 0.0
    model.run()  # only firms of the area have electric trucks now
    after = stops(model)
    assert after.loc[after["destination_id"].isin(area), "base_zone_id"].isin(area).all()
    model.settings.bans = ban(area, ["rigid"])
    model.run()  # and now none has any that may go
    assert set(model.undone["reason"]) == {"banned"} and set(model.undone["zone_id"]) <= set(area)
    assert not stops(model)["destination_id"].isin(area).any()


def test_calibration_gives_the_shares_of_tours_by_stops(make):
    model = make(max_stops=SHARES, rigid={"vehicles": {"wholesale": 2, "retail": 0.3}})
    targets = pd.DataFrame(
        {"measure": "stops_share", "group": "deliveries", "stops": [1, 2, 4], "target": [0.3, 0.3, 0.4]}
    )
    report = model.calibrate(targets, tolerance=0.02)
    assert np.abs(report["final"] - report["target"]).max() <= 0.02
    with pytest.raises(ValueError, match="from 1"):
        model.calibrate(targets.assign(stops=[2, 3, 4]))


def test_a_target_out_of_reach_leaves_the_others_met(make, caplog):
    model = make(max_stops=SHARES, rigid={"vehicles": {"wholesale": 2, "retail": 0.3}})
    model.settings.segments["deliveries"]["suppliers"]["time"] = -0.001  # trips are as long as they get
    columns = ["measure", "group", "stops", "target"]
    rows: list[tuple] = [("trip_km", "deliveries", None, 100), ("stops", "deliveries", None, 9_000)]
    rows += [("stops_share", "deliveries", first, share) for first, share in {1: 0.3, 2: 0.3, 4: 0.4}.items()]
    report = model.calibrate(pd.DataFrame(rows, columns=columns), tolerance=0.02)
    final = report.set_index("measure")["final"]
    assert final["trip_km"] < 20 and "it misses trip_km of deliveries by" in caplog.text
    assert final["stops"] == pytest.approx(9_000, rel=0.02)
    assert final["stops_share"].to_numpy() == pytest.approx([0.3, 0.3, 0.4], abs=0.02)
    assert model.totals("segment").loc["deliveries", "trip_km"] == final["trip_km"]


def test_calibration_sets_what_is_received_and_the_trucks_that_go_out(make):
    model = make(rigid={"vehicles": {"wholesale": 2}, "tours_a_day": 1.2}, max_stops=5, max_hours=5)
    model.run()
    totals = model.totals("class").loc["rigid"]
    targets = pd.DataFrame(
        [("km", "rigid", 1.4 * totals["km"]), ("vehicle_days", "rigid", 1.1 * totals["vehicle_days"])],
        columns=["measure", "group", "target"],
    )
    report = model.calibrate(targets, tolerance=0.02)
    assert (report["final"] / report["target"]).to_numpy() == pytest.approx(1, abs=0.02)
    assert model.settings.classes["rigid"]["tours_a_day"] > 1.3
    assert model.settings.segments["deliveries"]["receives"]["firms"]["retail"] > 1.3 * 1.2


def test_electric_vehicles_keep_to_the_rounds_of_their_firm(make):
    model = make(max_stops=SHARES, stop_hours=5, rigid={"vehicles": {"wholesale": 2, "retail": 0.3}} | LIMITS)
    area = model.zone_ids[:12]
    model.settings.bans = ban(area, ["rigid"], fuel="combustion")
    model.run()
    tours, trips = model.tours, model.trips
    at_stops = trips[trips["destination_id"].isin(area) & trips["customer"].notna()]
    assert len(at_stops) and tours["electric"].to_numpy()[at_stops["tour_id"]].all()
    assert tours[tours["electric"]].groupby("vehicle_id")["km"].sum().max() <= 60
    assert not len(model.undone)
    # A long round spends no more than `stop_hours` at its stops, whoever makes it
    driven = trips.groupby("tour_id")["minutes"].sum() / 60
    assert (tours["end_time"] - tours["start_time"] - driven).max() <= 5.01
    # With a shorter range, some zones have no firm with electric trucks near enough
    model.settings.classes["rigid"]["range"] = 12
    model.run()
    assert "range" in set(model.undone["reason"]) and set(model.undone["zone_id"]) <= set(area)


@pytest.mark.parametrize("limits", [{}, LIMITS])
def test_segments_share_the_trucks_of_a_firm(make, limits):
    def run(names):
        segments = {name: GOODS | {"stop_minutes": minutes} for name, minutes in names.items()}
        model = make(segments=segments, rigid={"vehicles": {"wholesale": 0.6, "retail": 0.3}} | limits)
        if limits:
            model.settings.bans = ban(model.zone_ids[:12], ["rigid"], fuel="combustion")
        model.run()
        return model

    alone, both = run({"food": 25}), run({"food": 25, "drinks": 15})
    pd.testing.assert_frame_equal(alone.vehicles.iloc[:, :7], both.vehicles.iloc[:, :7])
    tours = both.tours.sort_values(["vehicle_id", "start_time"])
    before = tours.groupby("vehicle_id")[["end_time", "segment"]].shift()
    again = before["end_time"].notna()
    assert (tours["start_time"] >= before["end_time"] - 1e-9)[again].all()
    assert (tours["segment"].astype(str) != before["segment"].astype(str))[again].sum() > 30  # both on the same day
    # Neither changes the deliveries of the other, nor the time that they take
    wanted = [
        of.tours.query("segment == 'food'")["stops"].sum() + (of.undone["segment"] == "food").sum()
        for of in (alone, both)
    ]
    assert wanted[0] == wanted[1]
    driven = both.trips.groupby("tour_id")["minutes"].sum()
    spent = 60 * (both.tours["end_time"] - both.tours["start_time"]) - driven
    np.testing.assert_allclose(
        spent / both.tours["stops"], both.tours["segment"].map({"food": 25, "drinks": 15}).astype(float), rtol=1e-3
    )
    if limits:
        assert tours[tours["electric"]].groupby("vehicle_id")["km"].sum().max() <= 60
