"""Do trucks avoid small roads, or single corridors, in Toowoomba?

python corridors.py paths WAY [WAY ...]; python corridors.py test

`paths` keeps, for a kind of route cost, which pairs of zones pass each of the 34 count sites, on the congested times of
runs/gravity_types. `test` puts the trucks of that run on them, those inside the city scaled to the counts, and compares
the errors. A site is always judged by a scale fitted without it. A corridor's own counts always gain when its trucks
are pushed off, so the counts away from it are what tells.

- small_N: N minutes more per km on residential, tertiary and similar roads, half on secondary, a quarter on primary.
- james_N, tor_N: N minutes more per km on that street alone, for a corridor that trucks avoid for reasons of its own.
"""

import dataclasses
import sys
from pathlib import Path

import compare
import numpy as np
import openmatrix as omx
import pandas as pd
import trial
import truck_types

HERE, RUN = Path(__file__).parent, trial.HERE / "runs/gravity_types"
KEPT = trial.HERE / "runs/corridors"
SMALL = dict.fromkeys(("motorway", "trunk", "centroid_connector"), 0.0) | {"primary": 0.25, "secondary": 0.5}
STREETS = {"james": ["James Street"], "tor": ["Tor Street"], "both": ["James Street", "Tor Street"]}
KINDS = {"rigid": ("external_rigid", "mcv"), "articulated": ("external_articulated", "hcv")}


def matrices(period: str) -> dict[str, np.ndarray]:
    with omx.open_file(str(RUN / f"matrices/demand_{period}_{compare.last_iteration(RUN)}.omx")) as file:
        return {name: np.array(file[name], np.float64) for names in KINDS.values() for name in names}


def paths(way: str) -> None:
    from aequilibrae.project.project import Project

    sys.path.insert(0, str(RUN))
    from run.config import read_assignment
    from run.road import RoadNetwork

    kind, _, strength = way.partition("_")
    sites, flows = truck_types.independent_sites(), compare.flows(RUN)
    settings = read_assignment(RUN / "demand_model/assignment.yml")
    ids, volumes = np.asarray(trial.gravity("midday").index, np.int64), {}
    with Project.open(RUN) as project:
        road = RoadNetwork(project, settings["road"], ids, settings["vehicles"]["classes"])
        links, (_, toll, value_of_time) = road.network.links, road.classes["mcv"]
        with compare.read_and_close(RUN / "project_database.sqlite") as database:
            about = pd.read_sql("SELECT link_id, name, link_type FROM links", database, index_col="link_id")
        names, types = links.link_id.map(about.name), links.link_id.map(about.link_type)
        km = links.distance / 1000
        if kind == "small":
            extra = types.map(SMALL).fillna(1.0) * km * float(strength)
        else:
            extra = names.isin(STREETS.get(kind, [])) * km * float(strength or 0)
        at_site = {f"s{k}": links.link_id.isin(site).astype(float) for k, site in enumerate(sites.links)}
        for period in compare.PERIODS:
            cost = {
                f"cost_{side.lower()}": links.link_id.map(flows[period][f"Congested_Time_{side}"]).fillna(1e6)
                + links[toll].fillna(0) / value_of_time
                + extra
                for side in ("AB", "BA")
            }
            graph = dataclasses.replace(road.network, links=links.assign(**cost, **at_site)).build_graph(
                settings["road"]["mode"],
                "cost",
                skimming=list(at_site),
                compact=True,
                remove_dead_ends=True,
                block_centroid_flows=road.block_centroids,
            )
            skims, trips = graph.compute_skims().results.skims, matrices(period)
            for site, name in enumerate(at_site):
                passes = np.asarray(skims[name])
                for part, of in trips.items():
                    volumes[site, part] = volumes.get((site, part), 0) + float((passes * of).sum())
    table = pd.Series(volumes).unstack()
    KEPT.mkdir(exist_ok=True)
    table.join(sites[["site", "description", "road", "rigid", "articulated"]]).to_parquet(KEPT / f"{way}.parquet")
    print(way, "done")


def test(folder: Path = KEPT) -> None:
    found = {path.stem: pd.read_parquet(path) for path in sorted(folder.glob("*.parquet"))}
    found = {"today": found.pop("today")} | found
    draws = np.random.default_rng(0).integers(0, len(found["today"]), (4000, len(found["today"])))
    for kind, (outside, inside) in KINDS.items():
        rows, first = [], None
        for way, table in found.items():
            count, other, local = (table[c].to_numpy() for c in (kind, outside, inside))
            level = np.array(
                [max(0, np.delete(count - other, i).sum() / np.delete(local, i).sum()) for i in range(len(count))]
            )
            miss = (other + level * local - count) ** 2
            first = miss if first is None else first
            change = np.sqrt(miss[draws].mean(1) / first[draws].mean(1)) - 1
            ratio = pd.Series(other + level * local, table.site) / count
            away = ~table.road.isin(["James Street", "Tor Street"]).to_numpy()
            rows.append(
                {"way": way, "error": np.sqrt(miss.mean()), "low": np.quantile(change, 0.05),
                 "high": np.quantile(change, 0.95), "away from both streets": np.sqrt(miss[away].mean())}
                | {name: ratio[site] for name, site in SHOWN.items()}
            )  # fmt: skip
        print(f"\n{kind}\n", pd.DataFrame(rows).round(2).to_string(index=False))


SHOWN = {"James St": 30071, "Tor St": 30074, "Bridge St": 30075, "Carrington": 32014, "Taylor": 32078, "Troys": 32074}

if __name__ == "__main__":
    if sys.argv[1] == "paths":
        for one in sys.argv[2:]:
            paths(one)
    else:
        test()
