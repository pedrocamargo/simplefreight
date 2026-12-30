"""The prototype: for each zone, the sizes nearest to the region's that give it its firms and its jobs"""

import sys
import time

import numpy as np
import pandas as pd
from prep import BANDS, published, truth
from score import score, simple


def solve(n, E, sizes, prior, band, target):
    """Shares by zone and size: prior x a factor by band x exp(theta of the zone x size), in logs"""
    logs, m, x = np.log(prior), np.zeros(len(target)), sizes / sizes.max()
    mean, theta, low, high = np.clip(E / n / sizes.max(), x[0] + 1e-9, 1 - 1e-9), np.zeros(len(n)), None, None

    def shares(theta):
        y = logs + m[band] + theta[:, None] * x
        y -= y.max(axis=1, keepdims=True)
        p = np.exp(y)
        return p / p.sum(axis=1, keepdims=True)

    for step in range(20):
        if step == 0:
            low, high = np.full(len(n), -4000.0), np.full(len(n), 4000.0)
            for _ in range(30):
                theta = (low + high) / 2
                above = shares(theta) @ x > mean
                low, high = np.where(above, low, theta), np.where(above, theta, high)
        for _ in range(2):  # Newton from the last step's
            p = shares(theta)
            first = p @ x
            var = np.maximum(p @ x**2 - first**2, 1e-12)
            theta = np.clip(theta + np.clip((mean - first) / var, -50, 50), -4000, 4000)
        p = shares(theta)
        got = np.bincount(band, n @ p, len(target))
        m += np.log(np.maximum(target, 1e-9) / np.maximum(got, 1e-9))
    return p


def synthesise(zones, bands, seed=1):
    out = []
    for k, (industry, z) in enumerate(zones.groupby(level="industry")):
        b = bands.loc[industry]
        upper = dict(zip(BANDS, np.append(BANDS[1:], 0), strict=False))
        s, w, j = [], [], []
        for i, (lo, row) in enumerate(b.iterrows()):  # up to 40 sizes a band, tilted to its mean
            top = upper[lo] - 1 if upper[lo] else max(int(z.jobs.max()), lo)
            g = np.unique(np.linspace(lo, top, 40).round())
            mean = row.jobs / row.firms
            q = np.ones(len(g))
            if len(g) > 1:
                lo_t, hi_t = -60.0, 60.0
                for _ in range(50):
                    t = (lo_t + hi_t) / 2
                    e = t * (g - lo) / (top - lo)
                    q = np.exp(e - e.max())
                    q /= q.sum()
                    lo_t, hi_t = (lo_t, t) if q @ g > mean else (t, hi_t)
            s.append(g)
            w.append(np.maximum(q / q.sum(), 1e-12) * row.firms)
            j.append(np.full(len(g), i))
        sizes, prior, band = map(np.concatenate, (s, w, j))
        n, E = z.firms.to_numpy(), z.jobs.to_numpy()
        p = solve(n, E, sizes, prior, band, b.firms.to_numpy(float))
        for zone, count, jobs, share in zip(z.index.get_level_values("zone_id"), n, E, p, strict=False):
            u = np.random.default_rng([seed, k, zone]).random()
            at = (np.arange(count) + u) / count  # evenly spaced draws
            e = sizes[np.minimum(np.searchsorted(np.cumsum(share), at), len(sizes) - 1)]
            more = e - 1.0  # jobs beyond the first
            more = more * (jobs - count) / more.sum() if more.sum() else np.full(count, (jobs - count) / count)
            c = np.floor(np.cumsum(more) + 1e-6)
            e = 1 + np.diff(c, prepend=0)
            out.append((zone, industry, e))
    r = pd.DataFrame(
        {
            "zone_id": np.repeat([o[0] for o in out], [len(o[2]) for o in out]),
            "industry": np.repeat([o[1] for o in out], [len(o[2]) for o in out]),
        }
    )
    return r.assign(jobs=np.concatenate([o[2] for o in out]))


if __name__ == "__main__":
    for area in sys.argv[1:]:
        d = truth(area)
        zones, bands = published(d)
        t = time.time()
        f = synthesise(zones, bands)
        t = time.time() - t
        met = (f.groupby(["industry", "zone_id"]).jobs.sum() == zones.jobs).all()
        print(
            f"{area}: {len(d)} firms, {d.jobs.sum()} jobs, {d.zone_id.nunique()} zones, {(d.jobs >= 100).sum()} large"
        )
        print(f"{t:.1f} s; every zone's jobs met: {met}")
        print(pd.DataFrame([*simple(d), score("direct", f, d)]).set_index("case").round(2).to_string())
