"""Which jobs make truck trips? Rates from elsewhere, and from Chicago's own counts, in place of the 1996 manual's

python rates.py load COST ...    # of routes.COSTS; every set of rates on the same paths of midday
python rates.py load_low COST ...  # only those of density
python rates.py compare COST; python rates.py compare_low COST
python rates.py estimate COST    # rates by industry from the counts, tried on counties left out

A day's trips of each set come from the model's gravity step, on midday times. Sets:

- `manual`: the model's own, of the Quick Response Freight Manual (1996);
- `detroit`: truck trips per job by industry of Detroit's survey of 2017 (SEMCOG's report, table 50, expanded);
- `detroit_homes`: with the manual's trips per household, which a survey of businesses doesn't have;
- `goods`: the manual's, only of the industries that handle goods;
- `density`: the manual's, times the Swiss van model's effect of density on the next stop (its table 6);
- `low_N`: the manual's, times N in the zones with at most 100 people and 100 jobs per km2;
- `each_*`: the part of the manual's trips that each industry makes, to estimate from.

None of these is for the package: neither report states a licence. LODES doesn't separate warehouses from transport.
"""

import sqlite3
import sys
from contextlib import closing

import numpy as np
import pandas as pd
import routes
import static
import yaml
from scipy.optimize import nnls
from static import MODEL, SIZES, WORK

SECTORS = {  # those of the model's zone table, with their LODES columns
    "emp_retail": [7], "emp_leisure": [17, 18], "emp_health_education": [15, 16],
    "emp_office": [9, 10, 11, 12, 13, 20], "emp_industrial": [1, 2, 3, 4, 5, 6, 8], "emp_other": [14, 19],
}  # fmt: skip
INDUSTRIES = {
    "farm": [1], "mining": [2], "construction": [3, 4], "manufacturing": [5], "wholesale": [6], "transport": [8],
    "retail": [7], "food_leisure": [17, 18], "education": [15], "health": [16], "government": [20],
    "office": [9, 10, 11, 12, 13], "other": [14, 19],
}  # fmt: skip
DETROIT = {  # single unit and combination trucks, trip ends a job; transport is the mean of it and of warehouses
    "farm": (0.431, 0.245), "mining": (0.667, 0), "construction": (0.503, 0.175), "manufacturing": (0.342, 0.261),
    "wholesale": (0.547, 0.401), "transport": (0.810, 0.942), "retail": (0.509, 0.252), "education": (0.150, 0.011),
    "government": (0.079, 0.004), "food_leisure": (0.383, 0.067), "health": (0.383, 0.067),
    "office": (0.383, 0.067), "other": (0.383, 0.067),
}  # fmt: skip
GOODS = ("farm", "mining", "construction", "manufacturing", "wholesale", "transport", "retail")
DENSITY = {"low": 1.71, "homes": 0.73, "between": 0.68}  # over job centres; mean of construction, trade and transport
SECTOR = {name: next(k for k, v in SECTORS.items() if codes[0] in v) for name, codes in INDUSTRIES.items()}
SECTOR["households"] = "households"
SETS = ("manual", "detroit", "detroit_homes", "goods", "density")
EACH = (*INDUSTRIES, "households")
PARTS = ("external", *SETS, *(f"each_{name}" for name in EACH))
LOW = ("manual", "density", "low_2", "low_3", "low_5")
DENSE = ("manual", "density", "dense_half", "both")


def zone_table() -> pd.DataFrame:
    """Jobs by industry, households and kind of density: the model's jobs of a sector, split as LODES has them there"""
    with closing(sqlite3.connect(f"file:{MODEL}/project_database.sqlite?mode=ro", uri=True)) as database:
        zones = pd.read_sql("SELECT * FROM zones", database).set_index("zone_id").sort_index()
    blocks = pd.read_parquet(MODEL.parent / "data/processed/landuse/jobs_by_block.parquet")
    lodes = blocks.groupby("zone_id")[[f"CNS{k:02}" for k in range(1, 21)]].sum().reindex(zones.index, fill_value=0)
    lodes.columns = range(1, 21)
    out = pd.DataFrame({"households": zones.households.to_numpy(float)}, zones.index)
    jobs = {}
    for sector, codes in SECTORS.items():
        share = lodes[codes].div(lodes[codes].sum(axis=1), axis=0).fillna(lodes[codes].sum() / lodes[codes].sum().sum())
        jobs |= dict(share.mul(zones[sector], axis=0).items())
    for name, codes in INDUSTRIES.items():
        out[name] = sum(jobs[k] for k in codes)
    people, work = zones.population / zones.area_km2, zones.employment / zones.area_km2
    low, homes = (people <= 100) & (work <= 100), people >= 2 * work
    out["density"] = np.select([low, homes, work <= 3000], ["low", "homes", "between"], "jobs")
    return out


