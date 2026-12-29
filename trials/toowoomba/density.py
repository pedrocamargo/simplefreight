"""A full run with more rigid truck trips where few people live or work

python density.py prepare; python trial.py run gravity_density; python density.py compare

A copy of runs/gravity_goods whose rigid trucks make FACTOR times the manual's trips in the zones with at most 100
people and 100 jobs per km2 (`transfer.kinds`), scaled again to the same 34 counts. FACTOR was the best of those
tried in transfer.py on the same counts, so this is not an independent test.
"""

import sys

import compare
import numpy as np
import pandas as pd
import trial
import truck_types
import yaml
from generation import Rigid, scale
from transfer import kinds

FACTOR = 3
COPY = trial.HERE / "runs/gravity_density"


def prepare() -> None:
    model = Rigid()
    more = np.where(kinds(model.zones) == "low", FACTOR, 1)
    every = np.ones(len(model.count), bool)
    before, after = (scale(model, model.volumes(model.trips(ends)), every) for ends in (model.ends, model.ends * more))
    trial.copy_inputs(trial.HERE / "runs/gravity_goods", COPY)
    path = COPY / "demand_model/commercial.yml"
    parameters = yaml.safe_load(path.read_text(encoding="utf-8"))
    parameters["scale"]["mcv"] *= float(after / before)
    path.write_text(yaml.safe_dump(parameters, sort_keys=False), encoding="utf-8")
    pd.DataFrame({"zone_id": model.zones.index, "factor": more}).to_csv(COPY / "inputs/rigid_factor.csv", index=False)
    ends = "        self.ends = pd.DataFrame(ends, model.zone_ids, self.rates.columns)\n"
    factor = 'pd.read_csv(parameters_path.parent.parent / "inputs/rigid_factor.csv", index_col="zone_id").factor'
    trial.replace(COPY / "run/vehicles.py", ends, f'{ends}        self.ends["mcv"] *= {factor}\n')
    print(f"{(more > 1).sum()} of {len(more)} zones; scale of the rigid trucks {parameters['scale']['mcv']:.3f}")
    for name, ends in (("before", model.ends), ("now", model.ends * more)):
        print(f"share of the rigid trip ends there {name}: {ends[more > 1].sum() / ends.sum():.2f}")


def compare_runs(*runs: str) -> None:
    """The vehicles of the runs at the 34 sites; the range is of the change of the error over draws of the sites"""
    sites, first = truck_types.independent_sites(), {}
    draws = np.random.default_rng(0).integers(0, len(sites), (4000, len(sites)))
    counts = {"light": "observed light", "rigid": "rigid", "articulated": "articulated"}
    for run in runs or ("gravity_goods", "gravity_density"):
        day = sum(compare.flows(trial.HERE / "runs" / run).values())
        for kind, names in {"light": ["car", "light", "lcv"], **compare.TYPES}.items():
            model = truck_types.at_sites(sum(day[f"{n}_tot"] for n in names), sites)
            count = sites[counts[kind]].to_numpy(float)
            miss, r2 = (model - count) ** 2, np.corrcoef(model, count)[0, 1] ** 2
            change = np.sqrt(miss[draws].mean(1) / first.setdefault(kind, miss)[draws].mean(1)) - 1
            low, high = np.quantile(change, [0.05, 0.95])
            print(f"{run:16s} {kind:12s} model/count {model.sum() / count.sum():.2f} R2 {r2:.2f} "
                  f"RMSE {np.sqrt(miss.mean()):.0f} ({low:+.0%} to {high:+.0%})")  # fmt: skip


if __name__ == "__main__":
    {"prepare": prepare, "compare": compare_runs}[sys.argv[1]](*sys.argv[2:])
