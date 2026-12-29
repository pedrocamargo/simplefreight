"""Trucks of today's gravity step and of simplefreight's tours at São Paulo's count sites

python check.py load    # both on the same paths: those of least cost at the road times of the model's saved run
python check.py compare
python check.py local    # only sites where few of the trucks come from outside, beside a volume by class of road
python check.py load avoid=1 [PERIOD ...] ; python check.py local avoid=1    # the same with trucks that avoid small
    # roads, at a strength: minutes there are felt as FELT to that power
python check.py load fixed=1 [PERIOD ...] ; python check.py local fixed=1    # a fixed cost there instead, in minutes
    # per km: all of it on the smallest roads and the shares of FIXED on the others. toll=0.5 halves the tolls
python check.py routes    # those loads against each other, on the same sites: is a strength better than shortest paths?
python check.py tours    # stops and km of the tours beside those that firms state

No reassignment, so the car traffic is that of the saved run. `load` also gives how near its volumes are to the
assigned ones for the gravity step. External trucks are the model's, the same in both.
"""

import dataclasses
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import openmatrix as omx
import pandas as pd
import yaml
from zones import MODEL, PROJECT, WORK

HERE = Path(__file__).parent
SIZES = ("truck_small", "truck_medium", "truck_large")  # those of the survey; TRUCKS has the few of 7 axles or more
TRUCKS = (*SIZES, "truck_extra")
PERIODS = ("early", "am_peak", "am_shoulder", "midday", "pm_shoulder", "pm_peak", "evening", "night")
FELT = {
    "motorway": 1,
    "motorway_link": 1,
    "trunk": 1,
    "trunk_link": 1,
    "centroid_connector": 1,
    "primary": 1.25,
    "secondary": 1.5,
}  # `avoid`: how long a truck feels a minute to be, by road; 2 on the others. A guess, not fitted
FIXED = {name: {1: 0, 1.25: 0.25, 1.5: 0.5}[felt] for name, felt in FELT.items()}  # `fixed`: also a guess
PARTS = ("external", "gravity", "sequential", "planned")


def count_links() -> pd.DataFrame:
    """Links of each site of the model's validation. Sites that each count a part of a link are one, as there."""
    links = pd.read_parquet(MODEL / "data/processed/count_links.parquet")
    links = links[links.quality != "doubtful"].sort_values("site_id")
    part = links.quality == "sum"
    links.loc[part, "site_id"] = links[part].groupby(["link_id", "way"]).site_id.transform("first")
    return links.drop_duplicates(["site_id", "link_id", "way"])


def demand(period: str, name: str, ids: np.ndarray) -> dict[str, np.ndarray]:
    """Trips of a truck size by part, over the centroids of the road network"""
    out = {}
    for part, path in {
        "external": MODEL / f"data/processed/external/external_{period}.omx",
        "gravity": MODEL / f"project/matrices/commercial_{period}.omx",  # with the external trucks: taken out below
        "sequential": WORK / f"sequential_{period}.omx",
        "planned": WORK / f"planned_{period}.omx",
    }.items():
        out[part] = np.zeros((len(ids),) * 2)
        with omx.open_file(str(path)) as file:
            if name in file.list_matrices():
                at = pd.Index(ids).get_indexer(list(file.mapping("main_index")))
                out[part][np.ix_(at, at)] = np.array(file[name])
    out["gravity"] = np.maximum(out["gravity"] - out["external"], 0)
    return out


def volume_files(way: str, strength: float) -> str:
    return f"{way}{strength:g}" if strength else "volumes"


