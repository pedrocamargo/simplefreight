"""Orders from door to door, such as meals, that couriers with a vehicle of their own pick up and bring at once."""

import copy
import logging
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from region import CLASSES, GIG, ON_DEMAND, PARCELS, ban, set_skims, write_region

import simplefreight._engine as _engine
from simplefreight import FreightModel


@pytest.fixture
def make(tmp_path):
    """Makes a model of orders, with changes to their segment, to the class of the couriers, and other segments"""

    def make(moto=None, segments=None, **changes) -> FreightModel:
        path = write_region(
            tmp_path,
            segments=copy.deepcopy(segments or {}) | {"meals": copy.deepcopy(ON_DEMAND) | changes},
            classes={"lcv": copy.deepcopy(CLASSES["lcv"]), "car": {}, "moto": moto or {}},
        )
        model = FreightModel(path)
        set_skims(model)
        return model

    return make


def orders(model):
    """The trips that bring one, with the `load` that they are a part of, who sends it, and the hour of the order"""
    trips = model.trips.query("segment == 'meals'").copy()
    trips["load"] = trips["pickup"].cumsum()
    trips["sender"] = trips["customer_id"].where(trips["pickup"]).ffill()
    trips["leaves"] = trips["departure_time"].where(~trips["pickup"]).bfill()
    trips["at_door"] = trips["departure_time"] + trips["minutes"] / 60
    trips["called"] = trips["at_door"] - trips["waited"] / 60
    return trips[trips["waited"].notna()]


def customers(*frames):
    """Who gets each order, sorted"""
    out = pd.concat([frame[["customer", "customer_id"]].astype({"customer": str}) for frame in frames])
    return out.sort_values(["customer", "customer_id"], ignore_index=True)


def test_couriers_leave_home_pick_orders_up_and_bring_them(make):
    model = make()
    model.run()
    folder = model.settings.path.parent
    homes = pd.read_parquet(folder / "households.parquet").set_index("household_id")["home_zone_id"]
    industry = pd.read_parquet(folder / "firms.parquet").set_index("firm_id")["industry"]
    vehicles, tours, trips = model.vehicles, model.tours.set_index("tour_id"), model.trips
    assert len(vehicles) == ON_DEMAND["workers"]["number"] and vehicles["household_id"].is_unique
    assert (vehicles["firm_id"] == -1).all() and vehicles["carrier"].isna().all()
    assert (vehicles["base_zone_id"].to_numpy() == homes.loc[vehicles["household_id"]]).all()
    home = vehicles.set_index("vehicle_id")["base_zone_id"].loc[tours["vehicle_id"]].to_numpy()
    by_tour = trips.groupby("tour_id")
    first, second, last = by_tour.nth(0), by_tour.nth(1), by_tour.nth(-1)
    for zone in (tours["origin_id"], tours["end_zone_id"], first["origin_id"], last["destination_id"]):
        assert (zone.to_numpy() == home).all()
    assert second["pickup"].all() and (pd.concat([first, last])["customer_id"] == -1).all()
    # Who sends and who gets them
    sent, brought = trips[trips["pickup"]], trips[trips["waited"].notna()]
    assert (
        set(industry.loc[sent["customer_id"]]) == {"retail"} and not (trips["pickup"] & trips["waited"].notna()).any()
    )
    assert set(industry.loc[brought.loc[brought["customer"] == "firm", "customer_id"]]) == {"office"}
    at_home = brought.query("customer == 'household'")
    assert (homes.loc[at_home["customer_id"]].to_numpy() == at_home["destination_id"]).all()
    assert len(sent) + len(brought) + 2 * len(tours) == len(trips) and tours["stops"].sum() == len(brought)


