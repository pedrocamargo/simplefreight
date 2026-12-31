"""Changes the settings until a simulated day meets targets, or by traffic counts."""

from __future__ import annotations

import copy
import logging
import math
from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from simplefreight._generation import MEASURES as OF_FIRMS
from simplefreight._generation import RateFit, fleet
from simplefreight._settings import RECEIVES, Settings, most_stops, read_table, works_for

if TYPE_CHECKING:
    from simplefreight._model import FreightModel
    from simplefreight._simulation import Day

MEASURES = ("vehicles", "vehicle_days", "stops", "km", "stops_per_tour", "trip_km", "km_share", "stops_share")
COLUMNS = ["measure", "group", "industry", "period", "stops", "target"]
MAX_STEP = 2.0  # largest change of a constant, or of the log of a rate or coefficient, in one iteration
# Weights of the squared steps between the logs of the factors of start hours in a row, against 1 of the divergence of
# the shares of the km from their targets. The first gives back smooth hours from the shares that they lead to
ROUGHNESS = 3e-4, 1e-3, 3e-3, 1e-2, 3e-2, 0.1, 0.3
# Stops that hold the weight of a zone to 1, as those of a run are mostly chance where they are few. 10 to 15 came
# closest to the zone totals on other simulated days in Chicago, with 30 to 60 stops a zone
FIRST_STOPS = 15
# With the coefficient of time of a chain
CHOICE = {"services": "customers", "goods": "suppliers", "gig": "workers", "on_demand": "pickups"}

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
        targets = pd.DataFrame(columns=["measure", "group", "target"])
    table = targets if isinstance(targets, pd.DataFrame) else read_table(Path(targets), "targets")
    settings, periods = model.settings, [period.name for period in model.periods]
    sizes = [name for name in table if name not in COLUMNS and name in model._inputs.firms.table]
    named = [name for name in COLUMNS if name != "industry" or name in table]
    named[named.index("period") : named.index("period")] = sizes
    table = table.assign(**{name: None for name in ("industry", "period") if name not in table})
    table = table.assign(stops=table.get("stops", np.nan)).reset_index(drop=True)
    table["industry"] = table["industry"].astype(object).where(table["industry"].notna(), None)
    fits = _rate_fits(table, model, sizes)
    fitted = np.isin(np.arange(len(table)), [i for rows, _ in fits for i in rows])
    levers, held = _levers(table, settings, periods, fits)
    given = dict.fromkeys(table.loc[table["measure"] == "vehicles", "group"])  # classes
    goal = table["target"].to_numpy(np.float64)
    of_km, of_stops = ((table["measure"] == name).to_numpy() for name in ("km_share", "stops_share"))
    shares = of_km | of_stops | fitted
    bands = [rows.index[rows["stops"].argsort()] for _, rows in table[of_stops].groupby("group")]
    profiles = [rows.index[rows["period"].map(periods.index).argsort()] for _, rows in table[of_km].groupby("group")]
    first_hours = {name: dict(of["start_hours"]) for name, of in settings.segments.items() if "start_hours" in of}
    history, kept, least = [], None, np.inf
    part, off = np.ones(len(fits)), np.full(len(fits), np.inf)  # of the change that each fit finds, and its error
    # Of the steps: a step that overshot its target is halved. Without it, planned tours swing around a target of
    # vehicle-days, as the last stop that fills the tours of a depot calls for one more
    size, side = np.ones(len(table)), np.zeros(len(table))
    while True:
        model.run()
        value, error, hours = np.empty(len(table)), np.empty(len(table)), {}
        value[~shares] = _measure(model, table[~shares])
        error[~shares] = np.abs(value[~shares] / goal[~shares] - 1)
        for i, (rows, fit) in enumerate(fits):
            value[rows] = fit.values(model._last())
            error[rows] = np.abs(value[rows] / fit.solve(value[rows]) - 1)
            before, off[i] = off[i], error[rows].max()
            part[i] = part[i] / 2 if off[i] > before else part[i]
        for rows in profiles:
            of_segments = {name: first_hours[name] for _, name in levers[rows[0]]}
            value[rows], best, new = _fit_hours(
                model._last(),
                settings,
                model._inputs.rules.banned,
                table["group"][rows[0]],
                of_segments,
                goal[rows],
                tolerance,
            )
            error[rows] = np.abs(value[rows] - best)
            hours |= new
        for rows in bands:
            value[rows] = _stops_shares(model._last(), settings, table["group"][rows[0]], table["stops"][rows])
            error[rows] = np.abs(value[rows] - goal[rows])
        history.append(value)
        moved, weights = _weigh_zones(model) if zone_stops else (0.0, {})
        largest = max([*error, moved])
        logger.info("calibration iteration %d: largest error %.4f", len(history) - 1, largest)
        # Over all targets, as one out of reach has the largest error in every iteration, and would choose one by chance
        left = np.maximum([*(error - tolerance), moved - tolerance], 0).sum()
        if left < least:
            least = left
            zones = model._inputs.zones.table
            kept = (
                copy.deepcopy((settings.classes, settings.segments)),
                (value, error, moved),
                zones.filter(regex="^stop_weight_").copy(),
            )
        if largest <= tolerance:
            break
        if len(history) > max_iterations:
            if kept is not None and left != least:
                (classes, segments), (value, error, moved), zone_weights = kept
                settings.classes.update(classes)
                settings.segments.update(segments)
                model._inputs.zones.table[zone_weights.columns] = zone_weights
                model.run()
            off = table.assign(error=error)[error > tolerance].groupby(["measure", "group"], sort=False)["error"].max()
            names = [f"{measure} of {group} by {by:.3f}" for (measure, group), by in off.items()]
            names += [f"zone_stops by {moved:.3f}"] if moved > tolerance else []
            logger.warning("calibration stopped before it met all targets; it misses %s", ", ".join(names))
            break
        for name, weight in weights.items():
            column = f"stop_weight_{name}"
            model._inputs.zones.table[column] = weight
            settings.segments[name]["customers"]["weight"] = column
        fleets = {name: _by_industry(model, name) for name in given}
        before, side = side, np.sign(value - goal)
        size = np.where(side * before < 0, size / 2, np.minimum(1.5 * size, 2.0))
        for i in np.flatnonzero(~shares):
            for lever, name in levers[i]:
                _move(lever, settings, name, float(goal[i]), float(value[i]), float(size[i]))
        for i, (_, fit) in enumerate(fits):
            fit.move(part[i])
        for name, had in fleets.items():  # those that go out are held to targets of their own
            have = _by_industry(model, name)
            for section in (settings.segments[of] for of in held if settings.segments[of].get("class") == name):
                for industry in section["goes_out"]:
                    if have[industry] > 0:
                        section["goes_out"][industry] *= had[industry] / have[industry]
        _make_room(settings, set(given), [fit for _, fit in fits])
        for rows in bands:
            pull = np.clip(goal[rows] / np.maximum(value[rows], 1e-3), 1 / 3, 3) ** np.minimum(size[rows], 1.0)
            for most in _rounds(settings, table["group"][rows[0]]):
                for stops in most:
                    most[stops] *= float(pull[_band(table["stops"][rows], stops)])
        for name, new in hours.items():
            settings.segments[name]["start_hours"].update(new)
    missed = np.abs(value - goal)
    if missed[of_km].max(initial=0) > tolerance:
        logger.warning(
            "start hours bring the shares of the km only to within %.3f of their targets", missed[of_km].max()
        )
    if missed[of_stops].max(initial=0) > tolerance:
        logger.warning("max_stops brings the shares of the tours only to within %.3f", missed[of_stops].max())
    missed = np.abs(value - goal)[fitted] / goal[fitted]
    if missed.max(initial=0) > tolerance:
        logger.warning("rates and powers bring the targets by industry and size only to within %.1f%%",
                       100 * missed.max())  # fmt: skip
    report = table[named].assign(initial=history[0], final=value)
    # Lists, as pandas compares the attrs of tables that it joins, and can't compare tables in them
    report.attrs["history"] = pd.DataFrame(np.column_stack(history)).to_dict("list")
    if zone_stops:
        weights = model._inputs.zones.table.filter(regex="^stop_weight_")
        report.attrs["zones"] = weights.rename_axis("zone_id").reset_index().to_dict("list")
    return report


