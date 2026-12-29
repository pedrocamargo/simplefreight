"""Vehicles of the runs of toowoomba_07 against the 34 count sites that set no input

python check.py split                 # the external trucks of runs/control by type, by assigning its trips again
python check.py scale RUN             # the factors on the trucks inside the study area that match the counts
python check.py compare RUN [RUN...]  # against runs/control
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "toowoomba"))
import compare  # noqa: E402
import numpy as np  # noqa: E402
import openmatrix as omx  # noqa: E402
import pandas as pd  # noqa: E402
import truck_types  # noqa: E402

CONTROL = HERE / "runs/control"
KINDS = {"cars and vans": ["car", "light", "lcv"], **compare.TYPES}
COUNTS = {"cars and vans": "observed light", "rigid": "rigid", "articulated": "articulated"}
ROADS = {
    32014: "Carrington Rd",
    32078: "Taylor St",
    38585: "James St",
    30071: "Tor St",
    32044: "",
    32020: "",
    32634: "",
}


def split() -> None:
    """As truck_types.assign, on the network of the control run and to its gap"""
    from aequilibrae.project.project import Project

    sys.path.insert(0, str(CONTROL))
    from run.config import read_assignment
    from run.road import RoadNetwork

    shares, volumes = truck_types.rigid_shares(), {}
    settings = read_assignment(CONTROL / "demand_model/assignment.yml")
    settings["road"]["rgap"] = 1e-4
    classes = settings["vehicles"]["classes"]
    del classes["heavy"]
    classes |= {"external_rigid": classes["mcv"], "external_articulated": classes["hcv"]}
    with Project.open(CONTROL) as project:
        for period in compare.PERIODS:
            file = CONTROL / f"matrices/demand_{period}_{compare.last_iteration(CONTROL)}.omx"
            with omx.open_file(str(file)) as matrices:
                ids = np.array(list(matrices.mapping("main_index")))
                demand = {c: np.array(matrices[c]) for c in ("car", "light", "lcv", "mcv", "hcv", "heavy")}
            share = pd.Series(ids).map(shares).to_numpy()
            rigid = np.nanmean(np.stack(np.broadcast_arrays(share[:, None], share[None])), axis=0)
            heavy = demand.pop("heavy")
            demand["external_rigid"] = heavy * np.nan_to_num(rigid)
            demand["external_articulated"] = heavy - demand["external_rigid"]
            road = RoadNetwork(project, settings["road"], ids, classes)
            road.assign(SimpleNamespace(name=period), demand)
            volumes[period] = road.link_flows[period]
    sum(volumes.values()).to_parquet(HERE / "runs/control_by_type.parquet")


def day(run: Path) -> pd.DataFrame:
    return (
        pd.read_parquet(HERE / "runs/control_by_type.parquet") if run == CONTROL else sum(compare.flows(run).values())
    )


def scale(name: str) -> None:
    sites, volumes = truck_types.independent_sites(), day(HERE / "runs" / name)
    for kind, (inside, outside) in compare.TYPES.items():
        a, b = (truck_types.at_sites(volumes[f"{c}_tot"], sites).sum() for c in (inside, outside))
        print(f"{kind}: counted {sites[kind].sum():.0f}, inside {a:.0f}, outside {b:.0f}, "
              f"factor on {inside} {(sites[kind].sum() - b) / a:.4f}")  # fmt: skip


def compare_runs(*names: str) -> None:
    sites = truck_types.independent_sites()
    draws = np.random.default_rng(0).integers(0, len(sites), (4000, len(sites)))
    first, table = {}, {}
    for name in ("control", *names):
        volumes = day(HERE / "runs" / name)
        for kind, classes in KINDS.items():
            model = truck_types.at_sites(sum(volumes[f"{c}_tot"] for c in classes), sites)
            count = sites[COUNTS[kind]].to_numpy(float)
            table[kind, name] = model / count
            miss = (model - count) ** 2
            change = np.sqrt(miss[draws].mean(1) / first.setdefault(kind, miss)[draws].mean(1)) - 1
            low, high = np.quantile(change, [0.05, 0.95])
            r2 = np.corrcoef(model, count)[0, 1] ** 2
            print(f"{name:10s} {kind:13s} model/count {model.sum() / count.sum():.2f} R2 {r2:.2f} "
                  f"RMSE {np.sqrt(miss.mean()):.0f} ({low:+.0%} to {high:+.0%})")  # fmt: skip
    print(
        pd.DataFrame(table, sites.site)
        .join(sites.set_index("site")["rigid"].rename(("counted", "rigid")))
        .round(2)
        .to_string()
    )
    for name in ("control", *names):
        flows = compare.flows(HERE / "runs" / name)["midday"]
        print(
            name,
            "minutes on link 11850 at midday",
            flows.loc[11850, ["Congested_Time_AB", "Congested_Time_BA"]].round(2).tolist(),
        )
        print(
            json.dumps(pd.read_csv(HERE / "runs" / name / "demand_results/convergence.csv").iloc[-1].round(5).to_dict())
        )


if __name__ == "__main__":
    {"split": split, "scale": scale, "compare": compare_runs}[sys.argv[1]](*sys.argv[2:])
