import numpy as np
import pandas as pd
import pytest

from simplefreight.synthesis import synthesise_firms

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
