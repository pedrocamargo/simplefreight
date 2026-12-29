"""The truth, and what a statistics office would publish of it. python prep.py abc|region"""

import sys

import numpy as np
import pandas as pd

AREA = {"abc": [354780, 354870, 354880, 351380, 352940, 354330, 354410]}
BANDS = np.array([1, 5, 10, 20, 50, 100, 250, 500, 1000])  # those of the US, 1 to 4 first
NAF = [
    (5, 9, "manufacturing"),
    (10, 33, "manufacturing"),
    (35, 39, "utilities_waste"),
    (41, 43, "construction"),
    (45, 46, "wholesale"),
    (47, 47, "retail"),
    (49, 53, "transport"),
    (55, 56, "food_lodging"),
    (58, 82, "office"),
    (84, 88, "public_health"),
    (90, 99, "other"),
]


def lyon():
    """France's Sirene: the employers of the Rhone department, with the middles of its bands as jobs"""
    d = pd.read_parquet(
        "D:/OL/AequilibraE/Models/Lyon/data/processed/landuse/establishments.parquet",
        columns=["commune", "iris", "naf", "band", "jobs"],
    )
    d = d[d.commune.str.startswith("69") & ~d.band.isin(["NN", "00"]) & d.iris.notna() & d.naf.notna()]
    two = d.naf.str[:2].astype(int)
    d["industry"] = np.select([two.between(a, b) for a, b, _ in NAF], [n for *_, n in NAF], "")
    d = d[d.industry != ""].assign(jobs=lambda x: np.ceil(x.jobs).astype(int))
    d["zone_id"] = pd.factorize(d.iris, sort=True)[0] + 1
    d["area_id"] = d.commune.astype(int)
    d = d[["zone_id", "area_id", "industry", "jobs"]].reset_index(drop=True)
    d["band"] = BANDS[np.searchsorted(BANDS, d.jobs, "right") - 1]
    return d


def truth(area):
    if area == "lyon":
        return lyon()
    d = pd.read_parquet("D:/OL/src/simplefreight/trials/sao_paulo/work/establishments.parquet")
    d = d[d.municipality.isin(AREA[area])] if area in AREA else d
    d = d[["zone_id", "industry", "jobs"]].reset_index(drop=True)
    d["band"] = BANDS[np.searchsorted(BANDS, d.jobs, "right") - 1]
    return d


def published(d):
    zones = d.groupby(["industry", "zone_id"]).jobs.agg(["size", "sum"]).set_axis(["firms", "jobs"], axis=1)
    bands = d.groupby(["industry", "band"]).jobs.agg(["size", "sum"]).set_axis(["firms", "jobs"], axis=1)
    return zones, bands


if __name__ == "__main__":
    d = truth(sys.argv[1])
    z, b = published(d)
    print(len(d), "firms", d.jobs.sum(), "jobs", d.zone_id.nunique(), "zones", len(z), "zone-industries")
    print((d.jobs**0.5).groupby(d.industry).sum().round().to_dict())
    print("firms per zone-industry", z.firms.describe().round(1).to_dict())
