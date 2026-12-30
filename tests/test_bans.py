"""Bans and charges of the settings, and the vehicles that may not be where they belong."""

import copy

import numpy as np
import pandas as pd
import pytest
from region import PARCELS, SEGMENTS, ban, set_skims

from simplefreight import FreightModel

TRADES = {"trades": SEGMENTS["trades"]}


def own(reopen, column="rigid", **has):
    """Firms, by id, that have so many vehicles, in the files of the last model; others have none"""
    folder = reopen().settings.path.parent
    firms = pd.read_parquet(folder / "firms.parquet")
    firms[column] = firms["firm_id"].map({int(name[1:]): n for name, n in has.items()}).fillna(0)
    firms.to_parquet(folder / "firms.parquet")
    return firms.set_index("firm_id")["zone_id"]


def test_a_firm_with_a_truck_banned_in_its_zone_stops_the_run(make_model, reopen):
    model = make_model()
    zone = own(reopen, _7=3, _8=1, _9=2)
    model = reopen()
    model.run()
    model.settings.bans = {
        "centre": {"zones": [int(zone[7])], "vehicles": ["rigid"]},
        "quiet": {"zones": [int(zone[8])], "vehicles": ["rigid"], "periods": ["night", "am"]},
    }
    with pytest.raises(ValueError) as error:
        model.run()
    assert str(error.value).splitlines() == [
        "vehicles that are banned in the zone of their firm or depot:",
        f"  firm 7, zone {zone[7]}: 3 rigid, ban 'centre'",
    ]
    # Bans that make up a day together, and settings that are read with them
    model.settings.bans["rest"] = {"zones": [int(zone[8])], "vehicles": ["rigid"], "periods": ["midday", "pm"]}
    with pytest.raises(ValueError, match=f"firm 8, zone {zone[8]}: 1 rigid, bans 'quiet', 'rest'"):
        model.run()
    model.write_settings(model.settings.path)
    with pytest.raises(ValueError, match="firm 7, zone"):
        reopen()
    # A ban of other vehicles or zones doesn't
    model.settings.bans = ban([zone[7]], ["lcv"], fuel="combustion", periods=["am"])
    model.run()


def test_a_message_names_only_so_many(make_model, reopen):
    make_model()
    zone = own(reopen, **{f"_{firm}": 1 for firm in range(1, 101)})
    model = reopen()
    model.settings.bans = ban(zone.loc[1:100].unique(), ["rigid"])
    with pytest.raises(ValueError, match="and 80 more$") as error:
        model.run()
    assert str(error.value).count("firm ") == 20 + 1


def test_a_ban_of_combustion_vehicles_leaves_electric_ones(make_model, reopen):
    make_model()
    zone = own(reopen, _7=3, _8=1)
    model = reopen()
    model.settings.bans = ban([zone[7], zone[8]], ["rigid"], fuel="combustion")
    model.settings.classes["rigid"]["electric"] = 0.0
    model.run()  # their fuel is drawn, so that these are electric
    rigid = model.vehicles.query("assignment_class == 'rigid'")
    assert len(rigid) == 4 and rigid["electric"].all()
    folder = model.settings.path.parent
    firms = pd.read_parquet(folder / "firms.parquet")
    firms["clean"] = np.where(firms["firm_id"] == 7, 0.5, 1.0)
    firms.to_parquet(folder / "firms.parquet")
    model = reopen()
    model.settings.bans = ban([zone[7], zone[8]], ["rigid"], fuel="combustion")
    model.settings.classes["rigid"]["electric"] = "clean"
    with pytest.raises(ValueError, match="firm 7, zone .*: 3 rigid with an electric share of 0.5, ban 'centre'"):
        model.run()


def test_vehicles_that_the_model_draws_are_never_banned_at_home(make_model):
    model = make_model(segments=SEGMENTS)
    model.run()
    area = model.zone_ids[::3]
    before = model.vehicles
    model.settings.bans = ban(area, ["rigid"])
    model.run()
    rigid = model.vehicles.query("assignment_class == 'rigid'")
    assert len(rigid) and not rigid["base_zone_id"].isin(area).any()
    kept = before[~(before["base_zone_id"].isin(area) & (before["assignment_class"] == "rigid"))]
    columns = ["assignment_class", "firm_id", "number", "electric"]
    pd.testing.assert_frame_equal(model.vehicles[columns], kept[columns].reset_index(drop=True))


def test_a_depot_with_vans_banned_in_its_zone_stops_the_run(make_model):
    model = make_model(segments={"parcels": PARCELS})
    depot = pd.read_csv(model.settings.path.parent / "zones.csv")["express"].iloc[0]
    model.settings.bans = ban([depot], ["lcv"])
    with pytest.raises(ValueError, match=f"depot of express, zone {depot}: lcv, ban 'centre'"):
        model.run()
    model.settings.bans = ban([depot], ["lcv"], fuel="combustion")
    model.run()
    vans = model.vehicles.query("carrier == 'parcels: express' and base_zone_id == @depot")
    assert len(vans) and vans["electric"].all()


