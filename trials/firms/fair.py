"""Trips by zone and industry, every method scaled to the true trips of each industry, as calibrated rates are"""

import sys
from pathlib import Path

import direct
import pandas as pd
from prep import published, truth

area = sys.argv[1]
d = truth(area)
zones, bands = published(d)
true = (d.jobs**0.5).groupby([d.industry, d.zone_id]).sum()
industries = sorted(d.industry.unique())
i = zones.index.get_level_values("industry")
cases = {
    "a rate per job": zones.jobs,
    "a rate per firm": zones.firms,
    "root of firms x jobs": (zones.firms * zones.jobs) ** 0.5,
}
f = direct.synthesise(zones, bands)
cases["direct"] = (f.jobs**0.5).groupby([f.industry, f.zone_id]).sum()
for k in ("free_5_1000",):
    w = Path(f"work/ps_{area}_{k}")
    x = list((w / "output").glob("*expanded_household_ids*"))
    if not x:
        continue
    s = pd.read_csv(w / "data/firms.csv")
    s["industry"] = s.ind.map(dict(enumerate(industries)))
    g = pd.read_csv(x[0]).merge(s, left_on="hh_id", right_on="firm")
    cases[f"PopulationSim, {k}"] = (g.jobs**0.5).groupby([g.industry, g.TAZ.rename("zone_id")]).sum()
if Path(f"work/st_firms_{area}.parquet").exists():
    g = pd.read_parquet(f"work/st_firms_{area}.parquet")
    cases["simpletour, 1 to 100+"] = (g.jobs**0.5).groupby([g.industry, g.zone_id]).sum()
total = true.groupby(level="industry").sum()
rows = {}
for n, t in cases.items():
    t = t.reindex(true.index, fill_value=0)
    t = t * (total / t.groupby(level="industry").sum()).reindex(true.index.get_level_values("industry")).to_numpy()
    e = t - true
    rows[n] = {
        "zone-industry %": e.abs().sum() / true.sum() * 100,
        "zone %": e.groupby(level="zone_id").sum().abs().sum() / true.sum() * 100,
    }
print(area)
print(pd.DataFrame(rows).T.round(1).to_string())
