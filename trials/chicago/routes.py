"""Which routes do trucks take? Chicago's trucks of a day on paths of midday, with several costs of small roads

python routes.py load NAME ...    # of COSTS; about a minute each
python routes.py compare
python routes.py assign TOLL FIXED ; python routes.py reassigned    # midday to equilibrium, for all vehicles

Minutes are felt longer on small roads (`avoid`: FELT to that power) or off the designated truck routes of the state
(`designated`: times that). `fixed` adds minutes per km instead, the same at any congestion: that many on the smallest
roads, half of it on secondary and a quarter on primary ones. `toll` multiplies the tolls, or divides the value of time,
and can come with a fixed cost. None of the strengths is estimated: `compare` picks one for each county from the others.
"""

import dataclasses
import itertools
import sys
from contextlib import closing

import geopandas as gpd
import numpy as np
import openmatrix as omx
import pandas as pd
import static
import yaml
from aequilibrae.matrix import AequilibraeMatrix
from static import HERE, MODEL, SIZES, WORK

COSTS = {"shortest": ("avoid", 0), "avoid_half": ("avoid", 0.5), "avoid_1": ("avoid", 1), "avoid_2": ("avoid", 2),
         "designated_1.5": ("designated", 1.5), "designated_2": ("designated", 2),
         "fixed_half": ("fixed", 0.5), "fixed_1": ("fixed", 1), "fixed_2": ("fixed", 2),
         "toll_0": ("toll", 0), "toll_half": ("toll", 0.5), "toll_2": ("toll", 2),
         "toll_quarter": ("toll", 0.25), "toll_half_fixed_half": ("toll", 0.5, 0.5),
         "toll_half_fixed_1": ("toll", 0.5, 1), "toll_quarter_fixed_1": ("toll", 0.25, 1)}  # fmt: skip
FELT = dict.fromkeys(("motorway", "motorway_link", "trunk", "trunk_link", "centroid_connector", "station_connector"), 1)
FELT |= {"primary": 1.25, "secondary": 1.5}  # 2 on the others, as in trials/sao_paulo
PARTS = ("external", "gravity", "sequential", "balanced")


def trips_in(ids: np.ndarray, n: int, periods: list[str]) -> dict[str, dict[str, np.ndarray]]:
    trips = {size: {part: np.zeros((len(ids),) * 2) for part in PARTS} for size in SIZES}
    for period in periods:
        with static.saved("demand", period) as file:
            for size in SIZES:
                every = np.array(file[size], np.float64)
                trips[size]["gravity"][:n, :n] += every[:n, :n]
                every[:n, :n] = 0
                trips[size]["external"] += every
        for kind in PARTS[2:]:
            with omx.open_file(str(WORK / f"{kind}_{period}.omx")) as file:
                for size in SIZES:
                    trips[size][kind][:n, :n] += np.array(file[size])
    return trips


def day_trips(ids: np.ndarray, n: int, _: str) -> dict[str, dict[str, np.ndarray]]:
    return trips_in(ids, n, static.periods())


def designated(link_ids: pd.Series) -> np.ndarray:
    """Links along a designated route: a quarter, half and three quarters of the way, within 20 m of one"""
    crs = 26916
    routes = pd.read_parquet(MODEL.parent / "data/processed/traffic/idot_truck_routes.parquet")
    routes = gpd.GeoSeries.from_wkb(routes.geometry, crs=4326).to_crs(crs)
    links = gpd.read_file(HERE / "project/project_database.sqlite", layer="links", columns=["link_id"]).to_crs(crs)
    near = np.ones(len(links), bool)
    for part in (0.25, 0.5, 0.75):
        points = gpd.GeoDataFrame({"n": range(len(links))}, geometry=links.interpolate(part, normalized=True), crs=crs)
        found = gpd.sjoin_nearest(points, gpd.GeoDataFrame(geometry=routes, crs=crs), max_distance=20)
        near &= points.n.isin(found.n).to_numpy()
    return link_ids.isin(links.link_id[near]).to_numpy()


