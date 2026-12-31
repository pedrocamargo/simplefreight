# distutils: language = c++
# cython: language_level=3, boundscheck=False, wraparound=False
"""The compiled kernels: keyed draws (rng.hpp), tours (tours.hpp), gig workers (workers.hpp, on_demand.hpp and gig.hpp)
and depots."""

import numpy as np

from cython.parallel import prange
from libc.math cimport INFINITY, exp, isfinite
from libc.stdint cimport int8_t, int32_t, int64_t, uint8_t, uint64_t
from libc.string cimport memcpy
from libcpp.vector cimport vector
from openmp cimport omp_get_num_procs, omp_set_num_threads

ctypedef const float* floats

VEHICLES = 2  # of Reason in tours.hpp

cdef extern from "rng.hpp" namespace "simplefreight" nogil:
    uint64_t chooser_key(uint64_t seed, uint64_t step, uint64_t a, uint64_t b, uint64_t c, uint64_t d)
    uint64_t alt_key(int64_t alt_id)
    double uniform(uint64_t chooser, uint64_t alt)
    double gumbel(uint64_t chooser, uint64_t alt)

cdef extern from "tours.hpp" namespace "simplefreight" nogil:
    cdef struct Trip:
        int32_t tour
        int32_t origin
        int32_t destination
        double departure

    cdef struct Roads:
        int64_t n_zones
        int64_t n_periods
        const float* const* time
        const float* const* distance
        const uint8_t* closed
        const int8_t* period_of_hour

    cdef struct Sequential:
        int64_t n_zones
        const float* time
        const float* distance
        const float* longest
        const float* onward
        const float* homeward
        const double* size
        const uint8_t* closed
        const uint8_t* charged
        const uint64_t* alt
        double go_on_constant
        double go_on_hours
        double stop_minutes
        double max_minutes
        double range
        int period
        const int8_t* period_of_hour

    cdef struct Vehicles:
        const uint64_t* key
        const int32_t* end
        const double* start
        const uint8_t* electric
        int32_t* zone
        double* clock
        double* km
        int32_t* stops
        uint8_t* paid
        uint8_t* active

    cdef struct Supply:
        int64_t n_zones
        int64_t n_classes
        int64_t n_firms
        const float* const* time
        const float* const* longest
        const double* range
        const uint8_t* open
        const int64_t* first
        const int32_t* spare
        const double* weight
        const int64_t* ids
        const uint64_t* firm_alt
        const uint64_t* zone_alt
        double vehicles_power
        double time_coef
        double max_minutes
        uint64_t seed
        int64_t segment

    cdef struct Planned:
        Roads roads
        const float* free_flow
        const float* longest
        const uint8_t* banned
        const int64_t* zone_ids
        double stop_minutes
        double max_minutes
        double range
        int32_t max_stops
        const double* log_share
        uint64_t seed
        int64_t segment

    cdef struct Owners:
        int64_t n
        const int32_t* zone
        const int64_t* id
        const int32_t* electric
        const uint8_t* others
        const int32_t* max_stops
        const double* stop_minutes
        const int64_t* first
        const int32_t* stops

    cdef struct Undone:
        int32_t of
        int32_t zone
        int8_t reason

    cdef cppclass Draft:
        double start
        vector[int32_t] stops

    cdef cppclass OwnerPlan:
        vector[Draft] tours
        vector[Undone] undone

    cdef struct Tours:
        int64_t n
        const int32_t* owner
        const double* start
        const double* stop_minutes
        const int64_t* first
        const int32_t* stops
        const uint8_t* electric

    cdef struct Fleet:
        const int32_t* zone
        const int64_t* first
        const uint8_t* electric
        const int32_t* most
        double range
        double max_minutes

    cdef cppclass Crewed:
        vector[int32_t] tour
        vector[int32_t] vehicle
        vector[double] start
        vector[Trip] trips
        vector[Undone] undone

    int32_t draw_member(int64_t n, const double* weight, const uint64_t* alt, uint64_t key)
    void choose(int64_t n_zones, const double* weight, const uint64_t* alt, const uint64_t* keys, int64_t n,
                int32_t* zone)
    void fill_factors(int64_t n_zones, const float* time, float coef, float coef_end, float* onward, float* homeward)
    vector[Trip] c_advance "simplefreight::advance"(const Sequential& d, const Vehicles& v, int64_t n_vehicles)
    void c_suppliers "simplefreight::suppliers"(const Supply& d, int64_t n, const int32_t* to, const uint64_t* key,
                                                int64_t* firm, int8_t* of_class, int8_t* reason)
    vector[OwnerPlan] c_plan "simplefreight::plan"(const Planned& d, const Owners& owners)
    vector[Crewed] c_crew "simplefreight::crew"(const Roads& roads, const Tours& tours, const Fleet& fleet)

