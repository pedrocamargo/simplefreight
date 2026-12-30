"""Other settings of Hobart's commercial vehicles, each calibrated to the same targets, against the counts

    python truck_variants.py RUN VARIANT

It works on the congested times of the run and changes nothing in the model.
"""

import logging
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
COPY = HERE / "work/model_copy"
sys.path[:0] = [str(COPY / part) for part in ("model", "notebooks", "deploy")]

import by_segment  # noqa: E402
import calibrate_freight as cf  # noqa: E402
import counts  # noqa: E402
import landuse_db  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
from run.freight import make_firms, open_model  # noqa: E402

SERVICES = ["trades", "service_vans", "rigid_works"]
VANS = ["trades", "service_vans", "van_deliveries", "parcels"]
VARIANTS = {  # share of works in the km of rigid trucks, and other values of the customers of segments
    "as_is": (0.5, {}),
    "power": (0.5, {"rigid_works": {"jobs_power": 0.5}}),
    "near": (0.5, {"rigid_works": {"time": -0.15}}),
    "power_near": (0.5, {"rigid_works": {"jobs_power": 0.5, "time": -0.15}}),
    "quarter": (0.25, {}),
    "power_quarter": (0.25, {"rigid_works": {"jobs_power": 0.5}}),
    "power_all": (0.5, {name: {"jobs_power": 0.5} for name in SERVICES}),
    "power_level": (0.5, {name: {"jobs_power": 0.5} for name in SERVICES}),  # firms keep their share of the visits
    "homes": (0.5, {}),  # homes get the share of the visits that "power_all" gives them
}


def simulate(run: Path, settings: dict, firms: pd.DataFrame):
    """The day on the last road times of a run"""
    with tempfile.TemporaryDirectory(dir=HERE / "work") as folder:
        path = Path(folder) / "settings.yml"
        path.write_text(yaml.safe_dump(settings, sort_keys=False), encoding="utf-8")
        shutil.copy(run / "project_database.sqlite", folder)  # for the zones: opening writes the firms next to it
        model = open_model(path, Path(folder), run / "demand_results/households.parquet", firms, 4)
    skims = cf.last_skims(run)
    model.skims.set_free_flow(skims["early"])
    for period, skim in skims.items():
        model.skims.set_road(period, skim)
    model.run()
    return model


def calibrate(model) -> float:
    """The present targets of vehicles, km, stops and hours. Returns how far the worst is off, in %"""
    table = cf.targets(model)
    model.calibrate(table[table.measure == "vehicles"])
    report = model.calibrate(table, max_iterations=12, tolerance=0.02)
    off = report[report.measure != "km_share"]
    return (100 * (off.final / off.target - 1)).abs().max()


def at_sites(run: Path, trips: pd.DataFrame, year: int = 2021) -> pd.DataFrame:
    """Modelled and counted vehicles at the sites that the model doesn't use, on the fastest paths"""
    links = by_segment.volumes(run, trips, [*by_segment.TRUCKS, *VANS])
    links["heavy"] = links[[*by_segment.TRUCKS, "run heavy"]].sum(axis=1)
    links["all"] = links[["heavy", *VANS, "run car", "run light"]].sum(axis=1)
    scenario = (run.parents[1], run.name) if run.parent.name == "scenarios" else (run,)
    sites = counts.matched_sites(counts.roads(*scenario), counts.read(), year)
    sites = sites[~sites["model input"]].reset_index(drop=True)
    at = pd.DataFrame([links.reindex(found).fillna(0).sum() for found in sites.links])
    return at.assign(site=sites.site, observed=sites.observed, observed_heavy=sites["observed heavy"])


def main(run: Path, name: str) -> None:
    logging.disable(logging.WARNING)
    cf.WORKS, customers = VARIANTS[name]
    settings = yaml.safe_load(cf.SETTINGS.read_text(encoding="utf-8"))
    for segment, values in customers.items():
        settings["segments"][segment]["customers"] |= values
    firms = make_firms(landuse_db.read(run).set_index("zone_id"), cf.SETTINGS.with_name("firms.yml"))
    for segment in SERVICES if name in ("power_level", "homes") else ():
        of = settings["segments"][segment]["customers"]
        rate = firms.industry.astype(str).map(of["firms"]).fillna(0)
        more = float((rate * firms.jobs).sum() / (rate * firms.jobs**0.5).sum())
        of["firms"] = {k: v * (more if name == "power_level" else 1 / more) for k, v in of["firms"].items()}
    model = simulate(run, settings, firms)
    worst = calibrate(model)
    at = at_sites(run, model.trips)
    at.to_csv(HERE / f"work/variant_{name}.csv", index=False)
    trips = model.trips[model.trips.segment.isin(SERVICES) & model.trips.customer.isin(["firm", "household"])]
    visits = trips.groupby(["segment", "customer"], observed=True).weight.sum().unstack()
    print(name, "visits to homes, %:", (100 * visits.household / visits.sum(axis=1)).round(0).to_dict())
    print(f"{name}: worst target {worst:.1f}% off")
    for column, counted in (("heavy", "observed_heavy"), ("all", "observed")):
        some = at[at[counted].notna()]
        error = 100 * np.sqrt(np.mean((some[column] - some[counted]) ** 2)) / some[counted].mean()
        r2 = np.corrcoef(some[column], some[counted])[0, 1] ** 2
        ratio = some[column].sum() / some[counted].sum()
        print(f"{name} {column}: RMSE {error:.1f}%, R2 {r2:.3f}, model / counted {ratio:.3f}, {len(some)} sites")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), sys.argv[2])
