"""The split of zone 284 against the model as it is, by assignment without feedback

In trials/toowoomba, with the model's notebooks on PYTHONPATH:

    python fix/prove.py prepare            # the other variants' copies, after zone_split.py on runs/fix
    python fix/prove.py assign before ...  # the trips of the model's saved run on each network
    python fix/prove.py report
    python fix/prove.py run                # the model on runs/fix, with feedback, from the road times of the saved run

`before` is the model's network, `split` the split of zone_split.py, `rural` the split with the highway correction of
roads.py and `feedback` the demand of the run with feedback on the split network. The other trips are those of the
saved run, those of zone 284 shared between its two parts as each kind is generated. What a connector on Carrington
Road would do, which the land does not support, is in cases.py.
"""

import sys

import numpy as np
import pandas as pd
import yaml
import zone_split
from evaluate import CLASSES, RUN, TRIALS, compare, demand, evaluate, sites_and_counts, trial

COPIES = {
    "before": TRIALS / "runs/fix_before",
    "split": RUN,
    "rural": TRIALS / "runs/fix_rural",
    "feedback": RUN,
}
GAP = 1e-4
FLOWS = TRIALS / "runs/fix/flows"
WARM = TRIALS / "runs/fix_warm"


def prepare() -> None:
    from aequilibrae.project.project import Project

    trial.copy_inputs(trial.MODEL, COPIES["before"])
    trial.copy_inputs(RUN, COPIES["rural"])
    with Project.open(COPIES["rural"]) as project:
        links = project.tables.links.data
        fast = links[["speed_ab", "speed_ba"]].min(axis=1) >= 90
        for link in links[fast & links.link_type.isin(["trunk", "primary"])].itertuples():
            project.tables.links.update(link.link_id, link_type="motorway", free_flow_time=link.free_flow_time / 0.85)


def shares() -> pd.Series:
    """The share of the trip ends of zone 284 that go to the estate, by class"""
    landuse = [pd.read_sql("SELECT * FROM zones", database(p), index_col="zone_id") for p in (trial.MODEL, RUN)]
    old, estate = landuse[0].loc[zone_split.ZONE], landuse[1].loc[zone_split.NEW]
    commercial = yaml.safe_load((RUN / "demand_model/commercial.yml").read_text(encoding="utf-8"))["trip_rates"]
    external = yaml.safe_load((RUN / "demand_model/external.yml").read_text(encoding="utf-8"))["zone_size"]

    def weighted(weights: dict) -> float:
        return sum(estate[c] * w for c, w in weights.items()) / sum(old[c] * w for c, w in weights.items())

    out = {name: weighted({c: rates[name] for c, rates in commercial.items()}) for name in ("lcv", "mcv", "hcv")}
    out["light"] = weighted(external["light"])
    out["external_rigid"] = out["external_articulated"] = weighted(external["heavy"])

    # residents' cars: the home ends of those who live there all go; the other ends go as the jobs
    results = trial.MODEL / "demand_results"
    trips = pd.read_parquet(results / f"trips_{trial.LAST}.parquet")
    home = pd.read_parquet(results / "households.parquet").set_index("household_id").home_zone_id
    cars = trips[trips["mode"] == "car_driver"]
    ends = pd.concat([cars.origin_id, cars.destination_id]) == zone_split.ZONE
    lives = pd.concat([cars.household_id, cars.household_id]).map(home) == zone_split.ZONE
    at_home = (ends & lives).sum() / ends.sum()
    jobs = [c for c in estate.index if c.startswith("emp_")]
    out["car"] = at_home * zone_split.HOMES_WEST + (1 - at_home) * estate[jobs].sum() / old[jobs].sum()
    return pd.Series(out)


def database(project):
    import sqlite3

    path = (project / "project_database.sqlite").as_posix()
    return sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)


def trips_of(name: str) -> tuple[np.ndarray, dict]:
    """The centroids of a variant, and its trips by period and class"""
    import openmatrix as omx

    source = RUN if name == "feedback" else trial.MODEL  # the demand of the run with feedback is already split
    base = demand(source)
    ids, by_class = base.pop("ids"), {}
    share = shares() if name in ("split", "rural") else None
    for period in base:
        with omx.open_file(str(source / f"matrices/demand_{period}_{trial.LAST}.omx")) as file:
            trips = {c: np.array(file[c]) for c in ("car", "light", "lcv", "mcv", "hcv", "heavy")}
        rigid = base[period]["rigid"] - trips["mcv"]
        trips["external_rigid"] = rigid
        trips["external_articulated"] = trips.pop("heavy") - rigid
        if share is not None:
            at, n = list(ids).index(zone_split.ZONE), list(ids).index(1001)  # the new zone comes before the stations
            for c, matrix in trips.items():
                wide = np.insert(np.insert(matrix, n, 0, axis=0), n, 0, axis=1)
                wide[n], wide[at] = share[c] * wide[at], (1 - share[c]) * wide[at]
                wide[:, n], wide[:, at] = share[c] * wide[:, at], (1 - share[c]) * wide[:, at]
                trips[c] = wide
        by_class[period] = trips
    if share is not None:
        ids = np.insert(ids, list(ids).index(1001), zone_split.NEW)
    return ids, by_class


