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
    Candidates,
    Households,
    Inputs,
    Settings,
    _List,
    gig_classes,
    most_stops,
    segment_key,
    works_for,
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
PARCEL, PICKUP_TRIP, DOOR = range(1, 4)  # of What in gig.hpp, what a trip of a gig worker is for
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
    household: np.ndarray  # that of a gig worker, -1 for the others
    person: np.ndarray  # the worker, -1 for the others or without a list of persons
    carrier: np.ndarray  # that of a depot, or of where a gig worker starts or loads, -1 for the others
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
    demand: np.ndarray  # the segment whose parcel, order, delivery or service the trip is for, -1 for those
    pickup: np.ndarray  # whether it picks up an order, of the customer
    waited: np.ndarray  # minutes from when an order asks for a worker until the trip brings it, NaN for the others
    # By stop that isn't made
    undone_segment: np.ndarray
    undone_base: np.ndarray  # -1 for deliveries and orders, that no firm or worker brings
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
    demand: np.ndarray | None = None  # None where all trips to customers are for the segment
    pickup: np.ndarray | None = None
    called: np.ndarray | None = None  # when the order of each trip to a door asked for a worker, NaN for the others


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
class _Orders:
    """The orders of a segment for a day, in order of when they ask for a worker"""

    s: int  # the position of the segment
    last: str  # the last gig segment that works for it, whose workers grow for those who find none
    call: np.ndarray  # minutes
    origin: np.ndarray  # the zone of who sends each, -1 for none
    to: np.ndarray
    senders: tuple[np.ndarray, np.ndarray]  # who sends each, as its kind and position
    receivers: tuple[np.ndarray, np.ndarray]
    pickup_minutes: float
    stop_minutes: float
    max_minutes: float
    reason: np.ndarray  # why no worker can bring it, -1 for those that one may
    done: np.ndarray  # whether a worker does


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
    people = {name: inputs.candidates(name, of) for name, of in settings.segments.items() if of["chain"] == "gig"}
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
    settings: Settings,
    inputs: Inputs,
    roads: dict[str, _Roads],
    people: dict[str, dict[str, Candidates]],
    seed: int,
) -> dict[str, tuple[Vehicles, list[_Work]]]:
    """The vehicles of each class and the work of the segments that use it"""
    vehicles, left, works = {}, {}, {name: [] for name in roads}
    at_home = np.ones(len(inputs.households or ()), bool)  # the households of which nobody is a worker yet
    for name in roads:
        vehicles[name] = firm_vehicles(settings, inputs, name, seed)
        left[name] = out_today(settings, inputs, name, vehicles[name], seed)

    def add(name: str, more: Vehicles, work: _Work) -> None:
        work.vehicle += len(vehicles[name].zone)
        vehicles[name] = vehicles[name].and_those_of(more)
        works[name].append(work)

    vans, gigs, orders = {}, {}, {}
    for name, section in settings.segments.items():
        if section["chain"] == "parcels":
            vans[name] = _Segment(settings, inputs, roads[section["class"]], name, seed)
        elif section["chain"] == "gig":  # with each of its classes
            gigs[name] = [_Segment(settings, inputs, roads[of], name, seed) for of in gig_classes(section)]
    wanted = {name: {column: of.wanted(column) for column in of.section["carriers"]} for name, of in vans.items()}
    for name, section in settings.segments.items():
        crews = [crews for gig, crews in gigs.items() if name in works_for(settings.segments[gig])]
        if section["chain"] == "on_demand" and crews:
            orders[name] = _orders(settings, inputs, name, crews, seed)

    for segment, section in settings.segments.items():
        if section["chain"] == "services":
            name = section["class"]
            chain = _Segment(settings, inputs, roads[name], segment, seed)
            works[name].append(chain.services(vehicles[name], left[name][segment]))
        elif section["chain"] == "gig":  # all of them take parcels before any vans
            parcels = next((name for name in works_for(section) if name in vans), None)
            mine = [orders[name] for name in works_for(section) if name in orders]
            found = _gig(vans.get(parcels), wanted.get(parcels, {}), mine, gigs[segment], people[segment], at_home)
            for name, more, work in found:
                add(name, more, work)
    for name, of in vans.items():
        for column in wanted[name]:
            add(of.roads.name, *of.parcels(column, wanted[name][column]))
    goods = [name for name, section in settings.segments.items() if section["chain"] == "goods"]
    if goods:
        vehicles, made = _goods(settings, inputs, roads, goods, vehicles, left, seed)
        for name, work in made.items():
            works[name].append(work)
    return {name: (vehicles[name], works[name]) for name in roads}