def load(periods: list[str], way: str, strength: float) -> None:
    sys.path.insert(0, str(MODEL / "project"))
    from aequilibrae.matrix import AequilibraeMatrix
    from aequilibrae.project.project import Project
    from aequilibrae.traffic import TrafficAssignment, TrafficClass
    from run.simpletour_aequilibrae import RoadNetwork

    folder, sites = MODEL / "project/demand_model", count_links()
    settings = yaml.safe_load((folder / "assignment.yml").read_text(encoding="utf-8"))["road"]
    with omx.open_file(str(MODEL / "project/matrices/skims_road_midday_iter03.omx")) as file:
        ids = np.sort(np.array(list(file.mapping("main_index"))))
    with Project.open(PROJECT) as project:
        road = RoadNetwork(project, settings, ids, [SimpleNamespace(name="midday")], folder)
        base = road.network.links
        for period in periods:
            columns = ", ".join(f"{name}_{way}" for name in TRUCKS for way in ("ab", "ba"))
            with closing(
                sqlite3.connect(f"file:{MODEL}/project/results_database.sqlite?mode=ro", uri=True)
            ) as database:
                query = f"SELECT link_id, Congested_Time_AB, Congested_Time_BA, {columns} FROM traffic_{period}_iter03"
                saved = pd.read_sql(query, database).set_index("link_id")
            times = {
                f"minutes_{w.lower()}": base.link_id.map(saved[f"Congested_Time_{w}"]).fillna(1e4) for w in ("AB", "BA")
            }
            if way == "avoid" and strength:
                felt = base.link_type.map(FELT).fillna(2.0) ** strength
                times = {name: minutes * felt for name, minutes in times.items()}
            elif way == "fixed":
                extra = base.link_type.map(FIXED).fillna(1.0) * strength * base.distance / 1000
                times = {name: minutes + extra for name, minutes in times.items()}
            tolls = {c: base[c] * strength for c in base if way == "toll" and c.startswith("toll_")}
            links, costs = road._restrict(base.assign(**times, **tolls), period)
            classes, rows = [], []
            for name in SIZES:
                _, toll, value_of_time = road.background_cores[name]
                matrix = AequilibraeMatrix(index=road.road_ids)
                for part, trips in demand(period, name, road.road_ids).items():
                    matrix[f"{name}_{part}"] = trips
                classes.append(
                    TrafficClass(name=name, mode=settings["mode"], cost="minutes", demand=matrix, pce=1.0,
                                 fixed_cost_field=costs.get(name, toll), vot=value_of_time,
                                 graph_options={"block_centroid_flows": True})
                )  # fmt: skip
            network = dataclasses.replace(road.network, links=links)
            flows = TrafficAssignment(network=network, classes=classes, project=project).execute(cores=3)
            flows = flows if "link_id" not in flows else flows.set_index("link_id")
            for side in ("ab", "ba"):
                here = sites[sites.way == side]
                for name in SIZES:
                    values = {part: flows[f"{name}_{part}_{side}"].reindex(here.link_id).to_numpy() for part in PARTS}
                    values["assigned"] = saved[f"{name}_{side}"].reindex(here.link_id).to_numpy()
                    rows.append(
                        pd.DataFrame({"site_id": here.site_id.to_numpy(), "period": period, "size": name} | values)
                    )
            table = pd.concat(rows).groupby(["site_id", "period", "size"], as_index=False).sum()
            table.to_parquet(WORK / f"{volume_files(way, strength)}_{period}.parquet")
            print(table.groupby("period")[[*PARTS, "assigned"]].sum().round().to_string(header=False), flush=True)


def at_sites(files: str = "volumes") -> pd.DataFrame:
    """Trucks counted, without buses, by site and by period or day, with those of each part of the model and the road"""
    volumes = pd.concat(pd.read_parquet(path) for path in WORK.glob(f"{files}_*.parquet"))
    volumes = volumes.groupby(["site_id", "period"], as_index=False)[[*PARTS, "assigned"]].sum()
    if volumes.period.nunique() == len(PERIODS):
        daily = volumes.groupby("site_id", as_index=False)[[*PARTS, "assigned"]].sum()
        volumes = pd.concat([volumes, daily.assign(period="daily")])
    counts = pd.read_csv(MODEL / "project/demand_results/validation/count_comparison.csv")
    counts = counts[counts.vehicle_class == "truck"]
    buses = pd.read_csv(MODEL / "data/processed/bus_shares.csv", keep_default_na=False)
    buses = buses.set_index(["source", "road"]).share.to_dict()
    named = counts.road_name.astype(str).str.extract(r"(SP\d{3})")[0].fillna("")
    share = [buses.get((s, r), buses.get((s, ""), 0.0)) for s, r in zip(counts.source, named, strict=True)]
    road = named.where(named != "", counts.road_name)
    table = counts.assign(counted=counts.observed * (1 - np.array(share)), road=road)
    table = table.merge(volumes, on=["site_id", "period"])
    table["external"] += table.model - table.assigned  # the trucks of 7 axles or more: nearly all external
    kinds = {"cet_msvp": "city streets", "metro_od2017_cordon": "cordon"}
    return table.assign(kind=table.source.map(kinds).fillna("highways"))


