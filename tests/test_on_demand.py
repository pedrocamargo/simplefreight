"""Orders from door to door, such as meals, that gig workers pick up and bring at once."""

import copy
import logging
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from region import CLASSES, ON_DEMAND, PARCELS, RIDERS, ban, set_skims, write_region

import simplefreight._engine as _engine
from simplefreight import FreightModel


@pytest.fixture
def make(tmp_path):
    """Makes a model of orders and of the riders who bring them, with changes to the orders, the riders, their class and
    other segments"""

    def make(moto=None, segments=None, riders=None, **meals) -> FreightModel:
        path = write_region(
            tmp_path,
            segments=copy.deepcopy(segments or {})
            | {"meals": copy.deepcopy(ON_DEMAND) | meals, "riders": copy.deepcopy(RIDERS) | (riders or {})},
            classes={"lcv": copy.deepcopy(CLASSES["lcv"]), "car": {}, "moto": moto or {}},
        )
        model = FreightModel(path)
        set_skims(model)
        return model

    return make


def orders(model):
    """The trips to a door, with who sends the order, when it asked and when the rider left for the pick-up"""
    trips = model.trips
    door, before = trips["waited"].notna(), trips.shift()
    out = trips[door].copy()
    out["sender"], out["set_off"] = before.loc[door, "customer_id"], before.loc[door, "departure_time"]
    out["called"] = out["departure_time"] + (out["minutes"] - out["waited"]) / 60
    return out


def customers(*frames):
    """Who gets each order, sorted"""
    out = pd.concat([frame[["customer", "customer_id"]].astype({"customer": str}) for frame in frames])
    return out.sort_values(["customer", "customer_id"], ignore_index=True)


def riders(number, **more):
    return {"workers": {"number": number, "time": -0.05}} | more


def test_riders_go_from_home_to_a_sender_pick_orders_up_and_bring_them(make):
    model = make()
    model.run()
    folder = model.settings.path.parent
    homes = pd.read_parquet(folder / "households.parquet").set_index("household_id")["home_zone_id"]
    industry = pd.read_parquet(folder / "firms.parquet").set_index("firm_id")["industry"]
    vehicles, tours, trips = model.vehicles, model.tours.set_index("tour_id"), model.trips
    assert len(vehicles) == RIDERS["workers"]["number"] and vehicles["household_id"].is_unique
    assert (vehicles["firm_id"] == -1).all() and vehicles["carrier"].isna().all()
    assert (vehicles["base_zone_id"].to_numpy() == homes.loc[vehicles["household_id"]]).all()
    home = vehicles.set_index("vehicle_id")["base_zone_id"].loc[tours["vehicle_id"]].to_numpy()
    by_tour = trips.groupby("tour_id")
    first, second, last = by_tour.nth(0), by_tour.nth(1), by_tour.nth(-1)
    for zone in (tours["origin_id"], tours["end_zone_id"], first["origin_id"], last["destination_id"]):
        assert (zone.to_numpy() == home).all()
    nobody = pd.concat([first, last])
    assert second["pickup"].all() and (nobody["customer_id"] == -1).all() and nobody["demand"].isna().all()
    # Nothing between a pick-up and its door: each pick-up is followed by the door of an order
    sent, brought = trips[trips["pickup"]], trips[trips["waited"].notna()]
    assert (brought.index == sent.index + 1).all() and (brought["tour_id"].to_numpy() == sent["tour_id"]).all()
    assert len(sent) + len(brought) + 2 * len(tours) == len(trips) and tours["stops"].sum() == len(brought)
    assert set(trips["segment"]) == {"riders"} and set(sent["demand"]) == set(brought["demand"]) == {"meals"}
    assert set(industry.loc[sent["customer_id"]]) == {"retail"}
    assert set(industry.loc[brought.loc[brought["customer"] == "firm", "customer_id"]]) == {"office"}
    at_home = brought.query("customer == 'household'")
    assert (homes.loc[at_home["customer_id"]].to_numpy() == at_home["destination_id"]).all()


