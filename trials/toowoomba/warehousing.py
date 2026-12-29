"""Are the trucks missing on Carrington Road a matter of generation?

python warehousing.py test    # after generation.py paths
python warehousing.py prepare; python trial.py run gravity_goods
python trial.py run tours_goods; python compare.py goods

`prepare` copies the runs of truck_types.py and sends their articulated trucks from outside the city to goods jobs.
`test` tries three changes to where trucks go, without reassignment, against the 34 counts of rigid and articulated
trucks:

- outside: what draws the trucks from outside the city. The model has the jobs and households by the rates of the Quick
  Response Freight Manual; `no homes` leaves the households out and `goods jobs` takes only manufacturing, transport,
  warehousing and wholesale;
- moved: the share of the industrial jobs of the three zones by Carrington Road that goes to the two zones west of them
  in the same census area, whose total is all that the census gives. No data says how many are there;
- homes: the trips of trucks inside the city that households make, as a share of today's.
"""

import itertools
import sys

import compare
import numpy as np
import openmatrix as omx
import pandas as pd
import trial
import yaml
from generation import PATHS, Rigid

BY_ROAD, WEST = [283, 284, 290], [281, 282]
GOODS = ["jobs_manufacturing", "jobs_transport_warehousing", "jobs_wholesale"]
OUTSIDE, MOVED, HOMES = ("today", "no homes", "goods jobs"), (0, 0.25, 0.5), (1, 0.5, 0)
SHOWN = [32014, 32078, 32074, 38585, 38586, 30075, 30074, 37608, 30071, 32661, 30034]


def prepare() -> None:
    for name in ("gravity", "tours"):
        source, copy = trial.HERE / f"runs/{name}_types", trial.HERE / f"runs/{name}_goods"
        trial.copy_inputs(source, copy)
        if (source / "freight").exists():
            trial.shutil.copytree(source / "freight", copy / "freight")
        path = copy / "demand_model/external.yml"
        settings = yaml.safe_load(path.read_text(encoding="utf-8"))
        settings["zone_size"]["external_articulated"] = {"jobs_manufacturing_transport_wholesale": 1.0}
        path.write_text(yaml.safe_dump(settings, sort_keys=False), encoding="utf-8")


