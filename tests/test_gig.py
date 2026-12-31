"""Gig: people with a vehicle of their own who take part of the parcels of the depots, before the vans, and bring them
with orders from door to door."""

import copy
import logging

import numpy as np
import pandas as pd
import pytest
import yaml
from region import CLASSES, GIG, ON_DEMAND, PARCELS, RIDERS, ban, road_skim, set_skims, write_region

import simplefreight._engine as _engine
from simplefreight import FreightModel

BIKES = {"car": {"electric": 0.2}, "ebike": {"electric": 1, "speed": 20, "range": 60}}
TWO_CLASSES = {"car": {"share": 0.4, "where": {"cars": {"min": 1}}}, "ebike": {"share": 0.6}}


@pytest.fixture
def make(tmp_path):
    """Makes a model of parcels and a segment of gig workers, with changes to it, the class car and the lists"""

    def make(car=None, lists=None, parcels=None, persons=False, **gig) -> FreightModel:
        path = write_region(
            tmp_path,
            segments={"parcels": copy.deepcopy(PARCELS) | (parcels or {}), "gig": copy.deepcopy(GIG) | gig},
            classes={"car": {"electric": 0.2} | (car or {}), "lcv": copy.deepcopy(CLASSES["lcv"])},
        )
        households = pd.read_parquet(tmp_path / "households.parquet")
        if lists is not None:
            lists(households)
            households.to_parquet(tmp_path / "households.parquet")
        if persons:
            table = households.loc[households.index.repeat(households["persons"]), ["household_id"]]
            table["PNUM"] = table.groupby("household_id").cumcount() + 1
            table["occupation"] = np.random.default_rng(3).choice(["driver", "clerk", "none"], len(table))
            table.to_parquet(tmp_path / "persons.parquet")
            path.write_text(yaml.safe_dump(yaml.safe_load(path.read_text()) | {"persons": "persons.parquet"}))
        model = FreightModel(path)
        set_skims(model)
        return model

    return make


def read(model, name):
    folder = model.settings.path.parent
    if name == "zones":
        return pd.read_csv(folder / "zones.csv", index_col="zone_id")
    return pd.read_parquet(folder / f"{name}.parquet").set_index(f"{name[:-1]}_id")


def cars(model):
    return model.vehicles.query("assignment_class == 'car'")


def depot_of(model):
    """The depot of each worker, by vehicle_id: where the first trip goes"""
    tours = model.tours.query("segment == 'gig'").set_index("tour_id")["vehicle_id"]
    first = model.trips.query("segment == 'gig' and trip_id == 1").set_index("tour_id")["destination_id"]
    return first.rename(index=tours)


def test_workers_go_from_home_to_the_depot_and_back_home_after_the_last_customer(make):
    model = make()
    model.run()
    vehicles, homes, zones = cars(model), read(model, "households")["home_zone_id"], read(model, "zones")
    assert len(vehicles) == GIG["workers"]["number"] and (vehicles["tours"] == 1).all()
    assert vehicles["household_id"].is_unique and (vehicles[["firm_id", "person_id"]] == -1).all(axis=None)
    assert (vehicles["base_zone_id"].to_numpy() == homes.loc[vehicles["household_id"]]).all()
    tours = model.tours.query("segment == 'gig'").set_index("tour_id")
    trips = model.trips.query("segment == 'gig'")
    home = vehicles.set_index("vehicle_id")["base_zone_id"].loc[tours["vehicle_id"]].to_numpy()
    by_tour = trips.groupby("tour_id")
    first, last = by_tour.nth(0), by_tour.nth(-1)
    for zone in (tours["origin_id"], tours["end_zone_id"], first["origin_id"], last["destination_id"]):
        assert (zone.to_numpy() == home).all()
    # The first trip goes to the depot that serves the customers of all the others
    column = vehicles.set_index("vehicle_id")["carrier"].astype(str).str.removeprefix("parcels: ")
    made = trips[trips["customer_id"] >= 0]
    of = column.loc[tours["vehicle_id"].loc[made["tour_id"]]]
    depot = [zones.at[zone, name] for zone, name in zip(made["destination_id"], of, strict=True)]
    assert (first.set_index("tour_id")["destination_id"].loc[made["tour_id"]].to_numpy() == depot).all()
    assert (by_tour.size() == tours["stops"] + 2).all() and tours["stops"].max() <= GIG["max_stops"]
    assert set(first["customer_id"]) == set(last["customer_id"]) == {-1}
    # Every trip starts where and once the one before ends, and the day has at most its hours, at the times of the roads
    same = trips["tour_id"].eq(trips["tour_id"].shift())
    before = trips.shift()[same]
    assert (trips.loc[same, "origin_id"] == before["destination_id"]).all()
    wait = 60 * (trips.loc[same, "departure_time"] - before["departure_time"]) - before["minutes"]
    np.testing.assert_allclose(wait, np.where(before["customer_id"] >= 0, GIG["stop_minutes"], 0), atol=1e-3)
    assert set(tours["out_hour"]) == {9, 16} and (tours["end_time"] - tours["start_time"]).max() <= GIG["max_hours"]