def _by_industry(model: FreightModel, name: str) -> dict[str, float]:
    """The vehicles that the settings give the firms of a class, by industry"""
    firms = model._inputs.firms
    vehicles = np.bincount(firms.industry, sum(fleet(model.settings, firms, name)), len(firms.industries))
    return dict(zip(firms.industries, vehicles.tolist(), strict=True))


def _weigh_zones(model: FreightModel) -> tuple[float, dict[str, np.ndarray]]:
    """The weights of the zones, by segment, that would give each its part of the stops of the last run, that which its
    customers have of the weight of all, and the largest share of the stops of a segment that they would move"""
    day, inputs = model._last(), model._inputs
    n = len(inputs.zones)
    stop = np.diff(day.tour, append=-1) == 0  # all the trips but the last of each tour
    segment, zone = day.segment[day.tour[stop]], day.destination[stop]
    moved, weights = 0.0, {}
    for s, (name, section) in enumerate(model.settings.segments.items()):
        if section["chain"] != "services":  # deliveries and parcels are where their customers are
            continue
        _, shut = inputs.rules.all_day[list(model.settings.classes).index(section["class"])]
        size = np.where(shut, 0.0, inputs.customers(name, section))
        made = np.bincount(zone[segment == s], minlength=n)
        goal, before = size * made.sum() / size.sum(), np.ones(n) * inputs.zone_weight(section)
        weight = (FIRST_STOPS + before * goal) / (FIRST_STOPS + made)
        weight *= size.sum() / (weight * size).sum()
        moved = max(moved, (np.abs(weight - before) * goal).sum() / 2 / max(made.sum(), 1))
        weights[name] = weight
    return moved, weights