def test_nobody_is_in_two_places_at_once_and_orders_come_in_time(make):
    model = make()
    model.run()
    trips, tours, of = model.trips, model.tours.set_index("tour_id"), model.settings.segments["meals"]
    same = trips["tour_id"].eq(trips["tour_id"].shift())
    before = trips.shift()[same]
    assert (trips.loc[same, "origin_id"] == before["destination_id"]).all()
    there = np.select([before["pickup"] == True, before["waited"].notna()], [5, 3], 0)  # noqa: E712
    spare = 60 * (trips.loc[same, "departure_time"] - before["departure_time"]) - before["minutes"] - there
    assert spare.min() > -1e-3
    # They wait for orders and for the end of the shift, but not with an order
    assert spare[trips.loc[same, "waited"].notna()].max() < 1e-3
    found = orders(model)
    assert found["waited"].min() > 0 and found["waited"].max() <= of["max_minutes"] + 1e-3
    assert (found["called"] <= found["leaves"] + 1e-6).all()
    hours = (found["called"] % 24).astype(int).value_counts(normalize=True).sort_index()
    asked = pd.Series(of["order_hours"]) / sum(of["order_hours"].values())
    assert set(hours.index) == set(asked.index) and np.abs(hours - asked).max() < 0.06
    # The last pick-up is within a shift, some of them of each length, and the way home is after it
    start = tours["start_time"]
    picked = trips[trips["pickup"]].set_index("tour_id")
    late = (picked["departure_time"] + picked["minutes"] / 60 - start.loc[picked.index]).groupby(level=0).max()
    assert late.max() <= 9 and ((late > 3).any() and (late > 5).any())


def test_orders_of_one_sender_go_together_where_that_is_sooner(make):
    alone, together = make(max_orders=1), make(max_orders=3)
    for model in (alone, together):
        model.settings.segments["meals"]["orders"]["households"]["persons"] = 0.1
        model.settings.segments["meals"]["workers"]["number"] = 600
        model.run()
    assert model.trips["pickup"].sum() < model.tours["stops"].sum()
    assert alone.trips["pickup"].sum() == alone.tours["stops"].sum()
    size = orders(together).groupby("load").size()
    assert set(size) == {1, 2, 3} and orders(together)["waited"].max() <= 45 + 1e-3
    assert len(together.undone) <= len(alone.undone)


def test_the_courier_who_is_there_first_takes_an_order():
    # Four zones along a road, 10 minutes apart, and two couriers at its ends
    minutes = 10 * np.abs(np.arange(4)[:, None] - np.arange(4)).astype(np.float32)
    closed, periods = np.zeros((2, 1, 4), np.uint8), np.zeros(24, np.int8)
    roads = SimpleNamespace(time=[minutes], distance=[minutes], closed=closed, period_of_hour=periods)
    ends = np.array([0, 3], np.int32)
    couriers = SimpleNamespace(
        home=ends, place=ends, electric=np.zeros(2, np.uint8), start=np.zeros(2), shift=np.full(2, 120.0)
    )
    # The first two are of one sender: the second goes along, as the courier hasn't left yet. The other one takes the
    # third, a minute before the first would be there
    given = SimpleNamespace(
        origin=np.array([1, 1, 3], np.int32),
        sender=np.array([0, 0, 1], np.int32),
        to=np.array([2, 3, 0], np.int32),
        call=np.array([10.0, 12.0, 50.0]),
    )
    trips, order, pickup, waited, done = _engine.on_demand(couriers, given, roads, minutes, 2, 5, 3, 45, np.inf, 2)
    courier, origin, destination, departure = trips
    assert done.all()
    assert list(zip(courier, origin, destination, departure, strict=True)) == [
        *[(0, 0, 0, 0), (0, 0, 1, 10), (0, 1, 2, 25), (0, 2, 3, 38), (0, 3, 0, 120)],
        *[(1, 3, 3, 0), (1, 3, 3, 50), (1, 3, 0, 55), (1, 0, 3, 120)],
    ]
    assert order.tolist() == [-1, 0, 0, 1, -1, -1, 2, 2, -1]
    assert pickup.tolist() == [False, True, False, False, False, False, True, False, False]
    assert waited[[2, 3, 7]].tolist() == [25, 36, 35]


def test_orders_are_the_same_whoever_brings_them(make):
    found, couriers = {}, {}
    model = make()
    for number in (200, 210):
        model.settings.segments["meals"]["workers"]["number"] = number
        model.run()
        assert len(model.vehicles) == number
        found[number] = customers(orders(model), model.undone)
        couriers[number] = set(model.vehicles["household_id"])
    pd.testing.assert_frame_equal(*found.values())
    assert len(couriers[200] - couriers[210]) <= 5


