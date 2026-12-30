"""Firm counts by a larger area only, like a ZIP code or an SA2, and jobs by zone: does placing firms help?"""

import numpy as np
import pandas as pd
import placed
import prep
from prep import truth

d = truth("lyon")
x = pd.read_parquet(
    "D:/OL/AequilibraE/Models/Lyon/data/processed/landuse/establishments.parquet",
    columns=["commune", "iris", "naf", "band"],
)
x = x[x.commune.str.startswith("69") & ~x.band.isin(["NN", "00"]) & x.iris.notna() & x.naf.notna()]
two = x.naf.str[:2].astype(int)
x = x[np.logical_or.reduce([two.between(a, b) for a, b, _ in prep.NAF])]
d["area"] = pd.factorize(x.commune)[0]
n = d.groupby("area").zone_id.nunique()
d = d[d.area.map(n) > 1].reset_index(drop=True)
print(d.area.nunique(), "communes of more than one zone,", d.zone_id.nunique(), "zones,", len(d), "firms")
key = [d.industry, d.zone_id]
true = (d.jobs**0.5).groupby(key).sum()
jobs = d.jobs.groupby(key).sum()
firms = d.groupby(["industry", "zone_id"]).size()
area = d.drop_duplicates("zone_id").set_index("zone_id").area


def frame(s):
    return s.rename("t").reset_index().assign(area=lambda q: q.zone_id.map(area))


def share(total, by, w):  # total by industry and area, shared by w
    w = frame(w)
    k = pd.MultiIndex.from_frame(w[["industry", *by]])
    s = w.t / w.groupby(["industry", *by]).t.transform("sum")
    return pd.Series(s.to_numpy() * total.reindex(k).to_numpy(), pd.MultiIndex.from_frame(w[["industry", "zone_id"]]))


region, by_area = true.groupby(level=0).sum(), (d.jobs**0.5).groupby([d.industry, d.area]).sum()
cases = {
    "region's rate per job": jobs
    * (region / jobs.groupby(level=0).sum()).reindex(jobs.index.get_level_values(0)).to_numpy(),
    "each area's rate per job": share(by_area, ["area"], jobs),
    "root of firms x jobs, if zones had firm counts": (firms * jobs) ** 0.5,
}
runs = [placed.place(d, d.area.to_numpy(), seed) for seed in range(1, 6)]
for _k, f in enumerate(runs[:1]):
    cases["firms placed in zones by jobs"] = (f.jobs**0.5).groupby([f.industry, f.zone_id]).sum()
cases["firms placed, mean of 5 draws"] = (
    sum((f.jobs**0.5).groupby([f.industry, f.zone_id]).sum().reindex(true.index, fill_value=0) for f in runs) / 5
)
r = {}
for name, t in cases.items():
    t = t.reindex(true.index, fill_value=0)
    t = t * (region / t.groupby(level=0).sum()).reindex(t.index.get_level_values(0)).to_numpy()
    e = t - true
    r[name] = {
        "zone-industry %": e.abs().sum() / true.sum() * 100,
        "zone %": e.groupby(level=1).sum().abs().sum() / true.sum() * 100,
    }
print(pd.DataFrame(r).T.round(1).to_string())
