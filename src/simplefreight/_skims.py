"""Road times and distances between the zones."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from simplefreight._settings import Settings, Zones

if TYPE_CHECKING:
    from aequilibrae.matrix import AequilibraeMatrix


class Skims:
    """The skims of a freight model, its `skims` attribute

    The setters take an AequilibraE `AequilibraeMatrix` with the cores `time`, in minutes, and `distance`, in km, not
    finite where there is no path. Its rows and columns are matched to the zones by its index, and other centroids and
    cores are ignored. Values within a zone are replaced by `intrazonal_ratio` of the settings times the smallest one
    from the zone to another.

    A class with a `speed` in the settings, such as bikes, has no times of its own: they are its distances without
    congestion at that speed, the same in every period.
    """

    def __init__(self, settings: Settings, zones: Zones) -> None:
        self._ids, self._ratio = zones.ids, settings.intrazonal_ratio
        self._classes, self._periods = settings.classes, tuple(period.name for period in settings.periods)
        # float32 (Z, Z) time and distance by class and period, None for free flow; classes may share them
        self._road: dict[tuple[str, str | None], tuple[np.ndarray, np.ndarray]] = {}

    def set_road(self, period: str, matrix: AequilibraeMatrix, classes: Sequence[str] | None = None) -> None:
        """Set the times and distances of a period, for some vehicle classes or, by default, for all without a
        `speed`"""
        if period not in self._periods:
            raise ValueError(f"unknown period {period!r}; expected one of {', '.join(self._periods)}")
        self._set(period, matrix, classes)

    def set_free_flow(self, matrix: AequilibraeMatrix, classes: Sequence[str] | None = None) -> None:
        """Set the times without congestion, for some vehicle classes or, by default, for all

        Drivers' homes and planned tours are chosen on them, so that they don't change from one iteration of a
        feedback loop to the next.
        """
        self._set(None, matrix, classes)

    def _set(self, period: str | None, matrix: AequilibraeMatrix, classes: Sequence[str] | None) -> None:
        time, distance = (read_skim(matrix, core, self._ids, self._ratio) for core in ("time", "distance"))
        if classes is None:
            classes = [name for name in self._classes if period is None or "speed" not in self._classes[name]]
        for name in classes:
            if name not in self._classes:
                raise ValueError(f"unknown class {name!r}; expected one of {', '.join(self._classes)}")
            speed = self._classes[name].get("speed")
            if speed is None:
                self._road[name, period] = time, distance
            elif period is None:
                self._road[name, period] = distance * np.float32(60 / speed), distance
            else:
                raise ValueError(f"class {name!r} has a speed: its times are its free-flow distances at that speed, "
                                 "the same in every period, so give it to set_free_flow alone")  # fmt: skip

    def road(self, vehicle_class: str, period: str) -> tuple[np.ndarray, np.ndarray]:
        """The times and distances of a class in a period"""
        if "speed" in self._classes.get(vehicle_class, {}):
            return self.free_flow(vehicle_class), self._road[vehicle_class, None][1]
        if (vehicle_class, period) not in self._road:
            raise ValueError(f"no skims of class {vehicle_class!r} in period {period!r}: call skims.set_road")
        return self._road[vehicle_class, period]

    def free_flow(self, vehicle_class: str) -> np.ndarray:
        """The times of a class without congestion"""
        if (vehicle_class, None) not in self._road:
            raise ValueError(f"no free-flow skims of class {vehicle_class!r}: call skims.set_free_flow")
        return self._road[vehicle_class, None][0]


def read_skim(matrix: AequilibraeMatrix, core: str, zones: np.ndarray, ratio: float) -> np.ndarray:
    """float32 (Z, Z), a core of a skim for the ids `zones`: inf without a path and, within a zone, `ratio` times the
    smallest value from it to another"""
    at = pd.Index(np.asarray(matrix.index).astype(np.int64)).get_indexer(zones)
    if (at < 0).any():
        raise ValueError(f"the index of the skims has no zone {zones[at < 0][0]}")
    if core not in matrix:
        raise ValueError(f"the skims have no core {core!r}; expected time and distance")
    values = np.asarray(matrix[core])[np.ix_(at, at)].astype(np.float32)
    values[~np.isfinite(values)] = np.inf
    np.fill_diagonal(values, np.inf)
    np.fill_diagonal(values, ratio * values.min(axis=1))
    return values
