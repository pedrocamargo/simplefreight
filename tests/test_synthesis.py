from itertools import combinations

import numpy as np
import pandas as pd
import pytest
from region import road_skim, write_region

from simplefreight.synthesis import synthesise_depots, synthesise_firms, synthesise_variable

ZONES = pd.Index([3, 10, 11, 40, 41, 42], name="zone_id")
JOBS = pd.DataFrame({"retail": [120, 35, 0, 400, 1, 60], "transport": [0, 900, 14, 30, 5, 250]}, index=ZONES)
FIRMS = pd.DataFrame({"retail": [30, 9, 0, 55, 1, 60], "transport": [0, 21, 6, 30, 1, 12]}, index=ZONES)
AREAS = pd.Series([1, 1, 1, 2, 2, 2], index=ZONES)
SIZES = pd.DataFrame({1: [70, 40], 5: [20, 30], 20: [8, 20], 100: [2, 10]}, index=["retail", "transport"])


def by_zone(firms, value="sum"):
    table = firms.groupby(["zone_id", "industry"])["jobs"].agg(value).unstack(fill_value=0)
    return table.reindex(index=ZONES, columns=JOBS.columns, fill_value=0)


def test_zones_get_their_jobs_and_firms():
    firms = synthesise_firms(JOBS, sizes=SIZES, firms=FIRMS)
    assert (by_zone(firms) == JOBS).all(axis=None)
    assert (by_zone(firms, "size") == FIRMS).all(axis=None)
    assert firms["jobs"].min() == 1
    assert firms["firm_id"].is_unique
    # Another industry changes nothing in this one
    alone = synthesise_firms(JOBS[["retail"]], sizes=SIZES, firms=FIRMS[["retail"]])
    assert alone["jobs"].tolist() == firms.loc[firms["industry"] == "retail", "jobs"].tolist()


@pytest.mark.parametrize("firms", [None, "area", "region"])
def test_firms_take_the_zones_that_have_their_jobs(firms):
    count = {None: None, "area": FIRMS.groupby(AREAS).sum().rename_axis("area_id"), "region": FIRMS.sum()}[firms]
    made = synthesise_firms(JOBS, sizes=SIZES, firms=count, areas=AREAS)
    assert (by_zone(made) == JOBS).all(axis=None)
    if firms is not None:
        assert made.groupby("industry").size().to_numpy() == pytest.approx(FIRMS.sum().to_numpy(), rel=0.05)


def test_areas_have_their_own_sizes():
    small = pd.DataFrame({1: 1, 5: 0, 20: 0, 100: 0}, index=SIZES.index)
    jobs = JOBS.where(AREAS == 1, 0).rename_axis("zone_id") + FIRMS.where(
        AREAS == 2, 0
    )  # none but small ones in area 2
    made = synthesise_firms(jobs, sizes=pd.concat({1: SIZES, 2: small}), firms=FIRMS, areas=AREAS)
    assert (by_zone(made) == jobs).all(axis=None)
    assert made.loc[made["zone_id"].map(AREAS) == 2, "jobs"].max() == 1
    # Firms by zone share the jobs of the region
    made = synthesise_firms(JOBS.sum(), sizes=SIZES, firms=FIRMS)
    assert (by_zone(made, "size") == FIRMS).all(axis=None)
    assert by_zone(made).sum().tolist() == JOBS.sum().tolist()


def test_a_region_shares_its_jobs_by_the_attraction():
    people = pd.Series([1000, 0, 500, 2000, 500, 1000], index=ZONES)
    many = JOBS.sum() * 100
    made = synthesise_firms(many, sizes=SIZES.sum(), attraction=people)  # the same sizes for all industries
    assert by_zone(made).sum().to_numpy() == pytest.approx(many.to_numpy())
    assert (by_zone(made)["retail"] / many["retail"]).to_numpy() == pytest.approx(people / people.sum(), abs=1e-4)
    # Firms alone have the mean size of their industry
    made = synthesise_firms(firms=FIRMS.sum() * 100, sizes=SIZES, attraction=people)
    assert made.groupby("industry").size().to_numpy() == pytest.approx(FIRMS.sum().to_numpy() * 100, rel=0.01)