def test_nobody_is_in_two_places_at_once_and_orders_come_in_time(make):
    model = make()
    model.run()
    trips, tours, of = model.trips, model.tours, model.settings.segments["meals"]
    same = trips["tour_id"].eq(trips["tour_id"].shift())
    before = trips.shift()[same]
    assert (trips.loc[same, "origin_id"] == before["destination_id"]).all()
    there = np.select([before["pickup"] == True, before["waited"].notna()], [5, 3], 0)  # noqa: E712
    spare = 60 * (trips.loc[same, "departure_time"] - before["departure_time"]) - before["minutes"] - there
    assert spare.min() > -1e-3
    # They wait for orders and for the end of their hours, but not with an order
    assert spare[trips.loc[same, "waited"].notna()].max() < 1e-3
    found = orders(model)
    assert found["waited"].min() > 0 and found["waited"].max() <= of["max_minutes"] + 1e-3
    assert (found["called"] <= found["set_off"] + 1e-6).all()
    hours = (found["called"] % 24).astype(int).value_counts(normalize=True).sort_index()
    asked = pd.Series(of["order_hours"]) / sum(of["order_hours"].values())
    assert set(hours.index) == set(asked.index) and np.abs(hours - asked).max() < 0.06
    # Everybody is home by the end of their own hours, and stays until then
    out = (tours["end_time"] - tours["start_time"]).to_numpy()
    theirs = np.array(sorted(RIDERS["max_hours"]))
    drawn = theirs[np.searchsorted(theirs, out - 1e-4)]
    assert (out <= drawn + 1e-4).all() and (drawn - out < 0.01).mean() > 0.95 and set(drawn) == set(theirs)


def test_the_rider_who_is_there_first_takes_an_order_and_is_home_in_time():
    # Four zones along a road, 10 minutes apart, and two riders at its ends, one for two hours and one for one
    minutes = 10 * np.abs(np.arange(4)[:, None] - np.arange(4)).astype(np.float32)
    closed, periods = np.zeros((2, 1, 4), np.uint8), np.zeros(24, np.int8)
    roads = SimpleNamespace(time=[minutes], distance=[minutes], closed=closed, period_of_hour=periods)
    kind = SimpleNamespace(**vars(roads), free_flow=minutes, longest=minutes, range=np.inf)
    ends = np.array([0, 3], np.int32)
    workers = SimpleNamespace(
        kind=np.zeros(2, np.int32),
        home=ends,
        place=ends,
        electric=np.zeros(2, np.uint8),
        start=np.zeros(2),
        max_minutes=np.array([120.0, 60.0]),
    )
    # The first goes to the one who is 10 minutes away. The second is picked up where the other one is, who would be
    # home after their hours, and goes to the first one, who is done with the first order by then
    given = SimpleNamespace(
        origin=np.array([1, 3], np.int32),
        to=np.array([2, 0], np.int32),
        call=np.array([10.0, 12.0]),
        pickup_minutes=np.full(2, 5.0),
        stop_minutes=np.full(2, 3.0),
        max_minutes=np.full(2, 90.0),
    )
    worker, order, arrive, done = _engine.dispatch(workers, given, [kind])
    assert worker.tolist() == [0, 0] and order.tolist() == [0, 1] and done.all()
    assert arrive.tolist() == [20, 48]


def slowly(kinds, w, o):
    """Who gets each order, worked out again from the rules, one period of times"""
    time, km = [of.time[0] for of in kinds], [of.distance[0] for of in kinds]

    def shut(c, zone):
        return kinds[w.kind[c]].closed[w.electric[c], 0, zone]

    able = [c for c in range(len(w.kind)) if not shut(c, w.home[c]) and not shut(c, w.place[c])]
    free = {c: w.start[c] + time[w.kind[c]][w.home[c], w.place[c]] for c in able}
    gone = {c: np.float64(km[w.kind[c]][w.home[c], w.place[c]]) for c in able}
    here = w.place.copy()
    found = []
    for i, (origin, to, call) in enumerate(zip(o.origin, o.to, o.call, strict=True)):
        best = None
        for c in able:
            k, home = w.kind[c], w.home[c]
            arrive = max(call, free[c]) + time[k][here[c], origin]
            door = arrive + o.pickup_minutes[i] + time[k][origin, to]
            back = door + o.stop_minutes[i] + time[k][to, home]
            far = gone[c] + km[k][here[c], origin] + km[k][origin, to]
            if (
                door <= call + o.max_minutes[i]
                and back - w.start[c] <= w.max_minutes[c]
                and not (shut(c, origin) or shut(c, to) or shut(c, home))
                and not (w.electric[c] and far + km[k][to, home] > kinds[k].range)
                and (best is None or (arrive, k, free[c]) < best[0])
            ):
                best = (arrive, k, free[c]), c, door + o.stop_minutes[i], far
        if best is not None:
            (arrive, _, _), c, free[c], gone[c] = best
            here[c] = to
            found.append((c, i, arrive))
    return found