def test_workers_and_vans_share_the_same_parcels(make):
    model = make()
    model.run()
    columns = ["destination_id", "customer", "customer_id"]
    made = model.trips.query("customer_id >= 0")
    vans, shares = model.tours.query("segment == 'parcels'")["km"].sum(), made["segment"].value_counts(normalize=True)
    assert shares["gig"] > 0.05 and not len(model.undone)
    model.settings.segments["gig"]["workers"]["number"] = 0.0
    model.run()
    alone = model.trips.query("customer_id >= 0")
    assert set(alone["segment"]) == {"parcels"} and not len(cars(model))
    for frame in (made, alone):
        frame["customer"] = frame["customer"].astype(str)
    pd.testing.assert_frame_equal(*(of[columns].sort_values(columns, ignore_index=True) for of in (made, alone)))
    assert vans < model.tours["km"].sum()


def test_more_workers_only_add_to_those_of_before(make):
    model = make(carriers=["express"])
    found = {}
    for number in (20, 24):
        model.settings.segments["gig"]["workers"]["number"] = number
        model.run()
        assert len(cars(model)) == number
        found[number] = model.trips.query("segment == 'gig'").merge(model.tours[["tour_id", "vehicle_id"]])
        found[number]["household_id"] = model.vehicles["household_id"].loc[found[number]["vehicle_id"]].to_numpy()
    before = set(found[20]["household_id"])
    assert len(before - set(found[24]["household_id"])) <= 2
    columns = ["household_id", "trip_id", "destination_id", "customer_id", "departure_time"]
    both = found[20][columns].merge(found[24][columns])
    assert len(both) > 0.75 * len(found[20])


def test_workers_are_those_who_meet_the_conditions(make):
    def with_cars(households):
        households["cars"] = households["household_id"] % 3

    where = {"cars": {"min": 1}, "occupation": ["driver", "clerk"], "persons": {"min": 2, "max": 4}}
    model = make(lists=with_cars, persons=True, workers={"number": 40, "time": -0.05, "where": where})
    model.run()
    households = read(model, "households").loc[cars(model)["household_id"]]
    assert (households["cars"] >= 1).all() and households["persons"].between(2, 4).all()
    persons = pd.read_parquet(model.settings.path.parent / "persons.parquet")
    persons.index = 100 * persons["household_id"] + persons["PNUM"]
    chosen = persons.loc[cars(model)["person_id"]]
    assert (chosen["household_id"].to_numpy() == cars(model)["household_id"]).all()
    assert set(chosen["occupation"]) == {"driver", "clerk"} and len(set(chosen["household_id"])) == 40
    # Without a list of persons, a household is as likely as another that meets them
    model = make(lists=with_cars, workers={"number": 40, "time": 0, "where": {"cars": 2}})
    model.run()
    assert (read(model, "households")["cars"].loc[cars(model)["household_id"]] == 2).all()