cdef extern from "workers.hpp" namespace "simplefreight" nogil:
    cdef struct People:
        int64_t n
        const int64_t* household
        const double* draw
        int64_t n_households
        const int32_t* zone
        const uint8_t* electric
        uint8_t* at_home

    cdef struct Jobs:
        Roads roads
        const float* free_flow
        const float* longest
        const uint8_t* starts
        double time_coef
        double stop_minutes
        double max_minutes
        double range
        int64_t n_depots
        const int32_t* depot
        const int64_t* wanted

    cdef struct Hired:
        vector[int64_t] person
        vector[int64_t] depot

    Hired c_hire "simplefreight::hire"(const Jobs& j, const People& p)

cdef extern from "on_demand.hpp" namespace "simplefreight" nogil:
    cdef struct Kind:
        Roads roads
        const float* free_flow
        const float* longest
        double range

    cdef struct Workers:
        const Kind* kinds
        int64_t n_kinds
        int64_t n
        const int32_t* kind
        const int32_t* home
        const int32_t* place
        const uint8_t* electric
        const double* start
        const double* max_minutes

    cdef struct Orders:
        int64_t n
        # From is a word of Python
        const int32_t* origin "from"
        const int32_t* to
        const double* call
        const double* pickup_minutes
        const double* stop_minutes
        const double* max_minutes

    cdef struct Assigned:
        vector[int32_t] worker
        vector[int32_t] order
        vector[double] arrive
        vector[uint8_t] done

    Assigned c_dispatch "simplefreight::dispatch"(const Workers& workers, const Orders& orders)

    void origins(const Roads& r, const double* size, double coef, double longest, const uint64_t* alt, int64_t n,
                 const int8_t* period, const int32_t* to, const uint64_t* key, int32_t* zone)

cdef extern from "gig.hpp" namespace "simplefreight" nogil:
    cdef struct Gig:
        Workers workers
        Orders orders
        const int64_t* first
        const int32_t* order
        const double* arrive
        bint stay
        int32_t max_stops
        double stop_minutes
        int64_t n_depots
        const int32_t* depot
        const int64_t* starts
        const int64_t* cells
        const int32_t* zone
        const uint8_t* only
        int32_t* left

    cdef struct Days:
        vector[Trip] trips
        vector[int32_t] order
        vector[uint8_t] what
        vector[int32_t] loaded

    Days c_gig "simplefreight::gig"(const Gig& g)

cdef extern from "depots.hpp" namespace "simplefreight" nogil:
    vector[int32_t] c_locate "simplefreight::locate"(int64_t n_zones, const float* time, const double* parcels,
                                                     const int32_t* sites, int64_t n_sites, vector[int32_t] chosen,
                                                     int64_t number)


def set_num_threads(int n):
    """Set the number of threads of the kernels; 0 = all cores"""
    omp_set_num_threads(n if n > 0 else omp_get_num_procs())