def _band(first: pd.Series, stops: np.ndarray | int) -> np.ndarray:
    """The position of the band of a number of stops, from the first number of each band"""
    return np.searchsorted(first.to_numpy(), stops, side="right") - 1


def _of_group(day: Day, settings: Settings, group: str) -> np.ndarray:
    """Whether each tour is of a segment or a class"""
    if group in settings.segments:
        return day.segment == list(settings.segments).index(group)
    return day.vehicle_class[day.vehicle] == list(settings.classes).index(group)


def _stops_shares(day: Day, settings: Settings, group: str, first: pd.Series) -> np.ndarray:
    """Of the tours of a segment or class, the share with the stops of each band"""
    stops = day.stops[_of_group(day, settings, group) & (day.stops > 0)]
    if not len(stops):
        raise ValueError(f"targets: stops_share of {group}: the model gives no tours")
    return np.bincount(_band(first, stops), minlength=len(first)) / len(stops)


def _segments_of(settings: Settings, group: str) -> list[str]:
    return [name for name in settings.segments if group in (name, *settings.classes_of(name))]


def _rounds(settings: Settings, group: str) -> list[dict[int, float]]:
    """The shares by stops, `max_stops`, of the tours of a segment or class"""
    found = {}
    for name in _segments_of(settings, group):
        section = settings.segments[name]
        for of_class in settings.classes_of(name) if group == name else [group]:
            most = most_stops(section, of_class) if section["chain"] == "goods" else None
            if not isinstance(most, dict):
                raise ValueError(f"targets: stops_share of {group}: segments.{name}.max_stops must be shares by stops")
            found[id(most)] = most
    return list(found.values())