def _orders(settings: Settings, inputs: Inputs, name: str, crews: list[list[_Segment]], seed: int) -> _Orders:
    """The orders of a segment for a day, for the gig segments of `crews`, by class, that work for it

    Where to order from goes by the times of the first class of the first of these. A zone is closed where it is to all
    their classes, with every fuel that they have, and the orders of the hours before the first in which any of their
    workers start are for those who are still out since the evening.
    """
    assert inputs.households is not None
    shut = []
    for crew in (crew for of in crews for crew in of):
        fuels = np.unique(crew._electric_cars(inputs.households)).astype(np.int64)
        shut.append(crew.roads.closed[fuels].min(axis=0, initial=1))
    first_hour = min(int(np.flatnonzero(np.isfinite(of[0].log_share))[0]) for of in crews)
    segment = _Segment(settings, inputs, crews[0][0].roads, name, seed)
    return segment.orders(first_hour, np.min(shut, axis=0), crews[-1][0].name)


def _gig(
    vans: _Segment | None,
    wanted: dict[str, _Parcels],
    orders: list[_Orders],
    crews: list[_Segment],
    people: dict[str, Candidates],
    at_home: np.ndarray,
) -> list[tuple[str, Vehicles, _Work]]:
    """The vehicles and work of a gig segment, by class

    `crews` has the segment with each of its classes. Its workers bring the `orders` that are left, and parcels of those
    `wanted`, by carrier, of the segment of the `vans`, if it works for one. Those of all classes are one pool. A
    household `at_home` gives one worker, and then no other.
    """
    one = crews[0]
    section, settings, zones = one.section, one.settings, one.zones
    serves, open_to = (np.ones(len(zones), bool) for _ in range(2))
    for key, mask in (("zones", serves), ("depots", open_to)):
        if key in section:
            mask[:] = False
            mask[zones.among(section[key], f"segments.{one.name}.{key}")] = True

    # The depots of all the carriers, and the cells, which are their zones with stops
    columns = [] if vans is None else section["carriers"]
    parts = [wanted[column] for column in columns]
    before = _starts(np.array([len(part.depot) for part in parts], np.int64))
    depot, zone, left = (
        np.concatenate([np.empty(0, np.int32), *(getattr(part, key) for part in parts)])
        for key in ("depot", "zone", "left")
    )
    of = np.concatenate([np.empty(0, np.int64), *(part.of + n for part, n in zip(parts, before[:-1], strict=True))])
    carrier = np.repeat(np.arange(len(columns)), np.diff(before))
    shut = np.all([crew.roads.all_day.all(axis=0) for crew in crews], axis=0)
    cells = np.flatnonzero(serves[zone] & open_to[depot[of]] & ~shut[zone])
    stops = np.bincount(of[cells], left[cells], len(depot))

    # The orders that nobody has taken, together, in order of when they ask for a worker
    rows = [np.flatnonzero(~some.done & (some.origin >= 0) & serves[some.to]) for some in orders]
    segment = np.repeat(np.arange(len(orders)), [len(some) for some in rows])
    row = np.concatenate([np.empty(0, np.int64), *rows])
    call = np.concatenate([np.empty(0), *(some.call[at] for some, at in zip(orders, rows, strict=True))])
    by_call = np.argsort(call, kind="stable")
    segment, row = segment[by_call], row[by_call]

    def gathered(key: str, kind: type) -> np.ndarray:
        values = [np.broadcast_to(getattr(some, key), len(some.to))[at] for some, at in zip(orders, rows, strict=True)]
        return np.concatenate([np.empty(0, kind), *values])[by_call]

    offered = SimpleNamespace(
        origin=gathered("origin", np.int32),
        to=gathered("to", np.int32),
        call=call[by_call],
        pickup_minutes=gathered("pickup_minutes", np.float64),
        stop_minutes=gathered("stop_minutes", np.float64),
        max_minutes=gathered("max_minutes", np.float64),
    )

    # Workers go to the places where deliveries start, the depots and then the zones of senders, as many as deliveries
    pickups = np.bincount(offered.origin, minlength=len(zones))
    senders = np.flatnonzero(pickups)
    place = np.concatenate([depot, senders]).astype(np.int32)
    weight = np.concatenate([stops, pickups[senders]])
    stop_minutes = section.get("stop_minutes", orders[0].stop_minutes if orders else 0.0)
    classes = gig_classes(section)
    total = sum(of_class["share"] for of_class in classes.values())
    numbers_of = [section["workers"]["number"] * of_class["share"] / total for of_class in classes.values()]
    most = max(settings.classes[name]["max_growth"] for name in classes)
    mine = np.array([some.last == one.name for some in orders], bool)[segment]  # for which more workers are hired
    kinds = [crew.roads for crew in crews]
    times, step, first = 1.0, GROWTH_STEP, None
    while True:
        free = at_home.copy()
        hired = [
            crew.hire(people[crew.roads.name], free, place, weight, times * number, stop_minutes)
            for crew, number in zip(crews, numbers_of, strict=True)
        ]
        here = [np.bincount(part.at, minlength=len(place)) for part in hired]  # by the place where they go
        first = here if first is None else first
        for part, at_first in zip(hired, first, strict=True):  # some places may have fewer than at first
            n, more = len(part.at), np.flatnonzero(numbers(part.at) > at_first[part.at])
            part.added = np.isin(np.arange(n), more[len(more) - (n - at_first.sum()) :])
        # One pool, in which the classes of a place take turns
        turn = np.concatenate([(numbers(part.at) - 0.5) / n[part.at] for part, n in zip(hired, here, strict=True)])
        kind = np.repeat(np.arange(len(crews), dtype=np.int32), [len(part.at) for part in hired])
        pool = {key: np.concatenate([getattr(part, key) for part in hired]) for key in vars(hired[0])}
        by_turn = np.lexsort((kind, turn, pool["at"]))
        pool = SimpleNamespace(kind=kind[by_turn], **{key: values[by_turn] for key, values in pool.items()})
        worker, order, arrive, done = _engine.dispatch(pool, offered, kinds)
        if done[mine].all() or times >= most:
            break
        times, step = min(times * (1 + step), most), 2 * step
    at_home[:] = free
    for s, some in enumerate(orders):
        some.done[row[done & (segment == s)]] = True

    # And parcels in the time that orders leave
    n = len(pool.at)
    by_worker = np.argsort(worker, kind="stable")
    taken = SimpleNamespace(
        first=_starts(np.bincount(worker, minlength=n)), order=order[by_worker], arrive=arrive[by_worker]
    )
    left_cells = left[cells]
    only = np.empty(0, np.uint8) if vans is None else vans.only_others(depot[of[cells]], zone[cells]).astype(np.uint8)
    depots = SimpleNamespace(
        depot=depot,
        starts=_starts(np.bincount(pool.at, minlength=len(place)))[: len(depot) + 1],
        cells=_starts(np.bincount(of[cells], minlength=len(depot))),
        zone=zone[cells],
        only=only,
        left=left_cells,
    )
    trips, order, what, loaded = _engine.gig(
        pool,
        offered,
        taken,
        depots,
        kinds,
        bool(orders),
        section.get("max_stops", 0),
        section.get("stop_minutes", 0.0),
    )
    left[cells] = left_cells
    for c, column in enumerate(columns):
        wanted[column].left = left[np.searchsorted(of, before[c]) : np.searchsorted(of, before[c + 1])]

    # Who each trip goes to
    loads = np.where(pool.at < len(depot), pool.at, loaded)  # the depot of each worker, -1 for none
    kind, customer = np.full(len(order), -1, np.int8), np.full(len(order), -1)
    demand, called = np.full(len(order), -1, np.int16), np.full(len(order), np.nan)
    parcel, door = np.flatnonzero(what == PARCEL), np.flatnonzero(what == DOOR)
    of_carrier = carrier[loads[trips[0][parcel]]]
    for c, column in enumerate(columns):
        at = parcel[of_carrier == c]
        kind[at], customer[at] = wanted[column].receivers(trips[2][at])
    if vans is not None:
        demand[parcel] = vans.s
    some_order = np.flatnonzero(order >= 0)
    for s, some in enumerate(orders):
        of_these = some_order[segment[order[some_order]] == s]
        demand[of_these] = some.s
        for trip, (kinds_of, rows_of) in ((PICKUP_TRIP, some.senders), (DOOR, some.receivers)):
            at = of_these[what[of_these] == trip]
            kind[at], customer[at] = kinds_of[row[order[at]]], rows_of[row[order[at]]]
    called[door] = offered.call[order[door]]

    names = [] if vans is None else carriers(settings)
    of_depot = np.array(
        [*(names.index((vans.name, columns[c])) for c in carrier if vans is not None), -1], np.int16
    )  # -1 for none
    found = []
    for k, crew in enumerate(crews):
        rows_k = np.flatnonzero(pool.kind == k)  # its workers, and then its trips
        vehicle_of = np.full(n, -1)
        vehicle_of[rows_k] = np.arange(len(rows_k))
        here_k = np.flatnonzero(pool.kind[trips[0]] == k)
        of_trip = vehicle_of[trips[0][here_k]]
        out = np.bincount(of_trip, minlength=len(rows_k)) > 0
        busy, tour = np.flatnonzero(out), (np.cumsum(out) - 1)[of_trip]  # as np.unique, without sorting the trips
        nobody, home = np.full(len(rows_k), -1), pool.home[rows_k]
        vehicles = Vehicles(
            home,
            nobody,
            pool.household[rows_k],
            pool.person[rows_k],
            of_depot[loads[rows_k]],
            np.ones(len(rows_k), np.int64),
            pool.electric[rows_k],
            pool.added[rows_k],
        )
        undone = _none_undone()
        if not k:
            for some in orders:
                if some.last == one.name:
                    undone = [np.concatenate(pair) for pair in zip(undone, _undone_orders(some), strict=True)]
        work = _Work(
            np.full(len(busy), one.s, np.int16),
            busy,
            home[busy],
            home[busy],
            pool.start[rows_k][busy],
            (tour.astype(np.int32), *(column[here_k] for column in trips[1:])),
            kind[here_k],
            customer[here_k],
            undone,
            demand[here_k],
            what[here_k] == PICKUP_TRIP,
            called[here_k],
        )
        found.append((crew.roads.name, vehicles, work))
    return found


