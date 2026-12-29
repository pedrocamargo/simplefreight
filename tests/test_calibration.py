import numpy as np
import pandas as pd
import pytest
from region import set_skims

from simplefreight import FreightModel

TARGETS = pd.DataFrame(
    [
        ("vehicle_days", "trades", 6_000),
        ("stops_per_tour", "trades", 3.5),
        ("trip_km", "lcv", 9.0),
        ("vehicle_days", "rigid", 35),
    ],
    columns=["measure", "group", "target"],
)


def test_calibration_reaches_its_targets(model, tmp_path):
    report = model.calibrate(TARGETS)
    assert (report["final"] / report["target"]).to_numpy() == pytest.approx(1, abs=0.01)
    assert (report["initial"] / report["target"]).to_numpy() != pytest.approx(1, abs=0.05)
    # The settings that it writes give the same day
    model.write_settings(tmp_path / "calibrated.yml")
    again = FreightModel(tmp_path / "calibrated.yml")
    set_skims(again)
    again.run()
    pd.testing.assert_frame_equal(again.tours, model.tours)


def test_zones_get_their_part_of_the_stops(make_model, tmp_path):
    rules = pd.DataFrame({"zone_id": [100, 200], "class": "all", "period": "all", "closed": 1})

    def misplaced(model):  # stops of the trades in other zones than the sizes have them, on another day
        model.settings.seed = 2
        model.run()
        zones, trips = model._zones.table, model.trips
        stops = trips[trips.duplicated("tour_id", keep="last") & (trips["segment"] == "trades")]
        share = stops["destination_id"].value_counts(normalize=True).reindex(zones.index, fill_value=0)
        size = (zones["households"] + 0.3 * zones["jobs"]).drop(rules["zone_id"]).reindex(zones.index, fill_value=0)
        return (share - size / size.sum()).abs().sum() / 2

    models = make_model(), make_model()
    for model in models:
        model.set_zone_rules(rules)
    report = models[1].calibrate(zone_stops=True)
    days = models[1].tours
    assert misplaced(models[1]) < 0.4 * misplaced(models[0])
    # The settings that it writes give the same day, with the weights among the zones
    folder = models[1].settings.path.parent
    zones = pd.read_csv(folder / "zones.csv").merge(report.attrs["zones"], on="zone_id")
    zones.to_csv(folder / "zones.csv", index=False)
    models[1].settings.file["seed"] = 1
    models[1].write_settings(folder / "calibrated.yml")
    again = FreightModel(folder / "calibrated.yml")
    again.set_zone_rules(rules)
    set_skims(again)
    again.run()
    pd.testing.assert_frame_equal(again.tours, days)


def km_shares(model, name):
    trips = model.trips[model.trips["assignment_class"] == name]
    return trips.groupby("period", observed=False)["km"].sum() / trips["km"].sum()


def test_start_hours_follow_the_profile_of_the_day(make_model):
    true = make_model()
    true.settings.segments["trades"]["start_hours"] = {6: 0.1, 7: 0.2, 8: 0.7}
    true.run()
    goal = km_shares(true, "lcv")
    model = make_model()
    model.run()
    assert np.abs(km_shares(model, "lcv") - goal).max() > 0.05
    rows = [("km_share", "lcv", period, share) for period, share in goal[::-1].items()]
    targets = pd.DataFrame(
        [*rows, ("vehicle_days", "lcv", None, 6_000)], columns=["measure", "group", "period", "target"]
    )
    model.calibrate(targets)
    assert km_shares(model, "lcv").to_numpy() == pytest.approx(goal.to_numpy(), abs=0.015)
    assert model.totals("class").loc["lcv", "vehicle_days"] == pytest.approx(6_000, rel=0.01)
    assert model.settings.segments["trades"]["start_hours"].keys() == {6, 7, 8}


def test_a_profile_out_of_reach_is_reported(model, caplog):
    rows = [("km_share", "trades", period, float(period == "pm")) for period in ("night", "am", "midday", "pm")]
    model.calibrate(pd.DataFrame(rows, columns=["measure", "group", "period", "target"]))
    assert "start hours bring" in caplog.text


def volumes_at_sites(model, on_path):
    matrices = [model.trip_matrices(period.name, by="segment") for period in model.periods]
    return pd.DataFrame(
        {name: on_path @ np.sum([m[name] for m in matrices], axis=0).ravel() for name in model.settings.segments}
    )


def test_rates_are_recovered_from_counts(make_model):
    draws = np.random.default_rng(3)
    on_path = draws.random((40, 60 * 60)) < 0.05 * draws.random((40, 1))
    factors = {"trades": 1.6, "deliveries": 0.4}
    true, model = make_model(), make_model()
    for name, key in (("trades", "vehicle_days"), ("deliveries", "stops")):
        rates = true.settings.segments[name][key]
        rates.update({variable: rate * factors[name] for variable, rate in rates.items()})
    true.run()
    model.run()
    other = draws.uniform(0, 100, 40)
    count = volumes_at_sites(true, on_path).sum(axis=1) * draws.normal(1, 0.1, 40) + other
    report = model.fit_to_counts(volumes_at_sites(model, on_path).assign(count=count, other=other))
    assert (np.abs(report["factor"] - pd.Series(factors)) < 3 * report["error"]).all()
    assert report.loc["trades", "factor"] == pytest.approx(1.6, rel=0.05)
    assert report.loc["trades", "from_counts"] > 0.9
    model.run()
    after = volumes_at_sites(model, on_path).sum(axis=1) + other
    assert after.sum() == pytest.approx(count.sum(), rel=0.03)


def test_counts_that_say_nothing_leave_the_rates(model):
    report = model.fit_to_counts(pd.DataFrame({"count": [100.0], "other": [90.0], "trades": [0.01]}))
    assert report.loc["trades", "factor"] == pytest.approx(1, abs=0.01)
    assert report.loc["trades", "from_counts"] < 0.01


def test_a_repeated_fit_stays_put(model):
    """With volumes that grew as the rates did, fitting again changes nothing, though the counts say little"""
    table = pd.DataFrame({"count": [130.0, 90.0, 60.0], "trades": [90.0, 60.0, 50.0], "deliveries": [30.0, 5.0, 40.0]})
    first = model.fit_to_counts(table)
    table[first.index] *= first["factor"]
    again = model.fit_to_counts(table, applied=first["factor"])
    np.testing.assert_allclose(again["factor"], 1, atol=1e-5)


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ([("stops_per_tour", "deliveries", 9)], "max_stops"),
        ([("trip_km", "trades", 9), ("trip_km", "lcv", 9)], "same setting"),
        ([("km", "vans", 9)], "a segment or a class"),
        ([("km_share", "trades", 1)], "a share for each period"),
    ],
)
def test_targets_that_cannot_be_met_are_refused(model, rows, message):
    with pytest.raises(ValueError, match=message):
        model.calibrate(pd.DataFrame(rows, columns=["measure", "group", "target"]))
