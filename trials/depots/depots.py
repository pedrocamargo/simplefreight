"""Hide the real depots of parcel networks, make them again in several ways, and compare the van km

python sites.py extract   # once, about a minute
python depots.py network  # once: the roads as a graph, and the zone of each node
python depots.py number   # how many depots a network has here, from its number in the rest of the country
python depots.py territories  # the real depots without territories, as planned tours choose their stops today
python depots.py package      # synthesise_depots against the search of this file (from scripts/dev.bat, as tours)
python depots.py tours        # whole van tours by the package, with a made-up level of parcels
python depots.py place [b2c|b2b]   # the test; the other word gives all parcels to households or to firms

Both kinds of tour share the drive from the depot to the area of delivery, which is what the place of the depot changes.
So the measure is the km of that drive (the stem), on the roads of the Lyon model by free-flow time, by zone crossed.
"""

import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import cache

import geopandas as gpd
import numpy as np
import openmatrix as omx
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from sites import REGION, WORK

LYON = "D:/OL/AequilibraE/Models/Lyon/"
DATABASE = f"file:{LYON}project/project_database.sqlite?mode=ro"
# company number, the fewest jobs of a depot, and the share of its parcels that go to households (assumed)
NETWORKS = {
    "La Poste": ("356000000", 50, 0.8),
    "TNT": ("973505357", 10, 0.5),
    "Chronopost": ("383960135", 10, 0.5),
    "Mondial Relay": ("385218631", 10, 0.8),
}
FEWEST = {"11": 10, "12": 20, "21": 50, "22": 100, "31": 200, "32": 250, "41": 500, "42": 1000, "51": 2000}
SEEDS = 20


@cache
def zones() -> pd.DataFrame:
    """The zones of the region, in the order of the skims"""
    query = "select zone_id, district, population, households, employment, emp_industrial from zones where internal=1"
    out = pd.read_sql(query, sqlite3.connect(DATABASE, uri=True)).sort_values("zone_id").reset_index(drop=True)
    firms = pd.read_parquet(LYON + "data/processed/landuse/establishments.parquet", columns=["x", "y", "naf", "jobs"])
    firms = firms[firms.naf.str[:2].isin(["49", "50", "51", "52", "53"]) & firms.x.notna()]
    jobs = located(firms).groupby("zone_id").jobs.sum()
    return out.assign(transport=out.zone_id.map(jobs).fillna(0.0))


def located(points: pd.DataFrame) -> pd.DataFrame:
    """Points with x and y, with the zone that holds them"""
    shapes = gpd.read_file(LYON + "data/processed/zones.gpkg", columns=["zone_id"])[["zone_id", "geometry"]]
    points = gpd.GeoDataFrame(points, geometry=gpd.points_from_xy(points.x, points.y), crs=shapes.crs)
    return points.sjoin(shapes, predicate="within").drop(columns=["geometry", "index_right"])


def sites(within: bool = True) -> pd.DataFrame:
    """Sites of the networks with enough jobs, one by town: in the region, or in the rest of the country"""
    sites = pd.read_parquet(WORK / "register.parquet")
    sites = sites[sites.commune.str[:2].isin(REGION) == within]
    name = {siren: network for network, (siren, _, _) in NETWORKS.items()}
    sites = sites.assign(network=sites.siren.map(name), fewest=sites.band.map(FEWEST)).dropna(
        subset=["network", "fewest"]
    )
    sites = sites[sites.fewest >= sites.network.map({n: v[1] for n, v in NETWORKS.items()})]
    sites = sites[sites.naf.str[:2].isin(["49", "52", "53"])]  # not head offices and call centres
    return sites.sort_values("fewest", ascending=False).drop_duplicates(["network", "commune"])