def chooser_keys(uint64_t seed, uint64_t step, int64_t group, const int64_t[::1] a, const int64_t[::1] b=None,
                 const int64_t[::1] c=None):
    """uint64[n] keys of the choosers of a step, from their group and up to three numbers that tell them apart, such as
    the id of the firm of a vehicle and its number in it"""
    cdef Py_ssize_t i, n = a.shape[0]
    cdef bint with_b = b is not None, with_c = c is not None
    out = np.empty(n, np.uint64)
    cdef uint64_t[::1] key = out
    for i in prange(n, nogil=True):
        key[i] = chooser_key(seed, step, group, a[i], b[i] if with_b else 0, c[i] if with_c else 0)
    return out


def alt_keys(const int64_t[::1] ids):
    """uint64[m] keys of alternatives from their ids"""
    out = np.empty(ids.shape[0], np.uint64)
    cdef uint64_t[::1] key = out
    cdef Py_ssize_t j
    for j in range(ids.shape[0]):
        key[j] = alt_key(ids[j])
    return out


def uniforms(const uint64_t[::1] keys, int64_t alternative=0):
    """float64[n] draws on (0, 1), one per key; `alternative` tells the draws of the same keys apart"""
    out = np.empty(keys.shape[0])
    cdef double[::1] value = out
    cdef uint64_t alt = alt_key(alternative)
    cdef Py_ssize_t i
    for i in prange(keys.shape[0], nogil=True):
        value[i] = uniform(keys[i], alt)
    return out


def choose_hours(const uint64_t[::1] keys, const double[::1] log_share):
    """int32[n] hour of each key by the shares of the 24 hours, whose logs are `log_share`"""
    out = np.empty(keys.shape[0], np.int32)
    cdef int32_t[::1] hour = out
    cdef Py_ssize_t i
    for i in prange(keys.shape[0], nogil=True):
        hour[i] = _best_hour(keys[i], &log_share[0])
    return out


cdef int32_t _best_hour(uint64_t key, const double* log_share) noexcept nogil:
    cdef int32_t h, arg = 0
    cdef double value, best = -INFINITY
    for h in range(24):
        if isfinite(log_share[h]):
            value = log_share[h] + gumbel(key, alt_key(h))
            if value > best:
                best = value
                arg = h
    return arg


def choose_zones(const uint64_t[::1] keys, const int64_t[::1] offsets, const float[:, ::1] time, double coef,
                 const double[::1] size, const uint64_t[::1] alt):
    """int32[n] zone of each key by size * exp(coef * time from its origin), -1 without any

    The keys of origin o are `offsets[o]:offsets[o + 1]`.
    """
    cdef int64_t o, n_zones = time.shape[0]
    out = np.empty(keys.shape[0], np.int32)
    cdef int32_t[::1] zone = out
    for o in prange(n_zones, nogil=True, schedule="dynamic"):
        _zones_from(o, n_zones, keys, offsets, time, coef, size, alt, zone)
    return out


cdef void _zones_from(int64_t o, int64_t n_zones, const uint64_t[::1] keys, const int64_t[::1] offsets,
                      const float[:, ::1] time, double coef, const double[::1] size, const uint64_t[::1] alt,
                      int32_t[::1] zone) noexcept nogil:
    cdef int64_t j
    cdef vector[double] weight
    if offsets[o] == offsets[o + 1]:
        return
    weight.resize(n_zones)
    for j in range(n_zones):
        weight[j] = size[j] * exp(coef * time[o, j]) if isfinite(time[o, j]) else 0.0
    choose(n_zones, weight.data(), &alt[0], &keys[offsets[o]], offsets[o + 1] - offsets[o], &zone[offsets[o]])


