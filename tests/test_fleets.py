import copy

import numpy as np
import pandas as pd
import pytest
from region import CLASSES, INDUSTRIES, PARCELS, SEGMENTS, ban, set_skims

from simplefreight import FreightModel
from simplefreight._fleets import firm_vehicles

OWNER = ["segment", "firm_id", "base_zone_id", "carrier"]


def classes(**changes):
    """The classes of the region with changes to the sections of some"""
    return {name: section | changes.get(name, {}) for name, section in copy.deepcopy(CLASSES).items()}


def firms_of(model):
    return pd.read_parquet(model.settings.path.parent / "firms.parquet").set_index("firm_id")


def expected_vehicles(firms, name):
    section = CLASSES[name]
    return firms["industry"].map(section["vehicles"]).fillna(0) * firms["jobs"] ** section["jobs_power"]


def stops(model):
    """The stops of the last run, with their vehicle and its owner"""
    trips, tours, vehicles = model.trips, model.tours.set_index("tour_id"), model.vehicles
    made = trips[trips.duplicated("tour_id", keep="last")].join(
        tours[["vehicle_id", "firm_id", "base_zone_id"]], "tour_id"
    )
    return made.join(vehicles[["carrier", "electric"]], "vehicle_id").assign(carrier=lambda x: named(x["carrier"]))


def named(carrier):
    return carrier.astype(object).fillna("")


def days(model):
    """What each vehicle that goes out does, whatever its fuel"""
    trips = model.trips.join(model.tours.set_index("tour_id")["vehicle_id"], "tour_id")
    who = model.vehicles.assign(carrier=named(model.vehicles["carrier"])).set_index("vehicle_id")
    who = who[["assignment_class", *OWNER[1:], "number"]].astype(str)
    who = list(who.loc[trips["vehicle_id"]].itertuples(index=False, name=None))
    rows = trips[["origin_id", "destination_id", "customer_id", "departure_time"]].itertuples(index=False, name=None)
    found = {}
    for vehicle, row in zip(who, rows, strict=True):
        found.setdefault(vehicle, []).append(row)
    return found


def test_zones_have_the_vehicles_that_their_firms_should(make_model):
    model = make_model(firms_a_zone=100)
    firms = firms_of(model)
    model.run()
    of_firms = model.vehicles[model.vehicles["firm_id"] > 0]
    for name in CLASSES:
        expected = expected_vehicles(firms, name).groupby(firms["zone_id"]).sum()
        drawn = of_firms[of_firms["assignment_class"] == name]["base_zone_id"].value_counts()
        off = (drawn.reindex(expected.index, fill_value=0) - expected).abs()
        even = CLASSES[name].get("even", 1.0)
        enough = expected * even * np.log(1 + 1 / even) >= 5  # owners, to have its vehicles without other zones
        assert enough.sum() > 20 and off[enough].max() < 1
        assert drawn.sum() == pytest.approx(expected.sum(), abs=10)
    assert (firms["zone_id"].loc[of_firms["firm_id"]].to_numpy() == of_firms["base_zone_id"]).all()


def test_firms_have_their_part_on_average_and_fleets_gather(make_model):
    def fleets(even):
        model = make_model(classes=classes(rigid={"even": even}), replications=60)
        model.run()
        rigid = model.vehicles[model.vehicles["assignment_class"] == "rigid"]
        return model, rigid.groupby("firm_id")["weight"].sum(), rigid

    model, mean, rigid = fleets(1.0)
    firms = firms_of(model)
    expected = expected_vehicles(firms, "rigid")
    mean = mean.reindex(firms.index, fill_value=0)
    by_size = pd.qcut(expected[expected > 0], 5)
    ratio = mean.groupby(by_size, observed=True).sum() / expected.groupby(by_size, observed=True).sum()
    assert ratio.to_numpy() == pytest.approx(1, abs=0.06)
    # The same vehicles in fewer hands
    _, _, gathered = fleets(0.2)
    assert len(gathered) == pytest.approx(len(rigid), rel=0.01)
    assert gathered["number"].mean() > 1.3 * rigid["number"].mean()