def trip_ends(zones: pd.DataFrame, parameters: dict) -> dict[tuple[str, str], np.ndarray]:
    """A day's trips from each zone by size and set, or industry of the manual's; `terminals` are of the large ones"""
    sector = {code: name for name, codes in SECTORS.items() for code in codes}
    ends = {}
    for size in SIZES:
        rates = {name: parameters["trip_rates"][sector[codes[0]]][size] for name, codes in INDUSTRIES.items()}
        homes = parameters["trip_rates"]["households"][size]
        each = {name: rates[name] * zones[name].to_numpy() for name in INDUSTRIES}
        each["households"] = homes * zones.households.to_numpy()
        ends |= {(size, f"each_{name}"): values for name, values in each.items()}
        detroit = sum(DETROIT[name][size == "truck_large"] * zones[name].to_numpy() for name in INDUSTRIES)
        ends[size, "manual"] = sum(each.values())
        ends[size, "detroit"] = detroit
        ends[size, "detroit_homes"] = detroit + each["households"]
        ends[size, "goods"] = sum(each[name] for name in GOODS)
        ends[size, "density"] = ends[size, "manual"] * np.exp(zones.density.map(DENSITY).fillna(0).to_numpy())
        for times in (2, 3, 5):
            ends[size, f"low_{times}"] = ends[size, "manual"] * np.where(zones.density == "low", times, 1)
        dense = np.where(zones.density == "jobs", 0.5, 1)
        ends[size, "dense_half"], ends[size, "both"] = ends[size, "manual"] * dense, ends[size, "low_3"] * dense
    return ends


def gravity(ends: np.ndarray, friction: np.ndarray) -> np.ndarray:
    a = np.ones(len(ends))
    for _ in range(200):
        b = 1 / np.maximum(friction.T @ (a * ends), 1e-300)
        new = 1 / np.maximum(friction @ (b * ends), 1e-300)
        done, a = np.abs(new / a - 1).max() < 1e-5, new
        if done:
            break
    return (a * ends)[:, None] * friction * (b * ends)


def day_trips(ids: np.ndarray, n: int, sets: tuple[str, ...]) -> dict[str, dict[str, np.ndarray]]:
    parameters = yaml.safe_load((MODEL / "demand_model/commercial.yml").read_text(encoding="utf-8"))
    zones = zone_table()
    ends = trip_ends(zones, parameters)
    places = parameters["freight_places"]
    terminals = pd.DataFrame(places["places"]).groupby("zone").trips.sum().reindex(zones.index, fill_value=0)
    with static.saved("skims_road", "midday") as file:
        minutes = np.array(file["time"][:n, :n], np.float64)
    trips = {}
    for size in SIZES:
        friction, own = np.exp(-parameters["beta"][size] * minutes), {}
        extra = terminals.to_numpy() / places["of_total"] * (size == places["class"])
        for name in sets:
            of_zone = ends[size, name] * ends[size, "manual"].sum() / ends[size, name].sum()  # the same trips in all
            made = gravity(of_zone + extra * of_zone.sum(), friction) * parameters["scale"][size]
            own[name] = np.zeros((len(ids),) * 2)
            own[name][:n, :n] = made
            if name == "manual" and sets == SETS:
                total = of_zone + extra * of_zone.sum()
                for each in EACH:
                    share = ends[size, f"each_{each}"] * (1 + extra.sum()) / np.maximum(total, 1e-12)
                    own[f"each_{each}"] = np.zeros((len(ids),) * 2)
                    own[f"each_{each}"][:n, :n] = made * (share[:, None] + share) / 2 / (1 + extra.sum())
        external = np.zeros((len(ids),) * 2)
        for period in static.periods():
            with static.saved("demand", period) as file:
                every = np.array(file[size], np.float64)
            every[:n, :n] = 0
            external += every
        trips[size] = {"external": external, **own}
        print(size, {name: round(float(matrix.sum())) for name, matrix in own.items()}, flush=True)
    return trips


def volumes(cost: str, files: str = "rates", parts: tuple[str, ...] = PARTS) -> pd.DataFrame:
    table = static.by_size(pd.read_parquet(WORK / f"{files}_{cost}.parquet"), parts)
    table["local"] = table.external < table.manual / 2
    return table


def scaled_error(misses: pd.DataFrame, roads: pd.Series, draw) -> pd.DataFrame:
    """Root mean of squared misses, and its 90% range over the first column's from draws of whole roads"""
    sums = misses.groupby(roads.to_numpy()).sum().to_numpy()
    picks = np.stack([sums[draw.integers(0, len(sums), len(sums))].sum(0) for _ in range(500)])
    low, high = np.quantile(np.sqrt(picks / picks[:, :1]), [0.05, 0.95], axis=0)
    return pd.DataFrame({"error": np.sqrt(misses.mean()), "low": low, "high": high})


