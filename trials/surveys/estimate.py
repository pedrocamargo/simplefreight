"""simplefreight's own formulas, estimated from the work tours of household surveys (work_tours.py)

python estimate.py toowoomba|chicago; python estimate.py transfer

- Next stop: a logit over all the zones of the size of each (households plus jobs by kind, each with a weight), the
  midday minutes to it and those from it to where the tour ends.
- Go on: after each work stop, whether another follows, by the hours since the start.

Standard errors are clustered by person. The stops of the day's sample, without weights. `transfer` tries the values
estimated in one city, those of the Swiss model of light commercial vehicles (ARE, 2024; no licence, so it stays here)
and the ones made up for the trial on the stops of the other city.
"""

import sqlite3
import sys
from contextlib import closing

import geopandas as gpd
import numpy as np
import openmatrix as omx
import pandas as pd
from scipy.optimize import minimize
from work_tours import MODELS, WORK

sys.path.insert(0, "../chicago")
TRIAL = "../toowoomba/runs/tours_goods"
GROUPS = {
    "all": lambda m: m.person.notna(),
    "vans, utes and pickups": lambda m: m.vehicle.isin(["van", "pickup"]),
    "trades": lambda m: m.trade == "trades",
    "care": lambda m: m.trade == "care",
    "professionals and managers": lambda m: m.trade.isin(["professionals", "managers"]),
    "sales and office": lambda m: m.trade == "sales and office",
}


def region(survey: str, moves: pd.DataFrame):
    """The stops with their zones, minutes between zones, and the zones' households, jobs and kind of density"""
    if survey == "chicago":
        import rates
        import static

        table = rates.zone_table()
        jobs = {"goods": ["construction", "manufacturing", "wholesale", "transport"],
                "retail": ["retail", "food_leisure"],
                "health_education": ["health", "education"], "office": ["office", "government", "other"]}  # fmt: skip
        zones = pd.DataFrame({"households": table.households} | {k: table[v].sum(axis=1) for k, v in jobs.items()})
        shapes = gpd.read_file("../chicago/project/project_database.sqlite", layer="zones", columns=["zone_id"])
        for ends, lon, lat in (("from_zone", "from_longitude", "from_latitude"), ("zone", "longitude", "latitude")):
            points = gpd.GeoDataFrame(geometry=gpd.points_from_xy(moves[lon], moves[lat]), index=moves.index, crs=4326)
            found = gpd.sjoin(points.to_crs(shapes.crs), shapes, predicate="within").zone_id
            moves[ends] = found[~found.index.duplicated()].reindex(moves.index)
        with static.saved("skims_road", "midday") as file:
            minutes = np.array(file["time"][: len(zones), : len(zones)], np.float64)
        return moves, minutes, zones, table.density
    with closing(sqlite3.connect(f"file:{TRIAL}/project_database.sqlite?mode=ro", uri=True)) as database:
        table = pd.read_sql("SELECT * FROM zones", database).set_index("zone_id").sort_index()
    zones = table[["households", "emp_industrial", "emp_retail", "emp_service", "emp_office"]].astype(float)
    zones.columns = ["households", "goods", "retail", "health_education", "office"]
    trips = pd.read_parquet(MODELS / "hobart/data/raw/qhts_toowoomba/hts_trips.parquet")
    of = pd.concat(
        [trips[[f"{e}_sa1_2016", f"{e}_zone"]].set_axis(["sa1", "zone"], axis=1) for e in ("origin", "destination")]
    )
    of = of.groupby("sa1").zone.agg(lambda zone: zone.mode()[0])
    moves["from_zone"], moves["zone"] = moves.origin.map(of), moves.destination.map(of)
    people = table.persons / table.area_km2
    work = zones[["goods", "retail", "health_education", "office"]].sum(axis=1) / table.area_km2
    density = np.select(
        [(people <= 100) & (work <= 100), people >= 2 * work, work <= 3000], ["low", "homes", "between"], "jobs"
    )
    with omx.open_file(f"{TRIAL}/matrices/skims_road_midday_iter03.omx") as file:
        at = [file.mapping(file.list_mappings()[0])[zone] for zone in zones.index]
        minutes = np.array(file["time"])[np.ix_(at, at)].astype(np.float64)
    return moves, minutes, zones, pd.Series(density, zones.index)


