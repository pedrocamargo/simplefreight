"""What each level of data costs: the firms of greater São Paulo, the ABC or the Rhone, made from fewer and fewer tables

python completeness.py region|abc|lyon
"""

import sqlite3
import sys
import time

import numpy as np
import pandas as pd
from prep import truth

from simplefreight.synthesis import synthesise_firms

DATABASE = "D:/OL/AequilibraE/Models/Sao_Paulo/project/project_database.sqlite"
AUSTRALIA = [1, 5, 20, 200]  # size bands

place = sys.argv[1]
d = truth(place)
if place == "lyon":  # communes, with the jobs of the zones for lack of their population
    areas = d.drop_duplicates("zone_id").set_index("zone_id").area_id
    people, other = None, truth("region")
else:  # districts
    with sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True) as database:
        zones = pd.read_sql("SELECT zone_id, population, district FROM zones", database, index_col="zone_id")
    zones = zones.loc[np.unique(d.zone_id)]
    areas, people, other = zones.district, zones.population, truth("lyon")
    d["area_id"] = d.zone_id.map(areas)
other = other.groupby("band").size()  # the sizes of the firms of another country, all industries together


def table(by, value="firms"):
    group = d.groupby([by, "industry"]).jobs
    return (group.sum() if value == "jobs" else group.size()).unstack(fill_value=0)


def bands(low, by=("industry",)):
    band = np.asarray(low)[np.searchsorted(low, d.jobs, "right") - 1]
    return d.groupby([*by, pd.Series(band, d.index, name="size")]).size().unstack(fill_value=0)


us = [1, 5, 10, 20, 50, 100, 250, 500, 1000]
jobs, every = table("zone_id", "jobs"), {"areas": areas}
largest = d[d.jobs >= 250][["zone_id", "industry", "jobs"]]
total = jobs.sum(axis=1)
cases = {
    "a. all firms, jobs in bands": {"known": d.assign(size=d.band)[["zone_id", "industry", "size"]]},
    "b. jobs and firms by zone, sizes of the region": {"jobs": jobs, "firms": table("zone_id"), "sizes": bands(us)},
    "c. the same, four size bands": {"jobs": jobs, "firms": table("zone_id"), "sizes": bands(AUSTRALIA)},
    "d. firms by zone, no jobs": {"firms": table("zone_id"), "sizes": bands(us)},
    "e. jobs by zone, firms by size and district": {
        "jobs": jobs,
        "firms": table("area_id"),
        "sizes": bands(us, ("area_id", "industry")),
        **every,
    },
    "f. the same, and all firms of 250 jobs or more": {
        "jobs": jobs,
        "firms": table("area_id"),
        "sizes": bands(us, ("area_id", "industry")),
        "known": largest,
        **every,
    },
    "g. jobs by zone, firms by size of the region": {"jobs": jobs, "firms": table("zone_id").sum(), "sizes": bands(us)},
    "g2. firms and jobs by zone, sizes of another country": {"jobs": jobs, "firms": table("zone_id"), "sizes": other},
    "g3. jobs by zone, firms by district, sizes of another country": {
        "jobs": jobs,
        "firms": table("area_id"),
        "sizes": other,
        **every,
    },
    "h. jobs by zone, sizes of another country": {"jobs": jobs, "sizes": other},
    "i. jobs by district, shared by all jobs of a zone": {
        "jobs": table("area_id", "jobs"),
        "firms": table("area_id"),
        "sizes": bands(us, ("area_id", "industry")),
        "attraction": total,
        **every,
    },
    "j. jobs of the region, shared by all jobs of a zone": {
        "jobs": jobs.sum(),
        "sizes": bands(us),
        "attraction": total,
    },
}
if people is not None:
    cases["k. jobs of the region, shared by population"] = {"jobs": jobs.sum(), "sizes": other, "attraction": people}
key = [d.industry, d.zone_id]
true = (d.jobs**0.5).groupby(key).sum()
of_industry = true.groupby(level=0).sum()
trips = {}
trips["rate per job, jobs by zone"] = d.jobs.groupby(key).sum()
by_area = (d.jobs**0.5).groupby([d.industry, d.area_id]).sum() / d.jobs.groupby([d.industry, d.area_id]).sum()
work = d.jobs.groupby(key).sum()
at = pd.MultiIndex.from_arrays([work.index.get_level_values(0), work.index.get_level_values(1).map(areas)])
trips["rate per job of each area, jobs by zone"] = work * by_area.reindex(at).to_numpy()
if people is not None:
    trips["rate per job, jobs shared by population"] = pd.concat({i: people for i in of_industry.index}).rename_axis(
        ["industry", "zone_id"]
    )
rows = {name: {} for name in trips}
for name, tables in cases.items():
    start = time.time()
    f = synthesise_firms(**tables)
    rows[name] = {"seconds": time.time() - start, "firms": len(f) / len(d), "jobs": f.jobs.sum() / d.jobs.sum()}
    rows[name]["100 jobs or more"] = (f.jobs >= 100).sum() / (d.jobs >= 100).sum()
    if "jobs" in tables and isinstance(tables["jobs"], pd.DataFrame) and tables["jobs"].index.name == "zone_id":
        met = (
            f.groupby(["zone_id", "industry"])
            .jobs.sum()
            .unstack(fill_value=0)
            .reindex(index=jobs.index, columns=jobs.columns, fill_value=0)
        )
        assert (met == jobs).all(axis=None), name
    trips[name] = (f.jobs**0.5).groupby([f.industry, f.zone_id]).sum()
for name, x in trips.items():
    x = x.reindex(true.index.union(x.index), fill_value=0)
    x = x * (of_industry / x.groupby(level=0).sum()).reindex(x.index.get_level_values(0)).to_numpy()
    e = x.sub(true, fill_value=0)
    rows[name]["zone and industry %"] = e.abs().sum() / true.sum() * 100
    rows[name]["zone %"] = e.groupby(level="zone_id").sum().abs().sum() / true.sum() * 100
print(f"{len(d)} firms, {len(areas)} zones, {areas.nunique()} areas")
print(pd.DataFrame(rows).T.round(2).to_string())