def fit(rows: pd.DataFrame, parts: list[str], hold: float) -> np.ndarray:
    """Multipliers of the parts, none under 0, held to one level for all by `hold` counts' worth of weight"""
    weight = 1 / np.sqrt(rows.counted.to_numpy() + 10)
    x, y = rows[parts].to_numpy() * weight[:, None], (rows.counted - rows.external).to_numpy() * weight
    level = max(static.level(rows.assign(sum=rows[parts].sum(axis=1)), "sum"), 0.05)
    ridge = np.sqrt(hold * (x**2).mean(0))
    return nnls(np.vstack([x, np.diag(ridge)]), np.r_[y, ridge * level])[0]


def compare(cost: str, files: str = "rates", sets: tuple[str, ...] = SETS) -> None:
    parts = PARTS if sets == SETS else ("external", *sets)
    table, draw, out = volumes(cost, files, parts), np.random.default_rng(1), []
    for where, among in (("all", table), ("local trucks", table[table.local])):
        for size, rows in among.groupby("size"):
            misses = {}
            for name in sets:
                scaled = pd.Series(0.0, rows.index)
                for one in rows.county.unique():
                    at = rows.county == one
                    scaled[at] = rows.external[at] + static.level(rows[~at], name) * rows[name][at]
                misses[name] = (np.sqrt(scaled) - np.sqrt(rows.counted)) ** 2
            found = scaled_error(pd.DataFrame(misses), rows.county.astype(str) + rows.road_name.astype(str), draw)
            out.append(
                found.assign(counts=where, size=size, sites=len(rows)).set_index(
                    ["counts", "size", "sites"], append=True
                )
            )
    print(pd.concat(out).round(3).to_string())


def estimate(cost: str) -> None:
    """Rates by industry from the counts where local trucks dominate, each county by those of the others"""
    table, zones, draw = volumes(cost), zone_table(), np.random.default_rng(1)
    parameters = yaml.safe_load((MODEL / "demand_model/commercial.yml").read_text(encoding="utf-8"))
    parts = [f"each_{name}" for name in EACH]
    print({name: round(zones[name].sum()) for name in EACH})
    for size, rows in table[table.local].groupby("size"):
        roads = rows.county.astype(str) + rows.road_name.astype(str)
        misses, chosen = {"manual": None}, {}
        for hold in (3, 10, 30, 100, 300, 1000):
            for name in ("manual", hold):
                scaled = pd.Series(0.0, rows.index)
                for one in rows.county.unique():
                    at = rows.county == one
                    if name == "manual":
                        scaled[at] = rows.external[at] + static.level(rows[~at], "manual") * rows.manual[at]
                    else:
                        scaled[at] = rows.external[at] + rows[parts][at] @ fit(rows[~at], parts, hold)
                misses[name] = (np.sqrt(scaled.clip(0)) - np.sqrt(rows.counted)) ** 2
        found = scaled_error(pd.DataFrame(misses), roads, draw)
        print("\n", size, len(rows), "counts; error at counties left out\n", found.round(3).to_string())
        hold = found.error.drop("manual").idxmin()
        groups = [index for _, index in rows.groupby(roads).groups.items()]
        fits = [fit(rows, parts, hold)]
        for _ in range(200):
            fits.append(
                fit(
                    rows.loc[np.concatenate([groups[k] for k in draw.integers(0, len(groups), len(groups))])],
                    parts,
                    hold,
                )
            )
        base = pd.Series({name: parameters["trip_rates"][SECTOR[name]][size] for name in EACH})
        rate = base * parameters["scale"][size]
        chosen = pd.DataFrame({"manual x scale": rate, "from counts": rate * fits[0],
                               "low": rate * np.quantile(fits, 0.05, 0),
                                "high": rate * np.quantile(fits, 0.95, 0)})  # fmt: skip
        big = size == "truck_large"
        chosen["detroit"] = pd.Series({name: DETROIT[name][big] for name in INDUSTRIES})
        print("trips a job or household, held by", hold, "\n", chosen.round(4).to_string())


if __name__ == "__main__":
    command, *rest = sys.argv[1:]
    if command == "load":
        routes.load(rest, PARTS, lambda ids, n, _: day_trips(ids, n, SETS), "rates")
    elif command == "load_low":
        routes.load(rest, ("external", *LOW), lambda ids, n, _: day_trips(ids, n, LOW), "low")
    elif command == "load_dense":
        routes.load(rest, ("external", *DENSE), lambda ids, n, _: day_trips(ids, n, DENSE), "dense")
    elif command == "compare_dense":
        compare(*rest, "dense", DENSE)
    elif command == "compare_low":
        compare(*rest, "low", LOW)
    elif command == "compare":
        compare(*rest)
    else:
        estimate(*rest)