def test() -> None:
    model, run = Rigid(), trial.HERE / "runs/gravity_types"
    zones, sites, n = model.zones, model.sites, len(model.zones)
    counts = {"rigid": sites.rigid.to_numpy(float), "articulated": sites.articulated.to_numpy(float)}
    rates = pd.DataFrame(yaml.safe_load((run / "demand_model/commercial.yml").read_text())["trip_rates"]).T
    sizes = yaml.safe_load((run / "demand_model/external.yml").read_text())["zone_size"]["external_rigid"]
    beta = yaml.safe_load((run / "demand_model/commercial.yml").read_text())["beta"]
    outside = {kind: 0 for kind in counts}
    with np.load(PATHS) as passes:
        weight = {p: 0 for p in compare.PERIODS}
        for period in compare.PERIODS:
            with omx.open_file(str(run / f"matrices/demand_{period}_{compare.last_iteration(run)}.omx")) as file:
                for kind in counts:
                    trips = np.array(file[f"external_{kind}"])
                    outside[kind] = outside[kind] + trips
                    weight[period] += trips.sum()
        paths = sum(passes[p] * (weight[p] / sum(weight.values())) for p in weight)

    def land_use(moved: float) -> pd.DataFrame:
        table = zones.copy()
        industry = [c for c in zones if c.startswith("jobs_") and c != "jobs_agriculture"] + ["emp_industrial"]
        table[industry] = table[industry].astype(float)
        gone = table.loc[BY_ROAD, industry] * moved
        table.loc[BY_ROAD, industry] -= gone
        table.loc[WEST, industry] += gone.sum().to_numpy() / len(WEST)
        return table

    def size(table: pd.DataFrame, draw: str) -> np.ndarray:
        if draw == "goods jobs":
            return table[GOODS].sum(axis=1).to_numpy()
        return sum(table[c] * r for c, r in sizes.items() if draw == "today" or c != "households").to_numpy()

    today, volumes = size(zones, "today"), {}
    for draw, moved, homes in itertools.product(OUTSIDE, MOVED, HOMES):
        table = land_use(moved)
        ratio = size(table, draw) / today
        for kind, name in (("rigid", "mcv"), ("articulated", "hcv")):
            trips = outside[kind].copy()  # each station keeps its trips
            entering, leaving = trips[n:, :n].copy(), trips[:n, n:].copy()
            into, out = entering * ratio, leaving * ratio[:, None]
            trips[n:, :n] = into * (entering.sum(1) / np.maximum(into.sum(1), 1e-9))[:, None]
            trips[:n, n:] = out * (leaving.sum(0) / np.maximum(out.sum(0), 1e-9))
            each = rates[name].copy()
            each["households"] *= homes
            inside = model.trips(table[each.index].to_numpy(float) @ each.to_numpy(float), beta[name])
            volumes[draw, moved, homes, kind] = (paths * trips).sum((1, 2)), model.volumes(inside)

    def predicted(way: tuple, kind: str, use: np.ndarray) -> np.ndarray:
        """With the trips inside the city scaled to the counts in `use`"""
        other, inside = volumes[*way, kind]
        return other + inside * max(0, (counts[kind] - other)[use].sum() / inside[use].sum())

    def error(way: tuple, use: np.ndarray) -> float:
        """Of both kinds, each over that of today's model"""
        return sum(np.sqrt(((predicted(way, k, use) - counts[k])[use] ** 2).mean()) / start[k] for k in counts)

    ways, every = list(itertools.product(OUTSIDE, MOVED, HOMES)), np.ones(len(sites), bool)
    first = ways[0]
    start = {k: np.sqrt(((predicted(first, k, every) - counts[k]) ** 2).mean()) for k in counts}
    rows = []
    for way in ways:
        row = dict(zip(("outside", "moved", "homes"), way, strict=True))
        for kind, count in counts.items():
            got = predicted(way, kind, every)
            row |= {
                f"{kind[:5]} RMSE": np.sqrt(((got - count) ** 2).mean()),
                f"{kind[:5]} R2": np.corrcoef(got, count)[0, 1] ** 2,
            }
        at = predicted(way, "rigid", every) / counts["rigid"]
        rows.append(row | {str(s): at[list(sites.site).index(s)] for s in SHOWN} | {"both": error(way, every)})
    print(pd.DataFrame(rows).sort_values("both").round(2).to_string(index=False))

    left, chosen = {(k, w): np.zeros(len(sites)) for k in counts for w in ("today", "chosen")}, []
    for kind, count in counts.items():
        for i in range(len(sites)):  # the way chosen for the kind without the site, tried on it
            use = every.copy()
            use[i] = False
            best = min(ways, key=lambda way: ((predicted(way, kind, use) - count)[use] ** 2).mean())
            chosen.append((kind, *best))
            left[kind, "today"][i] = (predicted(first, kind, use) - count)[i]
            left[kind, "chosen"][i] = (predicted(best, kind, use) - count)[i]
    print("chosen:", pd.Series(chosen).value_counts().to_dict())
    draws = np.random.default_rng(0).integers(0, len(sites), (4000, len(sites)))
    for kind in counts:
        a, b = left[kind, "today"] ** 2, left[kind, "chosen"] ** 2
        change = np.sqrt(b[draws].mean(1) / a[draws].mean(1)) - 1
        print(
            f"{kind}: RMSE at sites left out {np.sqrt(a.mean()):.0f} today, {np.sqrt(b.mean()):.0f} chosen,"
            f" change {np.quantile(change, 0.025):+.0%} to {np.quantile(change, 0.975):+.0%}"
        )


if __name__ == "__main__":
    {"prepare": prepare, "test": test}[sys.argv[1]]()
