"""One simulated day: the vehicles of the firms and depots, and the tours and trips to their customers."""

from __future__ import annotations

from dataclasses import dataclass, fields
from functools import cached_property, reduce
from types import SimpleNamespace

import numpy as np

import simplefreight._engine as _engine
from simplefreight._fleets import Vehicles, evenly, firm_vehicles, more_vehicles, numbers, out_today, rounded
from simplefreight._settings import (
    MAX_HOURS,
    OF_WORKERS,
    Candidates,
    Households,
    Inputs,
    Settings,
    _List,
    most_stops,
    segment_key,
)
from simplefreight._skims import Skims

# Step ids of the keyed draws, along with those of tours.hpp, from 101, and _fleets.py, 7 to 12 and 20 to 26. Never
# renumber: another id changes every draw that uses it
COUNT, START, HOME_SHARE, HOME, VEHICLE, REPLICATION = range(1, 7)
KIND, CUSTOMER, VAN, VAN_DEPOT, MAX_STOPS, DELIVERY, TRUCKS = range(13, 20)
WORKER, CAR, WORKERS = 22, 23, 27
ORDER, PICKUP, SHIFT = range(28, 31)
MINUTE = 24  # the alternative of the minute of a start, after the 24 hours
CUSTOMERS = ("firm", "household")
REASONS = ("banned", "range", "vehicles", "far")  # in the order of Reason in tours.hpp
ROUNDS = 20  # in which deliveries whose supplier has no time for them look for another
GROWTH_STEP = 0.05  # the least that a fleet that is too small grows by, doubled each time that this isn't enough
MOST_GROWTH = 2.0  # times that it grows in one go


@dataclass
class Day:
    """A simulated day, as arrays; zones, segments, classes, periods, firms and households are positions"""

    # By vehicle
    vehicle_class: np.ndarray
    base: np.ndarray
    firm: np.ndarray  # -1 for those of depots and workers
    household: np.ndarray  # that of a gig worker or courier, -1 for the others
    person: np.ndarray  # the worker, -1 for the others or without a list of persons
    carrier: np.ndarray  # that of a depot or gig worker, -1 for those of firms and couriers
    number: np.ndarray  # among those of the firm or depot, from 1
    electric: np.ndarray
    added: np.ndarray  # those that there are only because the others were too few
    # By tour, in order of segment, vehicle and start
    segment: np.ndarray
    vehicle: np.ndarray
    start_zone: np.ndarray
    end_zone: np.ndarray
    start: np.ndarray  # minutes
    end: np.ndarray
    stops: np.ndarray  # to pick orders up not included
    km: np.ndarray
    charge: np.ndarray
    # By trip, in order of tour and time
    tour: np.ndarray
    origin: np.ndarray
    destination: np.ndarray
    departure: np.ndarray
    period: np.ndarray
    trip_minutes: np.ndarray
    trip_km: np.ndarray
    kind: np.ndarray  # of the customer, a position in CUSTOMERS, -1 for trips to none, such as the last one
    customer: np.ndarray  # its position in the list, -1 for those
    pickup: np.ndarray  # whether it picks up an order, of the customer
    waited: np.ndarray  # minutes from when an order asks for a courier until the trip brings it, NaN for the others
    # By stop that isn't made
    undone_segment: np.ndarray
    undone_base: np.ndarray  # -1 for deliveries and orders, that no firm or courier brings
    undone_firm: np.ndarray
    undone_zone: np.ndarray
    undone_kind: np.ndarray
    undone_customer: np.ndarray
    undone_reason: np.ndarray


@dataclass
class _Work:
    """The tours of a segment, or of a class, and the stops not made; vehicles are positions among those of the class"""

    segment: np.ndarray
    vehicle: np.ndarray
    start_zone: np.ndarray
    end_zone: np.ndarray
    start: np.ndarray
    trips: tuple[np.ndarray, ...]  # tour, origin, destination and departure
    kind: np.ndarray
    customer: np.ndarray
    undone: list[np.ndarray]  # those of `Day`, in its order
    pickup: np.ndarray | None = None
    waited: np.ndarray | None = None


@dataclass
class _Plan:
    """The tours that a segment plans, before they have a vehicle, and the stops that it can't; owners are positions"""

    owner: np.ndarray
    start: np.ndarray
    first: np.ndarray  # int64, of the stops of each tour, and their number at the end
    stops: np.ndarray  # their zones
    electric: np.ndarray  # uint8, whether only the electric vehicles of the owner may make each stop
    lost: tuple[np.ndarray, ...]  # owner, zone and reason
    stop_minutes: np.ndarray


@dataclass
class _Tours:
    """Planned tours with their vehicles, those of the owner counted from 0"""

    plan: np.ndarray  # the position of the plan that each is of
    owner: np.ndarray
    vehicle: np.ndarray
    start: np.ndarray
    trips: tuple[np.ndarray, ...]  # tour, origin, destination and departure

    def without(self, gone: np.ndarray) -> _Tours:
        """Those of the other owners; `gone` is by owner"""
        keep = ~gone[self.owner]
        place, trip = np.cumsum(keep, dtype=np.int32) - 1, keep[self.trips[0]]
        tour, *rest = (column[trip] for column in self.trips)
        return _Tours(self.plan[keep], self.owner[keep], self.vehicle[keep], self.start[keep], (place[tour], *rest))

    def and_those_of(self, other: _Tours) -> _Tours:
        both = [
            np.concatenate([getattr(self, name), getattr(other, name)])
            for name in ("plan", "owner", "vehicle", "start")
        ]
        tour, *rest = (np.concatenate(pair) for pair in zip(self.trips, other.trips, strict=True))
        tour[len(self.trips[0]) :] += len(self.start)
        return _Tours(*both, (tour, *rest))


@dataclass
class _Deliveries:
    """The deliveries of a segment of goods, in order of zone, with who brings each"""

    zone: np.ndarray
    number: np.ndarray  # among those of the zone, from 1
    key: np.ndarray
    firm: np.ndarray  # the row of the supplier, -1 for none
    vehicle_class: np.ndarray  # the position of that of its truck among those of the settings
    reason: np.ndarray  # why nobody brings it
    within: np.ndarray  # whether some supplier could bring it, if it had the time

    def of(self, vehicle_class: int) -> np.ndarray:
        """The rows of those that a class brings, in order of firm, zone and number"""
        mine = np.flatnonzero((self.firm >= 0) & (self.vehicle_class == vehicle_class))
        return mine[np.argsort(self.firm[mine], kind="stable")]


