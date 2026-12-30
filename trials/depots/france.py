"""The rules of depots.py in the other regions of France, which had no part in choosing them

python france.py prepare   # once: people, jobs with goods and place of each town
python france.py test
python france.py number    # the depots of a region, from the network's in the others and its people

There is no road network here: towns are points, distances are straight lines, and a town is half its width from itself.
"""

import sys
import warnings
import zipfile
from concurrent.futures import ProcessPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
from sites import WORK

RAW = "D:/OL/AequilibraE/Models/Lyon/data/raw/"
ADMIN = "ign_admin/extracted_ADMIN-EXPRESS-COG-CARTO"
GOODS = [
    f"{i:02d}" for i in (*range(10, 40), 45, 46, 49)
]  # industry, wholesale and road transport, without post and depots
NETWORKS = {  # as in depots.py, with GLS, and the rule of 3 depots or more in a region
    "La Poste": ("356000000", 50, 0.8),
    "TNT": ("973505357", 10, 0.5),
    "Chronopost": ("383960135", 10, 0.5),
    "DHL Express": ("494956774", 10, 0.5),
    "GLS": ("315334011", 10, 0.5),
    "Mondial Relay": ("385218631", 10, 0.8),
}
FEWEST = {"11": 10, "12": 20, "21": 50, "22": 100, "31": 200, "32": 250, "41": 500, "42": 1000, "51": 2000}
LYON = "84"  # the region of depots.py


def prepare() -> None:
    from pathlib import Path

    warnings.simplefilter("ignore")
    path = next(Path(RAW, ADMIN).rglob("*.gpkg"))
    towns = gpd.read_file(path, layer="commune")
    parts = gpd.read_file(path, layer="arrondissement_municipal")
    print(list(towns.columns), list(parts.columns))
    region = towns.set_index("code_insee").code_insee_de_la_region
    parts["code_insee_de_la_region"] = parts.code_insee_de_la_commune_de_rattach.map(region)
    towns = towns[~towns.code_insee.isin(parts.code_insee_de_la_commune_de_rattach)]
    out = pd.concat([towns, parts], ignore_index=True)
    out = out.assign(x=out.geometry.centroid.x, y=out.geometry.centroid.y, width=np.sqrt(out.geometry.area))
    out = out.rename(columns={"code_insee": "town", "code_insee_de_la_region": "region"})
    with zipfile.ZipFile(RAW + "insee/DS_FLORES_A88_2024_CSV_FR.zip") as archive:
        jobs = pd.read_csv(archive.open("DS_FLORES_A88_2024_data.csv"), sep=";", dtype={"GEO": str, "ACTIVITY": str})
    jobs = jobs[jobs.GEO_OBJECT.isin(["COM", "ARM"]) & (jobs.FLORES_MEASURE == "EMPL3112")]
    print(sorted(jobs.ACTIVITY.unique())[-8:], jobs.LEGAL_FORM_WITH_PUBLIC.unique())
    jobs = jobs[jobs.LEGAL_FORM_WITH_PUBLIC == "1T9X7"]
    two = jobs[jobs.ACTIVITY.str.fullmatch(r"\d\d")]
    out["jobs"] = out.town.map(two.groupby("GEO").OBS_VALUE.sum()).fillna(0)
    out["goods"] = out.town.map(two[two.ACTIVITY.isin(GOODS)].groupby("GEO").OBS_VALUE.sum()).fillna(0)
    out = out[["town", "region", "population", "jobs", "goods", "x", "y", "width"]]
    out.to_parquet(WORK / "towns.parquet")
    print(out.groupby("region")[["population", "jobs", "goods"]].agg("sum").round(), len(out))


def median(weight: np.ndarray, number: int, allowed: np.ndarray, km: np.ndarray, power: float) -> np.ndarray:
    """As in depots.py, with the distance to a power"""
    where = np.flatnonzero(allowed)
    cost = km[where] ** power * weight.astype(np.float32)
    chosen, best = [], np.full(len(weight), np.inf, np.float32)
    for _ in range(number):
        chosen.append(int(np.minimum(cost, best).sum(1).argmin()))
        best = np.minimum(best, cost[chosen[-1]])
    better = True
    while better:
        better = False
        for i in range(number):
            total = np.minimum(cost, cost[chosen[:i] + chosen[i + 1 :]].min(0)).sum(1)
            new = int(total.argmin())
            if total[new] < total[chosen[i]] * (1 - 1e-6):
                chosen[i], better = new, True
    return where[chosen]