def level(rows: pd.DataFrame, part: str) -> float:
    """The factor of the internal trucks that fits the counts best, each miss weighed by the size of the count"""
    room, weight = rows.counted - rows.external, 1 / (rows.counted + 10)
    return max((weight * room * rows[part]).sum() / (weight * rows[part] ** 2).sum(), 0)


def compare() -> None:
    table = at_sites()
    check, here = table[table.period != "daily"], table.external + table.gravity
    print(f"gravity trucks here over those assigned: {here[check.index].sum() / check.model.sum():.3f}, "
          f"r {np.corrcoef(here[check.index], check.model)[0, 1]:.3f}")  # fmt: skip
    draw, out = np.random.default_rng(1), []
    for (kind, period), rows in table.groupby(["kind", "period"]):
        roads, misses = rows.road.unique(), {}
        for part in PARTS[1:]:
            scaled = pd.Series(0.0, rows.index)
            for road in roads:  # its trucks at the level that the other roads give
                at = rows.road == road
                scaled[at] = rows.external[at] + level(rows[~at], part) * rows[part][at]
            asis = rows.external + rows[part]
            misses[part] = (scaled - rows.counted) ** 2
            out.append(
                {"counts": kind, "period": period, "model": part, "sites": len(rows), "roads": len(roads),
                 "counted": rows.counted.mean(), "external": rows.external.mean(), "internal": rows[part].mean(),
                 "ratio": asis.sum() / rows.counted.sum(), "error": np.sqrt(((asis - rows.counted) ** 2).mean()),
                 "r": np.corrcoef(asis, rows.counted)[0, 1], "factor": level(rows, part),
                 "error scaled": np.sqrt(misses[part].mean()), "r scaled": np.corrcoef(scaled, rows.counted)[0, 1]}
            )  # fmt: skip
        by_road = pd.DataFrame(misses).groupby(rows.road).sum().to_numpy()
        picks = by_road[draw.integers(0, len(by_road), (2000, len(by_road)))].sum(1)
        for part, ratio in zip(PARTS[2:], (picks[:, 1:] / picks[:, :1]).T ** 0.5, strict=True):
            low, high = np.quantile(ratio, [0.05, 0.95])
            print(f"{kind}, {period}: scaled error of {part} over gravity's, 90% range by road {low:.2f} to {high:.2f}")
    print(pd.DataFrame(out).round(2).to_string(index=False))


def local(files: str = "volumes") -> None:
    """Where the trucks from outside the region are under a third of those in the models, so that the counts tell the
    models apart. `by class of road` has the same internal trucks on every road of a class: what no pattern would give.
    The errors are of square roots, as a few large counts would decide them otherwise."""
    table, parts = at_sites(files), PARTS[1:]
    inside = table[[*parts]].mean(axis=1)  # and not of the counts, which would pick the sites that the models miss
    table["by class of road"] = inside.groupby([table.kind, table.period, table.link_type]).transform("mean")
    table, draw, out = table[table.external < inside / 2], np.random.default_rng(1), []
    for (kind, period), rows in table.groupby(["kind", "period"]):
        if len(rows) < 25 or kind == "cordon":
            continue
        misses = {}
        for part in (*parts, "by class of road"):
            scaled = pd.Series(0.0, rows.index)
            for road in rows.road.unique():
                at = rows.road == road
                scaled[at] = rows.external[at] + level(rows[~at], part) * rows[part][at]
            misses[part] = (np.sqrt(scaled) - np.sqrt(rows.counted)) ** 2
        by_road = pd.DataFrame(misses).groupby(rows.road).sum().to_numpy()
        picks = by_road[draw.integers(0, len(by_road), (2000, len(by_road)))].sum(1)
        low, high = np.quantile(np.sqrt(picks / picks[:, :1]), [0.05, 0.95], axis=0)
        for k, (part, miss) in enumerate(misses.items()):
            asis = rows.external + rows[part]
            out.append(
                {"counts": kind, "period": period, "model": part, "sites": len(rows), "counted": rows.counted.mean(),
                 "external": rows.external.mean(), "ratio": asis.sum() / rows.counted.sum(),
                 "rank r": asis.corr(rows.counted, method="spearman"), "error scaled": np.sqrt(miss.mean()),
                 "over gravity, low": low[k], "high": high[k]}
            )  # fmt: skip
    print(pd.DataFrame(out).round(2).to_string(index=False))