@pytest.mark.parametrize("n_zones", [60, 400])
def test_each_order_goes_to_the_rider_who_can_be_there_first(n_zones):
    # Riders of two kinds of vehicle in one pool, in a city that is small or larger than what the search goes through
    draws = np.random.default_rng(n_zones)
    at = draws.uniform(0, 20, (n_zones, 2))
    kinds = []
    for speed, banned, reach in ((30.0, slice(0, 6), np.inf), (15.0, slice(6, 9), 45.0)):
        crow = np.hypot(*(at[:, None] - at).T)
        km = (crow * draws.uniform(1.1, 1.5, (n_zones, n_zones)) + 0.2).astype(np.float32, order="C")
        time = (km * np.float32(60 / speed)).astype(np.float32)
        closed = np.zeros((2, 1, n_zones), np.uint8)
        closed[0, 0, banned] = 1
        periods = np.zeros(24, np.int8)
        of = SimpleNamespace(time=[time], distance=[km], closed=closed, period_of_hour=periods)
        of.free_flow, of.longest, of.range = time, km, reach
        kinds.append(of)
    n, m = 60, 300

    def zones(size):
        return draws.integers(0, n_zones, size).astype(np.int32)

    workers = SimpleNamespace(
        kind=(draws.random(n) < 0.4).astype(np.int32),
        home=zones(n),
        place=zones(n),
        electric=(draws.random(n) < 0.5).astype(np.uint8),
        start=draws.uniform(600, 900, n),
        max_minutes=draws.choice([90.0, 180.0, 400.0], n),
    )
    given = SimpleNamespace(
        origin=zones(m),
        to=zones(m),
        call=np.sort(draws.uniform(600, 1200, m)),
        pickup_minutes=draws.choice([3.0, 8.0], m),
        stop_minutes=draws.choice([2.0, 4.0], m),
        max_minutes=draws.choice([50.0, 90.0], m),
    )
    worker, order, arrive, done = _engine.dispatch(workers, given, kinds)
    expected = slowly(kinds, workers, given)
    assert list(zip(worker, order, strict=True)) == [(c, i) for c, i, _ in expected]
    np.testing.assert_allclose(arrive, [when for _, _, when in expected])
    assert 0 < done.sum() < m and set(workers.kind[worker]) == {0, 1}


def test_orders_are_the_same_whoever_brings_them(make):
    found, households = {}, {}
    model = make()
    for number in (0, 200, 210):
        model.settings.segments["riders"]["workers"]["number"] = number
        model.run()
        assert len(model.vehicles) == number
        brought = orders(model) if number else model.trips
        found[number] = customers(brought, model.undone)
        households[number] = set(model.vehicles["household_id"])
    pd.testing.assert_frame_equal(found[0], found[200])
    pd.testing.assert_frame_equal(found[0], found[210])
    assert len(households[200] - households[210]) <= 5


