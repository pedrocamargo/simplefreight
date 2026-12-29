import numpy as np
import pandas as pd
from prep import BANDS


def place(d, area, seed=1):
    """The area's firms, their sizes even within a band, take zones by the jobs still free, the largest firm first"""
    rng, out = np.random.default_rng(seed), []
    d = d.assign(area=area)
    for (i, _a), g in d.groupby(["industry", "area"]):
        z = g.groupby("zone_id").jobs.sum()
        free = z.to_numpy(float).copy()
        e = []
        for b, h in g.groupby("band"):  # what is published: how many, and in the region their jobs
            top = BANDS[np.searchsorted(BANDS, b) + 1] - 1 if b < 1000 else 2000
            e.append(rng.integers(b, top + 1, len(h)))
        e = np.sort(np.concatenate(e))[::-1].astype(float)
        e = np.maximum(1, e * z.sum() / e.sum())
        at = np.empty(len(e), int)
        for k, x in enumerate(e):
            room = np.where(free >= x, free, 0)
            if room.any():
                c = np.cumsum(room)
                at[k] = min(np.searchsorted(c, rng.random() * c[-1], "right"), len(c) - 1)
            else:
                at[k] = free.argmax()
            free[at[k]] -= x
        f = pd.DataFrame({"zone_id": z.index.to_numpy()[at], "jobs": e})
        empty = z.index.difference(f.zone_id)
        f = pd.concat([f, pd.DataFrame({"zone_id": empty, "jobs": 1.0})])
        f["jobs"] = np.maximum(1, (f.jobs * f.zone_id.map(z) / f.groupby("zone_id").jobs.transform("sum")).round())
        out.append(f.assign(industry=i))
    return pd.concat(out)
