"""Is it how the classes are assigned? Truck tolls, value of time, hills and access in Toowoomba

python classes.py paths WAY [WAY ...]; python classes.py test
python classes.py assign FACTOR; python classes.py sizes    # trucks of FACTOR times their size in cars, reassigned

The model gives all vehicles the same links and the times of cars; trucks have only a toll, a value of time and a size
in passenger cars of their own. As in corridors.py, no reassignment: the trucks of runs/gravity_types on the paths of
its congested times, each type on its own cost. Ways, that join with +:

- today: the model's, 22.85 dollars on the bypass at 50.35 dollars an hour (rigid) and 96.70 (articulated);
- toll_N: the toll times N; 0 is what a rule or a rebate that keeps trucks on the bypass would do at most;
- time_N: the value of time times N, for the toll;
- hills: at most 50 km/h where the road climbs or falls 4 to 6% and 35 beyond that, 40 and 25 if articulated (made up);
- local_N: N minutes more per km on residential, service and living streets, which carry few trucks but to an address.

The toll can do nothing here: the bypass is an entry of its own to the network, so no trip chooses between it and the
old road over the range. Size acts by congestion alone, so `assign` gives the trips of the last pass of
runs/gravity_goods to the roads again.
"""

import dataclasses
import sys

import compare
import corridors
import numpy as np
import pandas as pd
import trial
import truck_types
from corridors import KINDS, RUN

KEPT = trial.HERE / "runs/classes"
HILLS = {"rigid": (50, 35), "articulated": (40, 25)}  # km/h at 4 to 6% and beyond
STREETS = ["residential", "living_street", "service"]


def paths(way: str) -> None:
    from aequilibrae.project.project import Project

    sys.path.insert(0, str(RUN))
    from run.config import read_assignment
    from run.road import RoadNetwork

    parts = {name: float(value or 0) for name, _, value in (part.partition("_") for part in way.split("+"))}
    sites, flows = truck_types.independent_sites(), compare.flows(RUN)
    settings = read_assignment(RUN / "demand_model/assignment.yml")
    ids, volumes = np.asarray(trial.gravity("midday").index, np.int64), {}
    with compare.read_and_close(RUN / "project_database.sqlite") as database:
        steep = " + ".join(f"slope_{{0}}_{side}" for side in ("ab", "ba"))
        query = f"SELECT link_id, link_type, {steep.format('4_6')} AS some, {steep.format('6up')} AS much FROM links"
        about = pd.read_sql(query, database, index_col="link_id").fillna({"some": 0, "much": 0})
    with Project.open(RUN) as project:
        road = RoadNetwork(project, settings["road"], ids, settings["vehicles"]["classes"])
        links = road.network.links
        about, km = about.loc[links.link_id].reset_index(drop=True), links.distance.to_numpy() / 1000
        at_site = {f"s{k}": links.link_id.isin(site).astype(float) for k, site in enumerate(sites.links)}
        for period in compare.PERIODS:
            trips = corridors.matrices(period)
            for kind, names in KINDS.items():
                _, toll, value_of_time = road.classes[names[1]]
                extra = links[toll].fillna(0).to_numpy() * parts.get("toll", 1) / value_of_time / parts.get("time", 1)
                extra = extra + about.link_type.isin(STREETS).to_numpy() * km * parts.get("local", 0)
                least = 0
                if "hills" in parts:
                    least = km * (about.some * 60 / HILLS[kind][0] + about.much * 60 / HILLS[kind][1]).to_numpy()
                    flat = (1 - about.some - about.much).clip(lower=0).to_numpy()
                cost = {}
                for side in ("AB", "BA"):
                    minutes = links.link_id.map(flows[period][f"Congested_Time_{side}"]).fillna(1e6).to_numpy()
                    slow = np.maximum(minutes, least + minutes * flat) if "hills" in parts else minutes
                    cost[f"cost_{side.lower()}"] = slow + extra
                graph = dataclasses.replace(road.network, links=links.assign(**cost, **at_site)).build_graph(
                    settings["road"]["mode"],
                    "cost",
                    skimming=list(at_site),
                    compact=True,
                    remove_dead_ends=True,
                    block_centroid_flows=road.block_centroids,
                )
                skims = graph.compute_skims().results.skims
                for site, name in enumerate(at_site):
                    passes = np.asarray(skims[name])
                    for part in names:
                        volumes[site, part] = volumes.get((site, part), 0) + float((passes * trips[part]).sum())
    KEPT.mkdir(exist_ok=True)
    table = pd.Series(volumes).unstack()
    table.join(sites[["site", "description", "road", "rigid", "articulated"]]).to_parquet(KEPT / f"{way}.parquet")
    print(way, "done")


def assign(factor: float) -> None:
    import openmatrix as omx
    from aequilibrae.project.project import Project

    run = trial.HERE / "runs/gravity_goods"
    sys.path.insert(0, str(run))
    from run.config import read_assignment
    from run.road import RoadNetwork

    settings = read_assignment(run / "demand_model/assignment.yml")
    settings["road"]["rgap"], classes, day = 1e-4, settings["vehicles"]["classes"], []
    for names in KINDS.values():
        for name in names:
            classes[name]["pce"] = max(1.0, classes[name]["pce"] * factor)
    with Project.open(run) as project:
        for period in compare.PERIODS:
            file = run / f"matrices/demand_{period}_{compare.last_iteration(run)}.omx"
            with omx.open_file(str(file)) as matrices:
                ids = np.array(list(matrices.mapping("main_index")))
                demand = {name: np.array(matrices[name]) for name in ("car", *classes)}
            road = RoadNetwork(project, settings["road"], ids, classes)
            road.assign(compare.SimpleNamespace(name=period), demand)
            day.append(road.link_flows[period])
            print(factor, period, "done", flush=True)
    KEPT.mkdir(exist_ok=True)
    sum(day).to_parquet(KEPT / f"size_{factor:g}.day")


def sizes() -> None:
    sites, rows = truck_types.independent_sites(), []
    groups = {"light": ("car", "light", "lcv"), **KINDS}
    counted = {"light": sites["observed light"], **{kind: sites[kind] for kind in KINDS}}
    for path in sorted(KEPT.glob("size_*.day")):
        day = pd.read_parquet(path)
        for kind, names in groups.items():
            model = truck_types.at_sites(sum(day[f"{name}_tot"] for name in names), sites)
            count = counted[kind].to_numpy(float)
            r2, rmse = np.corrcoef(model, count)[0, 1] ** 2, np.sqrt(((model - count) ** 2).mean())
            rows.append((kind, path.stem, model.sum() / count.sum(), r2, rmse))
    table = pd.DataFrame(rows, columns=["vehicles", "size", "model / count", "R2", "RMSE"])
    print(table.sort_values(["vehicles", "size"]).round(3).to_string(index=False))


if __name__ == "__main__":
    if sys.argv[1] == "paths":
        for one in sys.argv[2:]:
            paths(one)
    elif sys.argv[1] == "assign":
        assign(float(sys.argv[2]))
    elif sys.argv[1] == "sizes":
        sizes()
    else:
        corridors.test(KEPT)