def test_more_riders_where_some_orders_find_none(make, caplog):
    few = make(riders=riders(60))
    with caplog.at_level(logging.WARNING, "simplefreight"):
        few.run()
    assert not few.vehicles["added"].any() and set(few.undone["reason"]) == {"vehicles"}
    assert f"{len(few.undone)} meals find no gig worker in time; a larger max_growth of moto" in caplog.text
    lost, before = len(few.undone), set(few.vehicles["household_id"])
    caplog.clear()
    model = make(riders=riders(60), moto={"max_growth": 3})
    with caplog.at_level(logging.WARNING, "simplefreight"):
        model.run()
    added = model.vehicles["added"].sum()  # all but as many as there were at first
    assert len(model.vehicles) - added == 60 and len(model.vehicles) <= 180
    assert len(model.undone) < 0.5 * lost and len(before - set(model.vehicles["household_id"])) <= 5
    times = len(model.vehicles) / 60
    assert f"too few gig workers of class moto for their orders: they are now {times:.2f} times as large" in caplog.text


def test_the_next_segment_of_riders_takes_the_orders_that_are_left(make):
    more = copy.deepcopy(RIDERS) | {"class": "car"} | riders(40)
    model = make(riders=riders(40))
    model.run()
    alone, lost = model.trips, len(model.undone)
    model = make(riders=riders(40), moto={"max_growth": 3}, segments={"others": more})
    model.settings.segments = {of: model.settings.segments[of] for of in ("meals", "riders", "others")}
    model.settings.classes["car"]["max_growth"] = 3.0
    model.run()
    trips, vehicles = model.trips, model.vehicles
    # The first are as they were alone, and don't grow, as the last to work for the orders does
    columns = ["origin_id", "destination_id", "customer_id", "departure_time"]
    first = trips.query("segment == 'riders'")[columns].reset_index(drop=True)
    pd.testing.assert_frame_equal(first, alone[columns])
    assert not vehicles.query("assignment_class == 'moto'")["added"].any()
    assert vehicles.query("assignment_class == 'car'")["added"].any()
    theirs = trips.query("segment == 'others' and waited == waited")
    assert len(theirs) > 0 and len(model.undone) <= lost - len(theirs)
    total = len(orders(model)) + len(model.undone)
    assert total == alone["waited"].notna().sum() + lost


def test_a_household_gives_one_worker_among_all_segments(make):
    cars = copy.deepcopy(RIDERS) | {"class": "car", "works_for": "parcels", "max_stops": 10, "stop_minutes": 3}
    cars["workers"] = {"number": 100, "time": -0.05}
    model = make(segments={"parcels": PARCELS, "cars": cars})
    model.run()
    workers = model.vehicles.query("household_id >= 0")
    assert workers.groupby("assignment_class", observed=True).size().to_dict() == {"car": 100, "moto": 200}
    assert workers["household_id"].is_unique
    assert set(model.trips["segment"]) == {"parcels", "cars", "riders"}
    assert not model.trips.query("segment != 'riders'")["pickup"].any()


def test_bans_choose_the_riders_the_senders_and_the_customers(make):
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


def test_riders_move_in_no_zone_during_the_hours_of_a_ban(make):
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
    assert len(far) and (far["base_zone_id"] == -1).all() and (far["segment"] == "meals").all()
    assert orders(model)["waited"].max() <= 8 + 1e-3


def test_orders_after_midnight_are_for_those_who_are_still_out(make):
    model = make(order_hours={22: 1, 0: 1}, riders={"start_hours": {21: 1}, "max_hours": 5})
    model.run()
    late = orders(model).query("called >= 24")
    assert len(late) > 100 and set(late["hour"]) == {0, 1} and late["departure_time"].max() < 26


def test_riders_without_orders_or_out_of_reach_are_warned_of(make, caplog):
    model = make(orders={"households": {"constant": 0.002}})
    with caplog.at_level(logging.WARNING, "simplefreight"):
        model.run()
    idle = (model.vehicles["tours"] == 0).sum()
    assert idle and f"{idle} of the 200 gig workers of class moto get no orders" in caplog.text
    caplog.clear()
    model.settings.bans = ban(model.zone_ids, ["moto"])
    model.run()
    assert "200 of the 200 gig workers of class moto are too far from where orders are picked up, or" in caplog.text
    assert not len(model.trips) and set(model.undone["reason"]) == {"banned"}


