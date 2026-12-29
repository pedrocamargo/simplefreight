"""How near a set of firms (zone_id, industry, jobs) is to the truth"""

import numpy as np
from prep import BANDS, published


def score(name, firms, d, trips=None):
    key = ["industry", "zone_id"]
    if firms is not None:
        firms = firms.assign(
            band=BANDS[np.searchsorted(BANDS, np.maximum(firms.jobs, 1), "right") - 1], t=firms.jobs**0.5
        )
        a, b = (x.groupby([*key, "band"]).size() for x in (firms, d))
        wrong = a.sub(b, fill_value=0).abs().sum() / 2 / len(d) * 100
        trips, jobs = firms.groupby(key).t.sum(), firms.jobs.sum()
        big = (firms.jobs >= 100).sum()
        region = (
            firms.groupby(["industry", "band"])
            .size()
            .sub(d.groupby(["industry", "band"]).size(), fill_value=0)
            .abs()
            .sum()
            / 2
            / len(d)
            * 100
        )
        n = len(firms)
    else:
        wrong = jobs = big = region = n = np.nan
    true = (d.jobs**0.5).groupby([d.industry, d.zone_id]).sum()
    e = trips.sub(true, fill_value=0)
    zone = e.groupby(level="zone_id").sum()
    out = {
        "case": name,
        "firms": n,
        "jobs": jobs,
        "100+ jobs": big,
        "in wrong band %": wrong,
        "same, region %": region,
        "trips total": trips.sum() / true.sum(),
        "trips error, zone-industry %": e.abs().sum() / true.sum() * 100,
        "zone %": zone.abs().sum() / true.sum() * 100,
    }
    return out


def simple(d):
    """What needs no firms at all: rates from the region's totals, by industry"""
    z, _ = published(d)
    true = (d.jobs**0.5).groupby(d.industry).sum()
    i = z.index.get_level_values("industry")
    rows = []
    for name, x in {
        "a rate per job": z.jobs,
        "a rate per firm": z.firms,
        "root of firms x jobs": (z.firms * z.jobs) ** 0.5,
    }.items():
        rate = true / x.groupby(level="industry").sum()
        rows.append(score(name, None, d, x * rate.reindex(i).to_numpy()))
    return rows