def choose_members(const uint64_t[::1] keys, const int32_t[::1] zone, const int64_t[::1] first,
                   const double[::1] weight, const uint64_t[::1] alt):
    """int64[n] the row of a list that each key draws by weight, among those of its zone, -1 without any

    The rows of zone z are `first[z]:first[z + 1]`.
    """
    cdef Py_ssize_t i, n = keys.shape[0]
    out = np.empty(n, np.int64)
    cdef int64_t[::1] row = out
    if weight.shape[0] == 0:
        out[:] = -1
        return out
    for i in prange(n, nogil=True, schedule="dynamic", chunksize=256):
        row[i] = _member(&weight[0], &alt[0], first[zone[i]], first[zone[i] + 1], keys[i])
    return out


cdef int64_t _member(const double* weight, const uint64_t* alt, int64_t start, int64_t end,
                     uint64_t key) noexcept nogil:
    cdef int32_t member = draw_member(end - start, weight + start, alt + start, key)
    return start + member if member >= 0 else -1


def factors(const float[:, ::1] time, float coef, float coef_end, float[:, ::1] onward, float[:, ::1] homeward):
    """Write exp(coef * time) to `onward` and the transpose of exp(coef_end * time) to `homeward`, 0 without a path"""
    with nogil:
        fill_factors(time.shape[0], &time[0, 0], coef, coef_end, &onward[0, 0], &homeward[0, 0])


cdef _trips(const vector[Trip]& trips):
    cdef Py_ssize_t i, n = trips.size()
    arrays = np.empty(n, np.int32), np.empty(n, np.int32), np.empty(n, np.int32), np.empty(n)
    cdef int32_t[::1] tour = arrays[0], origin = arrays[1], destination = arrays[2]
    cdef double[::1] departure = arrays[3]
    for i in range(n):
        tour[i] = trips[i].tour
        origin[i] = trips[i].origin
        destination[i] = trips[i].destination
        departure[i] = trips[i].departure
    return arrays


def advance(state, int period, const int8_t[::1] period_of_hour, const float[:, ::1] time,
            const float[:, ::1] distance, const float[:, ::1] longest, const float[:, ::1] onward,
            const float[:, ::1] homeward, const double[:, :, ::1] size, const uint8_t[:, ::1] closed,
            const uint8_t[:, ::1] charged, const uint64_t[::1] alt, double go_on_constant, double go_on_hours,
            double stop_minutes, double max_minutes, double range_km):
    """Move the vehicles of `state` on through a period; its trips as (tour, origin, destination, departure)"""
    cdef const uint64_t[::1] key = state.key
    cdef const int32_t[::1] end = state.end
    cdef const double[::1] start = state.start
    cdef int32_t[::1] zone = state.zone, stops = state.stops
    cdef double[::1] clock = state.clock, km = state.km
    cdef const uint8_t[::1] electric = state.electric
    cdef uint8_t[::1] paid = state.paid, active = state.active
    cdef Vehicles v = Vehicles(&key[0], &end[0], &start[0], &electric[0], &zone[0], &clock[0], &km[0], &stops[0],
                               &paid[0], &active[0])
    cdef Sequential d = Sequential(time.shape[0], &time[0, 0], &distance[0, 0], &longest[0, 0], &onward[0, 0],
                                   &homeward[0, 0], &size[0, 0, 0], &closed[0, 0], &charged[0, 0], &alt[0],
                                   go_on_constant, go_on_hours, stop_minutes, max_minutes, range_km, period,
                                   &period_of_hour[0])
    cdef vector[Trip] trips
    with nogil:
        trips = c_advance(d, v, key.shape[0])
    return _trips(trips)


cdef Roads _roads(roads, vector[floats]& time, vector[floats]& distance):
    """Those of the `time` and `distance` of `roads`, by period, that the two vectors keep the pointers of"""
    cdef const uint8_t[:, :, ::1] closed = roads.closed
    cdef const int8_t[::1] period_of_hour = roads.period_of_hour
    time, distance = _pointers(roads.time), _pointers(roads.distance)
    return Roads(closed.shape[2], closed.shape[1], time.data(), distance.data(), &closed[0, 0, 0], &period_of_hour[0])