def next_stop_logit(stops: pd.DataFrame, minutes: np.ndarray, zones: pd.DataFrame, kinds: pd.DataFrame):
    """Minus its log likelihood and the scores, by parameters: the logs of the weights of jobs over those of households,
    the coefficients of the minutes and of those to the end, and the constants of `kinds`, 0 and 1 by zone"""
    index = zones.index
    start, chosen, end = (index.get_indexer(stops[name]) for name in ("from_zone", "zone", "end_zone"))
    size, there, back = zones.to_numpy(), minutes[start], minutes[:, end].T
    k, n = size.shape[1] - 1, len(stops)

    def parts(theta):
        weights = np.r_[1, np.exp(theta[:k])]
        total = size @ weights + 1e-9
        fixed = np.column_stack([size[:, 1:] * weights[1:] / total[:, None], kinds.to_numpy(float)])
        utility = np.log(total) + kinds.to_numpy(float) @ theta[k + 2 :] + theta[k] * there + theta[k + 1] * back
        utility -= utility.max(1, keepdims=True)
        p = np.exp(utility)
        p /= p.sum(1, keepdims=True)
        rows = np.arange(n)
        score = np.empty((n, len(theta)))
        mean = p @ fixed
        score[:, :k], score[:, k + 2 :] = (fixed[chosen] - mean)[:, :k], (fixed[chosen] - mean)[:, k:]
        score[:, k] = there[rows, chosen] - (p * there).sum(1)
        score[:, k + 1] = back[rows, chosen] - (p * back).sum(1)
        return -np.log(p[rows, chosen]).sum(), score

    return parts


def next_stop(stops: pd.DataFrame, minutes: np.ndarray, zones: pd.DataFrame, kinds: pd.DataFrame) -> dict[str, tuple]:
    parts, k = next_stop_logit(stops, minutes, zones, kinds), zones.shape[1] - 1
    names = [*zones.columns[1:], "minutes", "minutes to the end", *kinds.columns]
    first = np.r_[np.zeros(k), -0.05, -0.03, np.zeros(kinds.shape[1])]
    bounds = [(-6, 6)] * k + [(None, None)] * (2 + kinds.shape[1])
    fit = minimize(lambda x: (lambda f: (f[0], -f[1].sum(0)))(parts(x)), first, jac=True, bounds=bounds)
    out = with_errors(names, fit.x, lambda x: parts(x)[1], stops.person)
    for name in zones.columns[1:]:
        value, error = out[name]
        out[name] = (np.exp(value), np.exp(value) * error)
    out["fit"] = (1 - fit.fun / (len(stops) * np.log(len(zones))), len(stops))
    return out


def go_on(stops: pd.DataFrame, columns: list[str]) -> dict[str, tuple]:
    x, y = np.column_stack([np.ones(len(stops)), stops[columns]]), stops.goes_on.to_numpy(float)
    score = lambda b: (y - 1 / (1 + np.exp(-x @ b)))[:, None] * x  # noqa: E731
    fit = minimize(
        lambda b: (np.logaddexp(0, x @ b).sum() - y @ x @ b, -score(b).sum(0)), np.zeros(x.shape[1]), jac=True
    )
    return with_errors(["constant", *columns], fit.x, score, stops.person) | {"goes on": (y.mean(), len(y))}


def with_errors(names, theta, score, cluster) -> dict[str, tuple]:
    step = 1e-5
    hessian = np.stack(
        [(score(theta + e).sum(0) - score(theta - e).sum(0)) / (2 * step) for e in np.eye(len(theta)) * step]
    )
    bread = np.linalg.pinv(hessian)
    by_person = pd.DataFrame(score(theta)).groupby(cluster.to_numpy()).sum().to_numpy()
    errors = np.sqrt(np.diag(bread @ (by_person.T @ by_person) @ bread))
    return {name: (float(b), float(e)) for name, b, e in zip(names, theta, errors, strict=True)}


def read(survey: str):
    """The work stops of the survey, those with their zones in the region, minutes, zones and kinds of density"""
    moves = pd.read_parquet(WORK / f"{survey}.parquet").sort_values(["tour", "rank"])
    moves, minutes, zones, density = region(survey, moves)
    moves["end_zone"] = moves.groupby("tour").zone.transform("last").where(moves.closed)
    moves["hours"] = (moves.arrives + moves.stays.fillna(0) - moves.groupby("tour").leaves.transform("first")) / 60
    visits = moves[moves.place == "visit"].copy()
    visits["goes_on"] = visits.groupby("tour").cumcount(ascending=False) > 0
    inside = [visits[name].isin(zones.index) for name in ("from_zone", "zone", "end_zone")]
    kinds = pd.DataFrame({name: density == name for name in ("low", "homes", "between")})
    return visits, visits[np.logical_and.reduce(inside)], minutes, zones, kinds