def test_workers_live_near_their_depot_by_the_coefficient_of_time(make):
    minutes = {}
    for time in (-0.02, -0.3):
        model = make(workers={"number": 60, "time": time})
        model.run()
        minutes[time] = model.trips.query("segment == 'gig' and trip_id == 1")["minutes"].mean()
    assert minutes[-0.3] < 0.6 * minutes[-0.02]


def test_workers_are_tied_to_carriers_depots_and_zones(make):
    model = make(carriers=["express"])
    model.run()
    assert set(cars(model)["carrier"]) == {"parcels: express"}
    zones = read(model, "zones")
    depots, area = sorted(set(zones["post"]))[:2], [int(zone) for zone in zones.index[::2]]
    model = make(carriers=["post"], depots=[int(depot) for depot in depots], zones=area)
    model.run()
    stops = model.trips.query("segment == 'gig' and customer_id >= 0")
    assert set(depot_of(model)) == set(depots) and stops["destination_id"].isin(area).all()
    # They are at each depot by its parcels for the zones that they go to
    here = zones[zones["post"].isin(depots) & zones.index.isin(area)]
    share = here.groupby("post")["households"].sum() / here["households"].sum()
    found = depot_of(model).value_counts(normalize=True)
    assert found.loc[depots].to_numpy() == pytest.approx(share.loc[depots].to_numpy(), abs=0.15)


def test_bans_choose_the_workers_and_their_customers(make):
    model = make(workers={"number": 150, "time": -0.02})
    depots = set(read(model, "zones")[["post", "express"]].to_numpy().ravel())
    centre = [zone for zone in model.zone_ids[:15].tolist() if zone not in depots]
    model.settings.bans = ban(centre, ["car"], fuel="combustion")
    model.run()
    trips = model.trips.query("segment == 'gig'").join(model.tours.set_index("tour_id")["electric"], "tour_id")
    inside = trips["destination_id"].isin(centre) | trips["origin_id"].isin(centre)
    assert trips.loc[inside, "electric"].all() and not trips.loc[~inside, "electric"].all()
    assert trips.loc[inside, "customer_id"].max() > 0 and not len(model.undone)
    model.settings.bans = ban(centre, ["car"])
    model.run()
    trips = model.trips.query("segment == 'gig'")
    assert not trips["destination_id"].isin(centre).any() and not cars(model)["base_zone_id"].isin(centre).any()
    # Where only the vans are banned, workers bring what they can, before anything else
    model.settings.bans = ban(centre, ["lcv"])
    model.run()
    brought = model.trips.query("customer_id >= 0 and destination_id in @centre")
    assert set(brought["segment"]) == {"gig"} and set(model.undone["zone_id"]) <= set(centre)
    assert len(brought) > 2 * len(model.undone)


def test_cars_move_in_no_zone_during_the_hours_of_a_ban(make):
    model = make(workers={"number": 100, "time": -0.05}, start_hours={14: 0.5, 17: 0.5})
    centre = model.zone_ids[1:15]
    model.settings.bans = ban(centre, ["car"], periods=["am", "midday"])
    model.run()
    trips = model.trips.query("segment == 'gig'")
    shut = trips["period"].isin(["am", "midday"])
    assert not trips.loc[shut, "destination_id"].isin(centre).any()
    assert trips.loc[~shut, "destination_id"].isin(centre).any()


def test_the_range_of_electric_cars_limits_their_tours(make):
    model = make(car={"range": 60, "electric": 0.5}, workers={"number": 60, "time": -0.02})
    model.run()
    km = cars(model).query("tours > 0").groupby("electric")["km"].max()
    assert km[True] <= 60 < km[False]