def rare_trucks(make_model, n_zones, even, rate):
    """The trucks of each of 12,000 firms in so many zones, and those that they should have on average"""
    section = {"even": even, "vehicles": {name: rate * level for name, level in CLASSES["rigid"]["vehicles"].items()}}
    model = make_model(n_zones=n_zones, firms_a_zone=12_000 // n_zones, classes=classes(rigid=section))
    trucks = np.bincount(firm_vehicles(model.settings, model._inputs, "rigid", 1).firm, minlength=12_000)
    return trucks, rate * expected_vehicles(firms_of(model), "rigid")


@pytest.mark.parametrize("even", [0.05, 0.25, 1.0])
def test_as_many_firms_have_rare_vehicles_in_small_zones(make_model, even):
    for n_zones in (20, 600):
        trucks, expected = rare_trucks(make_model, n_zones, even, rate=0.4)
        assert trucks.sum() == pytest.approx(expected.sum(), rel=0.01)
        owners = (1 - (1 + 1 / even) ** (-even * expected)).sum()  # of fleets with a negative binomial size
        assert (trucks > 0).sum() == pytest.approx(owners, rel=0.1)


def test_few_owners_change_with_more_vehicles(make_model):
    before, after = (rare_trucks(make_model, 600, 0.1, rate)[0] for rate in (0.4, 0.404))
    assert np.minimum(before, after).sum() > 0.9 * before.sum()


def test_firms_keep_the_vehicles_that_are_known(make_model):
    path = make_model().settings.path
    firms = pd.read_parquet(path.parent / "firms.parquet")
    firms["rigid"] = np.where(firms["firm_id"] % 50 == 0, firms["firm_id"] % 4, np.nan)
    firms.to_parquet(path.parent / "firms.parquet")
    model = FreightModel(path)
    set_skims(model)
    model.run()
    rigid = model.vehicles[model.vehicles["assignment_class"] == "rigid"]
    known = firms.set_index("firm_id")["rigid"].dropna()
    np.testing.assert_array_equal(rigid["firm_id"].value_counts().reindex(known.index, fill_value=0), known)
    # The others have what they should have without them
    of_others = expected_vehicles(firms_of(model), "rigid").drop(known.index).sum()
    assert len(rigid) - known.sum() == pytest.approx(of_others, abs=10)


def test_a_larger_electric_share_only_converts_vehicles(make_model):
    models = [make_model(classes=classes(lcv={"electric": share})) for share in (0.3, 0.5)]
    for model in models:
        model.settings.segments["parcels"]["electric"] = 0.3
        model.run()
    before, after = (model.vehicles for model in models)
    of_firms = (before["firm_id"] > 0) & (before["assignment_class"] == "lcv")
    pd.testing.assert_frame_equal(before.drop(columns="electric"), after.drop(columns="electric"))
    pd.testing.assert_frame_equal(models[0].trips, models[1].trips)
    assert (after["electric"] >= before["electric"]).all()
    for vehicles, share in ((before, 0.3), (after, 0.5)):
        by_zone = vehicles[of_firms].groupby("base_zone_id")["electric"].agg(["sum", "size"])
        assert (by_zone["sum"] - share * by_zone["size"]).abs().max() < 1


def closed_to_combustion(model, **periods):
    area = model.zone_ids[:12]
    model.settings.bans = ban(area, fuel="combustion", **periods)
    return area


def test_only_electric_vehicles_stop_where_others_are_banned(model):
    model.run()
    before, untouched = stops(model), days(model)
    area = closed_to_combustion(model)
    model.run()
    after, undone = stops(model), model.undone
    inside, still_inside = (table["destination_id"].isin(area) for table in (before, after))
    assert after.loc[still_inside, "electric"].all()
    assert model.vehicles.loc[model.vehicles["base_zone_id"].isin(area), "electric"].all()

    # Goods and parcels go to the same customers, or are not brought
    def by_customer(table, zone):
        rows = table[table["segment"] != "trades"]
        rows = rows.assign(zone=rows[zone], customer=rows["customer"].astype(str))
        return rows.value_counts(["segment", "zone", "customer", "customer_id"]).sort_index()

    total = by_customer(after, "destination_id").add(by_customer(undone, "zone_id"), fill_value=0)
    pd.testing.assert_series_equal(total, by_customer(before, "destination_id"), check_names=False, check_dtype=False)
    assert undone["zone_id"].isin(area).all() and set(undone["segment"]) <= {"deliveries", "parcels"}
    # Other vans of services take over most visits of those that may not go
    trades = [(table["segment"] == "trades") & at for table, at in ((before, inside), (after, still_inside))]
    assert 0.7 * trades[0].sum() < trades[1].sum() < trades[0].sum()
    assert trades[1].sum() > 2 * (trades[0] & before["electric"]).sum()
    assert (after["segment"] == "trades").sum() == pytest.approx((before["segment"] == "trades").sum(), rel=0.05)
    # The day of a combustion van that had nothing to do with the area stays as it was
    trips = model.trips
    combustion = set(model.vehicles.query("not electric and tours > 0 and assignment_class == 'lcv'")["number"].index)
    now = days(model)
    used = {who for who, trips in untouched.items() if any(row[0] in area or row[1] in area for row in trips)}
    same = [who for who in untouched.keys() & now.keys() - used if who[0] == "lcv" and who[1] != "-1"]
    changed = [who for who in same if untouched[who] != now[who]]
    assert combustion and len(trips) and len(same) > 100 and len(changed) < 0.5 * len(same)


def test_the_ends_of_a_ban(make_model):
    def at(share):
        model = make_model(
            classes=classes(lcv={"electric": share}, rigid={"electric": share}),
            segments=SEGMENTS | {"parcels": PARCELS | {"electric": share}},
        )
        model.run()
        before = model.trips
        area = closed_to_combustion(model)
        model.run()
        return model, before, area

    model, before, _ = at(1.0)
    pd.testing.assert_frame_equal(model.trips, before)
    assert not len(model.undone)
    # Without electric vehicles, but for those of the firms and depots of the area
    model, _, area = at(0.0)
    made = stops(model)
    inside = made[made["destination_id"].isin(area)]
    assert len(inside) and inside["base_zone_id"].isin(area).all()
    others = made[~made["base_zone_id"].isin(area)]
    assert len(others) and not others["electric"].any()


def test_electric_vehicles_keep_within_their_hours_and_each_does_a_tour_at_a_time(model):
    area = closed_to_combustion(model)
    model.run()
    tours = model.tours.sort_values(["vehicle_id", "start_time"])
    same = tours["vehicle_id"].eq(tours["vehicle_id"].shift()).to_numpy()
    assert (tours["start_time"].to_numpy()[1:] >= tours["end_time"].to_numpy()[:-1] - 1e-9)[same[1:]].all()
    mixed = model.vehicles.groupby(["firm_id", "base_zone_id", "carrier"], observed=False, dropna=False)["electric"]
    others = (mixed.transform("mean") < 1).loc[tours["vehicle_id"]].to_numpy()
    made = stops(model)
    there = tours["tour_id"].isin(made.loc[made["destination_id"].isin(area), "tour_id"]) & others
    hours = (tours["end_time"] - tours["start_time"])[there].groupby(tours["vehicle_id"]).agg(["sum", "size"])
    assert (hours["size"] > 1).any() and hours.loc[hours["size"] > 1, "sum"].max() <= 10
    # Combustion vehicles still stop there at the hours when they may
    closed_to_combustion(model, periods=["am"])
    model.run()
    made = stops(model)
    there = made[made["destination_id"].isin(area)]
    assert set(there.loc[~there["electric"], "period"]) == {"night", "midday", "pm"}
    assert "am" in set(there["period"])


def test_days_stay_within_the_range(make_model):
    free = make_model()
    free.run()
    model = make_model(classes=classes(lcv={"range": 70}, rigid={"range": 70}))
    model.run()
    electric, undone = model.vehicles["electric"], model.undone
    assert free.vehicles.loc[electric, "km"].max() > 100
    assert 60 < model.vehicles.loc[electric, "km"].max() <= 70
    assert set(undone["reason"]) == {"range"}
    before, after = (of.tours.groupby("segment", observed=False)["stops"].sum() for of in (free, model))
    lost = undone["segment"].value_counts().reindex(before.index)
    planned = ["deliveries", "parcels"]
    assert ((after + lost)[planned] == before[planned]).all()
    assert lost["trades"] == 0 and after["trades"] < before["trades"]
    # A firm gives the tours that are too long to its other vehicles
    goods = [of.tours.query("segment == 'deliveries' and not electric")["km"].sum() for of in (free, model)]
    assert goods[1] > goods[0]


def test_charging_gives_back_what_vehicles_use(make_model):
    power = {"kwh_per_km": 0.3, "charger_kw": 7}
    model = make_model(classes=classes(lcv=power, rigid={"kwh_per_km": 1.0, "charger_kw": 500}))
    model.run()
    charging, vehicles, tours = model.charging(), model.vehicles, model.tours
    used = vehicles[vehicles["electric"]].groupby("assignment_class", observed=True)["km"].sum()
    given = charging.groupby("assignment_class", observed=True)["kwh"].sum()
    assert given["lcv"] == pytest.approx(0.3 * used["lcv"], rel=1e-6)
    assert given["rigid"] == pytest.approx(used["rigid"], rel=1e-6)
    # A fast charger takes minutes, so that the energy is where and when the vehicles are back
    last = tours[tours["electric"] & (tours["assignment_class"] == "rigid")].groupby("vehicle_id").tail(1)
    km = last["vehicle_id"].map(vehicles["km"]).groupby(last["end_zone_id"]).sum()
    rigid = charging[charging["assignment_class"] == "rigid"].groupby("zone_id")["kwh"].sum()
    np.testing.assert_allclose(rigid, km, rtol=1e-6)
    model = make_model()
    model.run()
    with pytest.raises(ValueError, match="no class has kwh_per_km"):
        model.charging()


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"lcv": {"vehicles": {"builders": 1}}}, "no firm is of industry 'builders'"),
        ({"lcv": {"electric": 1.2}}, "a share, from 0 to 1"),
        ({"lcv": {"electric": "clean"}}, "firms has no numeric column 'clean'"),
        ({"lcv": {"kwh_per_km": 0.2}}, "go together"),
        ({"lcv": {"range": 0}}, "above 0"),
    ],
)
def test_classes_that_make_no_sense_are_refused(make_model, changes, message):
    with pytest.raises(ValueError, match=message):
        make_model(classes=classes(**changes))


def test_no_more_vehicles_go_out_than_there_are(make_model):
    more = copy.deepcopy(SEGMENTS)
    more["cleaning"] = more["trades"] | {"goes_out": {"office": 0.6}}
    with pytest.raises(ValueError, match="more than all the lcv of office"):
        make_model(segments=more)
    assert set(INDUSTRIES) >= set(more["trades"]["goes_out"])