def suppliers(firms, roads, const int32_t[::1] to, const uint64_t[::1] key, const uint8_t[::1] may_stop,
              const uint64_t[::1] zone_alt, double vehicles_power, double time_coef, double max_minutes, uint64_t seed,
              int64_t segment):
    """The row of the firm that brings each delivery, -1 for none, the class of the vehicle and, for none, the reason

    `firms` has the `first` of each zone and, by firm, the `id`, `weight` and `spare` vehicles, by class and fuel.
    `roads` has the `free_flow` times, `longest` km and `range` of each class. Deliveries are in order of zone, `to`.
    """
    cdef const int64_t[::1] first = firms.first, ids = firms.id
    cdef const double[::1] weight = firms.weight, reach = roads.range
    cdef const int32_t[:, ::1] spare = firms.spare
    cdef const uint64_t[::1] firm_alt = alt_keys(firms.id)
    cdef vector[floats] time = _pointers(roads.free_flow), longest = _pointers(roads.longest)
    cdef int64_t n = to.shape[0]
    firm, of_class, reason = np.empty(n, np.int64), np.full(n, -1, np.int8), np.zeros(n, np.int8)
    if n == 0 or ids.shape[0] == 0:
        firm[:], reason[:] = -1, VEHICLES
        return firm, of_class, reason
    cdef int64_t[::1] to_firm = firm
    cdef int8_t[::1] to_class = of_class, why = reason
    cdef Supply d = Supply(may_stop.shape[0], reach.shape[0], ids.shape[0], time.data(), longest.data(), &reach[0],
                           &may_stop[0], &first[0], &spare[0, 0], &weight[0], &ids[0], &firm_alt[0], &zone_alt[0],
                           vehicles_power, time_coef, max_minutes, seed, segment)
    with nogil:
        c_suppliers(d, n, &to[0], &key[0], &to_firm[0], &to_class[0], &why[0])
    return firm, of_class, reason


def plan(owners, roads, const float[:, ::1] free_flow, const float[:, ::1] longest, const uint8_t[::1] banned,
         const int64_t[::1] zone_ids, double stop_minutes, double max_minutes, double range_km,
         const double[::1] log_share, uint64_t seed, int64_t segment):
    """Planned tours, before they have a vehicle

    `owners` has their `zone`, `id`, number of `electric` vehicles, whether they have `others`, `max_stops` of a tour
    and `stop_minutes`, and the `first` of their `stops`, the zones of these in order. `longest` is None without a
    range. Returns, by tour, the owner, start and first stop, with the number of stops at the end; the zones of the
    stops; and the owner, zone and reason of those not made.
    """
    cdef const int32_t[::1] zone = owners.zone, most = owners.max_stops, electric = owners.electric
    cdef const uint8_t[::1] others = owners.others
    cdef const double[::1] at_stop = owners.stop_minutes
    cdef const int64_t[::1] ids = owners.id, starts = owners.first
    cdef const int32_t[::1] stops = owners.stops
    cdef Owners who = Owners(zone.shape[0], &zone[0], &ids[0], &electric[0], &others[0], &most[0], &at_stop[0],
                             &starts[0], &stops[0])
    cdef vector[floats] time, distance
    cdef Planned d = Planned(_roads(roads, time, distance), &free_flow[0, 0], NULL, &banned[0], &zone_ids[0],
                             stop_minutes, max_minutes, range_km, 0, &log_share[0], seed, segment)
    if longest is not None:
        d.longest = &longest[0, 0]
    cdef vector[OwnerPlan] found
    cdef vector[Undone] undone
    cdef vector[double] start
    cdef vector[int32_t] owner, stop_zones
    cdef vector[int64_t] first
    cdef size_t o, i
    with nogil:
        found = c_plan(d, who)
        for o in range(found.size()):
            for i in range(found[o].tours.size()):
                owner.push_back(<int32_t> o)
                start.push_back(found[o].tours[i].start)
                first.push_back(stop_zones.size())
                stop_zones.insert(stop_zones.end(), found[o].tours[i].stops.begin(), found[o].tours[i].stops.end())
            undone.insert(undone.end(), found[o].undone.begin(), found[o].undone.end())
        first.push_back(stop_zones.size())
    return (
        _array(owner.data(), owner.size(), np.int32),
        _array(start.data(), start.size(), np.float64),
        _array(first.data(), first.size(), np.int64),
        _array(stop_zones.data(), stop_zones.size(), np.int32),
        _undone(undone),
    )


