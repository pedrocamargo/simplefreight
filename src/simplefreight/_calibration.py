"""Changes the settings until a simulated day meets targets, or by traffic counts."""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from simplefreight._settings import RATE, Settings, read_table

if TYPE_CHECKING:
    from simplefreight._model import FreightModel
    from simplefreight._simulation import Day

MEASURES = ("vehicle_days", "km", "stops_per_tour", "trip_km", "km_share")
MAX_STEP = 2.0  # largest change of a constant, or of the log of a rate or coefficient, in one iteration
FIRST_HOURS = 0.003  # weight of the start hours of the settings against 1 of the targets of km_share
# Stops that hold the weight of a zone to 1, as those of a run are mostly chance where they are few. 10 to 15 came
# closest to the zone totals on other simulated days in Chicago, with 30 to 60 stops a zone
FIRST_STOPS = 15

logger = logging.getLogger(__name__)


def calibrate(
    model: FreightModel,
    targets: str | Path | pd.DataFrame | None,
    max_iterations: int,
    tolerance: float,
    zone_stops: bool,
) -> pd.DataFrame:
    """`FreightModel.calibrate`"""
    if targets is None:
        targets = pd.DataFrame(columns=["measure", "group", "period", "target"])
    table = targets if isinstance(targets, pd.DataFrame) else read_table(Path(targets), "targets")
    if "period" not in table:
        table = table.assign(period=None)
    table = table[["measure", "group", "period", "target"]].reset_index(drop=True)
    settings, periods = model.settings, [period.name for period in model.periods]
    levers = _levers(table, settings, periods)
    goal = table["target"].to_numpy(np.float64)
    shares = (table["measure"] == "km_share").to_numpy()
    profiles = [rows.index[rows["period"].map(periods.index).argsort()] for _, rows in table[shares].groupby("group")]
    first_hours = {name: dict(section["start_hours"]) for name, section in settings.segments.items()}
    history = []
    # Of the steps: a step that overshot its target is halved. Without it, planned tours swing around a target of
    # vehicle-days, as the last stop that fills the tours of a depot calls for one more
    size, side = np.ones(len(table)), np.zeros(len(table))
    while True:
        model.run()
        value, error, hours = np.empty(len(table)), np.empty(len(table)), {}
        value[~shares] = _measure(model, table[~shares])
        error[~shares] = np.abs(value[~shares] / goal[~shares] - 1)
        for rows in profiles:
            of_segments = {name: first_hours[name] for name in levers[rows[0]][1]}
            value[rows], best, new = _fit_hours(model._last(), settings, of_segments, goal[rows])
            error[rows] = np.abs(value[rows] - best)
            hours |= new
        history.append(value)
        moved, weights = _weigh_zones(model) if zone_stops else (0.0, {})
        largest = max([*error, moved])
        logger.info("calibration iteration %d: largest error %.4f", len(history) - 1, largest)
        if largest <= tolerance:
            break
        if len(history) > max_iterations:
            logger.warning("calibration stopped with an error of %.4f, above the tolerance", largest)
            break
        for name, weight in weights.items():
            column = f"stop_weight_{name}"
            model._zones.table[column] = weight
            settings.segments[name]["next_stop"]["weight"] = column
        before, side = side, np.sign(value - goal)
        size = np.where(side * before < 0, size / 2, np.minimum(1.5 * size, 2.0))
        for i in np.flatnonzero(~shares):
            lever, segments = levers[i]
            sections = [settings.segments[name] for name in segments]
            _move(lever, sections, float(goal[i]), float(value[i]), float(size[i]))
        for name, new in hours.items():
            settings.segments[name]["start_hours"].update(new)
    if (missed := np.abs(value - goal)[shares].max(initial=0)) > tolerance:
        logger.warning("start hours bring the shares of the km only to within %.3f of their targets", missed)
    report = table.assign(initial=history[0], final=history[-1])
    report.attrs["history"] = pd.DataFrame(np.column_stack(history)).rename_axis(columns="iteration")
    if zone_stops:
        report.attrs["zones"] = model._zones.table.filter(regex="^stop_weight_")
    return report


