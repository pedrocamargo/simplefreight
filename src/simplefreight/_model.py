"""The model that users create."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from simplefreight import _calibration
from simplefreight._settings import ZoneRules, read_settings
from simplefreight._simulation import Day, simulate
from simplefreight._skims import Skims

if TYPE_CHECKING:
    from aequilibrae.matrix import AequilibraeMatrix


class FreightModel:
    """Simulates a weekday of the commercial vehicles of a city, one vehicle-day at a time

    Parameters
    ----------
    settings : str or Path
        The settings file, in YAML. The files that it names are relative to its folder.

    Attributes
    ----------
    settings : Settings
        The settings as read; `settings.segments` holds the sections of the segments, which can be changed between runs.
    periods : tuple of Period
        Their `name`, and the clock hours of their `start` and `end`.
    zone_ids : np.ndarray
        int64[Z], sorted.
    skims : Skims
        Takes the times and distances: `set_road` for each period and, for segments with planned tours or drivers'
        homes, `set_free_flow`.
    """

    def __init__(self, settings: str | Path) -> None:
        self.settings, self._zones, self._rules = read_settings(Path(settings))
        self.periods = self.settings.periods
        self.zone_ids = self._zones.ids
        self.skims = Skims(self.settings, self._zones)
        self._day: Day | None = None

    def set_zone_rules(self, rules: str | Path | pd.DataFrame | None) -> None:
        """Replace the zone rules

        Parameters
        ----------
        rules : str, Path, DataFrame or None
            A row per zone and rule: `zone_id`, `class` and `period`, by name or `all`, and `closed`, 1 where vehicles
            may not stop, or `daily_charge`, which a vehicle pays once a day. All the charged zones of a class are one
            charging area. None removes the rules.
        """
        source = Path(rules) if isinstance(rules, str) else rules
        self._rules = ZoneRules.read(source, self.settings, self._zones)

    def run(self) -> None:
        """Simulate the day, which replaces that of the last run"""
        self._day = simulate(self.settings, self._zones, self._rules, self.skims)

    def _last(self) -> Day:
        if self._day is None:
            raise RuntimeError("no results yet: call run()")
        return self._day

    @property
    def tours(self) -> pd.DataFrame:
        """The tours of the last run, one per vehicle-day, with the column names of simpletour where they mean the same

        `base_zone_id` is the zone that the vehicle belongs to and `number` its number there. In a segment with
        sequential tours the two name the same vehicle in every run. The tour starts at `origin_id` and ends at
        `end_zone_id`; `out_period` and `out_hour`, from 0 to 23, are those of the departure of its first trip, and
        `ret_period` and `ret_hour` of its last. `start_time` and `end_time` are clock hours, above 24 after midnight.
        `weight` is the number of vehicle-days that the row stands for, 1 without replications.
        """
        day, ids = self._last(), self.zone_ids
        first = np.flatnonzero(np.diff(day.tour, prepend=-1))
        last = np.append(first[1:], len(day.tour)) - 1
        return pd.DataFrame(
            {
                "tour_id": np.arange(len(day.base)),
                "segment": self._segment_names(day.segment),
                "assignment_class": self._class_names(day.segment),
                "base_zone_id": ids[day.base],
                "number": day.number,
                "origin_id": ids[day.start_zone],
                "end_zone_id": ids[day.end_zone],
                "out_period": self._period_names(day.period[first]),
                "ret_period": self._period_names(day.period[last]),
                "out_hour": _hour(day.departure[first]),
                "ret_hour": _hour(day.departure[last]),
                "start_time": day.start / 60,
                "end_time": day.end / 60,
                "stops": day.stops,
                "km": day.km,
                "daily_charge": day.charge,
                "weight": 1 / self.settings.replications,
            }
        )

    @property
    def trips(self) -> pd.DataFrame:
        """The trips of the last run, by tour and in order, with the column names of simpletour

        `trip_id` counts from 1 within the tour. `period` and `hour`, from 0 to 23, are those of the departure, and
        `departure_time` its clock hour, above 24 after midnight.
        """
        day, ids = self._last(), self.zone_ids
        segment = day.segment[day.tour]
        first = np.flatnonzero(np.diff(day.tour, prepend=-1))
        return pd.DataFrame(
            {
                "trip_id": np.arange(len(day.tour)) - first[day.tour] + 1,
                "tour_id": day.tour,
                "segment": self._segment_names(segment),
                "assignment_class": self._class_names(segment),
                "origin_id": ids[day.origin],
                "destination_id": ids[day.destination],
                "period": self._period_names(day.period),
                "hour": _hour(day.departure),
                "departure_time": day.departure / 60,
                "minutes": day.trip_minutes,
                "km": day.trip_km,
                "weight": 1 / self.settings.replications,
            }
        )

    def _period_names(self, period: np.ndarray) -> pd.Categorical:
        return pd.Categorical.from_codes(period, [period.name for period in self.periods])

    def _segment_names(self, segment: np.ndarray) -> pd.Categorical:
        return pd.Categorical.from_codes(segment, list(self.settings.segments))

    def _class_names(self, segment: np.ndarray) -> pd.Categorical:
        return pd.Categorical.from_codes(self._class_of_segment()[segment], self.settings.classes)

    def _class_of_segment(self) -> np.ndarray:
        return np.array([self.settings.classes.index(s["class"]) for s in self.settings.segments.values()], np.int8)

    def _groups(self, by: str) -> tuple[np.ndarray, list[str]]:
        """The segment or class of each tour, as a position, and their names"""
        if by not in ("segment", "class"):
            raise ValueError(f"unknown grouping {by!r}; expected segment or class")
        segment = self._last().segment
        if by == "segment":
            return segment, list(self.settings.segments)
        return self._class_of_segment()[segment], list(self.settings.classes)

    def summary(self) -> pd.DataFrame:
        """Tours, trips, distances and charges of the last run by segment and period, as the summary of simpletour

        One row per `segment`, with its `assignment_class`, and `period`: `tours`, those that start in the period;
        `trips`, those that start in it; `vehicle_km`, their distance; and `charges_paid`, the daily charges of the
        tours that start in it.
        """
        day, weight = self._last(), 1 / self.settings.replications
        segments, periods = list(self.settings.segments), [period.name for period in self.periods]
        n = len(periods)
        first = np.flatnonzero(np.diff(day.tour, prepend=-1))
        of_tour = day.segment.astype(np.int64) * n + day.period[first]
        of_trip = day.segment[day.tour].astype(np.int64) * n + day.period

        def total(group: np.ndarray, values: np.ndarray | None = None) -> np.ndarray:
            return weight * np.bincount(group, values, len(segments) * n)

        segment = np.repeat(np.arange(len(segments)), n)
        return pd.DataFrame(
            {
                "segment": self._segment_names(segment),
                "assignment_class": self._class_names(segment),
                "period": self._period_names(np.tile(np.arange(n), len(segments))),
                "tours": total(of_tour),
                "trips": total(of_trip),
                "vehicle_km": total(of_trip, day.trip_km),
                "charges_paid": total(of_tour, day.charge),
            }
        )

    def totals(self, by: str = "segment") -> pd.DataFrame:
        """Totals and averages of the last run by `segment` or by `class`

        `trip_km` is the mean length of a trip, those from the start and to the end of the day included.
        """
        day, weight = self._last(), 1 / self.settings.replications
        group, names = self._groups(by)

        def total(values: np.ndarray, groups: np.ndarray = group) -> np.ndarray:
            return weight * np.bincount(groups, values, len(names))

        vehicle_days, km = total(np.ones(len(group))), total(day.km)
        stops, trips = total(day.stops), total(np.ones(len(day.tour)), group[day.tour])
        with np.errstate(invalid="ignore"):
            return pd.DataFrame(
                {
                    "vehicle_days": vehicle_days,
                    "stops": stops,
                    "stops_per_tour": stops / vehicle_days,
                    "km": km,
                    "trip_km": km / trips,
                    "hours": total(day.end - day.start) / 60,
                    "daily_charges": total(day.charge),
                },
                index=pd.Index(names, name=by),
            )

    def trip_matrices(self, period: str, by: str = "class") -> AequilibraeMatrix:
        """The trips that start in a period: a float64 core per vehicle `class` or `segment`, over `zone_ids`"""
        from aequilibrae.matrix import AequilibraeMatrix

        periods = [p.name for p in self.periods]
        if period not in periods:
            raise ValueError(f"unknown period {period!r}; expected one of {', '.join(periods)}")
        day, n = self._last(), len(self.zone_ids)
        now = np.flatnonzero(day.period == periods.index(period))
        group, names = self._groups(by)
        of_trip = group[day.tour[now]]
        cell = day.origin[now].astype(np.int64) * n + day.destination[now]
        cores = {}
        for i, name in enumerate(names):
            trips = np.bincount(cell[of_trip == i], minlength=n * n)
            cores[name] = trips.reshape(n, n) / self.settings.replications
        matrix = AequilibraeMatrix(index=self.zone_ids)
        matrix.update(cores)
        return matrix

    def calibrate(
        self,
        targets: str | Path | pd.DataFrame | None = None,
        max_iterations: int = 20,
        tolerance: float = 0.01,
        zone_stops: bool = False,
    ) -> pd.DataFrame:
        """Run the model and change its settings until it meets targets

        Parameters
        ----------
        targets : str, Path or DataFrame, optional
            A row per target: `measure`, `group`, a segment or a vehicle class, and `target`. The measures are four of
            `totals` and `km_share`:

            - `vehicle_days` scales the rates.
            - `km` scales the rates or, where a target gives the `vehicle_days` of its segments, the coefficients of
              time.
            - `trip_km` scales the coefficients of time.
            - `stops_per_tour` shifts the constant of `go_on`, of sequential tours only.
            - `km_share`, with a column `period`, changes the start hours, of those that have a share: the part of the
              day's km that is of the trips that start in each period. Tours last hours, so that some profiles are out
              of reach; the start hours are then the nearest, and stay close to those that they were.
        max_iterations : int
        tolerance : float
            The largest relative error allowed or, of `km_share`, difference from the nearest share within reach; of
            `zone_stops`, the share of a segment's stops that another iteration would move.
        zone_stops : bool
            Also give each zone the part of the stops of a segment that the `size` of its `next_stop` has of the total,
            through a weight per zone. Without it, the zones that many others are near to get more stops than their
            size, and those of the outskirts fewer. Zones with less than some dozens of stops in a run hardly change.

        Returns
        -------
        pd.DataFrame
            The targets with the `initial` and `final` values, and those of every iteration in `attrs["history"]`.
            The changed settings stay in the model; `write_settings` writes them. With `zone_stops`, the settings name
            the weights as columns of the zones, `stop_weight_<segment>`: they are in `attrs["zones"]`, by zone_id, and
            belong in the zones that the written settings read.
        """
        return _calibration.calibrate(self, targets, max_iterations, tolerance, zone_stops)

    def fit_to_counts(
        self, counts: str | Path | pd.DataFrame, spread: float = 0.5, applied: pd.Series | None = None
    ) -> pd.DataFrame:
        """Scale the rates of the segments to traffic counts, given their volumes at the count sites

        The volumes are those of an assignment of `trip_matrices(period, by="segment")` of the last run. Counts tell how
        much traffic there is, but not if it comes from more tours, more stops or longer trips: only the rates change.

        Parameters
        ----------
        counts : str, Path or DataFrame
            A row per count: `count`; `other`, the vehicles in it that this model doesn't simulate, such as buses and
            external trucks, if any; and a column per segment, named after it, with its volume, 0 or empty where the
            count doesn't include it. Segments without a column keep their rates.
        spread : float
            How far the rates may be from right before seeing the counts: about the standard deviation of the factors.
        applied : Series, optional
            When fitting again after a run with the rates of an earlier fit: the product of the `factor` of the fits so
            far. `spread` then stays about the first rates. Without it, segments of which the counts say little drift.

        Returns
        -------
        pd.DataFrame
            By segment: the `factor` of its rates, its standard `error`, and `from_counts`, how much of what is known of
            it comes from the counts rather than from `spread`: near 0, they say nothing about the segment. The counts
            with the volumes `before` and `after` are in `attrs["counts"]`.
        """
        return _calibration.fit_to_counts(self.settings, counts, spread, applied)

    def write_settings(self, path: str | Path) -> None:
        """Write the settings with their current values; the files that they name stay relative to the file's folder"""
        text = yaml.safe_dump(self.settings.file, sort_keys=False, default_flow_style=None, width=120)
        Path(path).write_text(text, encoding="utf-8")

    def write_outputs(self, folder: str | Path, *, iteration: int | None = None, summary: bool = False) -> None:
        """Write vehicle_tours.parquet and vehicle_trips.parquet, the tables of `tours` and `trips`

        They can go in the folder of the outputs of simpletour, whose tours and trips are those of the residents. The
        seed of the settings is in their metadata.

        Parameters
        ----------
        folder : str or Path
            Created if missing.
        iteration : int, optional
            That of a feedback loop, added to every file name as `_iter_<nn>`, such as vehicle_tours_iter_01.parquet.
        summary : bool
            Also write vehicle_summary.parquet, the table of `summary`.
        """
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        suffix = "" if iteration is None else f"_iter_{iteration:02d}"
        metadata = {b"seed": str(self.settings.seed).encode()}

        def write(name: str, frame: pd.DataFrame) -> None:
            table = pa.Table.from_pandas(frame, preserve_index=False)
            table = table.replace_schema_metadata(table.schema.metadata | metadata)
            pq.write_table(table, folder / f"{name}{suffix}.parquet")

        write("vehicle_tours", self.tours)
        write("vehicle_trips", self.trips)
        if summary:
            write("vehicle_summary", self.summary())


def _hour(minutes: np.ndarray) -> np.ndarray:
    return (minutes // 60 % 24).astype(np.int8)