def test_workers_without_parcels_or_out_of_reach_are_warned_of(make, caplog):
    model = make(parcels={"parcels": {"households": {"persons": 0.001}}}, workers={"number": 500, "time": -0.1})
    with caplog.at_level(logging.WARNING, "simplefreight"):
        model.run()
    idle = (cars(model)["tours"] == 0).sum()
    assert idle and f"{idle} of the 500 gig workers of class car get no parcels" in caplog.text
    assert not (model.trips["segment"] == "parcels").any() and not len(model.undone)
    caplog.clear()
    depots = set(read(model, "zones")[["post", "express"]].to_numpy().ravel())
    model.settings.bans = ban(depots, ["car"])
    model.run()
    assert "500 of the 500 gig workers of class car are too far from the depots" in caplog.text


def test_calibration_finds_the_workers_and_where_they_live(make):
    model = make(workers={"number": 60, "time": -0.3})
    model.settings.replications = 5
    model.run()
    goal = model.totals().loc["gig"]
    workers = model.settings.segments["gig"]["workers"]
    workers |= {"number": 40.0, "time": -0.05}
    targets = [("vehicle_days", "gig", goal["vehicle_days"]), ("trip_km", "gig", goal["trip_km"])]
    model.calibrate(pd.DataFrame(targets, columns=["measure", "group", "target"]))
    assert model.totals().loc["gig", "km"] == pytest.approx(goal["km"], rel=0.03)
    workers = model.settings.segments["gig"]["workers"]
    assert workers["number"] == pytest.approx(60, rel=0.02) and workers["time"] < -0.15


def test_threads_change_nothing_and_every_table_has_the_workers(make, tmp_path):
    model = make(car={"kwh_per_km": 0.2, "charger_kw": 7.0})
    model.run()
    tours, vehicles = model.tours, cars(model)
    assert model.charging().query("assignment_class == 'car'")["kwh"].sum() == pytest.approx(
        0.2 * vehicles.query("electric")["km"].sum()
    )
    assert np.asarray(model.trip_matrices("midday")["car"]).sum() > 0
    model.write_outputs(tmp_path / "out", summary=True)
    model.settings.threads = 1
    model.run()
    pd.testing.assert_frame_equal(model.tours, tours)
    model.settings.replications = 3
    model.run()
    assert cars(model)["weight"].sum() == pytest.approx(GIG["workers"]["number"])


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"works_for": "mail"}, "works_for: expected parcels, got 'mail'"),
        ({"carriers": ["mail"]}, "carriers: expected some of post, express"),
        ({"depots": [20]}, "zone 20 has no depot of its carriers"),
        ({"zones": "inner"}, "no numeric column 'inner'"),
        ({"workers": {"time": 0}}, "missing key 'number'"),
        ({"workers": {"number": 5, "time": 0, "where": {"cars": 1}}}, "neither households nor persons have a column"),
        ({"workers": {"number": 5, "time": 0, "where": {"persons": 9}}}, "5 workers, .*only 0 households have one"),
        ({"workers": {"number": 5, "time": 0, "where": {"persons": {"over": 1}}}}, "unknown key 'over'"),
        ({"electric": "persons"}, "expected shares from 0 to 1"),
    ],
)
def test_settings_that_make_no_sense_are_refused(make, changes, message):
    with pytest.raises(ValueError, match=message):
        make(**changes)


def with_cars(households):
    households["cars"] = households["household_id"] % 3


@pytest.fixture
def mixed(tmp_path):
    """Makes a model of parcels and meals, and of riders who bring both, with changes to them, the classes and the
    households"""

    def make(number=60, classes=None, lists=None, **riders) -> FreightModel:
        both = {"works_for": ["meals", "parcels"], "max_stops": 10, "stop_minutes": 2}
        riders = copy.deepcopy(RIDERS) | both | {"workers": {"number": number, "time": -0.05}} | riders
        path = write_region(
            tmp_path,
            segments={"parcels": copy.deepcopy(PARCELS), "meals": copy.deepcopy(ON_DEMAND), "riders": riders},
            classes={"lcv": copy.deepcopy(CLASSES["lcv"]), "moto": {}} | copy.deepcopy(classes or {}),
        )
        if lists is not None:
            households = pd.read_parquet(tmp_path / "households.parquet")
            lists(households)
            households.to_parquet(tmp_path / "households.parquet")
        model = FreightModel(path)
        set_skims(model)
        return model

    return make