def _rate_fits(table: pd.DataFrame, model: FreightModel, sizes: list[str]) -> list[tuple[np.ndarray, RateFit]]:
    """The rows of targets by industry or size, with those of the whole of the same class or segment, and their fits"""
    settings, scope = model.settings, []
    for measure, group in zip(table["measure"], table["group"], strict=True):
        section = settings.segments.get(group, {})
        scope.append((measure, section.get("class", group) if measure == "vehicle_days" else group))
    detailed = table["industry"].notna() | table[sizes].notna().any(axis=1)
    fits = []
    for key in dict.fromkeys(of for of, one in zip(scope, detailed, strict=True) if one):
        rows = np.flatnonzero([of == key for of in scope])
        measure, group = key[0], table["group"][rows[0]]
        where = f"targets: {measure} of {group}"
        if measure not in OF_FIRMS:
            raise ValueError(f"{where}: only {', '.join(OF_FIRMS)} may be by industry or size")
        if not _segments_of(settings, group) or (measure == "vehicles" and "vehicles" not in settings.classes[group]):
            raise ValueError(f"{where}: expected a segment or a class of the settings, with rates by industry")
        if not (table["target"][rows] > 0).all():
            raise ValueError(f"{where}: expected targets above 0")
        fits.append((rows, RateFit(settings, model._inputs, table.loc[rows], sizes)))
    return fits


def _levers(
    table: pd.DataFrame, settings: Settings, periods: list[str], fits: list[tuple[np.ndarray, RateFit]]
) -> tuple[list[list[tuple[str, str]]], list[str]]:
    """What each target moves: `fleet` or `trucks` of a class, or `rate`, `go_on`, `time`, `hours` or `stops` of a
    segment; nothing for those of `fits`, which move rates by industry. And the segments of services
    whose rates have a target"""
    levers, taken = [], {}
    for rows, fit in fits:
        lever = "fleet" if fit.measure == "vehicles" else "rate"
        taken |= {(name, lever): f"targets: {fit.measure} of {table['group'][rows[0]]}" for name in fit.names}
    fitted = {i for rows, _ in fits for i in rows}
    of_rates = table[table["measure"].isin(["vehicle_days", "stops"])]
    counted = {
        name
        for measure, group in zip(of_rates["measure"], of_rates["group"], strict=True)
        for name in _segments_of(settings, group)
        if settings.segments[name]["chain"] == ("services" if measure == "vehicle_days" else "goods")
    }
    for i, (measure, group, target) in enumerate(zip(table["measure"], table["group"], table["target"], strict=True)):
        if i in fitted:
            levers.append([])
            continue
        where = f"targets: {measure} of {group}"
        if measure not in MEASURES:
            raise ValueError(f"{where}: unknown measure; expected one of {', '.join(MEASURES)}")
        segments = _segments_of(settings, group)
        if not segments:
            raise ValueError(f"{where}: expected a segment or a class of the settings")
        if measure == "vehicles":
            if "vehicles" not in settings.classes.get(group, {}):
                raise ValueError(f"{where}: expected a class whose vehicles the settings give")
            taken[group, "fleet"] = where
            levers.append([("fleet", group)])
            continue
        if not (target > (measure == "stops_per_tour") or (measure.endswith("_share") and target == 0)):
            raise ValueError(f"{where}: {target} is too low")
        lever = {"stops_per_tour": "go_on", "trip_km": "time", "km_share": "hours", "stops_share": "stops"}.get(measure)
        moves = []
        for name in segments:
            section = settings.segments[name]
            if section["chain"] == "on_demand" and measure not in ("stops", "trip_km"):
                raise ValueError(f"{where}: of orders, expected stops or trip_km")
            if measure == "vehicle_days" and section["chain"] == "goods":
                moves += [("trucks", of) for of in ([group] if group != name else settings.classes_of(name))]
            elif (
                measure == "km_share"
                and section["chain"] == "gig"
                and any(settings.segments[of]["chain"] == "on_demand" for of in works_for(section))
            ):
                raise ValueError(f"{where}: gig workers of {name} drive when there are orders, of some order_hours")
            elif measure == "stops" and section["chain"] == "services":
                raise ValueError(f"{where}: {name} makes stops as it goes on; give vehicle_days and stops_per_tour")
            elif measure == "km" and name in counted:
                moves.append(("time", name))  # with the vehicles or deliveries given, their legs make up the km
            else:
                moves.append((lever or "rate", name))
        moves = list(dict.fromkeys(moves))
        for lever, name in moves:
            if (other := taken.setdefault((name, lever), where)) != where:
                raise ValueError(f"{where}: it changes the same setting of {name} as {other[len('targets: ') :]}")
            section = settings.segments.get(name, {})
            if lever == "go_on" and "go_on" not in section:
                raise ValueError(f"{where}: {name} plans its tours; change its max_stops instead")
            if lever == "time":
                part = CHOICE.get(section["chain"])
                if part is None:
                    raise ValueError(
                        f"{where}: the trips of {name} have no coefficient of time, as depots have territories"
                    )
                if section[part]["time"] >= 0:
                    raise ValueError(f"{where}: segments.{name}.{part}.time must be below 0")
        levers.append(moves)
    for group, rows in table[table["measure"] == "km_share"].groupby("group"):
        if sorted(rows["period"]) != sorted(periods) or abs(rows["target"].sum() - 1) > 0.01:
            raise ValueError(f"targets: km_share of {group}: expected a share for each period, which add up to 1")
    for group, rows in table[table["measure"] == "stops_share"].groupby("group"):
        first = rows["stops"].sort_values()
        if first.isna().any() or first.duplicated().any() or first.min() != 1 or abs(rows["target"].sum() - 1) > 0.01:
            raise ValueError(
                f"targets: stops_share of {group}: expected shares by the first stops of each band, from 1"
            )
        for most in _rounds(settings, group):
            if len(set(_band(first, np.array(list(most))))) < len(rows):
                raise ValueError(f"targets: stops_share of {group}: max_stops lacks a band")
    moved = [name for name, lever in taken if lever == "rate"]
    return levers, [name for name in moved if settings.segments[name]["chain"] == "services"]


