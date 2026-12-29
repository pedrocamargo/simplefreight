"""Truck trip rates and zone effects found elsewhere, tried on Toowoomba's rigid trucks without reassignment

python transfer.py   # after generation.py paths and zones

Every set is scaled to the counts, so what it changes is where the trips are. Each count is judged by a scale fitted
without it. The rates of Detroit's 2017 survey (SEMCOG) and the zone effects of the Swiss model of light commercial
vehicles (ARE, 2024) state no licence: they stay in this trial.
"""

import numpy as np
import pandas as pd
from generation import Rigid, scale

DETROIT = {  # trip ends per job and day of single-unit trucks
    "jobs_agriculture": 0.431, "jobs_mining": 0.667, "jobs_construction": 0.503, "jobs_utilities_waste": 0.503,
    "jobs_manufacturing": 0.342, "jobs_wholesale": 0.547, "jobs_transport_warehousing": 0.810, "emp_retail": 0.509,
    "emp_service": 0.24, "emp_office": 0.35, "emp_other": 0.35,
}  # fmt: skip
CHICAGO = {  # from Chicago's counts of medium trucks, on paths that avoid small roads (trials/chicago/rates.py)
    "jobs_agriculture": 0.32, "jobs_mining": 4.68, "jobs_construction": 0.115, "jobs_utilities_waste": 0.115,
    "jobs_wholesale": 0.030, "jobs_transport_warehousing": 0.055,
}  # fmt: skip
CHICAGO_TOLLS = {  # the same on paths with a quarter of the toll, where trucks fit the counts better
    "jobs_agriculture": 1.309, "jobs_mining": 3.916, "jobs_construction": 0.124, "jobs_utilities_waste": 0.124,
    "jobs_wholesale": 0.028, "jobs_transport_warehousing": 0.114,
}  # fmt: skip
SWISS = {"low": 1.71, "homes": 0.73, "between": 0.68, "jobs": 0.0}


def kinds(zones: pd.DataFrame) -> pd.Series:
    """By people and jobs per km2, with the bounds of the Swiss model"""
    people, jobs = zones.persons / zones.area_km2, zones.filter(like="emp_").sum(axis=1) / zones.area_km2
    of = np.select(
        [(people <= 100) & (jobs <= 100), people >= 2 * jobs, jobs <= 3000], ["low", "homes", "between"], "jobs"
    )
    return pd.Series(of, zones.index)


def main() -> None:
    model = Rigid()
    zones, kind, every = model.zones, kinds(model.zones), np.eye(len(model.count), dtype=bool)
    today = model.ends
    goods = zones[["jobs_manufacturing", "jobs_wholesale", "jobs_transport_warehousing"]].sum(axis=1).to_numpy(float)
    sets = {
        "manual, as today": today,
        "Detroit": sum(zones[c] * rate for c, rate in DETROIT.items()).to_numpy(float),
        "Chicago's counts": sum(zones[c] * rate for c, rate in CHICAGO.items()).to_numpy(float),
        "Chicago's counts, lower tolls": sum(zones[c] * rate for c, rate in CHICAGO_TOLLS.items()).to_numpy(float),
        "goods jobs only": goods,
        "manual x zone effect": today * np.exp(kind.map(SWISS).to_numpy()),
        "manual x half the effect": today * np.exp(kind.map(SWISS).to_numpy() / 2),
        "manual x 3 where few live or work": today * np.where(kind == "low", 3, 1),
        "manual x half where jobs are dense": today * np.where(kind == "jobs", 0.5, 1),
        "manual x both": today * np.select([kind == "low", kind == "jobs"], [3, 0.5], 1),
        "manual without homes": today - zones.households.to_numpy(float) * model.rates.households,
    }
    goal, rows, first = model.count - model.other, [], None
    draws = np.random.default_rng(0).integers(0, len(goal), (4000, len(goal)))
    shown = {name: list(model.sites.site).index(site) for name, site in
             {"James": 30071, "Tor": 30074, "Carrington": 32014, "Taylor": 32078, "Troys": 32074}.items()}  # fmt: skip
    for name, ends in sets.items():
        volumes = model.volumes(model.trips(ends))
        miss = np.array([(volumes * scale(model, volumes, ~out) - goal)[out][0] for out in every]) ** 2
        first = miss if first is None else first
        change = np.sqrt(miss[draws].mean(1) / first[draws].mean(1)) - 1
        ratio = (volumes * scale(model, volumes, every[0] | True) + model.other) / model.count
        rows.append(
            {"rates": name, "left out": np.sqrt(miss.mean()), "low": np.quantile(change, 0.05),
             "high": np.quantile(change, 0.95), "R2": np.corrcoef(ratio * model.count, model.count)[0, 1] ** 2}
            | {place: ratio[k] for place, k in shown.items()}
        )  # fmt: skip
    print(pd.DataFrame(rows).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