def test_more_couriers_where_some_orders_find_none(make, caplog):
    few = make(workers={"number": 60, "time": -0.05})
    with caplog.at_level(logging.WARNING, "simplefreight"):
        few.run()
    assert not few.vehicles["added"].any() and set(few.undone["reason"]) == {"vehicles"}
    assert f"{len(few.undone)} meals find no courier in time; a larger max_growth of moto" in caplog.text
    lost, before = len(few.undone), set(few.vehicles["household_id"])
    caplog.clear()
    model = make(workers={"number": 60, "time": -0.05}, moto={"max_growth": 3})
    with caplog.at_level(logging.WARNING, "simplefreight"):
        model.run()
    added = model.vehicles["added"].sum()  # all but as many as there were at first
    assert len(model.vehicles) - added == 60 and len(model.vehicles) <= 180
    assert len(model.undone) < 0.5 * lost and len(before - set(model.vehicles["household_id"])) <= 5
    times = len(model.vehicles) / 60
    assert f"too few couriers with a moto for their orders: they are now {times:.2f} times as large" in caplog.text


def test_a_household_gives_one_worker_among_all_segments(make):
    gig = copy.deepcopy(GIG) | {"workers": {"number": 100, "time": -0.05}}
    model = make(segments={"parcels": PARCELS, "gig": gig})
    model.run()
    workers = model.vehicles.query("household_id >= 0")
    assert workers.groupby("assignment_class", observed=True).size().to_dict() == {"car": 100, "moto": 200}
    assert workers["household_id"].is_unique
    assert set(model.trips["segment"]) == {"parcels", "gig", "meals"}
    assert not model.trips.query("segment != 'meals'")["pickup"].any()


def test_bans_choose_the_couriers_the_senders_and_the_customers(make):
    model = make(moto={"electric": 0.4})
    centre = model.zone_ids[:15].tolist()
    model.settings.bans = ban(centre, ["moto"], fuel="combustion")
    model.run()
    trips = model.trips.join(model.tours.set_index("tour_id")["electric"], "tour_id")
    inside = trips["destination_id"].isin(centre) | trips["origin_id"].isin(centre)
    assert trips.loc[inside, "electric"].all() and not trips.loc[~inside, "electric"].all()
    # With one for all, nobody goes there, and orders of others come from elsewhere
    model.settings.bans = ban(centre, ["moto"])
    model.run()
    assert not model.trips[["origin_id", "destination_id"]].isin(centre).any(axis=None)
    banned = model.undone.query("reason == 'banned'")
    assert len(banned) and set(banned["zone_id"]) <= set(centre)
    assert not model.undone.query("reason != 'banned'")["zone_id"].isin(centre).any()


def test_couriers_move_in_no_zone_during_the_hours_of_a_ban(make):
    model = make()
    centre = model.zone_ids[:15]
    model.settings.bans = ban(centre, ["moto"], periods=["midday"])
    model.run()
    trips = model.trips
    into = trips["destination_id"].isin(centre)
    assert not (into & (trips["period"] == "midday")).any() and (into & (trips["period"] != "midday")).any()


def test_the_range_of_electric_motorcycles_limits_their_day(make):
    model = make(moto={"range": 60, "electric": 0.5})
    model.run()
    km = model.vehicles.query("tours > 0").groupby("electric")["km"].max()
    assert km[True] <= 60 < km[False]


def test_orders_too_far_from_who_sends_them_are_undone(make):
    model = make(max_minutes=8)
    model.run()
    far = model.undone.query("reason == 'far'")
    assert len(far) and (far["base_zone_id"] == -1).all() and orders(model)["waited"].max() <= 8 + 1e-3


def test_orders_after_midnight_are_for_those_who_are_still_out(make):
    model = make(order_hours={22: 1, 0: 1}, start_hours={21: 1}, shift_hours={5: 1})
    model.run()
    late = orders(model).query("called >= 24")
    assert len(late) > 100 and set(late["hour"]) == {0, 1} and late["departure_time"].max() < 26