def _undone_orders(orders: _Orders) -> list[np.ndarray]:
    """The orders that no worker brings, as the columns of those undone in `Day`"""
    left = np.flatnonzero(~orders.done)
    nobody, reason = np.full(len(left), -1), orders.reason[left]
    kinds, rows = orders.receivers
    return [
        np.full(len(left), orders.s, np.int16),
        nobody.astype(np.int32),
        nobody,
        orders.to[left],
        kinds[left],
        rows[left],
        np.where(reason < 0, REASONS.index("vehicles"), reason).astype(np.int8),
    ]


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

    @cached_property
    def log_share(self) -> np.ndarray:
        """float64[24], of its `start_hours`, which orders don't have"""
        return _log_shares(self.section["start_hours"])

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

    # ---- Gig: workers with a vehicle of their own, of one of the classes of the segment

    def hire(
        self,
        people: Candidates,
        at_home: np.ndarray,
        place: np.ndarray,
        stops: np.ndarray,
        number: float,
        stop_minutes: float,
    ) -> SimpleNamespace:
        """The workers of the class, in order of the place where they go and of who comes first there

        By worker: the position `at` of the `place` and its zone, whether the vehicle is `electric`, their `home`,
        `start` and `max_minutes`, and their `household` and `person`. See `_workers` for the others.
        """
        hours = self.section["max_hours"]
        longest = 60 * (max(hours) if isinstance(hours, dict) else hours)
        worker, at, electric = self._workers(people, at_home, place, stops, number, longest, stop_minutes)
        start, home = self._leave(people, worker, place[at], electric)
        return SimpleNamespace(
            at=at,
            place=place[at],
            electric=electric,
            home=home,
            start=start,
            max_minutes=self._max_minutes(people.ids[worker]),
            household=people.household[worker],
            person=people.person[worker],
        )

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
        place: np.ndarray,
        stops: np.ndarray,
        number: float,
        max_minutes: float,
        stop_minutes: float,
    ) -> tuple[np.ndarray, ...]:
        """The rows of the `people` who work, each with the position of a place and an electric vehicle or not, in order
        of place and of who comes first there

        The places, depots or the zones of senders, have a share of the `number` by their `stops`. Those of a place are
        the likeliest by a draw of each person and the time from home, so that more workers only add to those of before.
        One of them has a vehicle that may be at home and at the place in some hour of the start, and the time to get
        there and back with a stop in `max_minutes`.
        """
        roads, households = self.roads, people.households
        # Each class of several has draws of its own
        key = self.key if len(gig_classes(self.section)) == 1 else segment_key(f"{self.name}.{roads.name}")
        draw = _engine.uniforms(_engine.chooser_keys(self.seed, WORKERS, key, np.zeros(1, np.int64)))
        up_to = np.cumsum(number * stops / max(stops.sum(), 1.0))
        electric = self._electric_cars(households)
        starts = np.zeros(len(roads.time), np.uint8)
        starts[roads.period_of_hour[np.isfinite(self.log_share)]] = 1
        worker, works_at = _engine.hire(
            SimpleNamespace(
                household=people.household,
                draw=_engine.uniforms(_engine.chooser_keys(self.seed, WORKER, key, people.ids)),
                zone=households.zone,
                electric=electric.astype(np.uint8),
                at_home=at_home.view(np.uint8),
            ),
            SimpleNamespace(zone=place, wanted=np.diff(np.floor(up_to + draw), prepend=0).astype(np.int64)),
            roads,
            roads.free_flow,
            roads.longest,
            starts,
            self.section["workers"]["time"],
            stop_minutes,
            max_minutes,
            roads.range,
        )
        return worker, works_at, electric[people.household[worker]]

    def _electric_cars(self, households: Households) -> np.ndarray:
        """bool, whether the vehicle of each household is electric, if it has a worker"""
        share = self.section.get("electric", self.settings.classes[self.roads.name]["electric"])
        if isinstance(share, str):
            share = households.column(share, f"segments.{self.name}.electric")
        share = np.where(self.roads.all_day[0, households.zone], 1.0, share)
        return _engine.uniforms(_engine.chooser_keys(self.seed, CAR, self.key, households.ids)) < share

    def _max_minutes(self, ids: np.ndarray) -> np.ndarray:
        """float64, the most minutes of each worker from leaving home until being back, by `max_hours`, whose shares
        each draws from if it has them"""
        hours = self.section["max_hours"]
        if not isinstance(hours, dict):
            return np.full(len(ids), 60 * hours)
        up_to = np.cumsum([hours[of] for of in sorted(hours)])
        draw = _engine.uniforms(_engine.chooser_keys(self.seed, SHIFT, self.key, ids))
        return 60.0 * np.array(sorted(hours), np.float64)[np.searchsorted(up_to[:-1] / up_to[-1], draw, side="right")]

    # ---- On demand: orders from door to door, which gig workers bring

    def orders(self, first_hour: int, shut: np.ndarray, last: str) -> _Orders:
        """The orders of a day

        Those of the hours before `first_hour` come a day later. `shut`, (periods, Z), tells where no worker may go,
        and `last` is the last gig segment that works for them.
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
        call[hour < first_hour] += 60.0 * 24
        period = roads.period_of_hour[hour]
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
        order = np.argsort(call, kind="stable")
        return _Orders(
            self.s,
            last,
            call[order],
            origin[order],
            to[order],
            (kind[order], row[order]),
            (receivers[0][order], receivers[1][order]),
            section["pickup_minutes"],
            section["stop_minutes"],
            section["max_minutes"],
            reason[order],
            np.zeros(len(to), bool),
        )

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
        np.concatenate(
            [_or_all(work.demand, np.where(work.kind >= 0, work.segment[work.trips[0]], -1), work) for work in works]
        ),
        np.concatenate([_or_all(work.pickup, False, work) for work in works]),
        np.concatenate([_or_all(work.called, np.nan, work) for work in works]),
    )


def _or_all(values: np.ndarray | None, value, work: _Work) -> np.ndarray:
    """The values by trip, or `value` for all, or for each"""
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
    assert work.demand is not None and work.pickup is not None and work.called is not None
    vehicle, start, kind, pickup = work.vehicle[order], work.start[order], work.kind[by_trip], work.pickup[by_trip]
    called = work.called[by_trip]
    waited, door = np.full(len(tour), np.nan, np.float32), ~np.isnan(called)
    waited[door] = departure[door] + minutes[door] - called[door]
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
        demand=work.demand[by_trip].astype(np.int16),
        pickup=pickup,
        waited=waited,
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