def crew(tours, fleet, roads, double range_km, double max_minutes):
    """The vehicles of planned tours, each given to one after the other

    `tours` has, by tour, in order of owner, the `owner`, `start`, `stop_minutes` and the `first` of its stops, and by
    stop the zone, `stops`, and whether only `electric` vehicles may make it. `fleet` has the `zone` of the owners, the
    `first` vehicle of each, None for as many as their tours take, which are then `electric`, and the `most` that go
    out, None for depots.
    Returns the tour, vehicle, from 0 for each owner, and start of each one made, their trips, and the tour, zone and
    reason of the stops not made. A tour may come back in parts.
    """
    cdef const int32_t[::1] owner = tours.owner, stops = tours.stops, zone = fleet.zone
    cdef const double[::1] start = tours.start, at_stop = tours.stop_minutes
    cdef const uint8_t[::1] only = tours.electric, electric = fleet.electric
    cdef const int64_t[::1] first = tours.first, vehicles = fleet.first
    cdef vector[floats] time, distance
    cdef Roads r = _roads(roads, time, distance)
    cdef Tours t = Tours(owner.shape[0], &owner[0], &start[0], &at_stop[0], &first[0], &stops[0], &only[0])
    cdef const int32_t[::1] most = fleet.most
    cdef Fleet f = Fleet(&zone[0], NULL, NULL, NULL, range_km, max_minutes)
    if vehicles is not None:
        f.first = &vehicles[0]
        f.electric = &electric[0] if electric.shape[0] else NULL
    if most is not None:
        f.most = &most[0]
    cdef vector[Crewed] found
    cdef Crewed whole
    cdef Trip trip
    cdef size_t o, i
    cdef int32_t before
    with nogil:
        found = c_crew(r, t, f)
        for o in range(found.size()):
            before = <int32_t> whole.start.size()
            whole.tour.insert(whole.tour.end(), found[o].tour.begin(), found[o].tour.end())
            whole.vehicle.insert(whole.vehicle.end(), found[o].vehicle.begin(), found[o].vehicle.end())
            whole.start.insert(whole.start.end(), found[o].start.begin(), found[o].start.end())
            for i in range(found[o].trips.size()):
                trip = found[o].trips[i]
                trip.tour += before
                whole.trips.push_back(trip)
            whole.undone.insert(whole.undone.end(), found[o].undone.begin(), found[o].undone.end())
    return (
        _array(whole.tour.data(), whole.tour.size(), np.int32),
        _array(whole.vehicle.data(), whole.vehicle.size(), np.int32),
        _array(whole.start.data(), whole.start.size(), np.float64),
        _trips(whole.trips),
        _undone(whole.undone),
    )


def hire(people, depots, roads, const float[:, ::1] free_flow, const float[:, ::1] longest,
         const uint8_t[::1] starts, double time_coef, double stop_minutes, double max_minutes, double range_km):
    """The rows of the people who work and, for each, the row of the depot, in order of depot and of who comes first

    `people` has the `household` and `draw` of each and, by household, the `zone`, whether its vehicle is `electric`,
    and whether it is `at_home`, which is false once one of them works. `depots` has the `zone` of each and the workers
    `wanted`. `starts` tells in which periods they may start.
    """
    cdef const int64_t[::1] household = people.household, wanted = depots.wanted
    cdef const double[::1] draw = people.draw
    cdef const int32_t[::1] zone = people.zone, depot = depots.zone
    cdef const uint8_t[::1] electric = people.electric
    cdef uint8_t[::1] at_home = people.at_home
    cdef vector[floats] time, distance
    cdef Hired found
    if household.shape[0] and depot.shape[0]:
        found = c_hire(
            Jobs(_roads(roads, time, distance), &free_flow[0, 0], &longest[0, 0], &starts[0], time_coef, stop_minutes,
                 max_minutes, range_km, depot.shape[0], &depot[0], &wanted[0]),
            People(household.shape[0], &household[0], &draw[0], zone.shape[0], &zone[0], &electric[0], &at_home[0]),
        )
    return (
        _array(found.person.data(), found.person.size(), np.int64),
        _array(found.depot.data(), found.depot.size(), np.int64),
    )


