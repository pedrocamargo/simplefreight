"""Running simplefreight in an AequilibraE project: skims, vehicles, their tours and the assignment.

This module is the example's, not simplefreight's: copy it into the project's `run` folder and adapt it.
`run/__init__.py` imports `freight_model` and `calibrate`, and `parameters.yml` lists them under `run`.

What the project must provide: the road network, with link times in minutes, and a centroid with connectors for every
`zone_id` of the zones.

The example has no residents' traffic, and so no congestion: every period has the free-flow times, and the vehicles take
the paths of least time. In a model with a feedback loop, such as that of simpletour, give `skims.set_road` the
congested times of each iteration, run the freight model again, and assign its matrices as classes of their own beside
the cars.

A run writes, in the folder of the project:

- `demand_results/`: `vehicles.parquet`, `vehicle_tours.parquet`, `vehicle_trips.parquet`, `vehicle_summary.parquet`
  and, if there are stops that nobody makes, `vehicle_undone.parquet`;
- `matrices/`: the trips of every period by class, in OMX: `freight_<period>`;
- the results database: the vehicles by link, class and direction: `freight_<period>`. Classes with a `speed`, such as
  e-bikes, have trips and matrices, but take no room of the cars, and aren't assigned.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from aequilibrae.matrix import AequilibraeMatrix
from aequilibrae.project.project import Project
from aequilibrae.traffic import TrafficAssignment, TrafficClass

from simplefreight import FreightModel

MODE = "c"  # the mode letter of the links that the vehicles may use
TIME = "free_flow_time"  # the link field with the time, in minutes
METRES_PER_KM = 1000  # AequilibraE keeps link distances in metres


def freight_model(project: Project, settings_path: str | Path) -> FreightModel:
    """Run the model: skims, tours and assignment. Returns the model, with its tours and trips"""
    folder = project.project_base_path
    model = model_with_skims(project, settings_path)
    model.run()
    model.write_outputs(folder / "demand_results", summary=True)
    project.matrices.folder.mkdir(exist_ok=True)
    for period in model.periods:
        name = f"freight_{period.name}"
        matrix = model.trip_matrices(period.name)
        (project.matrices.folder / f"{name}.omx").unlink(missing_ok=True)
        project.matrices.save_matrix(f"{name}.omx", matrix, procedure="simplefreight")
        if name in project.results.list()["table_name"].to_numpy():
            project.results.delete_result(name)
        motor = [of for of in matrix if "speed" not in model.settings.classes[of]]
        volumes = link_volumes(project, matrix, motor)
        project.results.create(name, volumes, procedure="simplefreight", reference_table="links")
    return model


def calibrate(project: Project, settings_path: str | Path, targets_path: str | Path, output_path: str | Path):
    """Calibrate on the skims of the network, write the calibrated settings and return the report"""
    folder = project.project_base_path
    model = model_with_skims(project, settings_path)
    report = model.calibrate(folder / targets_path)
    model.write_settings(folder / output_path)  # in the folder of the settings, as the paths in it are relative to it
    return report


def model_with_skims(project: Project, settings_path: str | Path) -> FreightModel:
    """The model of a settings file, with free-flow times in every period"""
    model = FreightModel(project.project_base_path / settings_path)
    skims = free_flow_skims(project, model.zone_ids)
    model.skims.set_free_flow(skims)
    for period in model.periods:
        model.skims.set_road(period.name, skims)
    return model


def free_flow_skims(project: Project, zone_ids: np.ndarray) -> AequilibraeMatrix:
    """Time, in minutes, and distance, in km, of the paths of least time between the zones"""
    graph = project.road.build_graph(MODE, TIME, fields=["distance"], centroids=zone_ids, skimming=[TIME, "distance"])
    skims = graph.compute_skims().results.skims
    matrix = AequilibraeMatrix(index=zone_ids)
    matrix.update({"time": skims[TIME], "distance": skims["distance"] / METRES_PER_KM})
    return matrix


def link_volumes(project: Project, trips: AequilibraeMatrix, names: list[str] | None = None) -> pd.DataFrame:
    """The vehicles on each link, by class and direction, on the paths of least time, of some matrices or of all"""
    names = list(trips) if names is None else names
    zone_ids = np.asarray(trips.index)
    network = replace(project.road.build_network(fields=[TIME], modes=[MODE]), centroids=zone_ids)
    classes = []
    for name in names:
        demand = AequilibraeMatrix(index=zone_ids)
        demand[name] = np.array(trips[name])  # the columns of the result are named after it
        classes.append(TrafficClass(name=name, mode=MODE, cost=TIME, demand=demand))
    flows = TrafficAssignment(network=network, classes=classes, project=project).execute()
    return flows[[f"{name}_{way}" for name in names for way in ("ab", "ba", "tot")]]
