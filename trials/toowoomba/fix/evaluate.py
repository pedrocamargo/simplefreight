"""The trips of the model's saved run and their fit at the 34 count sites, for light vehicles, rigid and articulated
trucks. The external heavy vehicles are split by the counted share of rigid trucks at each station, as truck_types.py
does, and the counted rigid trucks are less the scheduled buses. The model is only read.
"""

import os
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent
TRIALS = HERE.parent
sys.path.insert(0, str(TRIALS))
sys.dont_write_bytecode = True

import compare  # noqa: E402
import numpy as np  # noqa: E402
import openmatrix as omx  # noqa: E402
import pandas as pd  # noqa: E402
import trial  # noqa: E402 - sets the threads before NumPy loads
import truck_types  # noqa: E402

RUN = TRIALS / "runs/fix"
os.environ["AEQ_CPUS"] = str(trial.THREADS)  # AequilibraE takes every core otherwise
sys.path.insert(0, str(RUN))  # the model's run code
CLASSES = {  # the classes of each kind, and the one whose toll and value of time choose the path
    "light": (["car", "light", "lcv"], "car"),
    "rigid": (["mcv", "external_rigid"], "mcv"),
    "articulated": (["hcv", "external_articulated"], "hcv"),
}


def sites_and_counts() -> pd.DataFrame:
    sites = truck_types.independent_sites()
    return sites.assign(light=sites["observed light"])


def model_flows() -> dict[str, pd.DataFrame]:
    """Link results of the model's saved run by period"""
    path = (trial.MODEL / "results_database.sqlite").as_posix()
    database = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)
    flows = {
        p: pd.read_sql(f"SELECT * FROM traffic_{p}_{trial.LAST}", database, index_col="link_id")
        for p in compare.PERIODS
    }
    database.close()
    return flows


def demand(folder: Path = trial.MODEL, iteration: str = trial.LAST) -> dict:
    """Trips of each period and kind of vehicle between the centroids, and their ids"""
    shares, out = truck_types.rigid_shares(), {}
    for period in compare.PERIODS:
        with omx.open_file(str(folder / f"matrices/demand_{period}_{iteration}.omx")) as file:
            out["ids"] = np.array(list(file.mapping("main_index")), np.int64)
            trips = {c: np.array(file[c]) for c in ("car", "light", "lcv", "mcv", "hcv", "heavy")}
        share = pd.Series(out["ids"]).map(shares).to_numpy()
        ends = np.stack(np.broadcast_arrays(share[:, None], share[None]))  # of the stations only
        rigid = np.nansum(ends, axis=0) / np.maximum((~np.isnan(ends)).sum(axis=0), 1)
        heavy = trips.pop("heavy")
        trips["external_rigid"] = heavy * rigid
        trips["external_articulated"] = heavy - trips["external_rigid"]
        out[period] = {kind: sum(trips[c] for c in classes) for kind, (classes, _) in CLASSES.items()}
    return out


def evaluate(sites: pd.DataFrame, volumes: dict[str, np.ndarray]) -> pd.DataFrame:
    """Model / count, R2 and RMSE of the daily volumes at the sites by kind of vehicle"""
    rows = {}
    for kind, model in volumes.items():
        count = sites[kind].to_numpy(float)
        rows[kind] = {
            "model / count": model.sum() / count.sum(),
            "R2": np.corrcoef(model, count)[0, 1] ** 2,
            "RMSE": np.sqrt(((model - count) ** 2).mean()),
        }
    return pd.DataFrame(rows).T