def deliveries(model, segment):
    """Who gets each parcel or order that is brought or undone, sorted"""
    trips, undone = model.trips, model.undone
    frames = [trips[(trips["demand"] == segment) & ~trips["pickup"]], undone[undone["segment"] == segment]]
    out = pd.concat([frame[["customer", "customer_id"]].astype({"customer": str}) for frame in frames])
    return out.sort_values(["customer", "customer_id"], ignore_index=True)


def test_riders_bring_parcels_in_the_time_that_orders_leave(mixed):
    model = mixed()
    model.run()
    trips, vehicles = model.trips, model.vehicles.set_index("vehicle_id")
    mine = trips[trips["segment"] == "riders"]
    sent, doors = mine[mine["pickup"]], mine[mine["waited"].notna()]
    assert (doors.index == sent.index + 1).all() and (doors["tour_id"].to_numpy() == sent["tour_id"]).all()
    assert set(sent["demand"]) == set(doors["demand"]) == {"meals"} and doors["waited"].max() <= 45 + 1e-3
    assert set(mine["demand"].dropna()) == {"meals", "parcels"}
    assert (mine["demand"].isna() == (mine["customer_id"] < 0)).all()
    assert (mine.dropna(subset="demand").groupby("tour_id")["demand"].nunique() == 2).any()
    # Nobody is in two places at once
    same = mine["tour_id"].eq(mine["tour_id"].shift())
    before = mine.shift()[same]
    assert (mine.loc[same, "origin_id"] == before["destination_id"]).all()
    kinds = [before["pickup"].eq(True), before["demand"] == "meals", before["demand"] == "parcels"]
    there = np.select(kinds, [5, 3, 2], 0)
    assert (
        60 * (mine.loc[same, "departure_time"] - before["departure_time"]) - before["minutes"] - there
    ).min() > -1e-3
    set_off = mine.shift().loc[doors.index, "departure_time"]
    called = doors["departure_time"] + (doors["minutes"] - doors["waited"]) / 60
    assert (called <= set_off + 1e-6).all()
    tours = model.tours.query("segment == 'riders'").set_index("tour_id")
    assert (tours["end_time"] - tours["start_time"]).max() <= max(RIDERS["max_hours"]) + 1e-4
    # Parcels are loaded at their depot before they are brought, at most max_stops of them
    zones = read(model, "zones")
    for tour, of in mine.groupby("tour_id"):
        parcels = of[of["demand"] == "parcels"]
        if len(parcels):
            column = vehicles.at[tours.at[tour, "vehicle_id"], "carrier"].removeprefix("parcels: ")
            (depot,) = set(zones.loc[parcels["destination_id"], column])
            first = parcels["trip_id"].iloc[0]
            visited = of.loc[(of["trip_id"] < first) & of["demand"].isna(), "destination_id"]
            assert depot in set(visited) and len(parcels) <= 10
    assert set(model.summary()["segment"]) == set(model.totals().index) == {"parcels", "riders"}
    # Every parcel and order is brought once or left, and threads change nothing
    found = {of: deliveries(model, of) for of in ("parcels", "meals")}
    model.settings.threads = 1
    model.run()
    pd.testing.assert_frame_equal(model.trips, trips)
    model.settings.segments["riders"]["workers"]["number"] = 0.0
    model.run()
    for of, those in found.items():
        pd.testing.assert_frame_equal(deliveries(model, of), those)