def routes() -> None:
    """The local trucks of the gravity step on each kind of path, at the sites that are local on all of them"""
    loads = {path.stem.removesuffix("_pm_peak") for path in WORK.glob("*_pm_peak.parquet")}
    keys, tables = ["kind", "road", "site_id", "period", "counted"], {}
    for name in sorted(loads, key=lambda x: (x != "volumes", x)):
        tables[name] = at_sites(name).query("period in ('am_shoulder', 'pm_peak')").set_index(keys)
    local = pd.concat({n: t.external < t[[*PARTS[1:]]].mean(axis=1) / 2 for n, t in tables.items()}, axis=1)
    draw = np.random.default_rng(1)
    for part in ("gravity", "sequential"):
        misses = {}
        for name, table in tables.items():
            rows = table[local.reindex(table.index).all(axis=1)].reset_index()
            rows = rows[rows.kind == "city streets"]
            scaled = pd.Series(0.0, rows.index)
            for _, one in rows.groupby("period"):
                for road in one.road.unique():
                    at = one.road == road
                    scaled[one.index[at]] = one.external[at] + level(one[~at], part) * one[part][at]
            misses[name] = pd.Series(
                ((np.sqrt(scaled) - np.sqrt(rows.counted)) ** 2).to_numpy(), [rows.period, rows.road]
            )
        table, out = pd.DataFrame(misses), []
        for period, rows in table.groupby(level=0):
            by_road = rows.groupby(level=1).sum().to_numpy()
            picks = by_road[draw.integers(0, len(by_road), (2000, len(by_road)))].sum(1)
            low, high = np.quantile(np.sqrt(picks / picks[:, :1]), [0.05, 0.95], axis=0)
            out.append(pd.DataFrame({"period": period, "error": np.sqrt(rows.mean()), "over shortest, low": low,
                                     "high": high}))  # fmt: skip
        print(
            f"{part}, city streets, {len(rows)} sites in the last period\n", pd.concat(out).round(2).to_string(), "\n"
        )


def tours() -> None:
    """Mean and quartiles of the stops and km of a tour. The means of the sequential tours were calibrated."""
    from survey import SEGMENTS, local_firms, read_survey

    firms, moves = read_survey()
    made = {part: pd.read_parquet(HERE / f"demand_results/{part}/vehicle_tours.parquet") for part in PARTS[2:]}
    rows = []
    for name in SEGMENTS:
        local = local_firms(firms, moves, name)
        weight = (local.weight * local.tours.clip(upper=20)).to_numpy()
        each = {"stated": (local, weight)}
        each |= {k: (t[t.segment == name], np.ones((t.segment == name).sum())) for k, t in made.items()}
        for source, (table, weight) in each.items():
            row = {"segment": name, "tours": source}
            for column in ("stops", "km"):
                order = np.argsort(table[column].to_numpy())
                at = np.searchsorted(np.cumsum(weight[order]), np.array([0.25, 0.5, 0.75]) * weight.sum())
                row[column] = np.average(table[column], weights=weight)
                row |= dict(
                    zip([f"{column} {q}" for q in (25, 50, 75)], table[column].to_numpy()[order][at], strict=True)
                )
            rows.append(row)
    print(pd.DataFrame(rows).round(1).to_string(index=False))


if __name__ == "__main__":
    command, *rest = sys.argv[1:]
    way, _, strength = rest.pop(0).partition("=") if rest and "=" in rest[0] else ("avoid", "", 0)
    if command == "load":
        load(rest or list(PERIODS), way, float(strength))
    elif command == "local":
        local(volume_files(way, float(strength)))
    else:
        {"compare": compare, "routes": routes, "tours": tours}[command]()
