"""simpletour's synthesizer, unmodified: a firm is a household, a job is a person. One run for each industry"""

import sys
import time
import warnings

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("\\", 1)[0].rsplit("/", 1)[0])
from prep import BANDS, published, truth
from score import score, simple
from simpletour.synthesis import synthesise_population

d = truth(sys.argv[1])
zones, bands = published(d)
rows = simple(d)
start = time.time()
ages = pd.MultiIndex.from_product([[18, 40], [0, 1]])  # made up, as every person must have an age and a sex
none = pd.DataFrame({1: [0.0] * 4}, index=ages)


def run(sizes_of):
    out, failed = [], {}
    for industry, z in zones.groupby(level="industry"):
        z = z.droplevel("industry").set_axis(["households", "persons"], axis=1)
        sizes = sizes_of(industry)
        table = pd.Series(
            sizes.to_numpy(),
            index=pd.MultiIndex.from_tuples([("lone" if s == 1 else "other", int(s)) for s in sizes.index]),
        )
        try:
            p = synthesise_population(
                z,
                households=table,
                age_sex=pd.Series(1.0, index=ages),
                worker=none,
                student=none,
                industry=pd.Series({1: 1.0}),
                cars=pd.Series({0: 1.0}),
                income=pd.Series({1: 1.0, 2: 1.0}),
                seed=1,
            )
        except Exception as e:
            failed[industry] = f"{type(e).__name__}: {str(e)[:90]}"
            continue
        n = p.persons.groupby("household_id").size()
        out.append(
            pd.DataFrame(
                {"zone_id": p.households.home_zone_id, "industry": industry, "jobs": p.households.household_id.map(n)}
            )
        )
    return pd.concat(out) if out else None, failed


def spread(top):  # band counts as whole sizes 1, 2, ... top or more, even within a band
    def of(industry):
        b = bands.loc[industry].firms.reindex(BANDS, fill_value=0)
        upper = np.append(BANDS[1:], 2000)
        s = pd.Series(0.0, index=range(1, 2000))
        for lo, hi, n in zip(BANDS, upper, b, strict=False):
            s[lo : hi - 1] = n / (hi - lo)
        return pd.concat([s[: top - 1], pd.Series({top: s[top:].sum()})])

    return of


def means(industry):  # one size a band, its mean
    b = bands.loc[industry]
    return pd.Series(b.firms.to_numpy(), index=np.round(b.jobs / b.firms).astype(int))


for name, f in {
    "simpletour, sizes 1 to 8 or more": spread(8),
    "simpletour, sizes 1 to 100 or more": spread(100),
    "simpletour, sizes 1 to 140 or more": spread(140),
    "simpletour, sizes 1 to 160 or more": spread(160),
}.items():
    t = time.time()
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        firms, failed = run(f)
    print(
        name,
        round(time.time() - t, 1),
        "s; failed:",
        failed,
        "; warnings:",
        sorted({str(x.message)[:60] for x in w}),
        flush=True,
    )
    if firms is not None and not failed:
        rows.append(score(name, firms, d))
    if name.endswith("1 to 100 or more"):
        firms.reset_index(drop=True).to_parquet(f"work/st_firms_{sys.argv[1]}.parquet")
r = pd.DataFrame(rows).set_index("case")
print(r.round(2).to_string())