def transfer() -> None:
    """Fit of the next stop (1 less its log likelihood over that of equal chances), mean log likelihood of going on"""
    data = {survey: read(survey) for survey in ("chicago", "toowoomba")}
    log = lambda *weights: np.log(np.maximum(weights, 1e-6))  # noqa: E731
    stop = {"no time, all the same size": np.r_[log(1, 1, 1, 1), 0, 0, 0, 0, 0],
            "made up: trades": np.r_[log(0.5, 0.5, 0, 0), -0.08, -0.03, 0, 0, 0],
            "made up: services": np.r_[log(0, 2, 2, 2), -0.08, -0.03, 0, 0, 0],
            # people + 0.84 jobs, 2.5 people a household; 9.07 per 100 CHF, at 29 CHF an hour and 0.56 a km at 40 km/h
            "Swiss: construction": np.r_[log(*[0.84 / 2.5] * 4), -0.078, 0, 1.59, 0.55, 0.46],
            "Swiss: administration": np.r_[log(*[0.63 / 2.5] * 4), -0.079, 0, 0.94, 0.53, 0.61]}  # fmt: skip
    on = {"made up: trades": (1.5, -0.25), "made up: services": (1.8, -0.35)}
    for survey, (visits, known, minutes, zones, kinds) in data.items():
        found = next_stop(known, minutes, zones, kinds)
        plain = next_stop(known, minutes, zones, kinds[[]])
        weights = log(*(found[name][0] for name in zones.columns[1:]))
        stop[f"{survey}, with density"] = np.r_[weights, [found[n][0] for n in (*list(found)[4:6], *kinds)]]
        weights = log(*(plain[name][0] for name in zones.columns[1:]))
        stop[survey] = np.r_[weights, [plain[n][0] for n in list(plain)[4:6]], 0, 0, 0]
        ended = visits[visits.closed & visits.hours.between(0, 24)]
        gone = go_on(ended, ["hours"])
        on[survey] = (gone["constant"][0], gone["hours"][0])
    rows = {}
    for survey, (visits, known, minutes, zones, kinds) in data.items():
        for group, of in ({name: GROUPS[name] for name in ("all", "vans, utes and pickups", "trades")}).items():
            here, ended = known[of(known)], visits[of(visits) & visits.closed & visits.hours.between(0, 24)]
            fit = next_stop_logit(here, minutes, zones, kinds)
            for name, theta in stop.items():
                rows["next stop", name, survey, group] = 1 - fit(theta)[0] / (len(here) * np.log(len(zones)))
            for name, (constant, hours) in on.items():
                chance = 1 / (1 + np.exp(-constant - hours * ended.hours))
                rows["go on", name, survey, group] = np.log(np.where(ended.goes_on, chance, 1 - chance)).mean()
                rows["share that goes on", name, survey, group] = chance.mean()
            rows["share that goes on", "observed", survey, group] = ended.goes_on.mean()
    print(pd.Series(rows).unstack([2, 3]).round(3).to_string())


def estimate(survey: str) -> None:
    visits, known, minutes, zones, kinds = read(survey)
    print(survey, len(visits), "work stops,", len(known), "with their three zones in the region")
    rows = {}
    for name, of in GROUPS.items():
        here, ended = known[of(known)], visits[of(visits) & visits.closed & visits.hours.between(0, 24)]
        if len(here) >= 60:
            rows["next stop", name] = next_stop(here, minutes, zones, kinds[[]])
            rows["next stop, density", name] = next_stop(here, minutes, zones, kinds)
        if len(ended) >= 60:
            rows["go on", name] = go_on(ended, ["hours"])
    for part in ("next stop", "next stop, density", "go on"):
        table = {
            name: {key: f"{b:.3f} ({e:.3f})" for key, (b, e) in found.items()}
            for (kind, name), found in rows.items()
            if kind == part
        }
        print(f"\n{part}: estimate (standard error); in the last row, the fit or share (sample)")
        print(pd.DataFrame(table).to_string())


if __name__ == "__main__":
    transfer() if sys.argv[1] == "transfer" else estimate(sys.argv[1])