@pytest.mark.parametrize("name", ["trades", "deliveries"])
def test_vehicles_leave_and_come_back_outside_the_hours_of_a_ban_at_home(make_model, name):
    segment = copy.deepcopy(SEGMENTS[name])
    segment.pop("driver_home", None)
    of = "lcv" if name == "trades" else "rigid"
    model = make_model(segments={name: segment})
    model.run()
    before = model.tours
    area = model.zone_ids[:20]
    model.settings.bans = ban(area, [of], periods=["am", "midday"])
    model.run()
    trips = model.trips
    moves = trips["origin_id"].isin(area) & (trips["trip_id"] == 1) | trips["destination_id"].isin(area)
    assert not (moves & trips["period"].isin(["am", "midday"])).any()
    based = model.tours["base_zone_id"].isin(area)
    assert based.sum() > 0.8 * before["base_zone_id"].isin(area).sum()
    # Also where they may not leave at any hour that their days start in
    model.settings.bans = ban(area, [of], periods=["night", "am", "midday"])
    model.run()
    based = model.tours[model.tours["base_zone_id"].isin(area)]
    assert len(based) and set(based["out_period"]) == set(based["ret_period"]) == {"pm"}


def test_no_van_is_kept_overnight_where_it_is_banned(make_model):
    trades = copy.deepcopy(TRADES)
    trades["trades"]["driver_home"] = {"start": 1.0, "end": 1.0, "time": -0.05}
    model = make_model(segments=trades)
    model.run()
    area = model.zone_ids[:12]
    before = model.tours["origin_id"].isin(area)
    model.settings.bans = ban(area, ["lcv"], fuel="combustion")
    model.run()
    tours = model.tours
    at_home = tours["origin_id"].isin(area) | tours["end_zone_id"].isin(area)
    assert before.any() and at_home.any() and tours.loc[at_home, "electric"].all()


def test_bans_can_name_a_column_of_the_zones(make_model, reopen):
    listed = make_model(bans=ban([10, 20, 30], ["rigid"]))
    listed.run()
    path = listed.settings.path
    zones = pd.read_csv(path.parent / "zones.csv")
    zones["in_centre"] = (zones["zone_id"] <= 30).astype(int)
    zones.to_csv(path.parent / "zones.csv", index=False)
    text = path.read_text(encoding="utf-8")
    assert "- 10\n" in text
    named = reopen()
    named.settings.bans["centre"]["zones"] = "in_centre"
    named.run()
    pd.testing.assert_frame_equal(named.trips, listed.trips)
    named.write_settings(path)
    again = FreightModel(path)
    set_skims(again)
    again.run()
    pd.testing.assert_frame_equal(again.trips, named.trips)


def test_charges_can_leave_electric_vehicles_out(make_model):
    model = make_model(segments=TRADES)
    area = model.zone_ids[:15].tolist()
    model.settings.charges = {"cordon": {"zones": area, "vehicles": ["lcv"], "price": 12, "fuel": "combustion"}}
    model.run()
    trips, tours = model.trips, model.tours
    inside = trips["destination_id"].isin(area) | trips["origin_id"].isin(area)
    pays = tours["tour_id"].isin(trips.loc[inside, "tour_id"]) & ~tours["electric"]
    np.testing.assert_array_equal(tours["daily_charge"], np.where(pays, 12.0, 0.0))
    assert pays.any() and tours["tour_id"].isin(trips.loc[inside, "tour_id"])[tours["electric"]].any()


@pytest.mark.parametrize(
    ("section", "message"),
    [
        ({"zones": [11], "vehicles": ["rigid"]}, "bans.a.zones: unknown zone_id 11"),
        ({"zones": "centre", "vehicles": ["rigid"]}, "no numeric column 'centre'"),
        ({"zones": "jobs", "vehicles": ["rigid"]}, "expected 0 or 1 in every row of the column 'jobs'"),
        ({"zones": 10, "vehicles": ["rigid"]}, "a list of zone ids or the name of a column"),
        ({"zones": [10], "vehicles": ["articulated"]}, "bans.a.vehicles: expected some of lcv, rigid"),
        ({"zones": [10], "vehicles": "rigid"}, "bans.a.vehicles: expected some of"),
        ({"zones": [10], "vehicles": ["rigid"], "fuel": "diesel"}, "bans.a.fuel: expected some of combustion"),
        ({"zones": [10], "vehicles": ["rigid"], "fuel": "electric"}, "bans.a.fuel: expected combustion"),
        ({"zones": [10], "vehicles": ["rigid"], "periods": ["noon"]}, "bans.a.periods: expected some of night"),
        ({"zones": [10]}, "missing key 'vehicles'"),
        ({"zones": [10], "vehicles": ["rigid"], "price": 3}, "unknown key 'price'"),
    ],
)
def test_bans_that_make_no_sense_are_refused(make_model, section, message):
    with pytest.raises(ValueError, match=message):
        make_model(bans={"a": section})


def test_charges_need_a_price_and_a_coefficient(make_model):
    charge = {"zones": [10], "vehicles": ["lcv"]}
    with pytest.raises(ValueError, match="charges.a: missing key 'price'"):
        make_model(charges={"a": charge})
    segments = copy.deepcopy(TRADES)
    del segments["trades"]["customers"]["charge"]
    with pytest.raises(ValueError, match="segments.trades.customers: missing key 'charge'"):
        make_model(segments=segments, charges={"a": charge | {"price": 3}})