def test_couriers_without_orders_or_out_of_reach_are_warned_of(make, caplog):
    model = make(orders={"households": {"constant": 0.002}})
    with caplog.at_level(logging.WARNING, "simplefreight"):
        model.run()
    idle = (model.vehicles["tours"] == 0).sum()
    assert idle and f"{idle} of the 200 couriers with a moto get no orders" in caplog.text
    caplog.clear()
    model.settings.bans = ban(model.zone_ids, ["moto"])
    model.run()
    assert "200 of the 200 couriers with a moto are too far from where orders are picked up, or banned" in caplog.text
    assert not len(model.trips) and set(model.undone["reason"]) == {"banned"}


def test_calibration_finds_the_orders_the_couriers_and_who_sends(make):
    model = make()
    model.settings.replications = 5
    model.run()
    goal, of = model.totals().loc["meals"], model.settings.segments["meals"]
    of["workers"]["number"], of["pickups"]["time"] = 150.0, -0.03
    of["orders"]["households"]["persons"] = 0.02
    targets = pd.DataFrame(
        [(measure, "meals", goal[measure]) for measure in ("stops", "vehicle_days", "trip_km")],
        columns=["measure", "group", "target"],
    )
    model.calibrate(targets)
    found = model.totals().loc["meals"]
    for measure in ("stops", "vehicle_days", "trip_km"):
        assert found[measure] == pytest.approx(goal[measure], rel=0.03)
    of = model.settings.segments["meals"]
    assert of["workers"]["number"] == pytest.approx(200, rel=0.03) and of["pickups"]["time"] < -0.05
    # Without a target of their own, couriers grow along with the orders
    model.calibrate(pd.DataFrame([("stops", "meals", 1.5 * goal["stops"])], columns=targets.columns))
    assert model.settings.segments["meals"]["workers"]["number"] > 280
    # By industry of who gets them
    offices = pd.DataFrame([("stops", "meals", "office", 60.0)], columns=["measure", "group", "industry", "target"])
    households = customers(orders(model), model.undone)["customer"].eq("household").sum()
    model.calibrate(offices)
    got = customers(orders(model), model.undone)["customer"].value_counts() / 5
    assert got["firm"] == pytest.approx(60, rel=0.1) and got["household"] == pytest.approx(households / 5, rel=0.05)
    with pytest.raises(ValueError, match="change its order_hours"):
        model.calibrate(
            pd.DataFrame([("km_share", "am", "meals", 0.2)], columns=["measure", "period", "group", "target"])
        )


def test_threads_change_nothing_and_every_table_has_the_orders(make, tmp_path):
    model = make(moto={"electric": 0.5, "kwh_per_km": 0.05, "charger_kw": 1.0})
    model.run()
    tours, trips = model.tours, model.trips
    assert model.charging()["kwh"].sum() == pytest.approx(0.05 * model.vehicles.query("electric")["km"].sum())
    assert sum(np.asarray(model.trip_matrices(of.name)["moto"]).sum() for of in model.periods) == len(trips)
    model.write_outputs(tmp_path / "out", summary=True)
    model.settings.threads = 1
    model.run()
    pd.testing.assert_frame_equal(model.tours, tours)
    pd.testing.assert_frame_equal(model.trips, trips)
    model.settings.replications = 3
    model.run()
    assert model.vehicles["weight"].sum() == pytest.approx(200)


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"orders": {"firms": {"mining": 1}, "jobs_power": 1}}, "mining"),
        ({"pickups": {"firms": {"retail": 1}}}, "missing key 'time'"),
        ({"shift_hours": {30: 1}}, "shift_hours"),
        ({"shift_hours": {}}, "shift_hours"),
        ({"pickup_minutes": 50}, "pickup_minutes"),
        ({"max_orders": 0}, "max_orders"),
        ({"order_hours": {24: 1}}, "order_hours"),
        ({"max_stops": 10}, "unknown key 'max_stops'"),
        ({"workers": {"number": 5, "time": 0, "where": {"cars": 1}}}, "neither households nor persons have a column"),
        ({"class": "bike"}, "bike"),
    ],
)
def test_settings_that_make_no_sense_are_refused(make, changes, message):
    with pytest.raises(ValueError, match=message):
        make(**changes)
