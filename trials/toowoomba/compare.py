"""Compares the two runs of trial.py: commercial trips, km, times of day, truck counts and the feedback loop

python compare.py          # with the trucks of the model
python compare.py types    # with rigid and articulated trucks scaled to the counts by truck_types.py
"""

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import openmatrix as omx
import pandas as pd
from aequilibrae.utils.db_utils import read_and_close

HERE = Path(__file__).parent
MODEL = Path("D:/OL/AequilibraE/Models/Toowoomba")
RUNS = {"gravity": HERE / "runs/gravity", "tours": HERE / "runs/tours"}
EXTERNAL = ("external_rigid", "external_articulated")
TYPES = {"rigid": ["mcv", "external_rigid"], "articulated": ["hcv", "external_articulated"]}
CLASSES = ["lcv", "mcv", "hcv"]
PERIODS = {"early": 3, "am1": 1, "am2": 1, "am3": 1, "midday": 6, "pm1": 1, "pm2": 3, "night": 8}  # hours of each
ZONES = 350  # the first centroids; the others are external stations

sys.path.insert(0, str(MODEL / "notebooks"))
import counts  # noqa: E402 - from the model


def last_iteration(run: Path) -> str:
    return max(file.stem.split("_")[-1] for file in (run / "matrices").glob("demand_midday_iter*.omx"))


def read(run: Path, kind: str, period: str, core: str) -> np.ndarray:
    with omx.open_file(str(run / f"matrices/{kind}_{period}_{last_iteration(run)}.omx")) as file:
        return np.array(file[core])[:ZONES, :ZONES]


def trips(run: Path) -> pd.DataFrame:
    """Trips, vehicle-km and trips within a zone by class and period"""
    rows = []
    for period in PERIODS:
        km = read(run, "skims_road", period, "distance")
        for name in CLASSES:
            matrix = read(run, "demand", period, name)
            rows.append((name, period, matrix.sum(), (matrix * km).sum(), np.trace(matrix)))
    return pd.DataFrame(rows, columns=["class", "period", "trips", "km", "within"])


def flows(run: Path) -> dict[str, pd.DataFrame]:
    with read_and_close(run / "results_database.sqlite") as database:
        return {
            period: pd.read_sql(f"SELECT * FROM traffic_{period}_{last_iteration(run)}", database, index_col="link_id")
            for period in PERIODS
        }


