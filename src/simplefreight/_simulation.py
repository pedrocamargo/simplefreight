"""One simulated day: the tours of every segment and their trips."""

from __future__ import annotations

import logging
from dataclasses import dataclass, fields
from types import SimpleNamespace

import numpy as np

import simplefreight._engine as _engine
from simplefreight._settings import RATE, Settings, ZoneRules, Zones, segment_key
from simplefreight._skims import Skims

# Step ids of the keyed draws, along with those of tours.hpp, from 101. Never renumber: a changed id changes every
# draw that uses it
COUNT, START, HOME_SHARE, HOME, VEHICLE, REPLICATION = range(1, 7)
MINUTE = 24  # the alternative of the minute of a start, after the 24 hours

logger = logging.getLogger(__name__)


@dataclass
class Day:
    """The simulated tours and trips, as arrays; zones, segments, classes and periods are positions"""

    # By tour
    segment: np.ndarray
    base: np.ndarray
    number: np.ndarray  # of the vehicle among those of its zone and segment, from 1
    start_zone: np.ndarray
    end_zone: np.ndarray
    start: np.ndarray  # minutes
    end: np.ndarray
    stops: np.ndarray
    km: np.ndarray
    charge: np.ndarray
    # By trip, sorted by tour and time
    tour: np.ndarray
    origin: np.ndarray
    destination: np.ndarray
    departure: np.ndarray
    period: np.ndarray
    trip_minutes: np.ndarray
    trip_km: np.ndarray


def simulate(settings: Settings, zones: Zones, rules: ZoneRules, skims: Skims) -> Day:
    _engine.set_num_threads(settings.threads)
    parts, n_tours = [], 0
    replications = np.arange(settings.replications)
    for seed in _engine.chooser_keys(settings.seed, REPLICATION, 0, np.zeros_like(replications), replications).tolist():
        for s, name in enumerate(settings.segments):
            part = _Segment(settings, zones, rules, skims, name, seed).run(s)
            part.tour += n_tours
            n_tours += len(part.base)
            parts.append(part)
    return Day(*(np.concatenate([getattr(part, field.name) for part in parts]) for field in fields(Day)))