def one(job: tuple[str, str, np.ndarray]) -> list[dict]:
    """The ways to make the depots of a network in a region, against the real ones"""
    region, network, truth = job
    towns = pd.read_parquet(WORK / "towns.parquet")
    towns = towns[towns.region == region].reset_index(drop=True)
    x, y = towns.x.to_numpy(np.float32) / 1000, towns.y.to_numpy(np.float32) / 1000
    km = np.hypot(x[:, None] - x, y[:, None] - y)
    np.fill_diagonal(km, towns.width / 2000)
    share, number = NETWORKS[network][2], len(truth)
    weight = (
        share * towns.population / towns.population.sum() + (1 - share) * towns.jobs / towns.jobs.sum()
    ).to_numpy()
    allowed = (towns.goods >= towns.goods.quantile(0.75)).to_numpy()
    size = (towns.goods / towns.goods.sum()).to_numpy()
    tries = [("real", truth)]
    tries += [
        ("drawn by goods jobs", np.random.default_rng(s).choice(len(size), number, replace=False, p=size))
        for s in range(10)
    ]
    tries += [(f"least km, power {p}", median(weight, number, allowed, km, p)) for p in (1, 0.5, 0.25)]
    every, right = np.arange(len(weight)), truth[km[truth].argmin(0)]
    near = km[right, every]
    dense = weight / towns.width**2  # a fifth of the parcels, where they are densest
    order = np.argsort(-dense)
    core = order[np.cumsum(weight[order]) <= 0.33]
    rows = []
    for way, depots in tries:
        mine = depots[km[depots].argmin(0)]
        rows.append({
            "region": region,
            "network": network,
            "depots": number,
            "way": way,
            "km": (weight * km[mine, every]).sum() / (weight * near).sum(),
            "km off": (weight * np.abs(km[mine, every] - near)).sum() / (weight * near).sum(),
            "km to real": km[np.ix_(truth, depots)].min(1).mean(),
            "within 15 km of the dense third": (km[np.ix_(depots, core)].min(1) < 15).mean(),
        })  # fmt: skip
    return rows


def test() -> None:
    towns = pd.read_parquet(WORK / "towns.parquet")
    towns["row"] = towns.groupby("region").cumcount()
    sites = pd.read_parquet(WORK / "register.parquet")
    name = {siren: network for network, (siren, _, _) in NETWORKS.items()}
    sites = sites.assign(network=sites.siren.map(name), fewest=sites.band.map(FEWEST)).dropna(
        subset=["network", "fewest"]
    )
    sites = sites[sites.fewest >= sites.network.map({n: v[1] for n, v in NETWORKS.items()})]
    sites = sites[sites.naf.str[:2].isin(["49", "52", "53"])].drop_duplicates(["network", "commune"])
    sites = sites.merge(towns[["town", "region", "row"]], left_on="commune", right_on="town")
    jobs = [
        (r, n, s.row.to_numpy()) for (r, n), s in sites.groupby(["region", "network"]) if len(s) >= 3 and int(r) > 10
    ]
    jobs.sort(key=lambda job: -len(job[2]))
    with ProcessPoolExecutor(10) as pool:
        out = pd.DataFrame([row for rows in pool.map(one, jobs) for row in rows])
    out.to_parquet(WORK / "france.parquet")
    out["where"] = np.where(out.region == LYON, "Lyon's region", "the others")
    cells = out.groupby(["where", "network", "region", "way"], sort=False).mean(numeric_only=True).reset_index()
    print(cells.drop_duplicates(["network", "region"]).groupby("where").size().to_dict(), "networks by region")
    columns = ["km", "km off", "km to real", "within 15 km of the dense third"]
    print(cells.groupby(["where", "way"], sort=False)[columns].mean().round(2).to_string())
    print(
        cells[cells["where"] == "the others"]
        .groupby(["network", "way"], sort=False)[["depots", *columns]]
        .mean()
        .round(2)
        .to_string()
    )
    wide = cells[cells["where"] == "the others"].pivot(index=["network", "region"], columns="way", values="km off")
    print("cases in which the error of least km, power 0.5, is under that of:")
    print(
        {
            way: f"{(wide['least km, power 0.5'] < wide[way]).sum()} of {len(wide)}"
            for way in wide
            if way != "least km, power 0.5"
        }
    )


def number() -> None:
    towns = pd.read_parquet(WORK / "towns.parquet")
    people = towns[towns.region != "94"].groupby("region").population.sum()
    sites = pd.read_parquet(WORK / "register.parquet")
    name = {siren: network for network, (siren, _, _) in NETWORKS.items()}
    sites = sites.assign(network=sites.siren.map(name), fewest=sites.band.map(FEWEST)).dropna(
        subset=["network", "fewest"]
    )
    sites = sites[sites.fewest >= sites.network.map({n: v[1] for n, v in NETWORKS.items()})]
    sites = sites[sites.naf.str[:2].isin(["49", "52", "53"])].drop_duplicates(["network", "commune"])
    sites["region"] = sites.commune.map(towns.set_index("town").region)
    found = (
        sites.groupby(["network", "region"]).size().unstack(fill_value=0).reindex(columns=people.index, fill_value=0)
    )
    rest = found.sum(axis=1).to_numpy()[:, None] - found
    expected = rest * people / (people.sum() - people)
    print(found.to_string())
    print(expected.round(1).to_string())
    off = (expected - found).abs().sum(axis=1) / found.sum(axis=1)
    print("mean error over the mean number:", off.round(2).to_dict())


if __name__ == "__main__":
    {"prepare": prepare, "test": test, "number": number}[sys.argv[1]]()