def test_parcels_leave_the_orders_as_they_are(mixed, monkeypatch):
    calls, whole = [], _engine.gig

    def keep(workers, orders, taken, depots, *rest):
        calls.append((workers, orders, taken, copy.deepcopy(depots), rest))
        return whole(workers, orders, taken, depots, *rest)

    monkeypatch.setattr(_engine, "gig", keep)
    mixed().run()
    ((workers, orders, taken, depots, rest),) = calls
    found = [whole(workers, orders, taken, copy.deepcopy(depots), *rest)]
    depots.cells = np.zeros_like(depots.cells)
    depots.zone, depots.only, depots.left = depots.zone[:0], depots.only[:0], depots.left[:0]
    found.append(whole(workers, orders, taken, depots, *rest))
    doors, sent = [], []
    for (tour, origin, destination, departure), order, what, _ in found:
        doors.append(np.column_stack([tour, order, origin, destination, departure])[what == 3])
        sent.append(np.column_stack([tour, order, destination])[what == 2])
    assert (found[0][2] == 1).any() and not (found[1][2] == 1).any()
    np.testing.assert_array_equal(*doors)
    np.testing.assert_array_equal(*sent)


def test_workers_of_several_classes_are_one_pool(mixed):
    model = mixed(number=80, classes=BIKES, lists=with_cars, **{"class": TWO_CLASSES})
    model.run()
    vehicles = model.vehicles.query("household_id >= 0")
    assert vehicles.groupby("assignment_class", observed=True).size().to_dict() == {"car": 32, "ebike": 48}
    assert vehicles["household_id"].is_unique
    owned = read(model, "households")["cars"].loc[vehicles["household_id"]].to_numpy()
    driven = (vehicles["assignment_class"] == "car").to_numpy()
    assert (owned[driven] >= 1).all() and (owned[~driven] == 0).any()
    bikes = vehicles[~driven]
    assert bikes["electric"].all() and bikes["km"].max() <= 60
    # Each trip has the minutes and km of its own class, and a class with a speed the same minutes all day
    trips = model.trips.query("segment == 'riders'")
    at = pd.Series(np.arange(len(model.zone_ids)), model.zone_ids)
    for name in ("car", "ebike"):
        mine = trips[trips["assignment_class"] == name]
        assert set(mine["demand"].dropna()) == {"meals", "parcels"}
        for period, some in mine.groupby("period", observed=True):
            cells = at.loc[some["origin_id"]].to_numpy(), at.loc[some["destination_id"]].to_numpy()
            for column, matrix in zip(("minutes", "km"), model.skims.road(name, period), strict=True):
                np.testing.assert_allclose(some[column], matrix[cells], rtol=1e-6)
    mine = trips[trips["assignment_class"] == "ebike"]
    np.testing.assert_allclose(mine["minutes"], 3 * mine["km"], rtol=1e-5)


def test_one_class_may_have_a_share(mixed):
    model = mixed()
    model.run()
    trips = model.trips
    model = mixed(**{"class": {"moto": {"share": 2}}})
    model.run()
    pd.testing.assert_frame_equal(model.trips, trips)


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"class": {"moto": {"where": {"persons": 1}}}}, "class.moto: missing key 'share'"),
        ({"class": {"bus": {"share": 1}}}, "riders.class"),
        ({"class": TWO_CLASSES, "electric": 0.5}, "electric: with several classes"),
        ({"class": {"car": {"share": 1, "where": {"persons": 9}}, "ebike": {"share": 1}}}, "riders.class.car: 30"),
        ({"classes": {"car": {}, "ebike": {"speed": 0}}}, "speed"),
        ({"max_stops": None}, "max_stops"),
    ],
)
def test_classes_that_make_no_sense_are_refused(mixed, changes, message):
    with pytest.raises(ValueError, match=message):
        mixed(**{"classes": BIKES, "lists": with_cars} | changes)


def test_a_class_with_a_speed_takes_no_times_of_a_period(mixed):
    model = mixed(classes=BIKES, lists=with_cars, **{"class": TWO_CLASSES})
    road = road_skim(read(model, "zones").reset_index(), 30.0)
    model.skims.set_road("am", road, ["car"])
    with pytest.raises(ValueError, match="class 'ebike' has a speed"):
        model.skims.set_road("am", road, ["ebike"])