class _Segment:
    def __init__(self, settings: Settings, zones: Zones, rules: ZoneRules, skims: Skims, name: str, seed: int) -> None:
        self.name, self.section, self.zones, self.skims, self.seed = name, settings.segments[name], zones, skims, seed
        self.key = segment_key(name)
        self.alt = _engine.alt_keys(zones.ids)
        self.period_of_hour = settings.period_of_hour
        c = settings.classes.index(self.section["class"])
        self.closed, self.charge = rules.closed[c], rules.charge[c]
        self.road = [skims.road(self.section["class"], period.name) for period in settings.periods]
        shares = np.zeros(24)
        shares[list(self.section["start_hours"])] = list(self.section["start_hours"].values())
        with np.errstate(divide="ignore"):
            self.log_share = np.log(shares)

    def run(self, s: int) -> Day:
        if self.section["tour"] == "planned":
            base, start_zone, end_zone, start, trips = self._planned()
        else:
            base, start_zone, end_zone, start, trips = self._sequential()
        tour, origin, destination, departure = trips
        period = self._period(departure)
        minutes, km = np.empty(len(tour), np.float32), np.empty(len(tour), np.float32)
        for p, (time, distance) in enumerate(self.road):
            now = period == p
            minutes[now] = time[origin[now], destination[now]]
            km[now] = distance[origin[now], destination[now]]
        n = len(base)
        n_trips = np.bincount(tour, minlength=n)
        end = start.copy()
        end[tour] = departure + minutes  # the last trip of each tour is the one that stays
        return Day(
            segment=np.full(n, s, np.int16),
            base=base,
            number=_numbers(base),
            start_zone=start_zone,
            end_zone=end_zone,
            start=start,
            end=end,
            stops=np.maximum(n_trips - 1, 0).astype(np.int32),
            km=np.bincount(tour, km, n),
            charge=self._charges(n, tour, origin, destination, period),
            tour=tour,
            origin=origin,
            destination=destination,
            departure=departure,
            period=period,
            trip_minutes=minutes,
            trip_km=km,
        )

    def _period(self, clock: np.ndarray) -> np.ndarray:
        return self.period_of_hour[(clock // 60).astype(np.int64) % 24]

    def _count(self) -> np.ndarray:
        """int64 per zone, the vehicle-days or, for planned tours, the stops that a zone generates

        The fraction is rounded by a draw of the zone's, so that growth only adds to the numbers of before.
        """
        expected = self.zones.size(self.section[RATE[self.section["tour"]]])
        keys = _engine.chooser_keys(self.seed, COUNT, self.key, self.zones.ids, np.zeros(len(expected), np.int64))
        return np.floor(expected + _engine.uniforms(keys)).astype(np.int64)

    def _free_flow(self) -> np.ndarray:
        time = self.skims.free_flow(self.section["class"])
        for congested, _ in self.road:
            if (np.isfinite(time) & np.isinf(congested)).any():
                raise ValueError(f"segments.{self.name}: some free-flow path is missing from the skims of a period")
        return time

    def _charges(self, n: int, tour: np.ndarray, *trips: np.ndarray) -> np.ndarray:
        """What each vehicle pays: the charge of the first charged zone that it is in, its start and end included"""
        origin, destination, period = trips
        charge = np.zeros(n)
        if self.charge.any():
            for zone in (destination, origin):  # the origin comes first, so that it is written last
                paid = self.charge[period, zone]
                at = np.flatnonzero(paid)[::-1]
                charge[tour[at]] = paid[at]
        return charge

    # ---- Sequential tours

    def _sequential(self) -> tuple:
        section, stop = self.section, self.section["next_stop"]
        n_zones = len(self.zones)
        base = np.repeat(np.arange(n_zones, dtype=np.int32), self._count())
        ids, number = self.zones.ids[base], _numbers(base)

        def keys(step: int) -> np.ndarray:
            return _engine.chooser_keys(self.seed, step, self.key, ids, number)

        start_keys = keys(START)
        start = 60.0 * (_engine.choose_hours(start_keys, self.log_share) + _engine.uniforms(start_keys, MINUTE))
        start_zone, end_zone = self._ends(base, keys)
        trips = [(np.empty(0, np.int32),) * 3 + (np.empty(0),)]
        if len(base):
            size, charged = self._sizes(stop)
            now = self._period(start)
            state = SimpleNamespace(
                key=keys(VEHICLE),
                end=end_zone,
                start=start,
                zone=start_zone.copy(),
                clock=start.copy(),
                stops=np.zeros(len(base), np.int32),
                paid=charged[now, start_zone] | charged[now, end_zone],
                active=np.ones(len(base), np.uint8),
            )
            onward, homeward = np.empty((2, n_zones, n_zones), np.float32)
            while state.active.any():
                for p in dict.fromkeys(self.period_of_hour.tolist()):  # from midnight on
                    if not (state.active[self._period(state.clock) == p]).any():
                        continue
                    time = self.road[p][0]
                    _engine.factors(time, stop["time"], stop.get("time_to_end", 0.0), onward, homeward)
                    trips.append(
                        _engine.advance(
                            state,
                            p,
                            self.period_of_hour,
                            time,
                            onward,
                            homeward,
                            size[p],
                            charged[p],
                            self.alt,
                            section["go_on"]["constant"],
                            section["go_on"].get("hours", 0.0),
                            section["stop_minutes"],
                            60 * section["max_hours"],
                        )
                    )
        trips = [np.concatenate(column) for column in zip(*trips, strict=True)]
        order = np.argsort(trips[0], kind="stable")
        return base, start_zone, end_zone, start, tuple(column[order] for column in trips)

    def _ends(self, base: np.ndarray, keys) -> tuple[np.ndarray, np.ndarray]:
        """The zones where vehicles start and end the day: their base or the driver's home

        One draw decides both, so that a vehicle that is kept at home overnight tends to start and end there.
        """
        home = self.section.get("driver_home")
        if home is None:
            return base, base
        share = _engine.uniforms(keys(HOME_SHARE))
        needs = np.flatnonzero(share < max(home["start"], home["end"]))
        zone = base.copy()
        zone[needs] = _engine.choose_zones(
            keys(HOME)[needs],
            np.searchsorted(base[needs], np.arange(len(self.zones) + 1)),
            self._free_flow(),
            home["time"],
            self.zones.size(home["size"]),
            self.alt,
        )
        zone = np.where(zone < 0, base, zone)
        return np.where(share < home["start"], zone, base), np.where(share < home["end"], zone, base)

    def _sizes(self, stop: dict) -> tuple[np.ndarray, np.ndarray]:
        """float64 (periods, 2, Z) sizes before and after paying the daily charge, and uint8 (periods, Z) where it is"""
        if self.charge.any() and "charge" not in stop:
            raise ValueError(f"segments.{self.name}.next_stop: missing key 'charge', as its class has daily charges")
        size = np.where(self.closed, 0.0, self.zones.stop_size(stop))
        unpaid = size * np.exp(stop.get("charge", 0.0) * self.charge)
        return np.stack([unpaid, size], axis=1), (self.charge > 0).astype(np.uint8)

    # ---- Planned tours

    def _planned(self) -> tuple:
        section = self.section
        starts = self.period_of_hour[np.isfinite(self.log_share)]
        shut = self.closed[starts].all(axis=0)
        base, start, trips, unserved = _engine.plan(
            self._count(),
            self._free_flow(),
            np.where(shut, 0.0, self.zones.stop_size(section["next_stop"])),
            self.alt,
            self.zones.ids,
            section["next_stop"]["time"],
            section["stop_minutes"],
            60 * section["max_hours"],
            section["max_stops"],
            self.log_share,
            self.period_of_hour,
            [time for time, _ in self.road],
            self.closed.astype(np.uint8),
            self.seed,
            self.key,
        )
        if unserved:
            logger.warning("segment %s: %d stops have no zone within reach of their depot", self.name, unserved)
        return base, base, base, start, trips


def _numbers(base: np.ndarray) -> np.ndarray:
    """int64, the number from 1 of each entry among those of the same zone, of zones in order"""
    first = np.searchsorted(base, base)
    return np.arange(len(base)) - first + 1