def _weigh_zones(model: FreightModel) -> tuple[float, dict[str, np.ndarray]]:
    """The weights of the zones, by segment, that would give each its part of the stops of the last run, as the sizes of
    `next_stop` have them, and the largest share of the stops of a segment that they would move"""
    day, zones = model._last(), model._zones
    stop = np.diff(day.tour, append=-1) == 0  # all the trips but the last of each tour
    segment, zone = day.segment[day.tour[stop]], day.destination[stop]
    moved, weights = 0.0, {}
    for s, (name, section) in enumerate(model.settings.segments.items()):
        shut = model._rules.closed[model.settings.classes.index(section["class"])].all(axis=0)
        size = np.where(shut, 0.0, zones.size(section["next_stop"]["size"]))
        now = zones.stop_size(section["next_stop"])
        made = np.bincount(zone[segment == s], minlength=len(zones))
        goal, before = size * made.sum() / size.sum(), np.divide(now, size, out=np.ones(len(zones)), where=size > 0)
        weight = (FIRST_STOPS + before * goal) / (FIRST_STOPS + made)
        weight *= size.sum() / (weight * size).sum()
        moved = max(moved, (np.abs(weight - before) * goal).sum() / 2 / max(made.sum(), 1))
        weights[name] = weight
    return moved, weights


def _levers(table: pd.DataFrame, settings: Settings, periods: list[str]) -> list[tuple[str, list[str]]]:
    """What each target moves, `rate`, `go_on`, `time` or `hours`, and in which segments"""

    def segments_of(group: str) -> list[str]:
        return [name for name, section in settings.segments.items() if group in (name, section["class"])]

    levers, taken = [], {}
    counted = {name for group in table.loc[table["measure"] == "vehicle_days", "group"] for name in segments_of(group)}
    for measure, group, _, target in table.itertuples(index=False):
        where = f"targets: {measure} of {group}"
        if measure not in MEASURES:
            raise ValueError(f"{where}: unknown measure; expected one of {', '.join(MEASURES)}")
        segments = segments_of(group)
        if not segments:
            raise ValueError(f"{where}: expected a segment or a class of the settings")
        if not (target > (measure == "stops_per_tour") or (measure == "km_share" and target == 0)):
            raise ValueError(f"{where}: {target} is too low")
        lever = {"vehicle_days": "rate", "stops_per_tour": "go_on", "trip_km": "time", "km_share": "hours"}.get(measure)
        if measure == "km":  # with the number of vehicles given, their legs make up the km
            lever = "time" if counted.intersection(segments) else "rate"
        for name in segments:
            section = settings.segments[name]
            if (other := taken.setdefault((name, lever), where)) != where:
                raise ValueError(f"{where}: it changes the same setting of {name} as {other[len('targets: ') :]}")
            if lever == "go_on" and section["tour"] == "planned":
                raise ValueError(f"{where}: {name} has planned tours; change its max_stops instead")
            if lever == "time" and section["next_stop"]["time"] >= 0:
                raise ValueError(f"{where}: segments.{name}.next_stop.time must be below 0")
        levers.append((lever, segments))
    for group, rows in table[table["measure"] == "km_share"].groupby("group"):
        if sorted(rows["period"]) != sorted(periods) or abs(rows["target"].sum() - 1) > 0.01:
            raise ValueError(f"targets: km_share of {group}: expected a share for each period, which add up to 1")
    return levers


def _measure(model: FreightModel, table: pd.DataFrame) -> np.ndarray:
    totals = pd.concat([model.totals("segment"), model.totals("class")])
    values = np.array([totals.loc[key] for key in zip(table["group"], table["measure"], strict=True)], np.float64)
    if (bad := ~(values > 0)).any():
        row = table[bad].iloc[0]
        raise ValueError(f"targets: {row['measure']} of {row['group']}: the model gives none")
    return values