@dataclass
class _Parcels:
    """The parcels of a carrier for a day: who gets each, and what its depots have left to bring"""

    key: int
    depot: np.ndarray  # their zones
    of: np.ndarray  # by zone with parcels, in order of depot: the position of the depot
    zone: np.ndarray
    left: np.ndarray  # int32, the stops that nobody has taken yet
    first: np.ndarray  # by zone of the city: the first of its parcels
    kind: np.ndarray  # by parcel: who gets it
    row: np.ndarray
    given: np.ndarray  # by zone of the city: the parcels that have a stop, made or not

    def receivers(self, zone: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Who gets the parcel of each stop, as its kind and position, those of a zone one after the other"""
        parcel = self.first[zone] + self.given[zone] + _count_up(zone) - 1
        self.given += np.bincount(zone, minlength=len(self.given))
        return self.kind[parcel], self.row[parcel]


def carriers(settings: Settings) -> list[tuple[str, str]]:
    """The segment and the column of every carrier of parcels"""
    return [
        (name, column)
        for name, section in settings.segments.items()
        if section["chain"] == "parcels"
        for column in section["carriers"]
    ]


def simulate(settings: Settings, inputs: Inputs, skims: Skims) -> Day:
    _engine.set_num_threads(settings.threads)
    days, n_vehicles, n_tours = [], 0, 0
    used = {name for segment in settings.segments for name in settings.classes_of(segment)}
    roads = {name: _Roads(settings, inputs, skims, name) for name in settings.classes if name in used}
    people = {name: inputs.candidates(name, of) for name, of in settings.segments.items() if of["chain"] in OF_WORKERS}
    replications = np.arange(settings.replications)
    for seed in _engine.chooser_keys(settings.seed, REPLICATION, 0, np.zeros_like(replications), replications).tolist():
        for name, (vehicles, works) in _chains(settings, inputs, roads, people, seed).items():
            day = _day(roads[name], vehicles, _joined(works))
            day.vehicle += n_vehicles
            day.tour += n_tours
            n_vehicles += len(day.base)
            n_tours += len(day.segment)
            days.append(day)
    return Day(*(np.concatenate([getattr(day, field.name) for day in days]) for field in fields(Day)))


def _chains(
    settings: Settings, inputs: Inputs, roads: dict[str, _Roads], people: dict[str, Candidates], seed: int
) -> dict[str, tuple[Vehicles, list[_Work]]]:
    """The vehicles of each class and the work of the segments that use it"""
    vehicles, left, works = {}, {}, {name: [] for name in roads}
    at_home = np.ones(len(inputs.households or ()), bool)  # the households of which nobody is a worker yet
    for name in roads:
        vehicles[name] = firm_vehicles(settings, inputs, name, seed)
        left[name] = out_today(settings, inputs, name, vehicles[name], seed)
    for segment, section in settings.segments.items():
        if section["chain"] == "services":
            name = section["class"]
            chain = _Segment(settings, inputs, roads[name], segment, seed)
            works[name].append(chain.services(vehicles[name], left[name][segment]))
        elif section["chain"] in ("parcels", "on_demand"):
            if section["chain"] == "parcels":
                found = _parcels(settings, inputs, roads, segment, people, at_home, seed)
            else:
                chain = _Segment(settings, inputs, roads[section["class"]], segment, seed)
                found = [(section["class"], *chain.on_demand(people[segment], at_home))]
            for name, more, work in found:
                work.vehicle += len(vehicles[name].zone)
                vehicles[name] = vehicles[name].and_those_of(more)
                works[name].append(work)
    goods = [name for name, section in settings.segments.items() if section["chain"] == "goods"]
    if goods:
        vehicles, made = _goods(settings, inputs, roads, goods, vehicles, left, seed)
        for name, work in made.items():
            works[name].append(work)
    return {name: (vehicles[name], works[name]) for name in roads}


def _parcels(settings, inputs, roads, name: str, people, at_home, seed) -> list[tuple[str, Vehicles, _Work]]:
    """The vehicles and work of a segment of parcels, by class: the gig workers of its depots, and then their vans"""
    section = settings.segments[name]
    vans = _Segment(settings, inputs, roads[section["class"]], name, seed)
    wanted, found = {column: vans.wanted(column) for column in section["carriers"]}, []
    for gig, of in settings.segments.items():
        if of["chain"] == "gig" and of["works_for"] == name:
            chain = _Segment(settings, inputs, roads[of["class"]], gig, seed)
            found.append((of["class"], *chain.gig(vans, wanted, people[gig], at_home)))
    return found + [(section["class"], *vans.parcels(column, wanted[column])) for column in wanted]


def _goods(settings, inputs, roads, segments: list[str], vehicles, left, seed) -> tuple[dict, dict[str, _Work]]:
    """The work of the goods segments by class, and the vehicles of each

    Where deliveries find no truck with time left, the fleets of their classes grow, up to their `max_growth`, and the
    day is planned again. The vehicles added are for goods alone: what goes out for services stays as it was.
    """
    times, step = dict.fromkeys(roads, 1.0), GROWTH_STEP
    fleets, trucks = vehicles, {name: rows[""] for name, rows in left.items()}
    while True:
        goods = _Goods(settings, inputs, roads, segments, fleets, trucks, seed)
        larger = {}
        for name, need in goods.plan().items():
            most = settings.classes[name]["max_growth"]
            if need > 1 and times[name] < most:
                larger[name] = min(times[name] * min(max(need, 1 + step), MOST_GROWTH), most)
        if not larger:
            return fleets, goods.work()
        times, step = times | larger, 2 * step
        for name in larger:
            more = more_vehicles(settings, inputs, name, vehicles[name], times[name], seed)
            whole = vehicles[name].and_those_of(more)
            rows = np.concatenate([left[name][""], np.arange(len(vehicles[name].zone), len(whole.zone))])
            fleets = fleets | {name: whole}
            trucks[name] = rows[np.argsort(whole.firm[rows], kind="stable")]


class _Roads:
    """What the vehicles of a class drive on, where they may stop and what limits their days"""

    def __init__(self, settings: Settings, inputs: Inputs, skims: Skims, name: str) -> None:
        self.name, self.c, self.skims = name, list(settings.classes).index(name), skims
        # (2, periods, Z), of combustion vehicles and electric ones
        self.closed, self.charge = inputs.rules.banned[self.c].astype(np.uint8), inputs.rules.charge[self.c]
        self.all_day = inputs.rules.all_day[self.c]  # (2, Z)
        section = settings.classes[name]
        self.range, self.max_minutes = float(section.get("range", np.inf)), 60 * section.get("max_hours", MAX_HOURS)
        self.limited = bool((self.closed[0] != self.closed[1]).any() or np.isfinite(self.range))
        self.period_of_hour = settings.period_of_hour
        roads = [skims.road(name, period.name) for period in settings.periods]
        self.time, self.distance = [time for time, _ in roads], [distance for _, distance in roads]
        # The km between zones in the period in which they are most, so that a day stays within the range in any other
        self.longest = reduce(np.maximum, self.distance) if np.isfinite(self.range) else self.distance[0]

    def between(self, by_period: list[np.ndarray], departure, origin, destination) -> np.ndarray:
        """float32, the time or distance of trips, by when they leave, in minutes"""
        period, found = self.period_of_hour[(departure // 60).astype(np.int64) % 24], np.empty(len(origin), np.float32)
        for p, matrix in enumerate(by_period):
            now = period == p
            found[now] = matrix[origin[now], destination[now]]
        return found

    @cached_property
    def free_flow(self) -> np.ndarray:
        time = self.skims.free_flow(self.name)
        for congested in self.time:
            if (np.isfinite(time) & np.isinf(congested)).any():
                raise ValueError(f"class {self.name}: some free-flow path is missing from the skims of a period")
        return time

    def crew(
        self, plans: list[_Plan], zone: np.ndarray, first=None, electric=None, most=None
    ) -> tuple[_Tours, tuple[np.ndarray, ...]]:
        """Give the tours of `plans`, of segments of the class, a vehicle each

        By owner, `zone`, the `first` of its vehicles, None for as many as its tours take, and the `most` that go out,
        None for depots. Returns the tours that they make, and the plan, owner, zone and reason of the stops that they
        don't. Tours with stops for electric vehicles only come first, and then those that start first.
        """
        of_plan = np.repeat(np.arange(len(plans)), [len(plan.start) for plan in plans])
        tours = [(plan.owner, plan.start, plan.stop_minutes, np.diff(plan.first)) for plan in plans]
        owner, start, at_stop, n = (np.concatenate(column) for column in zip(*tours, strict=True))
        lost = [(np.full(len(plan.lost[0]), p), *plan.lost) for p, plan in enumerate(plans)]
        if not len(start):
            none = np.empty(0, np.int32)
            made = _Tours(none, none, none, np.empty(0), (none, none, none, np.empty(0)))
            return made, tuple(np.concatenate(column) for column in zip(*lost, strict=True))
        stops, only = (
            np.concatenate(column) for column in zip(*((of.stops, of.electric) for of in plans), strict=True)
        )
        needs = np.bincount(np.repeat(np.arange(len(n)), n), only, len(n)) > 0
        order = np.lexsort((start, ~needs, owner))
        ordered = _starts(n[order])
        at = np.repeat(_starts(n)[order] - ordered[:-1], n[order]) + np.arange(ordered[-1])
        which, vehicle, begin, trips, (tour, where, reason) = _engine.crew(
            SimpleNamespace(
                owner=owner[order],
                start=start[order],
                stop_minutes=at_stop[order],
                first=ordered,
                stops=stops[at],
                electric=only[at],
            ),
            SimpleNamespace(
                zone=zone,
                first=first,
                electric=None if electric is None else electric.astype(np.uint8),
                most=most,
            ),
            self,
            np.inf if first is None else self.range,
            self.max_minutes,
        )
        which, tour = order[which], order[tour]
        lost.append((of_plan[tour], owner[tour], where, reason))
        return (
            _Tours(of_plan[which], owner[which], vehicle, begin, trips),
            tuple(np.concatenate(column) for column in zip(*lost, strict=True)),
        )


class _Goods:
    """The goods segments, together: their deliveries choose a supplier, and share the trucks that services leave"""

    def __init__(self, settings, inputs, roads, segments: list[str], vehicles, trucks, seed: int) -> None:
        self.settings, self.firms, self.seed = settings, inputs.firms, seed
        self.classes = [name for name in roads if any(name in settings.classes_of(of) for of in segments)]
        self.roads, self.alt = [roads[name] for name in self.classes], _engine.alt_keys(inputs.zones.ids)
        self.segments = [
            {name: _Segment(settings, inputs, roads[name], of, seed) for name in settings.classes_of(of)}
            for of in segments
        ]
        self.left = [trucks[name] for name in self.classes]
        n, self.first, self.electric, self.owned = len(self.firms), [], [], []
        for name, rows in zip(self.classes, self.left, strict=True):
            firm, electric = vehicles[name].firm[rows], vehicles[name].electric[rows]
            self.first.append(np.searchsorted(firm, np.arange(n + 1)).astype(np.int64))
            self.electric.append(electric)
            self.owned.append(
                np.stack([np.bincount(firm[electric == e], minlength=n) for e in (0, 1)]).astype(np.int32)
            )
        self.spare = [owned.copy() for owned in self.owned]  # those with time left, by class, fuel and firm
        self.deliveries = [next(iter(of.values())).deliveries() for of in self.segments]
        self.made: list[_Tours | None] = [None] * len(self.classes)

    def plan(self) -> dict[str, float]:
        """Plan the tours, and return how many times its fleet each class would need, 1 for one with enough

        A supplier plans all its deliveries at once. It passes on those for which its trucks have no time, and then
        plans the others again if it got more.
        """
        deliveries, made = self.deliveries, self.made
        suppliers = [self._weights(of) for of in self.segments]
        for turn in range(ROUNDS):
            more = np.zeros((len(self.classes), len(self.firms)), bool)
            for of, weights, wanted in zip(self.segments, suppliers, deliveries, strict=True):
                self._choose(of, weights, wanted, more)
                if turn == 0 and len(weights.row):  # when all have time: more trucks of the same firms aren't nearer
                    wanted.within = wanted.firm >= 0
                    wanted.reason[~wanted.within & (wanted.reason == REASONS.index("vehicles"))] = REASONS.index("far")
            for c in np.flatnonzero(more.any(axis=1)).tolist():
                tours, lost = self._plan(c, more[c], deliveries)
                before = made[c]
                made[c] = tours if before is None else before.without(more[c]).and_those_of(tours)
                self._pass_on(c, lost, deliveries)
            if not more.any() or all((wanted.firm >= 0).all() for wanted in deliveries):
                break
        need = dict.fromkeys(self.classes, 1.0)
        for of, wanted in zip(self.segments, deliveries, strict=True):
            brought, all_within = (wanted.firm >= 0).sum(), wanted.within.sum()
            for name in of:
                need[name] = max(need[name], min(all_within / max(brought, 1), MOST_GROWTH))
        return need

    def work(self) -> dict[str, _Work]:
        """The work by class of the tours planned"""
        customers = [
            next(iter(of.values())).receivers(wanted) for of, wanted in zip(self.segments, self.deliveries, strict=True)
        ]
        works = {}
        for c, name in enumerate(self.classes):
            works[name] = self._work(c, self.made[c], self.deliveries, customers, undone=not c)
        return works

    def _weights(self, segment: dict[str, _Segment]) -> SimpleNamespace:
        """The firms that may supply a segment, and the weight of each if it had one vehicle

        Who has longer rounds brings more, by as much, so that vehicles of all make about as many tours.
        """
        firms, one = self.firms, next(iter(segment.values()))
        weight = firms.weights(one.section["suppliers"], "firms", f"segments.{one.name}.suppliers")
        most, mean = one.rounds(firms.ids)
        weight = weight * most / mean
        has = np.sum([self.owned[self.classes.index(name)].sum(axis=0) for name in segment], axis=0)
        row = np.flatnonzero((weight > 0) & (has > 0))
        first = np.searchsorted(firms.zone[row], np.arange(len(one.zones) + 1)).astype(np.int64)
        return SimpleNamespace(row=row, first=first, id=firms.ids[row], weight=weight[row], spare=None)

    def _choose(self, segment: dict[str, _Segment], firms: SimpleNamespace, wanted: _Deliveries, more) -> None:
        """Find a supplier and the class of its truck for the deliveries without one, and mark in `more` who got some"""
        rows = np.flatnonzero(wanted.within & (wanted.firm < 0))
        classes = np.array([self.classes.index(name) for name in segment])
        roads, one = [self.roads[c] for c in classes], next(iter(segment.values()))
        firms.spare = np.ascontiguousarray(np.concatenate([self.spare[c][:, firms.row] for c in classes]))
        may = [~banned for of in roads for banned in of.all_day]
        firm, which, wanted.reason[rows] = _engine.suppliers(
            firms,
            SimpleNamespace(
                free_flow=[of.free_flow for of in roads],
                longest=[of.longest for of in roads],
                range=np.array([of.range for of in roads]),
            ),
            wanted.zone[rows],
            wanted.key[rows],
            np.sum([allowed.astype(np.uint8) << bit for bit, allowed in enumerate(may)], axis=0, dtype=np.uint8),
            self.alt,
            one.section["suppliers"]["vehicles_power"],
            one.section["suppliers"]["time"],
            60 * one.section["max_hours"] - one.section["stop_minutes"],
            self.seed,
            one.key,
        )
        found = firm >= 0
        rows = rows[found]
        wanted.firm[rows], wanted.vehicle_class[rows] = firms.row[firm[found]], classes[which[found]]
        more[wanted.vehicle_class[rows], wanted.firm[rows]] = True

    def _plan(self, c: int, who: np.ndarray, deliveries: list[_Deliveries]) -> tuple[_Tours, tuple[np.ndarray, ...]]:
        """The tours of a class for the firms of `who`, with as many trucks as they need today"""
        name, firms, n = self.classes[c], self.firms, len(self.firms)
        rows, plans = np.flatnonzero(who), []
        for segment, wanted in zip(self.segments, deliveries, strict=True):
            if name not in segment:
                plans.append(_no_plan())
                continue
            mine = wanted.of(c)
            mine = mine[who[wanted.firm[mine]]]
            first = _starts(np.bincount(np.searchsorted(rows, wanted.firm[mine]), minlength=len(rows)))
            plan = segment[name].goods(rows, self.owned[c][:, rows], first, wanted.zone[mine])
            plan.owner = rows[plan.owner].astype(np.int32)
            plan.lost = rows[plan.lost[0]], *plan.lost[1:]
            plans.append(plan)
        tours = np.sum([np.bincount(plan.owner, minlength=n) for plan in plans], axis=0)
        draw = _engine.uniforms(_engine.chooser_keys(self.seed, TRUCKS, segment_key(name), firms.ids))
        out = rounded(tours / self.settings.classes[name]["tours_a_day"], draw)
        most = np.clip(out, 1, np.maximum(self.owned[c].sum(axis=0), 1)).astype(np.int32)
        return self.roads[c].crew(plans, firms.zone, self.first[c], self.electric[c], most)

    def _pass_on(self, c: int, lost: tuple[np.ndarray, ...], deliveries: list[_Deliveries]) -> None:
        """Leave the deliveries that a firm can't make without a supplier, and its vehicles for them without time"""
        plan, firm, zone, _ = lost
        n_zones = self.roads[c].all_day.shape[1]
        for p, wanted in enumerate(deliveries):
            code = np.sort(firm[plan == p].astype(np.int64) * n_zones + zone[plan == p])
            if len(code):
                mine = wanted.of(c)
                end = np.searchsorted(wanted.firm[mine] * n_zones + wanted.zone[mine], code, side="right")
                rows = mine[end - numbers(code)]  # the last ones of each firm and zone
                wanted.firm[rows], wanted.reason[rows] = -1, REASONS.index("vehicles")
        self.spare[c][1, firm] = 0
        self.spare[c][0, firm[~self.roads[c].all_day[0, zone]]] = 0

    def _work(self, c: int, tours: _Tours | None, deliveries, customers, undone: bool) -> _Work:
        """The tours of a class, and with `undone` the deliveries that nobody brings"""
        if tours is None:
            tours = self.roads[c].crew([_no_plan()], self.firms.zone)[0]
        base, numbers_of = self.firms.zone[tours.owner], np.array([next(iter(of.values())).s for of in self.segments])
        tour, _, destination, _ = tours.trips
        kind, customer = np.full(len(tour), -1, np.int8), np.full(len(tour), -1, np.int64)
        stop = _stops(tour)
        order = stop[np.lexsort((destination[stop], tours.owner[tour[stop]], tours.plan[tour[stop]]))]
        brought = [wanted.of(c) for wanted in deliveries]
        kind[order] = np.concatenate([kinds[mine] for (kinds, _), mine in zip(customers, brought, strict=True)])
        customer[order] = np.concatenate([rows[mine] for (_, rows), mine in zip(customers, brought, strict=True)])
        left = _none_undone()
        if undone:
            parts = []
            for s, wanted, (kinds, rows) in zip(numbers_of, deliveries, customers, strict=True):
                mine = np.flatnonzero(wanted.firm < 0)
                nobody = np.full(len(mine), -1)
                segment = np.full(len(mine), s, np.int16)
                parts.append(
                    [
                        segment,
                        nobody.astype(np.int32),
                        nobody,
                        wanted.zone[mine],
                        kinds[mine],
                        rows[mine],
                        wanted.reason[mine],
                    ]
                )
            left = [np.concatenate(column) for column in zip(*parts, strict=True)]
        vehicle = self.left[c][self.first[c][tours.owner] + tours.vehicle]
        segment = numbers_of[tours.plan].astype(np.int16)
        return _Work(segment, vehicle.astype(np.int64), base, base, tours.start, tours.trips, kind, customer, left)


class _Segment:
    """A segment with the vehicles of one of its classes"""

    def __init__(self, settings: Settings, inputs: Inputs, roads: _Roads, name: str, seed: int) -> None:
        self.settings, self.inputs, self.zones, self.roads = settings, inputs, inputs.zones, roads
        self.name, self.section, self.seed = name, settings.segments[name], seed
        self.s, self.key = list(settings.segments).index(name), segment_key(name)
        self.alt = _engine.alt_keys(self.zones.ids)
        self.log_share = _log_shares(self.section["start_hours"])

    def _sources(self, part: str) -> list[tuple[_List, np.ndarray]]:
        return self.inputs.sources(self.section[part], f"segments.{self.name}.{part}")

    def _members(self, part: str, zone: np.ndarray, key: int, *who: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The customer of each stop, as its kind and position, drawn by weight among those of the zone"""
        sources = self._sources(part)
        kind, row = np.full(len(zone), -1, np.int8), np.full(len(zone), -1, np.int64)
        who = tuple(part.astype(np.int64) for part in who)
        keys = _engine.chooser_keys(self.seed, CUSTOMER, key, *who)
        point = _engine.uniforms(_engine.chooser_keys(self.seed, KIND, key, *who))
        size = [np.bincount(rows.zone, weight, len(self.zones)) for rows, weight in sources]
        point *= np.sum(size, axis=0)[zone]
        for i, (rows, weight) in enumerate(sources):
            mine = kind < 0
            if i < len(sources) - 1:
                mine &= point < size[i][zone]
            kind[mine] = CUSTOMERS.index(rows.name[:-1])
            row[mine] = _engine.choose_members(keys[mine], zone[mine], rows.first, weight, _engine.alt_keys(rows.ids))
        return kind, row

    # ---- Services: vehicles that choose a customer at a time

    def services(self, vehicles: Vehicles, out: np.ndarray) -> _Work:
        base, ids, number = vehicles.zone[out], self.inputs.firms.ids[vehicles.firm[out]], vehicles.number[out]
        electric = vehicles.electric[out]

        def keys(step: int) -> np.ndarray:
            return _engine.chooser_keys(self.seed, step, self.key, ids, number)

        start_zone, end_zone = self._ends(base, electric, keys)
        start_keys = keys(START)
        shut = self.roads.closed[electric.astype(np.int64), :, start_zone]
        start = 60.0 * (self._hours(start_keys, shut) + _engine.uniforms(start_keys, MINUTE))
        tour, origin, destination, departure = self._drive(keys(VEHICLE), start_zone, end_zone, start, electric)
        # Vehicles with nowhere to go stay where they are
        went = np.zeros(len(out), bool)
        went[tour] = True
        tour = (np.cumsum(went) - 1)[tour].astype(np.int32)
        stop = _stops(tour)
        who = ids[went][tour[stop]], number[went][tour[stop]], numbers(tour)[stop]
        customers = self._members("customers", destination[stop], self.key, *who)
        trips = tour, origin, destination, departure
        return self._work(out[went], start_zone[went], end_zone[went], start[went], trips, customers)

    def _hours(self, keys: np.ndarray, shut: np.ndarray) -> np.ndarray:
        """The hour in which each vehicle starts its day, one of a period that isn't `shut` to it where it starts

        If all those that days start in are, it is the nearest one to its own.
        """
        if not shut.any():
            return _engine.choose_hours(keys, self.log_share)
        pattern = shut[:, self.roads.period_of_hour].astype(np.int64) @ (1 << np.arange(24))
        hour = np.empty(len(keys), np.int32)
        for code in np.unique(pattern):
            mine, open_at = np.flatnonzero(pattern == code), code >> np.arange(24) & 1 == 0
            log_share = np.where(open_at, self.log_share, -np.inf)
            if np.isfinite(log_share).any():
                hour[mine] = _engine.choose_hours(keys[mine], log_share)
            else:
                own, at = _engine.choose_hours(keys[mine], self.log_share), np.flatnonzero(open_at)
                hour[mine] = at[np.abs(at - own[:, None]).argmin(axis=1)]
        return hour

    def _drive(self, key, start_zone, end_zone, start, electric: np.ndarray) -> list[np.ndarray]:
        """The trips, by vehicle, of those that choose a customer at a time"""
        section, stop, roads, n_zones = self.section, self.section["customers"], self.roads, len(self.zones)
        size, charged = self._sizes(start_zone, electric)
        closed = roads.closed.swapaxes(0, 1).copy()
        fuel, now = electric.astype(np.int64), roads.period_of_hour[(start // 60).astype(np.int64)]
        state = SimpleNamespace(
            key=key,
            end=end_zone,
            start=start,
            electric=electric.astype(np.uint8),
            zone=start_zone.copy(),
            clock=start.copy(),
            km=np.zeros(len(key)),
            stops=np.zeros(len(key), np.int32),
            paid=charged[now, fuel, start_zone] | charged[now, fuel, end_zone],
            active=np.ones(len(key), np.uint8),
        )
        onward, homeward = np.empty((2, n_zones, n_zones), np.float32)
        found = [(np.empty(0, np.int32),) * 3 + (np.empty(0),)]
        while state.active.any():
            for p in dict.fromkeys(roads.period_of_hour.tolist()):  # from midnight on
                hour = (state.clock // 60).astype(np.int64) % 24
                if not state.active[roads.period_of_hour[hour] == p].any():
                    continue
                _engine.factors(roads.time[p], stop["time"], stop.get("time_to_end", 0.0), onward, homeward)
                found.append(
                    _engine.advance(
                        state,
                        p,
                        roads.period_of_hour,
                        roads.time[p],
                        roads.distance[p],
                        roads.longest,
                        onward,
                        homeward,
                        size[p],
                        closed[p],
                        charged[p],
                        self.alt,
                        section["go_on"]["constant"],
                        section["go_on"].get("hours", 0.0),
                        section["stop_minutes"],
                        min(60 * section["max_hours"], roads.max_minutes),
                        roads.range,
                    )
                )
        trips = [np.concatenate(column) for column in zip(*found, strict=True)]
        order = np.argsort(trips[0], kind="stable")
        return [column[order] for column in trips]

    def _ends(self, base: np.ndarray, electric: np.ndarray, keys) -> tuple[np.ndarray, np.ndarray]:
        """The zones where vehicles start and end the day: that of their firm or of the driver's home

        One draw decides both, so that a vehicle that is kept at home overnight tends to start and end there. None is
        kept where it is banned all day.
        """
        home, households = self.section.get("driver_home"), self.inputs.households
        if home is None or households is None:
            return base, base
        share, at_home = _engine.uniforms(keys(HOME_SHARE)), keys(HOME)
        kept, zone = share < max(home["start"], home["end"]), base.copy()
        for fuel, banned in enumerate(self.roads.all_day):
            mine = np.flatnonzero(kept & (electric == fuel))
            zone[mine] = _engine.choose_zones(
                at_home[mine],
                np.searchsorted(base[mine], np.arange(len(self.zones) + 1)),
                self.roads.free_flow,
                home["time"],
                np.where(banned, 0.0, np.diff(households.first)),
                self.alt,
            )
        zone = np.where(zone < 0, base, zone)
        return np.where(share < home["start"], zone, base), np.where(share < home["end"], zone, base)

    def _sizes(self, start_zone: np.ndarray, electric: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """float64 (periods, 2, 2, Z) sizes for combustion vehicles and electric ones, before and after paying the daily
        charge, and uint8 (periods, 2, Z) where it is"""
        stop, roads = self.section["customers"], self.roads
        customers = self.inputs.customers(self.name, self.section) * self.inputs.zone_weight(self.section)
        size = np.where(roads.closed, 0.0, customers)
        # Where only electric vehicles may go, customers count for as many more as there would be vehicles near them
        # without the ban: other vehicles of the firm, or of others, take over the visits of those that may not go
        start = np.stack([np.bincount(start_zone, of, len(customers)) for of in (np.ones(len(electric)), electric)])
        onward, homeward = np.empty((2, len(customers), len(customers)), np.float32)
        for p, only_electric in enumerate((roads.closed[0] > roads.closed[1]) & (customers > 0)):
            if only_electric.any() and electric.any():
                _engine.factors(roads.time[p], stop["time"], 0.0, onward, homeward)
                all_near, electric_near = start @ onward[:, only_electric]
                size[1, p, only_electric] *= np.divide(
                    all_near, electric_near, out=np.ones(len(all_near)), where=electric_near > 0
                )
        unpaid = size * np.exp(stop.get("charge", 0.0) * roads.charge)
        charged = (roads.charge > 0).astype(np.uint8).swapaxes(0, 1).copy()
        return np.stack([unpaid, size], axis=2).swapaxes(0, 1).copy(), charged

    # ---- Goods: deliveries that firms bring, and plan the tours for

    def deliveries(self) -> _Deliveries:
        """Those of a day, before they have a supplier"""
        ids = self.zones.ids
        size = np.zeros(len(ids))
        for rows, weight in self._sources("receives"):
            size += np.bincount(rows.zone, weight, len(ids))
        draw = _engine.uniforms(_engine.chooser_keys(self.seed, COUNT, self.key, ids))
        zone = np.repeat(np.arange(len(ids), dtype=np.int32), rounded(size, draw))
        number, n = numbers(zone), len(zone)
        keys = _engine.chooser_keys(self.seed, DELIVERY, self.key, ids[zone], number)
        nobody, reason = np.full(n, -1), np.zeros(n, np.int8)
        return _Deliveries(zone, number, keys, nobody, nobody.astype(np.int8), reason, np.ones(n, bool))

    def receivers(self, wanted: _Deliveries) -> tuple[np.ndarray, np.ndarray]:
        """Who gets each delivery, as its kind and position"""
        return self._members("receives", wanted.zone, self.key, self.zones.ids[wanted.zone], wanted.number)

    def rounds(self, ids: np.ndarray) -> tuple[np.ndarray, float]:
        """int32, the most stops a tour of each firm, drawn by their shares if there are some, and the mean draw"""
        most = most_stops(self.section, self.roads.name)
        if not isinstance(most, dict):
            return np.full(len(ids), most, np.int32), float(most)
        stops = np.array(sorted(most), np.int32)
        up_to = np.cumsum([most[n] for n in stops.tolist()])
        draw = _engine.uniforms(_engine.chooser_keys(self.seed, MAX_STOPS, self.key, ids))
        mean = sum(n * share for n, share in most.items()) / up_to[-1]
        return stops[np.searchsorted(up_to[:-1] / up_to[-1], draw, side="right")], mean

    def goods(self, firm: np.ndarray, has: np.ndarray, first: np.ndarray, stops: np.ndarray) -> _Plan:
        """The tours of firms, by row, that have so many vehicles by fuel, for their deliveries to the zones `stops`"""
        firms, section = self.inputs.firms, self.section
        most, _ = self.rounds(firms.ids[firm])
        owners = SimpleNamespace(
            zone=firms.zone[firm],
            id=firms.ids[firm],
            electric=has[1].copy(),
            others=(has[0] > 0).astype(np.uint8),
            max_stops=most,
            stop_minutes=np.minimum(section["stop_minutes"], 60 * section.get("stop_hours", np.inf) / most),
            first=first,
            stops=stops,
        )
        return self._plan(owners, self.key, self.roads.range)

    # ---- Parcels: depots that deliver to the households and firms of their territories

    def wanted(self, column: str) -> _Parcels:
        """The parcels of a carrier for a day"""
        section, zones = self.section, self.zones
        key = segment_key(f"{self.name}.{column}")
        size = np.zeros(len(zones))
        for rows, weight in self._sources("parcels"):
            size += np.bincount(rows.zone, weight, len(zones))
        size *= section["carriers"][column] / sum(section["carriers"].values())
        n = rounded(size, _engine.uniforms(_engine.chooser_keys(self.seed, COUNT, key, zones.ids)))
        serves = zones.depots(column, n)
        to = np.flatnonzero(n)
        to = to[np.argsort(serves[to], kind="stable")]
        depot = np.unique(serves[to])
        zone = np.repeat(np.arange(len(zones), dtype=np.int32), n)
        kind, row = self._members("parcels", zone, key, zones.ids[zone], numbers(zone))
        cells = np.searchsorted(depot, serves[to]), to.astype(np.int32), n[to].astype(np.int32)
        return _Parcels(key, depot, *cells, _starts(n), kind, row, np.zeros(len(zones), np.int64))

    def parcels(self, column: str, wanted: _Parcels) -> tuple[Vehicles, _Work]:
        """The vans of a carrier, and their tours with the parcels that gig workers leave"""
        section, depot, n = self.section, wanted.depot, len(wanted.depot)
        owners = SimpleNamespace(
            zone=depot,
            id=self.zones.ids[depot],
            electric=np.ones(n, np.int32),
            others=np.zeros(n, np.uint8),
            max_stops=np.full(n, section["max_stops"], np.int32),
            stop_minutes=np.full(n, section["stop_minutes"]),
            first=_starts(np.bincount(wanted.of, wanted.left, n).astype(np.int64)),
            stops=np.repeat(wanted.zone, wanted.left),
        )
        # A depot has the vans that its parcels take if all of them may do what electric ones may, and those of its
        # electric share
        tours, lost = self.roads.crew([self._plan(owners, wanted.key, np.inf)], depot)
        vans = np.zeros(n, np.int64)
        np.maximum.at(vans, tours.owner, tours.vehicle + 1)
        first = _starts(vans)
        fleet = self._vans(column, wanted.key, np.repeat(depot, vans))
        if self.roads.limited:  # and then plans the tours for them
            electric = np.diff(_starts(fleet.electric)[first])
            owners.electric, owners.others = electric.astype(np.int32), (electric < vans).astype(np.uint8)
            plan = self._plan(owners, wanted.key, self.roads.range)
            tours, lost = self.roads.crew([plan], depot, first, fleet.electric)
        _, whose, zone, reason = lost
        customers = wanted.receivers(tours.trips[2][_stops(tours.trips[0])])
        nobody, segment = np.full(len(zone), -1), np.full(len(zone), self.s, np.int16)
        undone = [segment, depot[whose], nobody, zone, *wanted.receivers(zone), reason]
        base, vehicle = depot[tours.owner], first[tours.owner] + tours.vehicle
        return fleet, self._work(vehicle, base, base, tours.start, tours.trips, customers, undone)

    def _electric_vans(self, zone: np.ndarray) -> np.ndarray:
        """float64, the electric share of the vans of depots in these zones"""
        share = self.section.get("electric", self.settings.classes[self.section["class"]]["electric"])
        if isinstance(share, str):
            share = self.zones.table[share].to_numpy()[zone]
        return np.where(self.roads.all_day[0, zone], 1.0, share)

    def _vans(self, column: str, key: int, zone: np.ndarray) -> Vehicles:
        """The vans of a carrier, by the zone of their depot"""
        number = numbers(zone)
        draw = _engine.uniforms(_engine.chooser_keys(self.seed, VAN, key, self.zones.ids[zone], number))
        first = _engine.uniforms(_engine.chooser_keys(self.seed, VAN_DEPOT, key, self.zones.ids))
        nobody = np.full(len(zone), -1)
        carrier = np.full(len(zone), carriers(self.settings).index((self.name, column)), np.int16)
        electric = evenly(draw, zone, first) < self._electric_vans(zone)
        return Vehicles(zone, nobody, nobody, nobody, carrier, number, electric, np.zeros(len(zone), bool))

    def only_others(self, depot: np.ndarray, zone: np.ndarray) -> np.ndarray:
        """bool, whether the vans of a depot may not go to a zone at any hour"""
        combustion, both = self.roads.all_day[:, zone]
        return both | combustion & (self._electric_vans(depot) == 0)

    # ---- Gig: people who bring parcels with a car of their own, each of them like a firm with one vehicle

    def gig(
        self, vans: _Segment, wanted: dict[str, _Parcels], people: Candidates, at_home: np.ndarray
    ) -> tuple[Vehicles, _Work]:
        """The gig workers, and their tours with the parcels that they take from those in `wanted`, by carrier

        A household `at_home` gives one worker, and then no other.
        """
        section, roads, zones, columns = self.section, self.roads, self.zones, self.section["carriers"]
        serves, open_to = (np.ones(len(zones), bool) for _ in range(2))
        for key, mask in (("zones", serves), ("depots", open_to)):
            if key in section:
                mask[:] = False
                mask[zones.among(section[key], f"segments.{self.name}.{key}")] = True
        # The depots of all the carriers, and the cells, which are their zones with stops
        depot = np.concatenate([wanted[column].depot for column in columns])
        carrier = np.repeat(np.arange(len(columns)), [len(wanted[column].depot) for column in columns])
        before = _starts(np.bincount(carrier, minlength=len(columns)))
        of = np.concatenate([wanted[column].of + n for column, n in zip(columns, before[:-1], strict=True)])
        zone, left = (
            np.concatenate([getattr(wanted[column], name) for column in columns]) for name in ("zone", "left")
        )
        cells = np.flatnonzero(serves[zone] & open_to[depot[of]] & ~roads.all_day.all(axis=0)[zone])
        stops = np.bincount(of[cells], left[cells], len(depot))

        number, max_minutes = section["workers"]["number"], 60 * section["max_hours"]
        worker, works_at, electric = self._workers(people, at_home, depot, stops, number, max_minutes)
        start, home = self._leave(people, worker, depot[works_at], electric)
        trips = _no_trips()
        if len(worker) and len(cells):
            taken = left[cells]
            trips = _engine.gig(
                SimpleNamespace(home=home, electric=electric.astype(np.uint8), start=start),
                SimpleNamespace(
                    depot=depot,
                    workers=_starts(np.bincount(works_at, minlength=len(depot))),
                    cells=_starts(np.bincount(of[cells], minlength=len(depot))),
                    zone=zone[cells],
                    only=vans.only_others(depot[of[cells]], zone[cells]).astype(np.uint8),
                    left=taken,
                ),
                roads,
                roads.free_flow,
                section["max_stops"],
                section["stop_minutes"],
                max_minutes,
                roads.range,
            )
            left[cells] = taken
        for column, rows in zip(columns, np.split(left, np.searchsorted(of, before[1:-1])), strict=True):
            wanted[column].left = rows
        busy, tour = np.unique(trips[0], return_inverse=True)
        kind, customer = np.full(len(tour), -1, np.int8), np.full(len(tour), -1)
        stop = np.flatnonzero((np.diff(tour, prepend=-1) == 0) & (np.diff(tour, append=-1) == 0))
        of_carrier = carrier[works_at[trips[0][stop]]]
        for c, column in enumerate(columns):
            mine = stop[of_carrier == c]
            kind[mine], customer[mine] = wanted[column].receivers(trips[2][mine])
        known = carriers(self.settings)
        of_all = np.array([known.index((section["works_for"], column)) for column in columns], np.int16)
        n, home_of = len(worker), home[busy]
        cars = Vehicles(
            home,
            np.full(n, -1),
            people.household[worker],
            people.person[worker],
            of_all[carrier[works_at]],
            np.ones(n, np.int64),
            electric,
            np.zeros(n, bool),
        )
        segment, trips = np.full(len(busy), self.s, np.int16), (tour.astype(np.int32), *trips[1:])
        return cars, _Work(segment, busy, home_of, home_of, start[busy], trips, kind, customer, _none_undone())

    def _leave(
        self, people: Candidates, worker: np.ndarray, to: np.ndarray, electric: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        """When workers leave home for the zone `to`, in minutes, at an hour without a ban in either, and that home"""
        home, fuel = people.households.zone[people.household[worker]], electric.astype(np.int64)
        keys = _engine.chooser_keys(self.seed, START, self.key, people.ids[worker])
        shut = self.roads.closed[fuel, :, home] | self.roads.closed[fuel, :, to]
        return 60.0 * (self._hours(keys, shut) + _engine.uniforms(keys, MINUTE)), home

    def _workers(
        self,
        people: Candidates,
        at_home: np.ndarray,
        depot: np.ndarray,
        stops: np.ndarray,
        number: float,
        max_minutes: float,
    ) -> tuple[np.ndarray, ...]:
        """The rows of the `people` who work, each with the position of a depot and an electric car or not, in order of
        depot and of who comes first there

        Depots, or the zones where couriers start, have a share of the `number` by their `stops`. Those of a depot are
        the likeliest by a draw of each person and the time from home, so that more workers only add to those of before.
        One of them has a car that may be at home and at the depot in some hour of the start, and the time to get there
        and back with a stop in `max_minutes`.
        """
        section, roads, households = self.section, self.roads, people.households
        draw = _engine.uniforms(_engine.chooser_keys(self.seed, WORKERS, self.key, np.zeros(1, np.int64)))
        up_to = np.cumsum(number * stops / max(stops.sum(), 1.0))
        electric = self._electric_cars(households)
        starts = np.zeros(len(roads.time), np.uint8)
        starts[roads.period_of_hour[np.isfinite(self.log_share)]] = 1
        worker, works_at = _engine.hire(
            SimpleNamespace(
                household=people.household,
                draw=_engine.uniforms(_engine.chooser_keys(self.seed, WORKER, self.key, people.ids)),
                zone=households.zone,
                electric=electric.astype(np.uint8),
                at_home=at_home.view(np.uint8),
            ),
            SimpleNamespace(
                zone=depot.astype(np.int32), wanted=np.diff(np.floor(up_to + draw), prepend=0).astype(np.int64)
            ),
            roads,
            roads.free_flow,
            roads.longest,
            starts,
            section["workers"]["time"],
            section["stop_minutes"],
            max_minutes,
            roads.range,
        )
        return worker, works_at, electric[people.household[worker]]

    def _electric_cars(self, households: Households) -> np.ndarray:
        """bool, whether the car of each household is electric, if it has a worker"""
        section = self.section
        share = section.get("electric", self.settings.classes[section["class"]]["electric"])
        if isinstance(share, str):
            share = households.column(share, f"segments.{self.name}.electric")
        share = np.where(self.roads.all_day[0, households.zone], 1.0, share)
        return _engine.uniforms(_engine.chooser_keys(self.seed, CAR, self.key, households.ids)) < share

    # ---- On demand: orders from door to door, brought by couriers, each of them like a firm with one vehicle

    def on_demand(self, people: Candidates, at_home: np.ndarray) -> tuple[Vehicles, _Work]:
        """The couriers, and their tours with the orders of a day

        If some orders find no courier in time, there are more couriers, up to the `max_growth` of their class. A
        household `at_home` gives one, and then no other worker.
        """
        section, roads, zones = self.section, self.roads, self.zones
        orders = self._orders(np.unique(self._electric_cars(people.households)).astype(np.int64))
        given = np.flatnonzero(orders.origin >= 0)
        pickups = np.bincount(orders.origin[given], minlength=len(zones)).astype(np.float64)
        place, number, longest = np.flatnonzero(pickups), section["workers"]["number"], max(section["shift_hours"])
        most, times, step = self.settings.classes[section["class"]]["max_growth"], 1.0, GROWTH_STEP
        first = None
        while True:
            free = at_home.copy()
            worker, at, electric = self._workers(people, free, place, pickups[place], number * times, 60 * longest)
            start, home = self._leave(people, worker, place[at], electric)
            trips, order, pickup, waited, done = _no_trips(), *_nothing_brought(len(given))
            if len(worker) and len(given):
                trips, order, pickup, waited, done = _engine.on_demand(
                    SimpleNamespace(
                        home=home,
                        place=place[at].astype(np.int32),
                        electric=electric.astype(np.uint8),
                        start=start,
                        shift=self._shifts(people.ids[worker]),
                    ),
                    SimpleNamespace(
                        **{name: getattr(orders, name)[given] for name in ("origin", "sender", "to", "call")}
                    ),
                    roads,
                    roads.longest,
                    section["max_orders"],
                    section["pickup_minutes"],
                    section["stop_minutes"],
                    section["max_minutes"],
                    roads.range,
                    orders.n_senders,
                )
            here = np.bincount(at, minlength=len(place))  # couriers by the zone where they start
            first = here if first is None else first
            if done.all() or times >= most:
                break
            times, step = min(times * (1 + step), most), 2 * step
        at_home[:] = free
        orders.reason[given[~done]] = REASONS.index("vehicles")

        busy, tour = np.unique(trips[0], return_inverse=True)
        kind, customer = np.full(len(tour), -1, np.int8), np.full(len(tour), -1)
        for part, (kinds, rows) in ((pickup, orders.senders), (~pickup & (order >= 0), orders.receivers)):
            of = given[order[part]]
            kind[part], customer[part] = kinds[of], rows[of]
        n, left = len(worker), np.flatnonzero(orders.reason >= 0)
        more = np.flatnonzero(numbers(at) > first[at])  # some zones may have fewer than at first
        added = np.isin(np.arange(n), more[len(more) - (n - first.sum()) :])
        nobody = np.full(max(n, len(left)), -1)
        kinds, rows = orders.receivers
        undone = [
            np.full(len(left), self.s, np.int16),
            nobody[: len(left)].astype(np.int32),
            nobody[: len(left)],
            orders.to[left],
            kinds[left],
            rows[left],
            orders.reason[left],
        ]
        vehicles = Vehicles(
            home,
            nobody[:n],
            people.household[worker],
            people.person[worker],
            nobody[:n].astype(np.int16),
            np.ones(n, np.int64),
            electric,
            added,
        )
        segment, trips = np.full(len(busy), self.s, np.int16), (tour.astype(np.int32), *trips[1:])
        work = _Work(segment, busy, home[busy], home[busy], start[busy], trips, kind, customer, undone, pickup, waited)
        return vehicles, work

    def _orders(self, fuels: np.ndarray) -> SimpleNamespace:
        """The orders of a day, in order of when they ask for a courier: `call`, in minutes, the zones `origin`, -1 for
        none, and `to`, who sends and receives them and, for those that no courier can bring, the `reason`

        `fuels` are those that couriers may have. Orders of the hours before the first in which couriers start are for
        those who are still out since the evening.
        """
        section, zones, roads, ids = self.section, self.zones, self.roads, self.zones.ids
        size, sends = (
            np.sum([np.bincount(rows.zone, weight, len(zones)) for rows, weight in self._sources(part)], axis=0)
            for part in ("orders", "pickups")
        )
        n = rounded(size, _engine.uniforms(_engine.chooser_keys(self.seed, COUNT, self.key, ids)))
        to = np.repeat(np.arange(len(zones), dtype=np.int32), n)
        number = numbers(to)
        keys = _engine.chooser_keys(self.seed, ORDER, self.key, ids[to], number)
        hour = _engine.choose_hours(keys, _log_shares(section["order_hours"]))
        call = 60.0 * (hour + _engine.uniforms(keys, MINUTE))
        call[hour < np.flatnonzero(np.isfinite(self.log_share))[0]] += 60.0 * 24
        period, shut = roads.period_of_hour[hour], roads.closed[fuels].min(axis=0, initial=1)
        by_zone = np.lexsort((to, period))
        origin = np.empty(len(to), np.int32)
        origin[by_zone] = _engine.pickups(
            roads,
            np.where(shut, 0.0, sends),
            section["pickups"]["time"],
            section["max_minutes"] - section["pickup_minutes"],
            self.alt,
            period[by_zone],
            to[by_zone],
            _engine.chooser_keys(self.seed, PICKUP, self.key, ids[to], number)[by_zone],
        )
        reason = np.where(origin < 0, REASONS.index("far"), -1).astype(np.int8)
        closed = shut[period, to] > 0
        origin[closed], reason[closed] = -1, REASONS.index("banned")
        receivers = self._members("orders", to, self.key, ids[to], number)
        kind, row = np.full(len(to), -1, np.int8), np.full(len(to), -1, np.int64)
        some = np.flatnonzero(origin >= 0)
        kind[some], row[some] = self._members(
            "pickups", origin[some], segment_key(f"{self.name}.pickups"), ids[to[some]], number[some]
        )
        n_firms = len(self.inputs.firms)
        order = np.argsort(call, kind="stable")
        return SimpleNamespace(
            call=call[order],
            origin=origin[order],
            to=to[order],
            sender=(row + n_firms * (kind == CUSTOMERS.index("household")))[order].astype(np.int32),
            n_senders=n_firms + len(self.inputs.households or ()),
            senders=(kind[order], row[order]),
            receivers=tuple(of[order] for of in receivers),
            reason=reason[order],
        )

    def _shifts(self, ids: np.ndarray) -> np.ndarray:
        """float64, the minutes that each courier takes orders, drawn by the shares of `shift_hours`"""
        hours = np.array(sorted(self.section["shift_hours"]), np.float64)
        up_to = np.cumsum([self.section["shift_hours"][of] for of in sorted(self.section["shift_hours"])])
        draw = _engine.uniforms(_engine.chooser_keys(self.seed, SHIFT, self.key, ids))
        return 60.0 * hours[np.searchsorted(up_to[:-1] / up_to[-1], draw, side="right")]

    # ---- Every chain

    def _plan(self, owners: SimpleNamespace, key: int, reach: float) -> _Plan:
        """The tours of the owners, that know which of their vehicles may go where, and how far"""
        section, roads = self.section, self.roads
        if not len(owners.stops):
            return _no_plan()
        banned = roads.all_day.sum(axis=0, dtype=np.uint8)
        owner, start, first, stops, lost = _engine.plan(
            owners,
            roads,
            roads.free_flow,
            roads.longest if np.isfinite(reach) else None,
            banned,
            self.zones.ids,
            section["stop_minutes"],
            60 * section["max_hours"],
            reach,
            self.log_share,
            self.seed,
            key,
        )
        only = (banned[stops] > 0) & (np.repeat(owners.others[owner], np.diff(first)) > 0)
        return _Plan(owner, start, first, stops, only.astype(np.uint8), lost, owners.stop_minutes[owner])

    def _work(self, vehicle, start_zone, end_zone, start, trips, customers, undone=None) -> _Work:
        """The tours of the segment, with the customers, as their kind and position, of their stops"""
        tour = trips[0]
        kind, customer, stop = np.full(len(tour), -1, np.int8), np.full(len(tour), -1, np.int64), _stops(tour)
        kind[stop], customer[stop] = customers
        segment = np.full(len(vehicle), self.s, np.int16)
        undone = _none_undone() if undone is None else undone
        return _Work(segment, vehicle.astype(np.int64), start_zone, end_zone, start, trips, kind, customer, undone)


def _no_plan() -> _Plan:
    none = np.empty(0, np.int32)
    lost = none, none, np.empty(0, np.int8)
    return _Plan(none, np.empty(0), np.zeros(1, np.int64), none, np.empty(0, np.uint8), lost, np.empty(0))


def _no_trips() -> tuple[np.ndarray, ...]:
    none = np.empty(0, np.int32)
    return none, none, none, np.empty(0)


def _nothing_brought(n_orders: int) -> tuple[np.ndarray, ...]:
    kinds = (np.int32, bool, np.float32)
    return *(np.empty(0, kind) for kind in kinds), np.zeros(n_orders, bool)


def _log_shares(by_hour: dict[int, float]) -> np.ndarray:
    """float64[24], the logs of the shares by hour"""
    shares = np.zeros(24)
    shares[list(by_hour)] = list(by_hour.values())
    with np.errstate(divide="ignore"):
        return np.log(shares)


def _stops(tour: np.ndarray) -> np.ndarray:
    """The trips to customers, all but the last one of each tour"""
    return np.flatnonzero(np.diff(tour, append=-1) == 0)


def _starts(n: np.ndarray) -> np.ndarray:
    """int64, the position of the first member of each group of n, and their number at the end"""
    return np.concatenate([[0], np.cumsum(n)]).astype(np.int64)


def _none_undone() -> list[np.ndarray]:
    kinds = (np.int16, np.int32, np.int64, np.int32, np.int8, np.int64, np.int8)
    return [np.empty(0, kind) for kind in kinds]


def _count_up(zone: np.ndarray) -> np.ndarray:
    """int64, the number from 1 of each entry among those of its zone, in the order that they come"""
    order = np.argsort(zone, kind="stable")
    out = np.empty(len(order), np.int64)
    out[order] = numbers(zone[order])
    return out


def _joined(works: list[_Work]) -> _Work:
    before = np.cumsum([0, *(len(work.start) for work in works)], dtype=np.int32)
    trips = [(work.trips[0] + n, *work.trips[1:]) for work, n in zip(works, before[:-1], strict=True)]
    whole = [
        np.concatenate([getattr(work, name) for work in works])
        for name in ("segment", "vehicle", "start_zone", "end_zone", "start")
    ]
    return _Work(
        *whole,
        tuple(np.concatenate(column) for column in zip(*trips, strict=True)),
        np.concatenate([work.kind for work in works]),
        np.concatenate([work.customer for work in works]),
        [np.concatenate(column) for column in zip(*(work.undone for work in works), strict=True)],
        np.concatenate([_or_all(work.pickup, False, work) for work in works]),
        np.concatenate([_or_all(work.waited, np.float32(np.nan), work) for work in works]),
    )


def _or_all(values: np.ndarray | None, value, work: _Work) -> np.ndarray:
    """The values by trip, or the same one for all"""
    return np.full(len(work.kind), value) if values is None else values


def _day(roads: _Roads, vehicles: Vehicles, work: _Work) -> Day:
    """The day of the vehicles of a class, with its tours in order and what their trips take"""
    n = len(work.start)
    order = np.lexsort((work.start, work.vehicle, work.segment))
    place = np.empty(n, np.int32)
    place[order] = np.arange(n)
    by_trip = np.argsort(place[work.trips[0]], kind="stable")
    tour = place[work.trips[0]][by_trip]
    origin, destination, departure = (column[by_trip] for column in work.trips[1:])
    period = roads.period_of_hour[(departure // 60).astype(np.int64) % 24]
    minutes, km = (roads.between(of, departure, origin, destination) for of in (roads.time, roads.distance))
    assert work.pickup is not None and work.waited is not None
    vehicle, start, kind, pickup = work.vehicle[order], work.start[order], work.kind[by_trip], work.pickup[by_trip]
    end = start.copy()
    end[tour] = departure + minutes  # the last trip of each tour is the one that stays
    return Day(
        np.full(len(vehicles.zone), roads.c, np.int8),
        vehicles.zone,
        vehicles.firm,
        vehicles.household,
        vehicles.person,
        vehicles.carrier,
        vehicles.number,
        vehicles.electric,
        vehicles.added,
        segment=work.segment[order],
        vehicle=vehicle,
        start_zone=work.start_zone[order],
        end_zone=work.end_zone[order],
        start=start,
        end=end,
        stops=np.bincount(tour, (kind >= 0) & ~pickup, n).astype(np.int32),
        km=np.bincount(tour, km, n),
        charge=_charges(roads.charge, vehicles.electric, vehicle, tour, origin, destination, departure, period),
        tour=tour,
        origin=origin,
        destination=destination,
        departure=departure,
        period=period,
        trip_minutes=minutes,
        trip_km=km,
        kind=kind,
        customer=work.customer[by_trip],
        pickup=pickup,
        waited=work.waited[by_trip],
        **{
            field.name: values
            for field, values in zip([f for f in fields(Day) if f.name.startswith("undone")], work.undone, strict=True)
        },
    )


def _charges(
    rule: np.ndarray, electric: np.ndarray, vehicle: np.ndarray, tour: np.ndarray, *trips: np.ndarray
) -> np.ndarray:
    """What is paid in each tour: a vehicle pays the charge of the first charged zone of its day, where it starts and
    ends included"""
    origin, destination, departure, period = trips
    charge = np.zeros(len(vehicle))
    if rule.any() and len(tour):
        fuel = electric[vehicle[tour]].astype(np.int64)
        at_origin, at_destination = rule[fuel, period, origin], rule[fuel, period, destination]
        paid = np.where(at_origin > 0, at_origin, at_destination)
        some = np.flatnonzero(paid)
        some = some[np.lexsort((departure[some], vehicle[tour[some]]))]
        first = np.diff(vehicle[tour[some]], prepend=-1) != 0
        charge[tour[some[first]]] = paid[some[first]]
    return charge
