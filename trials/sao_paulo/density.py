"""Do São Paulo's trucks also make more trips a job where few people live or work?

python density.py load PERIOD    # once for each period, then:
python density.py compare

The gravity trips of the model, balanced again to trip ends that are more or fewer by zone and add up to the same: times
the zone effects of the Swiss model of light commercial vehicles (ARE, 2024; no stated licence, so for this trial only),
or 2, 3 or 5 times where at most 100 people and 100 jobs are on a km2; or half of them where over 3,000 jobs are and
fewer than two people a job; or 3 times and half (`both`). On paths that avoid small roads (`check.py`,
avoid=1), which fit the counts better.
"""

import sqlite3
import sys
from contextlib import closing

import check
import numpy as np
import pandas as pd

SWISS = {"low": 1.71, "homes": 0.73, "between": 0.68, "jobs": 0.0}
SETS = ("manual", "density", "low_2", "low_3", "low_5", "dense_half", "both")
of_model = check.demand


def factors() -> pd.DataFrame:
    """Times the trip ends of the model, by zone"""
    with closing(sqlite3.connect(check.PROJECT / "project_database.sqlite")) as database:
        zones = pd.read_sql(
            "SELECT zone_id, population, households, density, job_density FROM zones", database, index_col="zone_id"
        )
    people = (zones.density * zones.population / zones.households).fillna(0)  # `density` is of households
    jobs = zones.job_density
    kind = np.select([(people <= 100) & (jobs <= 100), people >= 2 * jobs, jobs <= 3000], list(SWISS)[:3], "jobs")
    sets = {"manual": 1.0, "density": np.exp(pd.Series(kind, zones.index).map(SWISS))}
    sets |= {f"low_{n}": np.where(kind == "low", n, 1.0) for n in (2, 3, 5)}
    sets["dense_half"] = np.where(kind == "jobs", 0.5, 1.0)
    return pd.DataFrame(sets | {"both": sets["low_3"] * sets["dense_half"]}, zones.index)


def demand(period: str, name: str, ids: np.ndarray) -> dict[str, np.ndarray]:
    model = of_model(period, name, ids)
    trips, out = model["gravity"], {"external": model["external"]}
    ends = trips.sum(1), trips.sum(0)
    for part, factor in factors().reindex(ids).fillna(1.0).items():
        rows, columns = (total * factor.to_numpy() for total in ends)
        rows, columns = (total * trips.sum() / total.sum() for total in (rows, columns))
        to = np.ones(len(ids))
        for _ in range(100):
            of = np.divide(rows, trips @ to, out=np.zeros(len(ids)), where=rows > 0)
            last, to = to, np.divide(columns, of @ trips, out=np.zeros(len(ids)), where=columns > 0)
            if np.abs(to - last).max() < 1e-4:
                break
        out[part] = of[:, None] * trips * to
        miss = np.abs(out[part].sum(1) - rows).max()
        print(f"{period} {name} {part}: {out[part].sum():.0f} trips, worst row {miss:.2f}", flush=True)
    return out


if __name__ == "__main__":
    check.PARTS, check.demand, check.volume_files = ("external", *SETS), demand, lambda way, strength: "density"
    if sys.argv[1] == "load":
        check.load(sys.argv[2:], "avoid", 1.0)
    else:
        check.local("density")
