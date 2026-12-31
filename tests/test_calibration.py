import numpy as np
import pandas as pd
import pytest
from region import CLASSES, ban, set_skims

from simplefreight import FreightModel

TARGETS = pd.DataFrame(
    [
        ("vehicles", "lcv", 6_500),
        ("vehicle_days", "trades", 2_500),
        ("stops_per_tour", "trades", 3.0),
        ("trip_km", "trades", 9.0),
        ("km", "rigid", 150_000),
        ("vehicle_days", "parcels", 250),
    ],
    columns=["measure", "group", "target"],
)


def test_calibration_reaches_its_targets(make_model, tmp_path):
    model = make_model(firms_a_zone=200)
    report = model.calibrate(TARGETS)
    assert (report["final"] / report["target"]).to_numpy() == pytest.approx(1, abs=0.01)
    assert (report["initial"] / report["target"]).to_numpy() != pytest.approx(1, abs=0.05)
    # The settings that it writes give the same day
    model.write_settings(tmp_path / "calibrated.yml")
    again = FreightModel(tmp_path / "calibrated.yml")
    set_skims(again)
    again.run()
    pd.testing.assert_frame_equal(again.tours, model.tours)


def test_firms_get_more_vehicles_where_all_of_them_are_out(make_model):
    model = make_model()
    before = model.settings.segments["trades"]["goes_out"].copy()
    report = model.calibrate(pd.DataFrame({"measure": ["vehicle_days"], "group": "trades", "target": 1_200}))
    assert report["final"].item() == pytest.approx(1_200, rel=0.01)
    after = model.settings.segments["trades"]["goes_out"]
    assert after["construction"] == pytest.approx(1) and after["office"] == pytest.approx(
        before["office"] / before["construction"]
    )
    more = model.settings.classes["lcv"]["vehicles"]["construction"] / CLASSES["lcv"]["vehicles"]["construction"]
    assert more * after["construction"] / before["construction"] == pytest.approx(
        1_200 / report["initial"].item(), rel=0.03
    )
    # Not with a target for them
    targets = pd.DataFrame(
        {"measure": ["vehicle_days", "vehicles"], "group": ["trades", "lcv"], "target": [1_200, 1_000]}
    )
    with pytest.raises(ValueError, match="more vehicles of lcv would have to go out"):
        make_model().calibrate(targets)


def test_zones_get_their_part_of_the_stops(make_model, tmp_path):
    closed = [100, 200]

    def misplaced(model):  # stops of the trades in other zones than those of the customers, on another day
        model.settings.seed, model.settings.replications = 2, 5
        model.run()
        folder, trips = model.settings.path.parent, model.trips
        firms, households = (pd.read_parquet(folder / f"{name}.parquet") for name in ("firms", "households"))
        size = households["home_zone_id"].value_counts()
        jobs = firms["jobs"].where(firms["industry"].isin(["office", "retail"]), 0).groupby(firms["zone_id"]).sum()
        size = size.add(jobs, fill_value=0).drop(closed).reindex(model.zone_ids, fill_value=0)
        stops = trips[trips.duplicated("tour_id", keep="last") & (trips["segment"] == "trades")]
        share = stops["destination_id"].value_counts(normalize=True).reindex(model.zone_ids, fill_value=0)
        return (share - size / size.sum()).abs().sum() / 2

    models = [make_model(firms_a_zone=200, bans=ban(closed, ["lcv"])) for _ in range(2)]
    report = models[1].calibrate(zone_stops=True)
    pd.concat([report, report])  # pandas compares what is in the attrs
    days = models[1].tours
    assert misplaced(models[1]) < 0.4 * misplaced(models[0])
    # The settings that it writes give the same day, with the weights among the zones
    folder = models[1].settings.path.parent
    zones = pd.read_csv(folder / "zones.csv").merge(pd.DataFrame(report.attrs["zones"]), on="zone_id")
    zones.to_csv(folder / "zones.csv", index=False)
    models[1].settings.file["seed"] = 1
    models[1].write_settings(folder / "calibrated.yml")
    again = FreightModel(folder / "calibrated.yml")
    set_skims(again)
    again.run()
    pd.testing.assert_frame_equal(again.tours, days)


def km_shares(model, name):
    trips = model.trips[model.trips["assignment_class"] == name]
    return trips.groupby("period", observed=False)["km"].sum() / trips["km"].sum()


