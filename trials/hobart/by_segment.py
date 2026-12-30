"""What the truck counts say about each segment of the commercial vehicles of a Hobart run

    python by_segment.py RUN

Each segment's trucks take the fastest paths on the congested times of the run. The volumes at the count sites that the
model doesn't use then give the factor of each segment that would fit the counts best. It changes nothing.
"""

import dataclasses
import logging
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "work/model_copy/model"), str(HERE / "work/model_copy/notebooks")]

import counts  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
from aequilibrae.matrix.aequilibrae_matrix import AequilibraeMatrix  # noqa: E402
from aequilibrae.project.project import Project  # noqa: E402
from aequilibrae.traffic import TrafficAssignment, TrafficClass  # noqa: E402
from run.road import RoadNetwork  # noqa: E402
from run.simpletour_aequilibrae import last_iteration  # noqa: E402
from scipy.optimize import nnls  # noqa: E402

TRUCKS = ["rigid_deliveries", "rigid_works", "articulated"]
CLASSES = ["car", "light", "heavy", "lcv", "mcv", "hcv"]


def volumes(run: Path, trips: pd.DataFrame | None = None, segments: list[str] = TRUCKS) -> pd.DataFrame:
    """Vehicles of the day on each link: each segment on the fastest paths, and what the run has"""
    settings = yaml.safe_load((run / "demand_model/assignment.yml").read_text(encoding="utf-8"))["road"]
    if trips is None:
        trips = pd.read_parquet(run / f"demand_results/vehicle_trips{last_iteration(run)}.parquet")
    trips = trips[trips.segment.isin(segments)]
    zones = np.sort(np.unique(trips[["origin_id", "destination_id"]]))
    total = 0
    with Project.open(run) as project:
        road = RoadNetwork(project, settings, zones)
        free = settings["time_field"]
        for period in counts.HOURS:
            result = counts.last_result(run, f"traffic_{period}")
            links = road.network.links.copy()
            for way in ("ab", "ba"):
                column = f"{free}_{way}" if f"{free}_{way}" in links else free
                times = result[f"Congested_Time_{way.upper()}"].reindex(links["link_id"]).to_numpy()
                links[f"{free}_{way}"] = np.where(times > 0, times, links[column])
            matrix = AequilibraeMatrix(index=zones)
            part = trips[trips.period == period]
            for name in segments:
                of = part[part.segment == name]
                table = np.zeros((len(zones), len(zones)))
                at = np.searchsorted(zones, of.origin_id), np.searchsorted(zones, of.destination_id)
                np.add.at(table, at, of.weight)
                matrix[name] = table
            links = links.drop(columns=[c for c in (free,) if c in links])
            options = {"block_centroid_flows": True}
            trucks = TrafficClass(name="t", mode="c", cost=free, demand=matrix, graph_options=options)
            network = dataclasses.replace(road.network, links=links)
            flows = TrafficAssignment(network=network, classes=[trucks], project=project).execute()
            ways = {n: flows.filter(regex=rf"^{n}_(ab|ba)$").sum(axis=1) for n in segments}
            own = {f"run {c}": result[f"{c}_ab"].fillna(0) + result[f"{c}_ba"].fillna(0) for c in CLASSES}
            day = pd.DataFrame(ways | own)
            total = day.fillna(0) + total
    return total


def main(run: Path) -> None:
    logging.disable(logging.WARNING)
    links = volumes(run)
    sites = counts.matched_sites(counts.roads(run), counts.read(), 2021)
    sites = sites[~sites["model input"] & sites["observed heavy"].notna()].reset_index(drop=True)
    at = pd.DataFrame([links.reindex(found).fillna(0).sum() for found in sites.links])
    counted = sites["observed heavy"]
    at.assign(site=sites.site, road=sites.road, counted=counted).to_csv(HERE / "work/by_segment.csv", index=False)
    print("Trucks at", len(at), "sites\n", at.sum().round(0).to_string(), "\ncounted", round(counted.sum()))
    fast, own = at[TRUCKS].sum(axis=1), at["run mcv"] + at["run hcv"]
    print("Fastest paths against the run's: R2", round(np.corrcoef(fast, own)[0, 1] ** 2, 3))

    left = (counted - at["run heavy"]).to_numpy()  # external trucks are set with counts of their own
    for label, weight in (("plain", np.ones(len(at))), ("1 / root of the count", 1 / np.sqrt(counted.to_numpy()))):
        x = at[TRUCKS].to_numpy()
        found = nnls(x * weight[:, None], left * weight)[0]
        rng = np.random.default_rng(0)
        draws = [rng.integers(len(at), size=len(at)) for _ in range(500)]
        many = [nnls((x * weight[:, None])[d], (left * weight)[d])[0] for d in draws]
        low, high = np.percentile(many, [5, 95], axis=0)
        error = [
            100 * np.sqrt(np.mean((x @ f + at["run heavy"] - counted) ** 2)) / counted.mean()
            for f in (np.ones(3), found)
        ]
        print(f"\n{label}: RMSE {error[0]:.1f}% as it is, {error[1]:.1f}% with the best factors")
        print(pd.DataFrame({"factor": found, "low": low, "high": high}, TRUCKS).round(2).to_string())
    print("\n", at[TRUCKS].corr().round(2).to_string())


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
