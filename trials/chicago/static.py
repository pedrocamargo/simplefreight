"""Do tours put Chicago's trucks on better roads than its gravity step? On fixed paths, without assignment

python static.py tours sequential|balanced|planned [STOPS]    # simulates them; STOPS a tour, 5 by default
python static.py load PERIOD ...  # each part of the trucks on the least-cost paths of the model's saved run
python static.py compare

The tours have the zone totals, trips, km and hours of the gravity step, so only what a tour changes is left: which
zones its trips join. `balanced` are the
sequential ones with as many stops in each zone as the gravity step has trips there (`zone_stops` of `calibrate`). The
stops a tour are made up. The model's folder is only read.
"""

import dataclasses
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

import numpy as np
import openmatrix as omx
import pandas as pd
import yaml
from aequilibrae.matrix import AequilibraeMatrix

HERE = Path(__file__).parent
WORK = HERE / "work"
MODEL = Path("D:/OL/AequilibraE/Models/Chicago/project")
SIZES = ("truck_small", "truck_medium", "truck_large")
PARTS = ("external", "gravity", "sequential", "balanced", "planned")
MINUTES = {"truck_small": 20, "truck_medium": 25, "truck_large": 45}  # of a stop


def periods() -> dict[str, list[int]]:
    settings = yaml.safe_load((MODEL / "demand_model/settings.yml").read_text(encoding="utf-8"))
    names, starts = zip(*((p["name"], p["start"]) for p in settings["periods"]), strict=True)
    return {name: [start, end] for name, start, end in zip(names, starts, (*starts[1:], starts[0]), strict=True)}


def saved(kind: str, period: str) -> omx.File:
    return omx.open_file(str(MODEL / f"matrices/{kind}_{period}_iter03.omx"))


def zone_ids() -> np.ndarray:
    with closing(sqlite3.connect(f"file:{MODEL}/project_database.sqlite?mode=ro", uri=True)) as database:
        return np.sort(pd.read_sql("SELECT zone_id FROM zones", database).zone_id.to_numpy(np.int64))


def tours(kind: str, stops: float) -> None:
    from simplefreight import FreightModel

    zones, n = zone_ids(), len(zone_ids())
    ends, km, trips = pd.DataFrame(0.0, zones, SIZES), {}, dict.fromkeys(SIZES, 0.0)
    skims = {}
    for period in periods():
        with saved("skims_road", period) as file, saved("demand", period) as demand:
            if list(file.mapping("main_index"))[:n] != zones.tolist():
                raise ValueError("the zones aren't the first of the skims")
            skims[period] = AequilibraeMatrix(index=zones)
            for name in ("time", "distance"):
                skims[period][name] = np.array(file[name][:n, :n], np.float64)
            distance = np.array(file["distance"][:n, :n])
            for size in SIZES:
                inside = np.array(demand[size][:n, :n])
                ends[size] += inside.sum(1)
                trips[size] += inside.sum()
                km[size, period] = (inside * distance).sum()
    ends = ends.join(ends.add_prefix("stops_")).rename_axis("zone_id")  # rates, and sizes of the stops
    ends.reset_index().to_parquet(WORK / f"zones_{kind}.parquet")
    km = pd.Series(km)
    rows = []
    for size in SIZES:
        rows += [
            ("stops_per_tour", f"{size}s", None, stops),
            ("trip_km", f"{size}s", None, km[size].sum() / trips[size]),
        ]
        rows += [("km", f"{size}s", None, km[size].sum())]
        rows += [("km_share", f"{size}s", period, share) for period, share in (km[size] / km[size].sum()).items()]
    targets = pd.DataFrame(rows, columns=["measure", "group", "period", "target"])
    common = {"seed": 1, "threads": 3, "zones": f"zones_{kind}.parquet", "periods": periods(), "classes": list(SIZES)}
    hours = {hour: round(1 / 24, 5) for hour in range(24)}
    sections = {
        "sequential": lambda size: {
            "class": size, "tour": "sequential", "vehicle_days": {size: 1 / (stops + 1)}, "start_hours": hours,
            "next_stop": {"size": {f"stops_{size}": 1}, "time": -0.05, "time_to_end": -0.05},
            "go_on": {"constant": 1.5, "hours": -0.05}, "stop_minutes": MINUTES[size], "max_hours": 24,
        },
        "planned": lambda size: {
            "class": size, "tour": "planned", "stops": {size: stops / (stops + 1)}, "start_hours": hours,
            "next_stop": {"size": {f"stops_{size}": 1}, "time": -0.05}, "max_stops": round(stops), "max_hours": 14,
            "stop_minutes": MINUTES[size],
        },
    }  # fmt: skip
    sections["balanced"] = sections["sequential"]
    path = WORK / f"{kind}.yml"
    path.write_text(
        yaml.safe_dump(common | {"segments": {f"{s}s": sections[kind](s) for s in SIZES}}), encoding="utf-8"
    )
    if kind == "planned":
        targets = targets[targets.measure != "stops_per_tour"]
    start = time.perf_counter()
    freight = FreightModel(path)
    freight.skims.set_free_flow(skims["night"])
    for period, matrix in skims.items():
        freight.skims.set_road(period, matrix)
    report = freight.calibrate(targets, zone_stops=kind == "balanced")
    for size in SIZES:
        trips = sum(np.asarray(freight.trip_matrices(period)[size]) for period in skims)
        off = np.abs((trips.sum(0) + trips.sum(1)) / 2 - ends[size]).sum() / ends[size].sum()
        print(f"{size}: {off:.1%} of the trip ends in other zones than the gravity step's")
    freight.write_settings(WORK / f"{kind}_calibrated.yml")
    print(kind, f"calibrated in {time.perf_counter() - start:.0f} s")
    print(report[report.measure != "km_share"].round(2).to_string(index=False))
    print(report[report.measure == "km_share"].round(3).to_string(index=False))
    print(freight.totals().round(1).to_string(), flush=True)
    for period in skims:
        freight.trip_matrices(period).save_as_omx(WORK / f"{kind}_{period}.omx", mode="w")