@cache
def real() -> dict[str, np.ndarray]:
    """The zones of the real depots of each network, as rows of `zones`"""
    where = pd.read_parquet(LYON + "data/processed/landuse/establishments.parquet", columns=["siret", "x", "y"])
    found = located(sites().merge(where, on="siret").dropna(subset=["x"]))
    row = pd.Series(np.arange(len(zones())), zones().zone_id)
    return {n: np.unique(row.reindex(found[found.network == n].zone_id).dropna().astype(int)) for n in NETWORKS}


@cache
def skims() -> tuple[np.ndarray, np.ndarray]:
    """Minutes and km between the zones at midday"""
    with omx.open_file(LYON + "project/matrices/skims_road_midday_iter02.omx") as skims:
        ids = np.array(list(skims.mapping("main_index")))
        row = np.searchsorted(ids, zones().zone_id)
        time, km = (np.array(skims[name], np.float32)[np.ix_(row, row)] for name in ("time", "distance"))
    return np.nan_to_num(time, posinf=1e4), np.nan_to_num(km, posinf=1e4)


def parcels(network: str, households: float | None = None) -> np.ndarray:
    """The share of the network's parcels in each zone"""
    share = NETWORKS[network][2] if households is None else households
    z = zones()
    return (share * z.households / z.households.sum() + (1 - share) * z.employment / z.employment.sum()).to_numpy()


# ---- Ways to make the depots


def draw(size: np.ndarray, number: int, seed: int) -> np.ndarray:
    """Depots as the firms are made today: zones by chance, in proportion to their jobs"""
    return np.sort(np.random.default_rng(seed).choice(len(size), number, replace=False, p=size / size.sum()))


def median(weight: np.ndarray, number: int, allowed: np.ndarray, power: float) -> np.ndarray:
    """The zones, among those `allowed`, that keep the parcels' minutes to the nearest depot, to a `power`, least

    One by one, each where it saves most, and then moves of one depot as long as one helps (Teitz and Bart 1968). A
    power under 1 cares less for the farthest zones, and has more depots where parcels are dense.
    """
    where = np.flatnonzero(allowed)
    cost = skims()[0][where] ** power * weight.astype(np.float32)
    chosen, best = [], np.full(len(weight), np.inf, np.float32)
    for _ in range(number):
        chosen.append(int(np.minimum(cost, best).sum(1).argmin()))
        best = np.minimum(best, cost[chosen[-1]])
    better = number > 0
    while better:
        better = False
        for i in range(number):
            others = cost[chosen[:i] + chosen[i + 1 :]].min(0) if number > 1 else np.full_like(best, 1e9)
            total = np.minimum(cost, others).sum(1)
            new = int(total.argmin())
            if total[new] < total[chosen[i]] * (1 - 1e-6):
                chosen[i], better = new, True
    return np.sort(where[chosen])


def ways(network: str, households: float | None, pool: ProcessPoolExecutor) -> dict[str, list[np.ndarray]]:
    z, number, weight = zones(), len(real()[network]), parcels(network, households)
    seeds = range(5 if number > 50 else SEEDS)
    allowed = (z.emp_industrial >= z.emp_industrial.quantile(0.75)).to_numpy()
    return {
        "real": [real()[network]],
        "drawn by industrial jobs": [draw(z.emp_industrial.to_numpy(), number, s) for s in seeds],
        "drawn by transport jobs": [draw(z.transport.to_numpy(), number, s) for s in seeds],
        **{f"least time, power {p}": [pool.submit(median, weight, number, allowed, p)] for p in (1, 0.5, 0.25)},
    }


# ---- The km of the stem on the roads