def pickups(roads, const double[:, ::1] size, double time_coef, double max_minutes, const uint64_t[::1] alt,
            const int8_t[::1] period, const int32_t[::1] to, const uint64_t[::1] key):
    """int32[n] zone where each order is picked up, by `size` in its period and the time from there, -1 without any

    It takes at most `max_minutes` from there. Orders are sorted by `period` and zone, `to`.
    """
    out = np.empty(key.shape[0], np.int32)
    cdef int32_t[::1] zone = out
    cdef vector[floats] time, distance
    cdef Roads r = _roads(roads, time, distance)
    if key.shape[0]:
        with nogil:
            origins(r, &size[0, 0], time_coef, max_minutes, &alt[0], key.shape[0], &period[0], &to[0], &key[0],
                    &zone[0])
    return out


cdef Workers _workers(workers, kinds, vector[floats]& matrices, vector[Kind]& found):
    """The workers, and in `found` their kinds of vehicle, from the `time`, `distance`, `closed` and `period_of_hour`
    of each, as those of `_roads`, its `free_flow` and `longest` times and km, and its `range`"""
    cdef const uint8_t[:, :, ::1] closed
    cdef const int8_t[::1] period_of_hour
    cdef const float[:, ::1] free_flow, longest
    cdef const int32_t[::1] kind = workers.kind, home = workers.home, place = workers.place
    cdef const uint8_t[::1] electric = workers.electric
    cdef const double[::1] start = workers.start, max_minutes = workers.max_minutes
    cdef size_t at = 0, periods
    for of in kinds:
        for matrix in _pointers([*of.time, *of.distance]):
            matrices.push_back(matrix)
    for of in kinds:
        closed, period_of_hour = of.closed, of.period_of_hour
        free_flow, longest, periods = of.free_flow, of.longest, len(of.time)
        found.push_back(Kind(
            Roads(closed.shape[2], periods, &matrices[at], &matrices[at + periods], &closed[0, 0, 0],
                  &period_of_hour[0]),
            &free_flow[0, 0], &longest[0, 0], of.range,
        ))
        at += 2 * periods
    return Workers(found.data(), found.size(), home.shape[0], &kind[0], &home[0], &place[0], &electric[0], &start[0],
                   &max_minutes[0])


cdef Orders _orders(orders):
    cdef const int32_t[::1] origin = orders.origin, to = orders.to
    cdef const double[::1] call = orders.call, pickup = orders.pickup_minutes, stop = orders.stop_minutes
    cdef const double[::1] longest = orders.max_minutes
    return Orders(to.shape[0], &origin[0], &to[0], &call[0], &pickup[0], &stop[0], &longest[0])