def load(names: list[str], kinds: tuple[str, ...], files: str) -> None:
    sys.dont_write_bytecode = True  # in the model's folder
    sys.path.insert(0, str(MODEL / "run"))  # its road.py alone: the package needs more than this environment has
    from types import SimpleNamespace

    from aequilibrae.project.project import Project
    from aequilibrae.traffic import TrafficAssignment, TrafficClass
    from road import RoadNetwork

    folder, n = MODEL / "demand_model", len(zone_ids())
    settings = yaml.safe_load((folder / "assignment.yml").read_text(encoding="utf-8"))
    centroids = pd.read_csv(MODEL / "inputs/centroids.csv")
    counts = count_links()
    with saved("demand", "midday") as file:
        ids = np.array(list(file.mapping("main_index")), np.int64)
    known = [SimpleNamespace(name=name) for name in periods()]
    with Project.open(HERE / "project") as project:
        road = RoadNetwork(project, settings["road"], settings["vehicles"]["classes"], folder, ids, centroids, known, 3)
        for period in names:
            with closing(sqlite3.connect(f"file:{MODEL}/results_database.sqlite?mode=ro", uri=True)) as database:
                query = f"SELECT link_id, Congested_Time_AB ab, Congested_Time_BA ba FROM traffic_{period}_iter03"
                times = pd.read_sql(query, database).set_index("link_id")
            links = road._links(SimpleNamespace(name=period))
            for way in ("ab", "ba"):  # those of the stations' links, which the results don't have, are as they were
                links[f"minutes_{way}"] = links.link_id.map(times[way]).fillna(links[f"free_flow_time_{way}"])
            classes = []
            for size in SIZES:
                matrix = AequilibraeMatrix(index=ids)
                with saved("demand", period) as file:
                    every = np.array(file[size], np.float64)
                inside = np.zeros_like(every)
                inside[:n, :n] = every[:n, :n]
                parts = {} if files == "balanced" else {"external": every - inside, "gravity": inside}
                for kind in kinds:
                    parts[kind] = np.zeros_like(every)
                    with omx.open_file(str(WORK / f"{kind}_{period}.omx")) as file:
                        parts[kind][:n, :n] = np.array(file[size])
                for part, trips in parts.items():
                    matrix[f"{size}_{part}"] = trips
                spec = settings["vehicles"]["classes"][size]
                classes.append(
                    TrafficClass(name=size, mode="c", cost="minutes", demand=matrix, pce=1.0,
                                 fixed_cost_field=f"toll_{spec['toll_class']}", vot=spec["value_of_time"] / 60,
                                 graph_options={"block_centroid_flows": True})
                )  # fmt: skip
            network = dataclasses.replace(road.network, links=links)
            flows = TrafficAssignment(network=network, classes=classes, project=project).execute(cores=3)
            flows = flows if "link_id" not in flows else flows.set_index("link_id")
            rows = {}
            for size in SIZES:
                for part in parts:
                    ways = [flows[f"{size}_{part}_{way}"].reindex(counts.link).to_numpy() for way in ("ab", "ba")]
                    rows[f"{size}_{part}"] = np.where(counts.way > 0, *ways)
            pd.DataFrame(rows).groupby(counts.count_id).sum().to_parquet(WORK / f"{files}_{period}.parquet")
            print(period, "done", flush=True)