def trucks_by_type(run: Path, traffic: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Trucks of the day by link, with the external ones by type; the runs of trial.py have those of `truck_types.py
    assign`, which assigns the same trips"""
    day = sum(traffic.values())
    return (
        day
        if "external_rigid_tot" in day
        else pd.read_parquet(run.with_name(f"{run.name}_types") / "day_by_type.parquet")
    )


def main(suffix: str = "") -> None:
    pd.options.display.width, pd.options.display.max_columns = 160, None
    if suffix:
        for name, run in RUNS.items():
            RUNS[name] = run.with_name(f"{run.name}_{suffix}")
    daily = pd.concat({name: trips(run) for name, run in RUNS.items()}, names=["run"]).reset_index("run")
    by_class = daily.groupby(["class", "run"])[["trips", "km", "within"]].sum().loc[CLASSES]
    by_class["trip_km"] = by_class.km / by_class.trips
    by_class["within"] /= by_class.trips
    print(by_class.round(2), "\n")
    hours = daily.pivot_table(index="period", columns=["class", "run"], values="trips").loc[list(PERIODS)]
    print((100 * hours / hours.sum()).round(1)[CLASSES], "\n")

    between = {}  # daily trips between zones, all periods
    for name, run in RUNS.items():
        between[name] = {c: sum(read(run, "demand", period, c) for period in PERIODS) for c in CLASSES}
    for c in CLASSES:
        a, b = (between[name][c] for name in RUNS)
        same = [np.corrcoef(x, y)[0, 1] for x, y in ((a.sum(axis=1), b.sum(axis=1)), (a.ravel(), b.ravel()))]
        print(f"{c}: correlation of the two runs {same[0]:.2f} by origin zone, {same[1]:.2f} by pair of zones")

    roads = counts.state_roads(RUNS["gravity"])
    sites = counts.matched_sites(roads, counts.census())
    hour_period = np.repeat(np.arange(len(PERIODS)), list(PERIODS.values()))  # from 3 am
    day = SimpleNamespace(periods=[SimpleNamespace(name=p) for p in PERIODS], hour_period=hour_period, day_start=3)
    results, by_period, by_type = {}, {}, []
    inner = sites[~sites["external input"]]
    counted = counted_trucks()
    for name, run in RUNS.items():
        traffic = flows(run)
        heavy = [c for c in ("mcv", "hcv", "heavy", *EXTERNAL) if f"{c}_tot" in traffic["midday"]]
        classes = {"all": ["car", "light", "lcv", *heavy], "light": ["car", "light", "lcv"], "heavy": heavy}
        fit = counts.daily_regressions(counts.daily_volumes(traffic, sites, classes)).xs("independent sites", level=1)
        for vehicle in fit.index:
            results[vehicle, name] = fit.loc[vehicle]
        summed = {
            p: t.assign(**{f"heavy_{w}": sum(t[f"{c}_{w}"] for c in heavy if c not in CLASSES) for w in ("ab", "ba")})
            for p, t in traffic.items()
        }
        hourly = counts.hourly_volumes(day, summed, roads, counts.census())
        by_period["counted"] = hourly.groupby("period")["observed"].sum()
        by_period[name] = hourly.groupby("period")["model"].sum()
        day_trucks = trucks_by_type(run, traffic)
        for trucks, vehicles in TYPES.items():
            volumes = [day_trucks[f"{c}_tot"] for c in vehicles]
            inside, external = (np.array([v.reindex(k).fillna(0).sum() for k in inner.links]) for v in volumes)
            model = inside + external
            count = counted[trucks].loc[inner.site].to_numpy(float)
            error = 100 * np.sqrt(((model - count) ** 2).mean()) / count.mean()
            fit = np.corrcoef(model, count)[0, 1] ** 2
            by_type.append(
                (trucks, name, count.sum(), external.sum(), inside.sum(), model.sum() / count.sum(), fit, error)
            )
        length = roads_length(run)
        total = sum(traffic.values())  # vehicles of the day by link
        km = {c: round((total[f"{c}_tot"] * length.reindex(total.index)).sum()) for c in ["car", *CLASSES]}
        ways = ("AB", "BA")
        hours = sum(
            (t[f"car_{way.lower()}"] * t[f"Congested_Time_{way}"]).sum() for t in traffic.values() for way in ways
        )
        print(f"\n{name}: km on links {km}, car hours {hours / 60:,.0f}")
    by_type = pd.DataFrame(
        by_type, columns=["trucks", "run", "counted", "external", "inside", "model / count", "R²", "RMSE %"]
    )
    print("\nTrucks by type at the independent sites:\n", by_type.sort_values(["trucks", "run"]).round(2))
    columns = ["sites", "model / count", "R²", "RMSE %", "GEH < 5 %"]
    print("\nAll vehicles at the hourly count sites:\n", pd.DataFrame(by_period).loc[list(PERIODS)].round())
    print("\n", pd.DataFrame(results).T.sort_index()[columns].astype(float).round(3))


def counted_trucks() -> pd.DataFrame:
    """Rigid and articulated trucks a day by count site; the rigid ones include buses"""
    table = counts.census()
    table = table[table.TRAFFIC_YEAR.eq(counts.YEAR) & table.TRAVEL_DIRECTION.eq("BOTH DIRECTIONS")]
    table = table.drop_duplicates("SITE_ID").set_index("SITE_ID")
    return pd.DataFrame({"rigid": table.AADT_CLASS_1B, "articulated": table.AADT_CLASS_1C + table.AADT_CLASS_1D})


def roads_length(run: Path) -> pd.Series:
    with read_and_close(run / "project_database.sqlite") as database:
        return pd.read_sql("SELECT link_id, distance FROM links", database, index_col="link_id").distance / 1000


if __name__ == "__main__":
    main(*sys.argv[1:])