def load(names: list[str], parts: tuple[str, ...], trips_of, files: str, when: tuple = ("midday",)) -> None:
    """The trips of `trips_of(ids, zones, period)` on the paths of the congested times of each period of `when`"""
    sys.dont_write_bytecode = True  # in the model's folder
    sys.path.insert(0, str(MODEL / "run"))
    import sqlite3
    from types import SimpleNamespace

    from aequilibrae.project.project import Project
    from aequilibrae.traffic import TrafficAssignment, TrafficClass
    from road import RoadNetwork

    folder, n, counts = MODEL / "demand_model", len(static.zone_ids()), static.count_links()
    settings = yaml.safe_load((folder / "assignment.yml").read_text(encoding="utf-8"))
    centroids = pd.read_csv(MODEL / "inputs/centroids.csv")
    with static.saved("demand", "midday") as file:
        ids = np.array(list(file.mapping("main_index")), np.int64)
    known = [SimpleNamespace(name=name) for name in static.periods()]
    with Project.open(HERE / "project") as project:
        road = RoadNetwork(project, settings["road"], settings["vehicles"]["classes"], folder, ids, centroids, known, 3)
        for name, period in itertools.product(names, when):
            with closing(sqlite3.connect(f"file:{MODEL}/results_database.sqlite?mode=ro", uri=True)) as database:
                query = f"SELECT link_id, Congested_Time_AB ab, Congested_Time_BA ba FROM traffic_{period}_iter03"
                times = pd.read_sql(query, database).set_index("link_id")
            links, trips = road._links(SimpleNamespace(name=period)), trips_of(ids, n, period)
            (kind, strength, *fixed), smallness = COSTS[name], links.link_type.map(FELT).fillna(2.0)
            felt, extra = smallness.to_numpy() ** strength if kind == "avoid" else 1.0, 0
            if kind == "designated":
                free = links.link_type.isin([k for k, v in FELT.items() if v == 1]) | designated(links.link_id)
                felt = np.where(free, 1.0, strength)
                print(f"{free.mean():.0%} of the links are designated, motorways or trunk roads")
            elif kind == "fixed":
                fixed = [strength]
            elif kind == "toll":
                tolls = [column for column in links if column.startswith("toll_")]
                links = links.assign(**{column: links[column] * strength for column in tolls})
            for each in fixed:
                extra = each * (smallness - 1) * links.distance / 1000
            for way in ("ab", "ba"):
                minutes = links.link_id.map(times[way]).fillna(links[f"free_flow_time_{way}"])
                links[f"minutes_{way}"] = minutes * felt + extra
            classes = []
            for size in SIZES:
                matrix = AequilibraeMatrix(index=ids)
                for part, values in trips[size].items():
                    matrix[f"{size}_{part}"] = values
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
            at = f"_{period}" if len(when) > 1 else ""
            pd.DataFrame(rows).groupby(counts.count_id).sum().to_parquet(WORK / f"{files}_{name}{at}.parquet")
            print(name, period, "done", flush=True)


def assign(toll: float, fixed: float, period: str = "midday") -> None:
    """All vehicles of the period, with the trucks' tolls times `toll` and `fixed` minutes per km on small roads"""
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(MODEL / "run"))
    from types import SimpleNamespace

    from aequilibrae.project.project import Project
    from road import RoadNetwork

    folder = MODEL / "demand_model"
    settings = yaml.safe_load((folder / "assignment.yml").read_text(encoding="utf-8"))
    settings["road"] |= {"rgap": 1e-3, "max_iter": 100}
    classes = settings["vehicles"]["classes"]

    class Changed(RoadNetwork):
        def _links(self, period) -> pd.DataFrame:
            links = super()._links(period)
            small = (links.link_type.map(FELT).fillna(2.0) - 1) * links.distance / 1000
            for size in SIZES:
                spec = classes[size]
                for column in (f"toll_{spec['toll_class']}_{way}" for way in ("ab", "ba")):
                    links[column] = links[column] * toll + fixed * small * spec["value_of_time"] / 60
            return links

    centroids = pd.read_csv(MODEL / "inputs/centroids.csv")
    with static.saved("demand", period) as file:
        ids = np.array(list(file.mapping("main_index")), np.int64)
        names = [
            name for name in file.list_matrices() if name == "car" or name.startswith("car_vot") or name in classes
        ]
        demand = {name: np.array(file[name], np.float64) for name in names}
    print({name: round(float(values.sum())) for name, values in demand.items()}, flush=True)
    known = [SimpleNamespace(name=name) for name in static.periods()]
    with Project.open(HERE / "project") as project:
        road = Changed(project, settings["road"], classes, folder, ids, centroids, known, 3)
        flows, _, gaps = road.assign(SimpleNamespace(name=period), demand)
    print(gaps.tail(1).to_string())
    flows.to_parquet(WORK / f"assigned_{toll:g}_{fixed:g}.parquet")