def test_start_hours_follow_the_profile_of_the_day(make_model):
    true = make_model(firms_a_zone=200)
    true.settings.segments["trades"]["start_hours"] = {6: 0.1, 7: 0.2, 8: 0.7}
    true.run()
    goal = km_shares(true, "lcv")
    model = make_model(firms_a_zone=200)
    model.run()
    assert np.abs(km_shares(model, "lcv") - goal).max() > 0.05
    rows = [("km_share", "lcv", period, share) for period, share in goal[::-1].items()]
    targets = pd.DataFrame(
        [*rows, ("vehicle_days", "lcv", None, 2_500)], columns=["measure", "group", "period", "target"]
    )
    model.calibrate(targets)
    assert km_shares(model, "lcv").to_numpy() == pytest.approx(goal.to_numpy(), abs=0.015)
    assert model.totals("class").loc["lcv", "vehicle_days"] == pytest.approx(2_500, rel=0.01)
    assert model.settings.segments["trades"]["start_hours"].keys() == {6, 7, 8}


def test_start_hours_of_trucks_with_several_tours(make_model):
    def make(hours):
        model = make_model(firms_a_zone=200)
        model.settings.classes["rigid"]["tours_a_day"] = 4
        model.settings.segments["deliveries"] |= {"start_hours": hours, "max_stops": 2, "stop_minutes": 60}
        model.run()
        return model

    goal = km_shares(make({5: 0.1, 6: 0.3, 8: 0.6}), "rigid")
    model = make({5: 0.6, 6: 0.3, 8: 0.1})
    assert model.tours.query("segment == 'deliveries'").groupby("vehicle_id").size().mean() > 1.5
    before = np.abs(km_shares(model, "rigid") - goal).max()
    rows = [("km_share", "rigid", period, share) for period, share in goal.items()]
    model.calibrate(pd.DataFrame(rows, columns=["measure", "group", "period", "target"]))
    assert np.abs(km_shares(model, "rigid") - goal).max() < min(0.02, before / 3)


def all_day(make_model, hours, **bans):
    model = make_model(firms_a_zone=200, **bans)
    model.settings.segments["deliveries"] |= {"start_hours": dict(enumerate(hours)), "stop_minutes": 40}
    model.run()
    return model


def test_start_hours_where_bans_choose_them_for_some(make_model):
    bans = {"bans": ban([100, 200, 300], ["rigid"], periods=["am", "midday"])}
    hour = np.arange(24)
    goal = km_shares(all_day(make_model, 0.01 + np.exp(-((hour - 9) ** 2) / 8), **bans), "rigid")
    model = all_day(make_model, np.ones(24), **bans)
    assert np.abs(km_shares(model, "rigid") - goal).max() > 0.1
    rows = [("km_share", "rigid", period, share) for period, share in goal.items()]
    model.calibrate(pd.DataFrame(rows, columns=["measure", "group", "period", "target"]))
    assert km_shares(model, "rigid").to_numpy() == pytest.approx(goal.to_numpy(), abs=0.015)