def network() -> None:
    connection = sqlite3.connect(DATABASE, uri=True)
    links = pd.read_sql(
        "select a_node, b_node, direction, distance, free_flow_time as minutes from links where modes like '%c%'",
        connection,
    )
    links["minutes"] = pd.to_numeric(links.minutes, errors="coerce").fillna(links.distance / 500)
    ahead = links[links.direction >= 0].rename(columns={"a_node": "a", "b_node": "b"})
    back = links[links.direction <= 0].rename(columns={"b_node": "a", "a_node": "b"})
    edges = (
        pd.concat([ahead, back])[["a", "b", "distance", "minutes"]].sort_values("minutes").drop_duplicates(["a", "b"])
    )
    nodes = gpd.read_file(
        LYON + "project/project_database.sqlite", layer="nodes", columns=["node_id"], engine="pyogrio"
    )
    nodes = located(
        pd.DataFrame({"node": nodes.node_id, "x": nodes.to_crs(2154).geometry.x, "y": nodes.to_crs(2154).geometry.y})
    )
    ids = np.unique(np.concatenate([edges.a, edges.b]))
    nodes = nodes.drop_duplicates("node")  # some are on the border of two zones
    zone_of = pd.Series(nodes.zone_id.to_numpy(), nodes.node).reindex(ids).fillna(-1).to_numpy(int)
    a, b = np.searchsorted(ids, edges.a), np.searchsorted(ids, edges.b)
    centroid = np.isin(ids, zones().zone_id)
    a = np.where(centroid[a], a + len(ids), a)  # paths start at a zone but never cross one
    np.savez(
        WORK / "network.npz",
        ids=ids,
        a=a,
        b=b,
        km=edges.distance / 1000,
        minutes=edges.minutes.clip(1e-4),
        zone=zone_of,
    )
    print(len(ids), "nodes", len(edges), "edges; nodes outside the zones", (zone_of < 0).sum())


@cache
def graph():
    n = np.load(WORK / "network.npz")
    size = 2 * len(n["ids"])
    km = csr_matrix((n["km"], (n["a"], n["b"])), (size, size))
    return n["ids"], n["zone"], csr_matrix((n["minutes"], (n["a"], n["b"])), (size, size)), km


def stem(job: tuple[int, np.ndarray, np.ndarray]) -> np.ndarray:
    """km by zone crossed, there and back, from one depot to the zones it serves"""
    depot, served, weight = job
    ids, zone, minutes, km = graph()
    start = np.searchsorted(ids, zones().zone_id[depot]) + len(ids)
    before = dijkstra(minutes, indices=start, return_predecessors=True)[1]
    at, load = np.searchsorted(ids, zones().zone_id.to_numpy()[served]), weight.copy()
    out = np.zeros(zone.max() + 2)  # the last for nodes outside the zones
    while len(at):
        came = before[at]
        on = came >= 0
        at, came, load = at[on], came[on], load[on]
        if len(at):
            np.add.at(out, zone[at], 2 * load * np.asarray(km[came, at]).ravel())
        at = came
        going = at < len(ids)
        at, load = at[going], load[going]
    return out


def jobs(depots: np.ndarray, weight: np.ndarray) -> list:
    """A job of `stem` by depot: each zone is served by the nearest one"""
    nearest = depots[skims()[0][depots].argmin(0)]
    return [(d, np.flatnonzero(nearest == d), weight[nearest == d]) for d in depots]


# ---- Tests