def test_known_firms_stay_and_the_others_make_up_the_rest():
    known = pd.DataFrame({"zone_id": [40, 10, 10], "industry": ["retail", "transport", "transport"]})
    known["jobs"] = [250, 500, np.nan]
    known["size"] = [100, 100, 20]
    made = synthesise_firms(JOBS, sizes=SIZES, firms=FIRMS, known=known)
    assert (by_zone(made) == JOBS).all(axis=None)
    assert (by_zone(made, "size") == FIRMS).all(axis=None)
    assert {250, 500} <= set(made["jobs"])
    # The firms of a base stay in a scenario with more jobs
    base = synthesise_firms(JOBS, sizes=SIZES)
    more = synthesise_firms(JOBS + 50, sizes=SIZES, known=base)
    assert (by_zone(more) == JOBS + 50).all(axis=None)
    of_base, of_more = (made.groupby(["zone_id", "industry", "jobs"]).size() for made in (base, more))
    assert (of_more.sub(of_base, fill_value=0) >= 0).all()
    # A register of all firms needs no other table: the jobs of a firm are in its band
    register = pd.DataFrame({"zone_id": 3, "industry": "retail", "size": np.repeat([1, 5, 20, 100], [70, 20, 8, 2])})
    made = synthesise_firms(known=register)
    assert np.histogram(made["jobs"], [1, 5, 20, 100, np.inf])[0].tolist() == [70, 20, 8, 2]


@pytest.mark.parametrize(
    ("tables", "message"),
    [
        ({}, "needs jobs, firms or known"),
        ({"jobs": JOBS}, "sizes: needed"),
        ({"jobs": JOBS.rename_axis(None), "sizes": SIZES}, "zone_id or area_id"),
        ({"jobs": JOBS.sum(), "sizes": SIZES}, "attraction: needed"),
        ({"jobs": JOBS, "sizes": SIZES.drop(index="retail")}, "industry retail is missing"),
        ({"jobs": JOBS, "sizes": SIZES[[1, 5]]}, "three bands"),
        ({"jobs": JOBS, "sizes": pd.concat({9: SIZES}), "areas": AREAS}, "none of its areas"),
    ],
)
def test_a_missing_table_is_named(tables, message):
    with pytest.raises(ValueError, match=message):
        synthesise_firms(**tables)


@pytest.fixture
def region(tmp_path):
    """The zones of the made-up region, and their free-flow skim"""
    write_region(tmp_path)
    zones = pd.read_csv(tmp_path / "zones.csv")
    return zones.set_index("zone_id"), road_skim(zones, 50)


def test_depots_go_where_parcels_are_nearest(region):
    zones, skim = region
    parcels, sites = zones[["households", "jobs"]], zones.index[zones["jobs"] > zones["jobs"].quantile(0.6)]
    made = synthesise_depots(parcels, skim, number={"households": 1, "jobs": 3}, sites=sites)
    assert made.nunique().to_dict() == {"households": 1, "jobs": 3}
    assert np.isin(made, sites).all()
    time = pd.DataFrame(np.array(skim["time"]), zones.index, zones.index)
    values = time.to_numpy(copy=True)
    np.fill_diagonal(values, np.inf)
    np.fill_diagonal(values, values.min(axis=1) / 2)
    time[:] = values

    def cost(name, depots):
        return (parcels[name] * np.sqrt(time.loc[list(depots)].min())).sum()

    for name, number in (("households", 1), ("jobs", 3)):
        depots = made[name].unique()
        assert (made[name] == time.loc[np.sort(depots)].idxmin()).all()  # each zone has the nearest
        # No move of one depot is better, which leaves them close to the best places
        here, moves = cost(name, depots), ({*depots} - {old} | {new} for old in depots for new in sites)
        assert min(cost(name, few) for few in moves if len(few) == number) >= here * (1 - 1e-6)
        assert here <= 1.02 * min(cost(name, few) for few in combinations(sites, number))