def _fit_hours(
    day: Day, settings: Settings, first_hours: dict[str, dict[int, float]], goal: np.ndarray
) -> tuple[np.ndarray, np.ndarray, dict[str, dict[int, float]]]:
    """The share of the km in each period of the last run, the best that other start hours give, and these by segment

    A tour of a segment that starts in an hour drives in each period what those of the last run do.
    """
    n_segments, n_periods = len(settings.segments), len(settings.periods)
    where = [list(settings.segments).index(name) for name in first_hours]
    start = day.segment.astype(np.int64) * 24 + (day.start // 60).astype(np.int64) % 24
    cell = start[day.tour] * n_periods + day.period
    km = np.bincount(cell, day.trip_km, n_segments * 24 * n_periods).reshape(n_segments, 24, n_periods)[where]

    def table(hours: list[dict[int, float]]) -> np.ndarray:
        share = np.array([[of.get(hour, 0.0) for hour in range(24)] for of in hours])
        return share / share.sum(axis=1, keepdims=True)

    first = table(list(first_hours.values()))
    now = share = table([settings.segments[name]["start_hours"] for name in first_hours])
    km_per_share = np.divide(km, now[:, :, None], out=np.zeros_like(km), where=now[:, :, None] > 0)
    of_hour = km_per_share.sum(axis=2)
    for _ in range(200):  # expectation-maximisation of the share of each start hour
        by_period = np.einsum("sh,shp->p", share, km_per_share)
        pull = km_per_share @ np.divide(goal * by_period.sum(), by_period, out=np.ones(n_periods), where=by_period > 0)
        share = share * np.divide(pull, of_hour, out=np.ones_like(pull), where=of_hour > 0)
        share = (share / share.sum(axis=1, keepdims=True) + FIRST_HOURS * first) / (1 + FIRST_HOURS)
    best = np.einsum("sh,shp->p", share, km_per_share)
    hours = {name: {h: float(share[i, h]) for h in of} for i, (name, of) in enumerate(first_hours.items())}
    return km.sum(axis=(0, 1)) / km.sum(), best / best.sum(), hours


def _scale_rates(section: dict, factor: float) -> None:
    rates = section[RATE[section["tour"]]]
    for name in rates:
        rates[name] *= factor


def _move(lever: str, sections: list[dict], goal: float, value: float, size: float) -> None:
    for section in sections:
        if lever == "rate":
            _scale_rates(section, (goal / value) ** min(size, 1.0))
        elif lever == "go_on":
            # The stops after the first are close to the odds of going on
            shift = size * math.log((goal - 1) / max(value - 1, 1e-3))
            section["go_on"]["constant"] += min(max(shift, -MAX_STEP), MAX_STEP)
        else:
            factor = math.exp(min(max(size * math.log(value / goal), -MAX_STEP), MAX_STEP))
            stop = section["next_stop"]
            for name in stop.keys() & {"time", "time_to_end"}:
                stop[name] *= factor


def fit_to_counts(
    settings: Settings, counts: str | Path | pd.DataFrame, spread: float, applied: pd.Series | None
) -> pd.DataFrame:
    """`FreightModel.fit_to_counts`"""
    table = counts if isinstance(counts, pd.DataFrame) else read_table(Path(counts), "counts")
    names = [name for name in settings.segments if name in table]
    if not names:
        raise ValueError("counts: expected a column with the volumes of a segment, named after it")
    count, volume = table["count"].to_numpy(np.float64), table[names].fillna(0).to_numpy(np.float64)
    other = table["other"].to_numpy(np.float64) if "other" in table else np.zeros(len(table))
    if not ((count >= 0) & (other >= 0) & (volume >= 0).all(axis=1)).all():
        raise ValueError("counts: expected numbers from 0 in count, other and the volumes")

    use = volume.sum(axis=1) > 0
    prior, factor = 1 / spread**2, np.ones(len(names))
    earlier = np.ones(len(names)) if applied is None else applied[names].to_numpy(np.float64)
    for _ in range(10_000):
        # Counts are taken to vary by as much around the model as they do at its best, in proportion to their size
        modelled = (other + volume @ factor)[use]
        geh_squared = 2 * (modelled - count[use]) ** 2 / (modelled + count[use])
        noise = max(geh_squared.sum() / max(use.sum() - len(names), 1), 1.0)
        pull = factor * (volume[use].T @ (count[use] / modelled))
        before, factor = factor, (prior + pull / noise) / (prior * earlier + volume[use].sum(axis=0) / noise)
        if np.abs(factor / before - 1).max() < 1e-7:
            break
    of_prior = prior / factor**2
    information = (volume[use].T / modelled) @ volume[use] / noise + np.diag(of_prior)
    variance = np.diag(np.linalg.inv(information))
    for name, value in zip(names, factor, strict=True):
        _scale_rates(settings.segments[name], float(value))
    report = pd.DataFrame(
        {"factor": factor, "error": np.sqrt(variance), "from_counts": 1 - of_prior * variance},
        index=pd.Index(names, name="segment"),
    )
    report.attrs["counts"] = table.assign(before=other + volume.sum(axis=1), after=other + volume @ factor)
    return report