def tours(stops: int = 50_000, most: int = 100, stop_minutes: float = 2.0, hours: float = 10.0) -> None:
    """km of whole tours: the drive to the area and the way between stops. The level of parcels is made up"""
    made = package()
    from simplefreight import _engine

    time, km = (np.ascontiguousarray(skim) for skim in skims())
    n = len(time)
    alt, ids = _engine.alt_keys(zones().zone_id.to_numpy()), zones().zone_id.to_numpy(np.int64)

    def drive(depots: np.ndarray, weight: np.ndarray, own: bool, beta: float) -> tuple[float, int, int]:
        nearest = depots[time[depots].argmin(0)].astype(np.int32)
        keys = _engine.chooser_keys(0, 1, 1, ids, np.zeros(n, np.int64))
        here = np.floor(stops * weight + _engine.uniforms(keys)).astype(np.int64)
        if not own:
            here = np.bincount(nearest, here, n).astype(np.int64)
        base, _, trips, left = _engine.plan(
            here, nearest if own else None, time, weight, alt, ids, beta, stop_minutes, 60 * hours, most, np.zeros(24),
            np.zeros(24, np.int8), [time], np.zeros((1, n), np.uint8), 0, 1,
        )  # fmt: skip
        return km[trips[1], trips[2]].sum(), len(base), left

    for network in NETWORKS:
        weight, depots = parcels(network), real()[network]
        cases = {
            "real, territories": (depots, True, 0.0),
            "real, no territories": (depots, False, coefficient(depots, weight)[0]),
            "drawn": (draw(zones().emp_industrial.to_numpy(), len(depots), 0), True, 0.0),
            "drawn, another seed": (draw(zones().emp_industrial.to_numpy(), len(depots), 1), True, 0.0),
            "synthesise_depots": (made[network], True, 0.0),
        }
        for case, (where, own, beta) in cases.items():
            total, count, left = drive(where, weight, own, beta)
            if case == "real, territories":
                first = total
            print(
                f"{network:14s}{case:24s} km {total:9,.0f} {total / first:5.2f}"
                f" | tours {count:5d} | km a tour {total / count:5.0f} | unserved {left}"
            )


def package() -> dict[str, np.ndarray]:
    """The depots by `synthesise_depots`, as rows of `zones`"""
    from time import perf_counter

    from aequilibrae.matrix import AequilibraeMatrix

    from simplefreight.synthesis import synthesise_depots

    z, time = zones().set_index("zone_id"), skims()[0]
    skim = AequilibraeMatrix(index=z.index.to_numpy())
    skim.update({"time": time.astype(np.float64)})
    start = perf_counter()
    table = synthesise_depots(
        pd.DataFrame({network: parcels(network) for network in NETWORKS}, z.index),
        skim,
        number={network: len(depots) for network, depots in real().items()},
        sites=z.index[z.emp_industrial >= z.emp_industrial.quantile(0.75)],
    )
    print(f"the four networks in {perf_counter() - start:.2f} s")
    before = pd.read_parquet(WORK / "place_depots.parquet").query("way == 'least time, power 0.5'")
    made = {}
    for network in NETWORKS:
        made[network] = z.index.get_indexer(table[network].unique())
        old = z.index.get_indexer(before[before.network == network].zone_id)
        weight = parcels(network)
        cost, was = ((weight * np.sqrt(time[depots].min(0))).sum() for depots in (made[network], old))
        same = len(np.intersect1d(made[network], old))
        print(f"{network:14s} {len(made[network])} depots, {same} as before; cost {cost / was:.4f} of before")
    return made


def number() -> None:
    inside, outside = sites(), sites(within=False)
    people = zones().population.sum()
    rest = 66.0e6 - people  # metropolitan France, 2023
    print(f"{people / 1e6:.2f} million people in the region")
    out = pd.DataFrame({"elsewhere": outside.groupby("network").size(), "here": inside.groupby("network").size()})
    out["expected here"] = (out.elsewhere * people / rest).round(1)
    out["zones"] = pd.Series({n: len(z) for n, z in real().items()})
    print(out.reindex(NETWORKS).to_string())


