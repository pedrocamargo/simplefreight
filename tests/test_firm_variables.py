"""Columns of the firms, such as floor area, in each step of the model"""

import numpy as np
import pandas as pd
import pytest

POWERS = {"floor_area": {"retail": 0.5, "construction": 0.2, "wholesale": 0.3}}


@pytest.fixture
def make(make_model, reopen):
    """Makes a model whose firms have a floor area, and settings that `change` changes"""

    def make(change=lambda settings: None, area=lambda firms: 30.0 * firms["jobs"]):
        path = make_model(firms_a_zone=100).settings.path
        firms = pd.read_parquet(path.parent / "firms.parquet")
        firms.assign(floor_area=area(firms)).to_parquet(path.parent / "firms.parquet")
        model = reopen()
        change(model.settings)
        model.write_settings(path)  # so that reading them checks them
        return reopen()

    return make


def by_zone(firms, weight, zones):
    return weight.groupby(firms["zone_id"]).sum().reindex(zones, fill_value=0).to_numpy()


def test_vehicles_deliveries_and_parcels_grow_with_the_floor_area(make):
    def change(settings):
        settings.classes["lcv"] |= {"jobs_power": {"construction": 0.3, "wholesale": 0.5, "office": 0.5}}
        settings.classes["lcv"]["powers"] = {"floor_area": {"construction": 0.1}}
        settings.segments["deliveries"]["receives"] |= {
            "firms": {"retail": 0.05, "construction": 0.1},
            "powers": POWERS,
        }
        settings.segments["parcels"]["parcels"] = {
            "firms": {"office": 0.02},
            "jobs_power": 0,
            "powers": {"floor_area": 1},
        }

    model = make(change)
    model.run()
    firms = pd.read_parquet(model.settings.path.parent / "firms.parquet")
    area, zones = firms["floor_area"], model.zone_ids

    def expected(rates, jobs_power, powers):
        of = firms["industry"]
        jobs_power = of.map(jobs_power).fillna(0) if isinstance(jobs_power, dict) else jobs_power
        area_power = of.map(powers).fillna(0) if isinstance(powers, dict) else powers
        return by_zone(firms, of.map(rates).fillna(0) * firms["jobs"] ** jobs_power * area**area_power, zones)

    lcv = model.settings.classes["lcv"]
    vehicles = model.vehicles[(model.vehicles["assignment_class"] == "lcv") & model.vehicles["firm_id"].ge(0)]
    want = expected(lcv["vehicles"], lcv["jobs_power"], lcv["powers"]["floor_area"])
    assert len(vehicles) == pytest.approx(want.sum(), rel=0.01)
    trips = model.trips[model.trips["customer"] == "firm"]
    receives = model.settings.segments["deliveries"]["receives"]
    stops = trips.loc[trips["segment"] == "deliveries", "destination_id"].value_counts().reindex(zones, fill_value=0)
    want = expected(receives["firms"], receives["jobs_power"], POWERS["floor_area"])
    assert np.abs(stops - want).max() <= 1
    stops = trips.loc[trips["segment"] == "parcels", "destination_id"].value_counts().reindex(zones, fill_value=0)
    assert np.abs(stops - expected({"office": 0.02}, 0, 1)).max() <= 2  # one for each carrier


def test_larger_warehouses_supply_more(make):
    def area(firms):
        return np.where(firms["firm_id"] % 2, 100.0, 900.0)

    def share(power):
        def change(settings):
            settings.segments["deliveries"]["suppliers"] |= {"time": 0.0, "powers": {"floor_area": power}}
            settings.classes["rigid"] |= {"vehicles": {"wholesale": 5}, "jobs_power": 0, "even": 1, "tours_a_day": 5}
            settings.segments["deliveries"]["vehicles"] = ["rigid"]

        model = make(change, area)
        model.run()
        tours = model.tours[model.tours["segment"] == "deliveries"]
        return tours.loc[tours["firm_id"] % 2 == 0, "stops"].sum() / tours["stops"].sum()

    assert share(0) == pytest.approx(0.5, abs=0.06)
    assert share(0.5) == pytest.approx(0.75, abs=0.06)


def test_visits_go_to_the_customers_with_most_floor_area(make):
    def change(settings):
        customers = settings.segments["trades"]["customers"]
        customers.pop("households", None)
        customers |= {"firms": {"retail": 1, "office": 1}, "jobs_power": 0, "powers": {"floor_area": 1}}

    model = make(change, lambda firms: np.where(firms["industry"] == "retail", 300.0, 100.0))
    model.run()
    firms = pd.read_parquet(model.settings.path.parent / "firms.parquet").set_index("firm_id")
    visits = model.trips[(model.trips["segment"] == "trades") & (model.trips["customer"] == "firm")]
    industry = firms.loc[visits["customer_id"], "industry"].value_counts()
    has = firms["industry"].value_counts()
    assert industry["retail"] / industry["office"] == pytest.approx(3 * has["retail"] / has["office"], rel=0.15)


@pytest.mark.parametrize(
    ("changes", "area", "message"),
    [
        ({"powers": {"area": 1}}, 9.0, "no numeric column 'area'"),
        ({"powers": {"floor_area": 1}}, np.nan, "negative or missing values"),
        ({"powers": {"jobs": 1}}, 9.0, "is jobs_power"),
        ({"powers": {"floor_area": {"farming": 1}}}, 9.0, "no firm is of industry"),
        ({"jobs_power": {"construction": 0.5}}, 9.0, "missing industry"),
    ],
)
def test_wrong_columns_and_powers_are_refused(make, changes, area, message):
    with pytest.raises(ValueError, match=message):
        make(lambda settings: settings.classes["lcv"].update(changes), lambda firms: area)