def count_links() -> pd.DataFrame:
    """The link directions of each count that the model's validation takes and has trucks"""
    used = pd.read_csv(MODEL / "demand_results/validation/counts.csv", low_memory=False)
    used = used.count_id[used.observed_truck_large.notna()]
    links = pd.read_parquet(MODEL / "inputs/validation/traffic_counts.parquet").set_index("count_id").loc[used]
    return links[["links", "link_directions"]].explode(["links", "link_directions"]).reset_index().set_axis(
        ["count_id", "link", "way"], axis=1
    )  # fmt: skip


def at_counts() -> pd.DataFrame:
    """A row per count and truck size: the trucks counted, those of each part and of the model's own assignment"""
    volumes = sum(pd.read_parquet(WORK / f"volumes_{period}.parquet") for period in periods())
    return by_size(
        volumes.join(sum(pd.read_parquet(WORK / f"balanced_{period}.parquet") for period in periods())), PARTS
    )


def by_size(volumes: pd.DataFrame, parts: tuple[str, ...]) -> pd.DataFrame:
    counts = pd.read_csv(MODEL / "demand_results/validation/counts.csv", low_memory=False).set_index("count_id")
    counts = counts.loc[volumes.index]
    rows = []
    for size in SIZES:
        part = volumes[[f"{size}_{p}" for p in parts]].set_axis(parts, axis=1)
        about = {"size": size, "counted": counts[f"observed_{size}"], "assigned": counts[f"model_{size}"]}
        rows.append(part.assign(**about).join(counts[["road_class", "area_type", "county", "road_name", "miles"]]))
    rows = pd.concat(rows).reset_index()
    inside = rows[[*parts[1:]]].mean(axis=1)
    rows["by class of road"] = inside.groupby([rows["size"], rows.road_class, rows.area_type]).transform("mean")
    rows["local"] = rows.external < inside / 2  # and not of the counts, which would pick the ones that the models miss
    return rows


def level(rows: pd.DataFrame, part: str) -> float:
    """The factor of the trucks inside that fits the counts best, each miss weighed by the size of the count"""
    room, weight = rows.counted - rows.external, 1 / (rows.counted + 10)
    return max((weight * room * rows[part]).sum() / (weight * rows[part] ** 2).sum(), 0)


def compare() -> None:
    table, draw, out = at_counts(), np.random.default_rng(1), []
    here = table.external + table.gravity
    print(
        f"gravity here over the model's own: {here.sum() / table.assigned.sum():.3f}, r {here.corr(table.assigned):.3f}"
    )
    table["group"] = table.county.astype(str) + table.road_name.astype(str)  # a road in a county, left out together
    for where, among in (("all", table), ("local trucks", table[table.local])):
        for size, rows in among.groupby("size"):
            fold = pd.Series(pd.factorize(rows.group)[0] % 10, rows.index)
            misses = {}
            for part in (*PARTS[1:], "by class of road"):
                scaled = pd.Series(0.0, rows.index)
                for k in range(10):
                    at = fold == k
                    scaled[at] = rows.external[at] + level(rows[~at], part) * rows[part][at]
                misses[part] = (np.sqrt(scaled) - np.sqrt(rows.counted)) ** 2
                out.append(
                    {"counts": where, "size": size, "model": part, "sites": len(rows), "counted": rows.counted.mean(),
                     "external": rows.external.mean(), "ratio": (rows.external + rows[part]).sum() / rows.counted.sum(),
                     "factor": level(rows, part), "rank r": scaled.corr(rows.counted, method="spearman"),
                     "r": np.corrcoef(scaled, rows.counted)[0, 1],
                     "RMSE %": np.sqrt(((scaled - rows.counted) ** 2).mean()) / rows.counted.mean() * 100,
                     "error": np.sqrt(misses[part].mean())}
                )  # fmt: skip
            by_road = pd.DataFrame(misses).groupby(rows.group).sum().to_numpy()
            picks = np.stack([by_road[draw.integers(0, len(by_road), len(by_road))].sum(0) for _ in range(1000)])
            low, high = np.quantile(np.sqrt(picks / picks[:, :1]), [0.05, 0.95], axis=0)
            for row, *ends in zip(out[-len(PARTS) :], low, high, strict=True):
                row["over gravity, low"], row["high"] = ends
    print(pd.DataFrame(out).round(2).to_string(index=False))


if __name__ == "__main__":
    command, *rest = sys.argv[1:]
    if command == "tours":
        tours(rest[0], float(rest[1]) if rest[1:] else 5.0)
    elif command == "load":
        if rest[:1] == ["balanced"]:
            load(rest[1:] or list(periods()), ("balanced",), "balanced")
        else:
            load(rest or list(periods()), ("sequential", "planned"), "volumes")
    else:
        compare()