def place(households: float | None = None) -> None:
    z, (_, km) = zones(), skims()
    work, tasks = [], []
    with ProcessPoolExecutor(5) as pool:
        made = {network: ways(network, households, pool) for network in NETWORKS}
        for network in NETWORKS:
            for way, tries in made[network].items():
                for seed, depots in enumerate(tries):
                    depots = depots if isinstance(depots, np.ndarray) else depots.result()
                    mine = jobs(depots, parcels(network, households))
                    work.append((network, way, seed, depots, len(tasks), len(tasks) + len(mine)))
                    tasks += mine
        loads = np.array(list(pool.map(stem, tasks, chunksize=16)))
    rows, by_zone = [], {}
    for network, way, seed, depots, first, last in work:
        load, weight = loads[first:last].sum(0), parcels(network, households)
        by_zone[network, way, seed] = load
        base, truth = by_zone[network, "real", 0], real()[network]
        nearest, right = depots[skims()[0][depots].argmin(0)], truth[skims()[0][truth].argmin(0)]
        d = z.district.to_numpy()
        share, was = (np.bincount(d[n] * 100 + d, weight, 10000) for n in (nearest, right))
        rows.append({
            "network": network,
            "depots": len(truth),
            "way": way,
            "km": load.sum() / base.sum(),
            "km by zone": np.abs(load - base).sum() / base.sum(),
            "other start": np.abs(share - was).sum() / 2,
            "km to real": np.mean(km[np.ix_(truth, depots)].min(1)),
        })  # fmt: skip
    out = pd.DataFrame(rows)
    name = "place" if households is None else f"place_{households:.0f}"
    out.to_parquet(WORK / f"{name}.parquet")
    chosen = [(n, w, s, int(i)) for n, w, s, depots, _, _ in work if s == 0 for i in z.zone_id[depots]]
    pd.DataFrame(chosen, columns=["network", "way", "seed", "zone_id"]).to_parquet(WORK / f"{name}_depots.parquet")
    show = out.groupby(["network", "depots", "way"], sort=False)[["km", "km by zone", "other start", "km to real"]]
    print(show.mean().round(2).to_string())
    drawn = out[out.way.str.startswith("drawn")].groupby(["network", "way"], sort=False)["km"].quantile([0.05, 0.95])
    print(drawn.unstack().round(2).to_string())
    every = pd.DataFrame({k: v for k, v in by_zone.items() if k[2] == 0 or k[1].startswith("drawn")})
    every = every.T.groupby(level=[1, 2], sort=False).sum().T  # the networks together, with as many parcels each
    base = every["real", 0]
    total = pd.DataFrame(
        {"km": every.sum() / base.sum(), "km by zone": every.sub(base, axis=0).abs().sum() / base.sum()}
    )
    print("all networks\n", total.groupby(level=0, sort=False).mean().round(2).to_string())


def coefficient(depots: np.ndarray, weight: np.ndarray) -> tuple[float, np.ndarray]:
    """The coefficient of time with which stops in any zone are as far as with territories, and the stops by depot"""
    time = skims()[0]
    mine = jobs(depots, weight)
    own = np.array([w.sum() for _, _, w in mine])
    near = sum((w * time[d, s]).sum() for d, s, w in mine)  # the mean minutes, as own sums to 1
    low, high = -2.0, 0.0
    for _ in range(40):
        middle = (low + high) / 2
        share = weight * np.exp(middle * time[depots])
        share *= (own / share.sum(1))[:, None]
        low, high = (middle, high) if (share * time[depots]).sum() < near else (low, middle)
    return middle, share


def territories() -> None:
    """Each real depot has the parcels of its territory, but its stops may be in any zone, by parcels and minutes"""
    time, km = skims()
    for network, depots in real().items():
        weight = parcels(network)
        mine = jobs(depots, weight)
        middle, share = coefficient(depots, weight)
        got = share.sum(0)
        every = np.arange(len(weight))
        base = sum(stem(job) for job in mine)
        load = sum(stem((d, every, share[i])) for i, d in enumerate(depots))
        nearest = time[depots].argmin(0)
        outside = 1 - share[nearest, every].sum()
        print(
            f"{network:15s} {middle:6.3f} a minute | km {load.sum() / base.sum():.2f}"
            f" | km by zone off {np.abs(load - base).sum() / base.sum():.0%}"
            f" | stops in another depot's territory {outside:.0%}"
            f" | parcels in the wrong zone {np.abs(got - weight).sum() / 2:.0%}"
        )


if __name__ == "__main__":
    what, *more = sys.argv[1:]
    if what == "place":
        place({"b2c": 1.0, "b2b": 0.0}[more[0]] if more else None)
    else:
        {f.__name__: f for f in (network, number, territories, package, tours)}[what]()