def assign(*names: str) -> None:
    import ctypes

    kernel = ctypes.windll.kernel32
    kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x00004000)  # below normal
    from aequilibrae.project.project import Project
    from compare import SimpleNamespace
    from run.config import read_assignment
    from run.road import RoadNetwork

    FLOWS.mkdir(exist_ok=True)
    for name in names:
        settings = read_assignment(COPIES[name] / "demand_model/assignment.yml")
        settings["road"]["rgap"] = GAP
        classes = settings["vehicles"]["classes"]
        classes["external_rigid"] = classes["external_articulated"] = classes["heavy"]
        ids, trips = trips_of(name)
        with Project.open(COPIES[name]) as project:
            road = RoadNetwork(project, settings["road"], ids, classes)
            for period, matrices in trips.items():
                road.assign(SimpleNamespace(name=period), matrices)
                road.link_flows[period].to_parquet(FLOWS / f"{name}_{period}.parquet")
                gap = road.link_flows[period].attrs["report"]["convergence"]
                print(name, period, "iterations", len(gap["iteration"]), "gap", gap["rgap"][-1], flush=True)


def widen(array: np.ndarray, at: int, new: int, axis: int) -> np.ndarray:
    """The array with a copy of its row or column `at` before `new`"""
    return np.insert(array, new, np.take(array, at, axis=axis), axis=axis)


def warm_start() -> None:
    """The road skims and shadow prices of the saved run, those of the new zone as those of zone 284"""
    import openmatrix as omx

    (WARM / "matrices").mkdir(parents=True, exist_ok=True)
    (WARM / "demand_results").mkdir(exist_ok=True)
    for period in compare.PERIODS:
        name = f"matrices/skims_road_{period}_{trial.LAST}.omx"
        with omx.open_file(str(trial.MODEL / name)) as source, omx.open_file(str(WARM / name), "w") as copy:
            ids = np.array(list(source.mapping("main_index")), np.int64)
            at, new = list(ids).index(zone_split.ZONE), list(ids).index(1001)
            for core in source.list_matrices():
                copy[core] = widen(widen(np.array(source[core]), at, new, 0), at, new, 1)
            copy.create_mapping("main_index", np.insert(ids, new, zone_split.NEW))
    name = f"demand_results/shadow_prices_{trial.LAST}.npz"
    with np.load(trial.MODEL / name) as state:
        arrays = dict(state)
    at, new = list(arrays["zone_id"]).index(zone_split.ZONE), len(arrays["zone_id"])
    for key in ("work", "school"):
        arrays[key] = widen(arrays[key], at, new, 1)
    arrays["zone_id"] = np.append(arrays["zone_id"], zone_split.NEW)
    np.savez(WARM / name, **arrays)


def run() -> None:
    """The demand model on runs/fix, to the gap and stopping rules of its assignment.yml"""
    import ctypes
    import logging

    from aequilibrae.project.project import Project

    kernel = ctypes.windll.kernel32
    kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x00004000)  # below normal
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    warm_start()
    # the saved population, those of zone 284 living in the new zone (all of them: HOMES_WEST is 1), so that only the
    # split differs from the saved run; the synthesis of the split tables gives each zone the same households
    path = RUN / "demand_results/households.parquet"
    households = pd.read_parquet(path)
    households.loc[households.home_zone_id == zone_split.ZONE, "home_zone_id"] = zone_split.NEW
    households.to_parquet(path, index=False)
    (RUN / "demand_model/population.yml").unlink(missing_ok=True)
    with Project.open(RUN) as project:
        project.run["demand_model"](warm_start=WARM, threads=trial.THREADS)


def volumes(name: str, sites: pd.DataFrame) -> dict[str, np.ndarray]:
    day = sum(pd.read_parquet(file) for file in FLOWS.glob(f"{name}_*.parquet"))
    out = {}
    for kind, (classes, _) in CLASSES.items():
        total = sum(day[f"{c}_tot"] for c in classes)
        out[kind] = np.array([total.reindex(links).fillna(0).sum() for links in sites.links])
    return out


def report() -> None:
    sites = sites_and_counts()
    whole = [n for n in COPIES if len(list(FLOWS.glob(f"{n}_*.parquet"))) == len(compare.PERIODS)]
    found = {name: volumes(name, sites) for name in whole}
    print(shares().round(3).to_string(), "\n")
    print(pd.concat({name: evaluate(sites, v) for name, v in found.items()}).round(3).to_string(), "\n")
    per_site = pd.DataFrame(
        {(kind, name): v[kind] / sites[kind] for kind in CLASSES for name, v in found.items()}
    ).set_axis(sites.site)
    moved = pd.DataFrame(
        {(kind, name): np.abs(v[kind] - found["before"][kind]) for kind in CLASSES for name, v in found.items()}
    ).set_axis(sites.site)
    changed = moved.max(axis=1) > 20
    print("model / count at the sites that move by over 20 vehicles a day in any variant:")
    print(per_site[changed].round(2).to_string())
    for name, v in found.items():
        total = {kind: round(float(v[kind].sum() - found["before"][kind].sum())) for kind in CLASSES}
        print(name, "change of the vehicles at all sites", total)


if __name__ == "__main__":
    command, *names = sys.argv[1:]
    if command == "assign":
        assign(*names)
    else:
        {"prepare": prepare, "report": report, "run": run}[command]()