def test_calibration_finds_the_orders_the_riders_and_who_sends(make):
    model = make()
    model.settings.replications = 5
    model.run()
    of = model.settings.segments

    def brought():
        trips = model.trips.query("waited == waited")
        return [len(trips) / 5, len(model.vehicles.query("tours > 0")) / 5, trips["km"].mean()]

    goal = brought()
    of["riders"]["workers"]["number"], of["meals"]["pickups"]["time"] = 150.0, -0.03
    of["meals"]["orders"]["households"]["persons"] = 0.02
    columns = ["measure", "group", "target"]
    targets = [("stops", "meals", goal[0]), ("vehicle_days", "riders", goal[1]), ("trip_km", "meals", goal[2])]
    model.calibrate(pd.DataFrame(targets, columns=columns))
    assert brought() == pytest.approx(goal, rel=0.03)
    of = model.settings.segments
    assert of["riders"]["workers"]["number"] == pytest.approx(200, rel=0.03) and of["meals"]["pickups"]["time"] < -0.05
    # By industry of who gets them
    households = customers(orders(model))["customer"].eq("household").sum()
    model.calibrate(pd.DataFrame([("stops", "meals", "office", 60.0)], columns=[*columns[:2], "industry", "target"]))
    got = customers(orders(model))["customer"].value_counts() / 5
    assert got["firm"] == pytest.approx(60, rel=0.1) and got["household"] == pytest.approx(households / 5, rel=0.1)


def test_counts_scale_the_riders_and_their_orders(make):
    model = make()
    model.run()
    counts = pd.DataFrame({"count": [2000.0], "riders": [1000.0]})
    factor = model.fit_to_counts(counts, spread=1).loc["riders", "factor"]
    of = model.settings.segments
    assert factor > 1.5 and of["riders"]["workers"]["number"] == pytest.approx(200 * factor)
    assert of["meals"]["orders"]["households"]["persons"] == pytest.approx(0.03 * factor)


@pytest.mark.parametrize(
    "target, message",
    [
        (("vehicle_days", "meals", ""), "of orders, expected stops or trip_km"),
        (("km", "meals", ""), "of orders, expected stops or trip_km"),
        (("km_share", "riders", "am"), "drive when there are orders"),
        (("km_share", "moto", "am"), "drive when there are orders"),
    ],
)
def test_calibration_refuses_what_orders_and_their_riders_cant_meet(make, target, message):
    model = make()
    measure, group, period = target
    with pytest.raises(ValueError, match=message):
        model.calibrate(pd.DataFrame([(measure, group, period, 0.2)], columns=["measure", "group", "period", "target"]))


def test_threads_change_nothing_and_every_table_has_the_riders(make, tmp_path):
    model = make(moto={"electric": 0.5, "kwh_per_km": 0.05, "charger_kw": 1.0})
    model.run()
    tours, trips = model.tours, model.trips
    assert model.charging()["kwh"].sum() == pytest.approx(0.05 * model.vehicles.query("electric")["km"].sum())
    assert sum(np.asarray(model.trip_matrices(of.name)["moto"]).sum() for of in model.periods) == len(trips)
    assert list(model.trip_matrices("midday", by="segment")) == ["riders"]
    assert set(model.summary()["segment"]) == set(model.totals().index) == {"riders"}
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
        ({"pickup_minutes": 50}, "pickup_minutes"),
        ({"order_hours": {24: 1}}, "order_hours"),
        ({"class": "moto"}, "unknown key 'class'"),
        ({"riders": {"max_hours": {30: 1}}}, "max_hours: expected hours above 0 and up to 24"),
        ({"riders": {"max_hours": {}}}, "max_hours: expected shares by hours"),
        ({"riders": {"max_hours": 30}}, "max_hours: expected at most 24"),
        ({"riders": {"max_stops": 10}}, "max_stops: only for gig workers who bring parcels"),
        ({"riders": {"works_for": ["meals", "meals"]}}, "works_for: expected meals"),
        ({"segments": {"snacks": ON_DEMAND}}, "snacks: no gig segment works for it"),
    ],
)
def test_settings_that_make_no_sense_are_refused(make, changes, message):
    with pytest.raises(ValueError, match=message):
        make(**changes)