def test_start_hours_stay_smooth_with_a_profile_out_of_reach(make_model):
    # Trucks of the closed zones drive at night, however few the profile wants there
    model = all_day(make_model, np.ones(24), bans=ban([100, 200, 300], ["rigid"], periods=["am", "midday", "pm"]))
    goal = {"night": 0.13, "am": 0.2, "midday": 0.47, "pm": 0.2}
    rows = [("km_share", "rigid", period, share) for period, share in goal.items()]
    model.calibrate(pd.DataFrame(rows, columns=["measure", "group", "period", "target"]))
    assert km_shares(model, "rigid").to_dict() == pytest.approx(goal, abs=0.1)
    assert max(model.settings.segments["deliveries"]["start_hours"].values()) < 0.4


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
    factors = {"trades": 1.3, "deliveries": 0.6, "parcels": 1.0}
    true, model = make_model(firms_a_zone=200), make_model(firms_a_zone=200)
    segments = true.settings.segments
    for name, rates in (
        ("trades", segments["trades"]["goes_out"]),
        ("deliveries", segments["deliveries"]["receives"]["firms"]),
    ):
        rates.update({variable: rate * factors[name] for variable, rate in rates.items()})
    true.run()
    model.run()
    seen, noise = volumes_at_sites(true, on_path), draws.normal(1, 0.1, 40)
    # With the other traffic known, the counts tell the rates of a segment
    other = seen.drop(columns="trades").sum(axis=1)
    table = pd.DataFrame({"count": seen["trades"] * noise + other, "other": other})
    alone = make_model(firms_a_zone=200).fit_to_counts(table.assign(trades=volumes_at_sites(model, on_path)["trades"]))
    assert alone.loc["trades", "factor"] == pytest.approx(1.3, rel=0.05)
    assert alone.loc["trades", "from_counts"] > 0.9
    # Segments on the same roads are hard to tell apart, which the errors say
    other = draws.uniform(0, 100, 40)
    count = seen.sum(axis=1) * noise + other
    report = model.fit_to_counts(volumes_at_sites(model, on_path).assign(count=count, other=other))
    assert (np.abs(report["factor"] - pd.Series(factors)) < 3 * report["error"]).all()
    assert report.loc["trades", "error"] > 3 * alone.loc["trades", "error"]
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
        ([("vehicles", "trades", 9)], "a class whose vehicles"),
        ([("trip_km", "parcels", 9)], "no coefficient of time"),
        ([("stops", "trades", 9)], "give vehicle_days and stops_per_tour"),
    ],
)
def test_targets_that_cannot_be_met_are_refused(model, rows, message):
    with pytest.raises(ValueError, match=message):
        model.calibrate(pd.DataFrame(rows, columns=["measure", "group", "target"]))


def by_industry_and_size(model, targets):
    """What the last run gives for targets by industry and size, from the tables that it writes"""
    firms = pd.read_parquet(model.settings.path.parent / "firms.parquet").set_index("firm_id")
    tours, stops = model.tours, model.trips
    values = []
    for row in targets.itertuples():
        if row.measure == "vehicles":
            of = model.vehicles.loc[model.vehicles["assignment_class"] == row.group, "firm_id"]
        elif row.measure == "vehicle_days":
            of = tours[tours["segment"] == row.group].drop_duplicates("vehicle_id")["firm_id"]
        else:
            of = stops.loc[(stops["segment"] == row.group) & (stops["customer"] == "firm"), "customer_id"]
        found = firms.loc[of[of >= 0]]
        if isinstance(row.industry, str):
            found = found[found["industry"] == row.industry]
        for size, limits in (("jobs", {1: 5, 5: 20}), ("floor_area", {0: 200, 200: 1_000})):
            low = getattr(row, size, np.nan)
            if not np.isnan(low):
                found = found[found[size].between(low, limits.get(low, np.inf), inclusive="left")]
        values.append(len(found))
    return np.array(values)


def test_rates_by_industry_and_size_are_recovered(make_model):
    true, model = make_model(firms_a_zone=200), make_model(firms_a_zone=200)
    lcv, segments = true.settings.classes["lcv"], true.settings.segments
    lcv["vehicles"] |= {"construction": 0.9, "office": 0.03}
    lcv["jobs_power"] = 0.75
    segments["trades"]["goes_out"]["construction"] = 0.5
    receives = segments["deliveries"]["receives"]
    receives["firms"]["retail"], receives["jobs_power"] = 1.7, {"retail": 0.3, "construction": 0.5}
    true.run()
    rows: list[tuple] = [("vehicles", "lcv", of, None) for of in ("construction", "office", "wholesale")]
    rows += [("vehicles", "lcv", None, low) for low in (1, 5, 20)]
    rows += [("vehicle_days", "trades", of, None) for of in ("construction", "office")]
    rows += [("stops", "deliveries", "retail", low) for low in (1, 5, 20)]
    targets = pd.DataFrame(rows, columns=["measure", "group", "industry", "jobs"])
    targets["target"] = by_industry_and_size(true, targets)
    report = model.calibrate(targets, tolerance=0.02)
    assert report["final"].to_numpy() == pytest.approx(report["target"].to_numpy(), rel=0.02)
    assert (by_industry_and_size(model, targets) == report["final"]).all()
    found = model.settings.classes["lcv"]
    assert found["vehicles"] == pytest.approx(lcv["vehicles"], rel=0.05)
    assert found["jobs_power"] == pytest.approx(0.75, abs=0.02)
    segments = model.settings.segments
    assert segments["trades"]["goes_out"] == pytest.approx({"construction": 0.5, "office": 0.5}, rel=0.02)
    # An industry without a target keeps its rate and power
    assert segments["deliveries"]["receives"]["firms"] == pytest.approx({"retail": 1.7, "construction": 0.4}, rel=0.02)
    assert segments["deliveries"]["receives"]["jobs_power"] == pytest.approx(receives["jobs_power"], abs=0.02)