def dispatch(workers, orders, kinds):
    """The worker, order and arrival at the pick-up of each order that one takes, in the order in which they are given
    out, and whether each order is taken

    `workers` has, by worker, the position of its `kind` of vehicle, the zone of its `home` and the `place` that it goes
    to first, whether it is `electric`, when it leaves home, `start`, and the `max_minutes` until it is back. `orders`
    has the zone `origin` of each, the zone `to`, when it asks for a worker, `call`, in this order, its
    `pickup_minutes` and `stop_minutes`, and the `max_minutes` from the call to the door. See `_workers` for `kinds`.
    """
    cdef vector[floats] matrices
    cdef vector[Kind] found
    cdef Workers who = _workers(workers, kinds, matrices, found)
    cdef Orders what = _orders(orders)
    cdef Assigned out
    with nogil:
        out = c_dispatch(who, what)
    return (
        _array(out.worker.data(), out.worker.size(), np.int32),
        _array(out.order.data(), out.order.size(), np.int32),
        _array(out.arrive.data(), out.arrive.size(), np.float64),
        _array(out.done.data(), out.done.size(), bool),
    )


def gig(workers, orders, taken, depots, kinds, bint stay, int max_stops, double stop_minutes):
    """The days of gig workers: the orders that they took, and in between parcels of depots, taken in turn

    Returns the trips as (tour, origin, destination, departure), by worker, whose row is the tour; for each the order,
    -1 for none, and what it is for, 0 nobody, 1 a parcel, 2 the pick-up of the order and 3 its door; and by worker the
    depot that gave it parcels, -1 for none. See `dispatch` for `workers`, `orders` and `kinds`. `taken` has the
    `first` order of each worker and, by order taken, the `order` and when the worker would `arrive` at its pick-up.
    `depots` has the zone of each, `depot`, the first of its workers, `starts`, who are those in order of depot who
    start there, and of its `cells` and, by cell, a zone with stops, `zone`, whether `only` workers may go there, and
    the stops `left`, which lose those taken. With `stay`, workers stay until the end of their hours.
    """
    cdef const int64_t[::1] first = taken.first, starts = depots.starts, cells = depots.cells
    cdef const int32_t[::1] order = taken.order, depot = depots.depot, zone = depots.zone
    cdef const double[::1] arrive = taken.arrive
    cdef const uint8_t[::1] only = depots.only
    cdef int32_t[::1] left = depots.left
    cdef vector[floats] matrices
    cdef vector[Kind] found
    cdef Workers who = _workers(workers, kinds, matrices, found)
    cdef Gig g = Gig(who, _orders(orders), &first[0], &order[0], &arrive[0], stay, max_stops, stop_minutes,
                     depot.shape[0], &depot[0], &starts[0], &cells[0], &zone[0], &only[0], &left[0])
    cdef Days out
    with nogil:
        out = c_gig(g)
    return (
        _trips(out.trips),
        _array(out.order.data(), out.order.size(), np.int32),
        _array(out.what.data(), out.what.size(), np.uint8),
        _array(out.loaded.data(), out.loaded.size(), np.int32),
    )


cdef _undone(const vector[Undone]& stops):
    cdef Py_ssize_t i, n = stops.size()
    arrays = np.empty(n, np.int32), np.empty(n, np.int32), np.empty(n, np.int8)
    cdef int32_t[::1] of = arrays[0], zone = arrays[1]
    cdef int8_t[::1] reason = arrays[2]
    for i in range(n):
        of[i], zone[i], reason[i] = stops[i].of, stops[i].zone, stops[i].reason
    return arrays


cdef vector[floats] _pointers(matrices) except *:
    cdef vector[floats] found
    cdef const float[:, ::1] matrix
    for matrix in matrices:
        found.push_back(&matrix[0, 0])
    return found


cdef _array(const void* values, size_t n, kind):
    out = np.empty(n, kind)
    cdef uint8_t[::1] into = out.view(np.uint8)
    if n:
        memcpy(&into[0], values, into.shape[0])
    return out


def locate(const float[:, ::1] time, const double[::1] parcels, const int32_t[::1] sites, known, int64_t number):
    """int32 zones of the depots: the `known` ones and `number` more, among `sites`"""
    cdef vector[int32_t] chosen = known
    with nogil:
        chosen = c_locate(time.shape[0], &time[0, 0], &parcels[0], &sites[0], sites.shape[0], chosen, number)
    return np.array(chosen, np.int32)
