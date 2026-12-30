"""Install the commercial vehicles of simplefreight in the Hobart model, from the copy that was tested (work/model_copy)

    python install.py files      the code, settings, inputs, wheel, notebooks and texts
    python install.py results    the results of both years, in place of those of the run before

It stops where a file of the model is not that of its backup, so nothing that changed since is overwritten.
"""

import filecmp
import re
import shutil
import sys
from pathlib import Path

MODELS = Path("D:/OL/AequilibraE/Models")
MODEL, BACKUP = MODELS / "hobart_07", MODELS / "hobart_07_backup_2026-12-30"
COPY = Path(__file__).resolve().parent / "work/model_copy"
WHEEL = "wheels/simplefreight-0.1.0-cp313-cp313-win_amd64.whl"
NEW = [
    "deploy/calibrate_freight.py",
    "development/freight.md",
    "model/demand_model/freight/firms.yml",
    "model/demand_model/freight/settings.yml",
    "model/inputs/firms/firm_sizes.csv",
    "model/run/freight.py",
    "notebooks/freight_inputs.py",
    WHEEL,
]
CHANGED = [
    "README.md",
    "requirements.txt",
    "data/processed/landuse.parquet",
    "data/processed/landuse_2025.parquet",
    "deploy/calibrate_rounds.py",
    "deploy/model.yml",
    "deploy/reports/word/charts.py",
    "deploy/reports/word/model_report.py",
    "model/demand_model/assignment.yml",
    "model/demand_model/commercial.yml",
    "model/run/config.py",
    "model/run/simpletour_aequilibrae.py",
    "model/run/vehicles.py",
    "model/scenarios/2025/demand_model/assignment.yml",
    "notebooks/08_commercial_vehicles.ipynb",
    "notebooks/09_calibration.ipynb",
    "notebooks/11_scenario_2025.ipynb",
    "notebooks/landuse_db.py",
    "notebooks/model_files.py",
]
RUNS = {"model": "development/freight_2021", "model/scenarios/2025": "development/freight_2025/scenarios/2025"}
RESULTS = ["demand_results", "matrices", "path_files"]


def files() -> None:
    for name in NEW:
        if (MODEL / name).exists():
            raise SystemExit(f"{name} is already in the model")
    for name in CHANGED:
        if not filecmp.cmp(MODEL / name, BACKUP / name, shallow=False):
            raise SystemExit(f"{name} has changed since the backup")
    for name in NEW + CHANGED:
        (MODEL / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(COPY / name, MODEL / name)
    print(len(NEW), "new files and", len(CHANGED), "changed")


def results() -> None:
    for project, run in RUNS.items():
        old, new, saved = MODEL / project, COPY / run, BACKUP / project
        last = max(
            int(re.search(r"iter(\d+)", p.name)[1]) for p in (new / "demand_results").glob("trips_iter*.parquet")
        )
        for folder in RESULTS:
            for path in (old / folder).rglob("*"):
                if path.is_file() and not (saved / path.relative_to(old)).exists():
                    raise SystemExit(f"{path} is not in the backup")
        for folder in RESULTS:
            shutil.rmtree(old / folder)
            earlier = [f"*iter{i:02d}*" for i in range(1, last)]
            shutil.copytree(new / folder, old / folder, ignore=shutil.ignore_patterns(*earlier))
        shutil.copy2(new / "results_database.sqlite", old / "results_database.sqlite")
        print(project, "has iteration", last, "of", run)


if __name__ == "__main__":
    {"files": files, "results": results}[sys.argv[1]]()