def test_a_total_moves_the_industries_without_targets(make_model):
    model = make_model(firms_a_zone=200)
    model.run()
    before = {name: rate for name, rate in model.settings.classes["lcv"]["vehicles"].items()}
    total = model.totals("class").loc["lcv", "vehicles"]
    rows = [("vehicles", "lcv", None, 1.5 * total), ("vehicles", "lcv", "construction", 3_000)]
    rows += [("stops", "parcels", "households", 9_000), ("stops", "parcels", None, 12_000)]
    report = model.calibrate(pd.DataFrame(rows, columns=["measure", "group", "industry", "target"]))
    assert report["final"].to_numpy() == pytest.approx(report["target"].to_numpy(), rel=0.01)
    after = model.settings.classes["lcv"]["vehicles"]
    assert after["office"] / before["office"] == pytest.approx(after["wholesale"] / before["wholesale"])
    assert model.totals("class").loc["lcv", "vehicles"] == pytest.approx(1.5 * total, rel=0.01)
    assert model.totals().loc["parcels", "stops"] == pytest.approx(12_000, rel=0.01)


def test_targets_by_size_that_contradict_each_other_are_reported(make_model, caplog):
    model = make_model(firms_a_zone=200)
    rows = [("vehicles", "lcv", low, target) for low, target in ((1, 3_000), (5, 1_000), (20, 3_000))]
    report = model.calibrate(pd.DataFrame(rows, columns=["measure", "group", "jobs", "target"]))
    assert "by industry and size only to within" in caplog.text
    assert len(report.attrs["history"][0]) == 3 and len(report.attrs["history"]) < 10  # no power gives these
    assert report["final"].sum() == pytest.approx(7_000, rel=0.01)  # though their sum is met


def test_the_power_of_floor_area_is_recovered(make_model, reopen):
    path = make_model(firms_a_zone=200).settings.path
    file = path.parent / "firms.parquet"
    draws = np.random.default_rng(5)
    firms = pd.read_parquet(file)
    firms.assign(floor_area=30 * firms["jobs"] * draws.lognormal(0, 0.8, len(firms))).to_parquet(file)

    def make(powers):
        model = reopen()
        model.settings.segments["deliveries"]["receives"] |= {"jobs_power": 0.0, "powers": powers}
        model.settings.segments["deliveries"]["receives"]["firms"] = {"retail": 0.1, "construction": 0.05}
        return model

    true, model = make({"floor_area": {"retail": 0.6, "construction": 0.2}}), make({"floor_area": 0.4})
    true.run()
    rows = [("stops", "deliveries", of, low) for of in ("retail", "construction") for low in (0, 200, 1_000)]
    targets = pd.DataFrame(rows, columns=["measure", "group", "industry", "floor_area"])
    targets["target"] = by_industry_and_size(true, targets)
    report = model.calibrate(targets, tolerance=0.03)
    assert report["final"].to_numpy() == pytest.approx(report["target"].to_numpy(), rel=0.03)
    receives = model.settings.segments["deliveries"]["receives"]
    assert receives["powers"]["floor_area"] == pytest.approx({"retail": 0.6, "construction": 0.2}, abs=0.03)
    assert receives["firms"] == pytest.approx({"retail": 0.1, "construction": 0.05}, rel=0.15)


@pytest.mark.parametrize(
    ("row", "message"),
    [
        (("km", "trades", "construction", None), "may be by industry or size"),
        (("vehicle_days", "trades", "construction", 5), "depend on the industry alone"),
        (("vehicle_days", "deliveries", "retail", None), "a segment of services"),
        (("vehicles", "lcv", "farming", None), "no firm is of industry"),
        (("stops", "lcv", "retail", None), "a segment of goods, parcels or orders"),
    ],
)
def test_targets_by_industry_that_no_rate_has_are_refused(model, row, message):
    with pytest.raises(ValueError, match=message):
        model.calibrate(pd.DataFrame([(*row, 9)], columns=["measure", "group", "industry", "jobs", "target"]))
