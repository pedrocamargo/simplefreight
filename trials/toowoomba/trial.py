"""Runs two copies of the Toowoomba model: one as it is, with its gravity step for commercial vehicles, and one with
the tours of simplefreight in its place

python trial.py prepare; python trial.py calibrate; python trial.py run gravity; python trial.py run tours

The model itself is only read. compare.py compares the two runs.
"""

import logging
import os
import shutil
import sys
from pathlib import Path

THREADS = 3  # each run, below normal priority, beside other work on this computer
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(name, str(THREADS))
os.environ.setdefault("AEQ_SHOW_PROGRESS", "FALSE")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from aequilibrae.matrix import AequilibraeMatrix  # noqa: E402
from aequilibrae.project.project import Project  # noqa: E402

from simplefreight import FreightModel  # noqa: E402

HERE = Path(__file__).parent
MODEL = Path("D:/OL/AequilibraE/Models/Toowoomba/project")
GRAVITY, TOURS = HERE / "runs/gravity", HERE / "runs/tours"
LAST = "iter03"  # of the model's saved run, whose trips and skims `calibrate` uses
VEHICLES = ("lcv", "mcv", "hcv")


def prepare() -> None:
    """Copy the model with its population but no results, and put the adapter in the run code of one copy"""
    for copy in (GRAVITY, TOURS):
        copy_inputs(MODEL, copy)
        (copy / "demand_model/population.yml").unlink()

    shutil.copy(HERE / "tour_vehicles.py", TOURS / "run/tour_vehicles.py")
    replace(TOURS / "run/vehicles.py", "CommercialVehicles(model, folder / path)", "TourVehicles(model, folder / path)")
    replace(
        TOURS / "run/vehicles.py",
        "\n\nclass OtherVehicles:",
        "\nfrom .tour_vehicles import TourVehicles\n\n\nclass OtherVehicles:",
    )
    replace(
        TOURS / "demand_model/assignment.yml", "commercial: commercial.yml", "commercial: ../freight/calibrated.yml"
    )

    (TOURS / "freight").mkdir()
    shutil.copy(HERE / "settings.yml", TOURS / "freight/settings.yml")


def copy_inputs(source: Path, copy: Path) -> None:
    """Copy a project with its population but none of its other results"""
    copy.mkdir(parents=True)
    for name in ("project_database.sqlite", "public_transport.sqlite", "parameters.yml"):
        shutil.copy(source / name, copy / name)
    for name in ("inputs", "demand_model", "run"):
        shutil.copytree(source / name, copy / name, ignore=shutil.ignore_patterns("__pycache__"))
    (copy / "demand_results").mkdir()
    for name in ("households.parquet", "persons.parquet"):
        shutil.copy(source / "demand_results" / name, copy / "demand_results" / name)


def replace(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise ValueError(f"{path}: expected {old!r} once")
    path.write_text(text.replace(old, new), encoding="utf-8")


def gravity(period: str, kind: str = "demand") -> AequilibraeMatrix:
    """The trips, or with `kind` skims_road the skims, of a period of the model's saved run"""
    return AequilibraeMatrix.from_omx(MODEL / f"matrices/{kind}_{period}_{LAST}.omx")


def with_skims(settings: Path, free_flow: AequilibraeMatrix) -> FreightModel:
    """simplefreight on the skims of the saved run"""
    freight = FreightModel(settings)
    freight.skims.set_free_flow(free_flow)
    for period in freight.periods:
        freight.skims.set_road(period.name, gravity(period.name, "skims_road"))
    return freight


def free_flow_skims() -> AequilibraeMatrix:
    """Those that the model starts from, made by its run code"""
    sys.path.insert(0, str(TOURS))
    from run.config import read_assignment
    from run.road import RoadNetwork

    with Project.open(TOURS) as project:
        ids = np.asarray(gravity("midday").index, np.int64)
        assignment = read_assignment(TOURS / "demand_model/assignment.yml")
        road = RoadNetwork(project, assignment["road"], ids, assignment["vehicles"]["classes"])
        skims = AequilibraeMatrix(index=ids)
        skims.update(road.free_flow_skims())
    return skims


def calibrate() -> None:
    """Scale the made-up rates of each class to its daily km in the gravity step"""
    free_flow = free_flow_skims()
    free_flow.save_as_omx(TOURS / "freight/free_flow.omx")  # for tour_vehicles.py
    freight = with_skims(TOURS / "freight/settings.yml", free_flow)
    km = dict.fromkeys(VEHICLES, 0.0)
    for period in freight.periods:
        demand = gravity(period.name)
        at = pd.Index(np.asarray(demand.index, np.int64)).get_indexer(freight.zone_ids)
        distance = freight.skims.road("lcv", period.name)[1]
        for name in VEHICLES:
            km[name] += (np.asarray(demand[name])[np.ix_(at, at)] * distance).sum()
    targets = pd.DataFrame({"measure": "km", "group": km.keys(), "target": km.values()})
    report = freight.calibrate(targets)
    freight.write_settings(TOURS / "freight/calibrated.yml")
    report.to_csv(TOURS / "freight/calibration.csv", index=False)
    print(report.round(2).to_string(index=False), "\n", freight.totals().round(2).to_string())


def scale_km(copy: Path, factors: dict[str, float]) -> None:
    """Scale the rates of the tours so that the daily km of the classes in `factors` change by them"""
    folder = copy / "freight"
    freight = with_skims(folder / "calibrated.yml", AequilibraeMatrix.from_omx(folder / "free_flow.omx"))
    freight.run()
    km = freight.totals("class").km
    targets = pd.DataFrame(
        {"measure": "km", "group": factors.keys(), "target": [km[c] * f for c, f in factors.items()]}
    )
    print(freight.calibrate(targets).round(2).to_string(index=False), "\n", freight.totals().round(2).to_string())
    freight.write_settings(folder / "calibrated.yml")


def run(copy: Path) -> None:
    """The `demand_model` of a copy, to the gap and stopping rules of its assignment.yml

    It starts from the road times of the model's saved run, or a copy of truck_types.py or warehousing.py from those of
    the run that it is a copy of: from free flow, a run takes hours to settle.
    """
    import ctypes

    kernel = ctypes.windll.kernel32
    kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x00004000)  # below normal
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    kind, _, change = copy.name.partition("_")
    steps = [kind, f"{kind}_types", f"{kind}_goods", f"{kind}_density", f"{kind}_rural"]  # each is a copy of the last
    start = copy.with_name(steps[steps.index(copy.name) - 1]) if change else MODEL
    with Project.open(copy) as project:
        project.run["demand_model"](warm_start=start, threads=THREADS)


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(HERE / "runs" / sys.argv[2])
    else:
        {"prepare": prepare, "calibrate": calibrate}[sys.argv[1]]()
