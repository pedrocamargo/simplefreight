"""How far a run of the Hobart model is from the residents' calibration targets, on its own travel times

    python targets.py RUN [TARGETS]

It prints the largest errors, with those of the last calibration of the model beside them, and changes nothing.
"""

import logging
import sys
from pathlib import Path

COPY = Path(__file__).resolve().parent / "work/model_copy"
FIT = Path("D:/OL/AequilibraE/Models/hobart_07_backup_2026-12-30/development/calibration_0.7/calibration_fit_2021.csv")
sys.path[:0] = [str(COPY / "model"), str(COPY / "notebooks")]

import pandas as pd  # noqa: E402
from run.simpletour_aequilibrae import last_run  # noqa: E402


def main(run: Path, targets: Path) -> None:
    logging.disable(logging.WARNING)
    model = last_run(run, "demand_model/settings.yml")
    now = model.raw.calibrate(targets, max_iterations=1).drop(columns="final")
    now.to_csv(COPY.parent / f"targets_{run.name}.csv", index=False)
    before = pd.read_csv(FIT)
    keys = [c for c in now if c not in ("target", "initial")]
    for name, table in (("before", before), ("now", now)):
        table["error %"] = 100 * (table.initial / table.target - 1)
        size = table["error %"].abs()
        within = f"{(size <= 1).sum()} within 1%, {(size <= 2).sum()} within 2%"
        print(f"{name}: {len(table)} targets, {within}, worst {size.max():.1f}%")
    both = now.copy()
    if len(before) == len(now):
        both["error before %"] = before["error %"].to_numpy()
    both = both.loc[both["error %"].abs().sort_values(ascending=False).index]
    print(both.head(25).round(4).to_string(index=False, max_colwidth=40))
    print(now["error %"].abs().groupby(now[keys[0]]).agg(["size", "mean", "max"]).round(2).to_string())


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