def reassigned() -> None:
    """The trucks of midday of each `assign`, in and out of the region together, against the daily counts: one factor
    for all of them, fitted on the other counties, so only the places count. And their share of the counts on toll
    roads, other motorways and primary roads, over that on all roads."""
    counts, draw, rows = static.count_links(), np.random.default_rng(1), []
    known, tolls = pd.read_parquet(WORK / "routes_shortest.parquet"), pd.read_csv(MODEL / "inputs/tolls.csv")
    tolled = counts.link.isin(tolls.link_id[tolls.toll > 0]).groupby(counts.count_id).any()
    base = static.by_size(known, PARTS).set_index(["count_id", "size"])
    runs = sorted(WORK.glob("assigned_*.parquet"), key=lambda path: -float(path.stem.split("_")[1]))
    for size in SIZES:
        at, miss, about = base.xs(size, level="size"), {}, {}
        for path in runs:
            flows = pd.read_parquet(path)
            flows = flows if "link_id" not in flows else flows.set_index("link_id")
            ways = [flows[f"{size}_{way}"].reindex(counts.link).to_numpy() for way in ("ab", "ba")]
            model = pd.Series(np.where(counts.way > 0, *ways), counts.count_id).groupby(level=0).sum()
            here = at.assign(external=0.0, model=model.reindex(at.index))
            scaled = pd.Series(0.0, here.index)
            for one in here.county.unique():
                out = here.county == one
                scaled[out] = static.level(here[~out], "model") * here.model[out]
            miss[path.stem] = (np.sqrt(scaled) - np.sqrt(here.counted)) ** 2
            road = here.road_class.mask(tolled.reindex(here.index, fill_value=False), "toll road")
            total = here.groupby(road)[["model", "counted"]].sum()
            ratio = total.model / total.counted / (here.model.sum() / here.counted.sum())
            about[path.stem] = ratio[["toll road", "motorway", "primary"]].to_dict()
        sums = (
            pd.DataFrame(miss).groupby((at.county.astype(str) + at.road_name.astype(str)).to_numpy()).sum().to_numpy()
        )
        picks = np.stack([sums[draw.integers(0, len(sums), len(sums))].sum(0) for _ in range(500)])
        low, high = np.quantile(np.sqrt(picks / picks[:, :1]), [0.05, 0.95], axis=0)
        for k, (name, one) in enumerate(miss.items()):
            rows.append({"size": size, "run": name, "error": np.sqrt(one.mean()), "over as now, low": low[k],
                         "high": high[k]} | about[name])  # fmt: skip
    print(pd.DataFrame(rows).round(2).to_string(index=False))


def compare(by_period: bool) -> None:
    """The error is of square roots of volumes, with one factor for the local trucks fitted on the other counties.
    `chosen` takes, for each county, the cost with the least error in the others."""
    tables, ends = {}, [f"_{period}" for period in static.periods()] if by_period else [""]
    for name in (cost for cost in COSTS if all((WORK / f"routes_{cost}{end}.parquet").exists() for end in ends)):
        table = static.by_size(sum(pd.read_parquet(WORK / f"routes_{name}{end}.parquet") for end in ends), PARTS)
        tables[name] = table.set_index(["count_id", "size"])
    base, rows, draw = tables["shortest"], [], np.random.default_rng(1)
    for where, keep in (("all", base.local | True), ("local trucks", base.local)):
        for size in SIZES:
            at = keep & (base.index.get_level_values("size") == size)
            county = base.county[at].astype(str).to_numpy()
            for part in PARTS[1:]:
                miss, ratio = {}, {}
                for name, table in tables.items():
                    here = table[at]
                    scaled = np.zeros(len(here))
                    for one in np.unique(county):
                        out = county == one
                        scaled[out] = here.external[out] + static.level(here[~out], part) * here[part][out]
                    miss[name] = (np.sqrt(scaled) - np.sqrt(here.counted.to_numpy())) ** 2
                    ratio[name] = (here.external + here[part]).sum() / here.counted.sum()
                miss = pd.DataFrame(miss)
                total = miss.groupby(county).sum()
                best = {one: total.drop(index=one).sum().idxmin() for one in total.index}
                miss["chosen"] = [miss.loc[k, best[one]] for k, one in enumerate(county)]
                roads = (base.county[at].astype(str) + base.road_name[at].astype(str)).to_numpy()
                sums = miss.groupby(roads).sum().to_numpy()
                picks = np.stack([sums[draw.integers(0, len(sums), len(sums))].sum(0) for _ in range(500)])
                low, high = np.quantile(np.sqrt(picks / picks[:, :1]), [0.05, 0.95], axis=0)
                for k, name in enumerate(miss):
                    rows.append(
                        {"counts": where, "size": size, "model": part, "cost": name, "sites": len(miss),
                         "ratio": ratio.get(name), "error": np.sqrt(miss[name].mean()), "over shortest, low": low[k],
                         "high": high[k]}
                    )  # fmt: skip
                print(where, size, part, "chosen:", pd.Series(best).value_counts().to_dict())
    print(pd.DataFrame(rows).round(2).to_string(index=False))


if __name__ == "__main__":
    command, *rest = sys.argv[1:]
    if command == "load":
        load(rest or list(COSTS), PARTS, day_trips, "routes")
    elif command == "load_periods":
        load(rest, PARTS, lambda ids, n, period: trips_in(ids, n, [period]), "routes", tuple(static.periods()))
    elif command == "assign":
        assign(*map(float, rest))
    elif command == "reassigned":
        reassigned()
    else:
        compare(rest == ["periods"])