def _measure(model: FreightModel, table: pd.DataFrame) -> np.ndarray:
    by_class = model.totals("class")
    by_class["vehicles"] -= by_class["added"]
    day, weight, orders = model._last(), 1 / model.settings.replications, {}
    for s, (name, section) in enumerate(model.settings.segments.items()):
        if section["chain"] == "on_demand":  # those brought, and the km from their pick-up to their door
            km = day.trip_km[(day.demand == s) & ~day.pickup]
            orders[name] = {"stops": weight * len(km), "trip_km": km.mean() if len(km) else np.nan}
    totals = pd.concat([model.totals("segment"), by_class, pd.DataFrame.from_dict(orders, orient="index")])
    values = np.array([totals.loc[key] for key in zip(table["group"], table["measure"], strict=True)], np.float64)
    if (bad := ~(values > 0)).any():
        row = table[bad].iloc[0]
        raise ValueError(f"targets: {row['measure']} of {row['group']}: the model gives none")
    return values


def _fit_hours(
    day: Day,
    settings: Settings,
    banned: np.ndarray,
    group: str,
    first_hours: dict[str, dict[int, float]],
    goal: np.ndarray,
    tolerance: float,
) -> tuple[np.ndarray, np.ndarray, dict[str, dict[int, float]]]:
    """The share of the km of a segment or class in each period of the last run, the best that other start hours give,
    and these by segment

    A vehicle that starts its first tour of a segment in an hour drives in each period what those of the last run do.
    Its next tours leave when it is back, whatever their start hour. As the first tour has the earliest of the hours
    that all its tours drew, the shares move less the more tours a vehicle makes. Where bans leave a vehicle only some
    of the hours, their shares count among these alone.

    The start hours are the first ones times factors, and of those that come about as near to the targets, the ones
    whose factors differ least from an hour to the next. Else targets out of reach would send all vehicles out at once.
    """
    n_segments, n_periods = len(settings.segments), len(settings.periods)
    where = np.array([list(settings.segments).index(name) for name in first_hours])
    # By vehicle of a segment, of which the first tour is that which starts first
    code, first_tour, of_vehicle = np.unique(
        day.vehicle.astype(np.int64) * n_segments + day.segment, return_index=True, return_inverse=True
    )
    segment, hour = code % n_segments, (day.start[first_tour] // 60).astype(np.int64) % 24
    trip_km = day.trip_km * _of_group(day, settings, group)[day.tour]
    cell = of_vehicle[day.tour] * n_periods + day.period
    km = np.bincount(cell, trip_km, len(code) * n_periods).reshape(-1, n_periods)

    def table(hours: list[dict[int, float]]) -> np.ndarray:
        share = np.array([[of.get(hour, 0.0) for hour in range(24)] for of in hours])
        return share / share.sum(axis=1, keepdims=True)

    first = table(list(first_hours.values()))
    now = table([settings.segments[name]["start_hours"] for name in first_hours])
    # Those with the same hours to choose from, and those that have no choice
    row = np.full(n_segments, -1)
    row[where] = np.arange(len(where))
    mine = row[segment] >= 0
    may = _open_hours(day, settings, banned, first_tour, of_vehicle, hour) & (first > 0)[row[segment]]
    chose = mine & may[np.arange(len(hour)), hour]
    if not chose.any():
        value = km[mine].sum(axis=0) / km[mine].sum()
        return value, value, {}
    held = (may[chose] < (first > 0)[row[segment[chose]]]).any(axis=1)
    kinds, kind = np.unique(
        (row[segment[chose]] * 2 + held) << 24 | may[chose] @ (1 << np.arange(24)), return_inverse=True
    )
    of, open_at = kinds >> 25, (kinds[:, None] >> np.arange(24) & 1).astype(float)
    cell = (kind * 24 + hour[chose])[:, None] * n_periods + np.arange(n_periods)
    km_per_share = np.bincount(cell.ravel(), km[chose].ravel(), len(kinds) * 24 * n_periods)
    km_per_share = km_per_share.reshape(-1, 24, n_periods)
    had = now[of] * open_at
    km_per_share *= np.divide(had.sum(axis=1, keepdims=True), had, out=np.zeros_like(had), where=had > 0)[:, :, None]
    # The km of a segment, and of those of it that bans hold, don't change: an hour gains nothing by its longer tours
    group_of, begin = np.unique(kinds >> 24, return_index=True)
    slices = [slice(*k) for k in pairwise([*begin, len(of)])]
    total = np.add.reduceat(np.bincount(kind, km[chose].sum(axis=1)), begin)
    others = km[mine & ~chose].sum(axis=0)
    all_km = others.sum() + total.sum()

    # The logs of the factors, by Newton's method with Marquardt's damping
    s, h = np.nonzero(first)
    rough = np.zeros((len(s), len(s)))
    for i in range(len(where)):
        at = np.flatnonzero(s == i)
        after = np.roll(at, -1)
        weight = 1 / ((h[after] - h[at] - 1) % 24 + 1)
        for a, b, c in ((at, at, 1), (after, after, 1), (at, after, -1), (after, at, -1)):
            np.add.at(rough, (a, b), c * weight)

    def shares(log: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The part of the km in each period and its change with each log"""
        share = np.zeros_like(first)
        share[s, h] = first[s, h] * np.exp(log - log.max())
        share = share[of] * open_at
        share /= share.sum(axis=1, keepdims=True)
        mean = np.einsum("kh,khp->kp", share, km_per_share)
        by_period = np.add.reduceat(mean, begin)
        change = np.array([np.einsum("kh,khp->hp", share[k], km_per_share[k]) - share[k].T @ mean[k] for k in slices])
        scale = total / np.maximum(by_period.sum(axis=1), 1e-9)
        by_period *= scale[:, None]
        profile = by_period / np.maximum(total, 1e-9)[:, None]
        change = scale[:, None, None] * (change - change.sum(axis=2, keepdims=True) * profile[:, None])
        change = np.array([change[group_of >> 1 == i].sum(axis=0) for i in range(len(where))])[s, h]
        return (others + by_period.sum(axis=0)) / all_km, change / all_km

    def nearest(log: np.ndarray, weight: float) -> tuple[np.ndarray, np.ndarray]:
        """The logs with the least divergence and roughness, from others on, and the part of the km in each period"""

        def cost(log: np.ndarray, part: np.ndarray) -> float:
            return float(weight * log @ rough @ log - goal @ np.log(np.maximum(part, 1e-9)))

        (part, change), damping = shares(log), 1e-3
        for _ in range(100):
            pull = np.divide(goal, part, out=np.zeros(n_periods), where=part > 0)
            curve = np.divide(pull, part, out=np.zeros(n_periods), where=part > 0)
            matrix = change * curve @ change.T + 2 * weight * rough + damping * np.eye(len(log))
            step = np.linalg.solve(matrix, 2 * weight * rough @ log - change @ pull)
            new, turn = shares(log - step)
            if cost(log - step, new) < cost(log, part):
                log, part, change, damping = log - step, new, turn, max(damping / 4, 1e-6)
                if np.abs(step).max() < 0.01:
                    break
            else:
                damping *= 8
        return log, part

    log, best = nearest(np.log(now[s, h] / first[s, h]), ROUGHNESS[0])
    miss = np.abs(best - goal).max()
    most = min(1.25 * miss, miss + 0.05) + tolerance / 2  # the miss that smoother hours may have
    for weight in ROUGHNESS[1:]:
        smoother, part = nearest(log, weight)
        if np.abs(part - goal).max() > most:
            break
        log, best = smoother, part
    tours = np.bincount(day.segment, minlength=n_segments)
    step = (np.bincount(segment, minlength=n_segments) / np.maximum(tours, 1))[where][:, None]
    share = np.zeros_like(first)
    share[s, h] = first[s, h] * np.exp(log - log.max())
    share = now * np.divide(share, now, out=np.zeros_like(now), where=now > 0) ** step
    share /= share.sum(axis=1, keepdims=True)
    hours = {name: {h: float(share[i, h]) for h in of} for i, (name, of) in enumerate(first_hours.items())}
    return km.sum(axis=0) / km.sum(), best, hours


def _open_hours(
    day: Day, settings: Settings, banned: np.ndarray, first_tour: np.ndarray, of_vehicle: np.ndarray, hour: np.ndarray
) -> np.ndarray:
    """bool (vehicles, 24), whether the bans let the first tour of each vehicle start in each hour

    The zone where it starts must be open then. So must that of the depot of a gig worker, and for a planned tour, each
    zone when it sets out for it.
    """
    chain = np.array([of["chain"] for of in settings.segments.values()])[day.segment]
    of_first = np.zeros(len(chain), bool)
    of_first[first_tour] = True
    begins = np.diff(day.tour, prepend=-1) > 0
    goes = np.isin(chain, ["goods", "parcels"])[day.tour] | (begins & (chain == "gig")[day.tour])
    trip = np.flatnonzero(of_first[day.tour] & goes)
    vehicle = np.concatenate([np.arange(len(first_tour)), of_vehicle[day.tour[trip]]])
    zone = np.concatenate([day.start_zone[first_tour], day.destination[trip]])
    clock = np.concatenate([day.start[first_tour], day.departure[trip]])
    who = day.vehicle[first_tour][vehicle]
    shut = banned[day.vehicle_class[who], day.electric[who].astype(np.int64), :, zone]  # (zones to be open, periods)
    some = shut.any(axis=1)
    vehicle, shut = vehicle[some], shut[some]
    later = (clock[some] // 60).astype(np.int64) - hour[vehicle]
    shut = np.take_along_axis(shut, settings.period_of_hour[(later[:, None] + np.arange(24)) % 24], axis=1)
    may = np.ones((len(hour), 24), bool)
    np.logical_and.at(may, vehicle, ~shut.astype(bool))
    may[np.arange(len(hour)), hour] = True
    return may


def _scale(rates: dict[str, float], factor: float) -> None:
    for name in rates:
        rates[name] *= factor


def _scale_rates(section: dict, factor: float) -> None:
    if section["chain"] == "services":
        _scale(section["goes_out"], factor)
    elif section["chain"] == "gig":
        section["workers"]["number"] *= factor
    else:
        who = section[RECEIVES[section["chain"]]]
        for name in who.keys() & {"firms", "households"}:
            _scale(who[name], factor)


def _make_room(settings: Settings, given: set[str], fits: Sequence[RateFit] = ()) -> None:
    """Give firms more vehicles of the classes of which more than all would go out for services: those of the
    industries with a target of their own first, and then of all

    Classes of `given` have targets for their vehicles, and are an error.
    """
    for name, of_class in settings.classes.items():
        sections = [of for of in settings.segments.values() if of["chain"] == "services" and of["class"] == name]
        shares = [section["goes_out"] for section in sections]
        for fit in fits:
            if name in given or fit.measure != "vehicle_days" or not any(fit.sections[0] is of for of in sections):
                continue
            for industry in fit.alone & of_class["vehicles"].keys():
                most = max(sum(share.get(industry, 0.0) for share in shares), 1.0)
                of_class["vehicles"][industry] *= most
                for share in shares:
                    if industry in share:
                        share[industry] /= most
        most = max(
            (sum(share.get(of, 0.0) for share in shares) for of in {of for share in shares for of in share}), default=0
        )
        if most <= 1:
            continue
        if name in given:
            raise ValueError(f"targets: more vehicles of {name} would have to go out than there are")
        logger.info("more vehicles of %s would go out than there are: firms get %.3f times as many", name, most)
        _scale(of_class["vehicles"], most)
        for section in sections:
            _scale_rates(section, 1 / most)


def _move(lever: str, settings: Settings, name: str, goal: float, value: float, size: float) -> None:
    section = settings.classes[name] if lever in ("fleet", "trucks") else settings.segments[name]
    if lever == "fleet":
        _scale(section["vehicles"], (goal / value) ** min(size, 1.0))
    elif lever == "trucks":
        section["tours_a_day"] = max(section["tours_a_day"] * (value / goal) ** min(size, 1.0), 1.0)
    elif lever == "rate":
        _scale_rates(section, (goal / value) ** min(size, 1.0))
    elif lever == "go_on":
        # The stops after the first are close to the odds of going on
        shift = size * math.log((goal - 1) / max(value - 1, 1e-3))
        section["go_on"]["constant"] += min(max(shift, -MAX_STEP), MAX_STEP)
    else:
        factor = math.exp(min(max(size * math.log(value / goal), -MAX_STEP), MAX_STEP))
        stop = section[CHOICE[section["chain"]]]
        for key in stop.keys() & {"time", "time_to_end"}:
            stop[key] *= factor


def fit_to_counts(
    settings: Settings, counts: str | Path | pd.DataFrame, spread: float, applied: pd.Series | None
) -> pd.DataFrame:
    """`FreightModel.fit_to_counts`"""
    table = counts if isinstance(counts, pd.DataFrame) else read_table(Path(counts), "counts")
    names = [name for name in settings.segments if name in table and settings.classes_of(name)]  # not orders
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
    scaled = set()  # the segments of orders, which go with the first of the gig workers who bring them
    for name, value in zip(names, factor, strict=True):
        section = settings.segments[name]
        _scale_rates(section, float(value))
        for of in works_for(section) if section["chain"] == "gig" else []:
            if settings.segments[of]["chain"] == "on_demand" and of not in scaled:
                _scale_rates(settings.segments[of], float(value))
                scaled.add(of)
    _make_room(settings, set())
    report = pd.DataFrame(
        {"factor": factor, "error": np.sqrt(variance), "from_counts": 1 - of_prior * variance},
        index=pd.Index(names, name="segment"),
    )
    compared = table.assign(before=other + volume.sum(axis=1), after=other + volume @ factor)
    report.attrs["counts"] = compared.to_dict("list")
    return report