def test_known_depots_stay(region):
    zones, skim = region
    known = pd.DataFrame({"carrier": ["a", "a", "b"], "zone_id": [70, 300, 70]})
    listed = synthesise_depots(zones["jobs"], skim, known=known)
    assert {name: set(listed[name]) for name in listed} == {"a": {70, 300}, "b": {70}}
    more = synthesise_depots(zones["jobs"][::-1], skim, known=known, number=pd.Series({"a": 5}))
    assert more["a"].nunique() == 5 and {70, 300} <= set(more["a"])
    pd.testing.assert_series_equal(more["b"], listed["b"])


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({}, "a needs a depot"),
        ({"number": {"a": 3}, "sites": [10, 20]}, "a site for each"),
        ({"number": {"a": 1}, "known": pd.DataFrame({"carrier": "a", "zone_id": [10, 20]})}, "all of its known ones"),
        ({"known": pd.DataFrame({"carrier": ["a"], "zone_id": 5})}, "known: some zone_id"),
    ],
)
def test_depots_that_cannot_be(region, changes, message):
    zones, skim = region
    with pytest.raises(ValueError, match=message):
        synthesise_depots(zones[["jobs"]].set_axis(["a"], axis=1), skim, **changes)


def test_firms_get_a_floor_area_from_what_there_is():
    firms = synthesise_firms(JOBS, sizes=SIZES, firms=FIRMS)
    per_job = pd.Series({"retail": 40.0, "transport": 110.0})
    # Only the area for each job of an industry, over all its firms
    made = synthesise_variable(firms, "floor_area", per_job=per_job, power=0.7, spread=0.5)
    of = made.groupby("industry")[["floor_area", "jobs"]].sum()
    assert (of["floor_area"] / of["jobs"]).to_dict() == pytest.approx(per_job.to_dict())
    # The draws of a firm are its own
    log = np.log(
        made["floor_area"] / synthesise_variable(firms, "floor_area", per_job=per_job, power=0.7)["floor_area"]
    )
    assert log.std() == pytest.approx(0.5, abs=0.08)
    some = synthesise_variable(firms[firms["zone_id"] != 10], "floor_area", per_job=per_job, power=0.7, spread=0.5)
    ratio = some["floor_area"] / made["floor_area"]
    assert ratio.groupby(firms["industry"]).std().max() < 1e-9  # those of an industry only move together, to its mean
    # The area of each zone, with some firms that are known
    known = firms.assign(floor_area=np.where(firms.index % 5 == 0, 7.0, np.nan))
    totals = pd.Series([9_000.0, 50_000, np.nan, 30_000, 900, 0], index=ZONES)
    made = synthesise_variable(known, "floor_area", per_job=per_job, totals=totals)
    assert (made["floor_area"][::5] == 7).all()
    by = made.groupby("zone_id")["floor_area"].sum()
    assert by.drop([11, 42]).to_dict() == pytest.approx(totals.drop([11, 42]).to_dict())
    assert by[42] == 7 * (known["zone_id"].eq(42) & known["floor_area"].notna()).sum()  # more is known than there is
    # The area of each industry in larger areas, without anything else
    by_area = pd.DataFrame({"retail": [900.0, 400], "transport": [1_000, 3_000]}, index=pd.Index([1, 2], name="area"))
    made = synthesise_variable(firms.assign(area=firms["zone_id"].map(AREAS)), "floor_area", totals=by_area)
    assert made.pivot_table("floor_area", "area", "industry", "sum").to_numpy() == pytest.approx(by_area.to_numpy())
    with pytest.raises(ValueError, match="missing for zone_id 11"):
        synthesise_variable(firms, "floor_area", totals=totals)


def test_known_firms_keep_their_other_columns():
    known = pd.DataFrame({"zone_id": [10], "industry": ["transport"], "jobs": [400], "floor_area": [9_000.0]})
    firms = synthesise_firms(JOBS, sizes=SIZES, firms=FIRMS, known=known)
    assert list(firms) == ["firm_id", "zone_id", "industry", "jobs", "floor_area"]
    assert firms["floor_area"].count() == 1 and firms.loc[firms["floor_area"].idxmax(), "jobs"] == 400
    filled = synthesise_variable(firms, "floor_area", per_job=50)["floor_area"]
    assert filled.notna().all() and filled.max() >= 9_000
