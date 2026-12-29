# distutils: language = c++
# cython: language_level=3, boundscheck=False, wraparound=False
"""The compiled kernels: keyed draws (rng.hpp) and tours (tours.hpp)."""

import numpy as np

from cython.parallel import prange
from libc.math cimport INFINITY, exp, isfinite
from libc.stdint cimport int8_t, int32_t, int64_t, uint8_t, uint64_t
from libcpp.vector cimport vector
from openmp cimport omp_get_num_procs, omp_set_num_threads

ctypedef const float* floats

cdef extern from "rng.hpp" namespace "simplefreight" nogil:
    uint64_t chooser_key(uint64_t seed, uint64_t step, uint64_t a, uint64_t b, uint64_t c)
    uint64_t alt_key(int64_t alt_id)
    double uniform(uint64_t chooser, uint64_t alt)
    double gumbel(uint64_t chooser, uint64_t alt)

cdef extern from "tours.hpp" namespace "simplefreight" nogil:
    cdef struct Trip:
        int32_t tour
        int32_t origin
        int32_t destination
        double departure

    cdef struct Sequential:
        int64_t n_zones
        const float* time
        const float* onward
        const float* homeward
        const double* size
        const uint8_t* charged
        const uint64_t* alt
        double go_on_constant
        double go_on_hours
        double stop_minutes
        double max_minutes
        int period
        const int8_t* period_of_hour

    cdef struct Vehicles:
        const uint64_t* key
        const int32_t* end
        const double* start
        int32_t* zone
        double* clock
        int32_t* stops
        uint8_t* paid
        uint8_t* active

    cdef struct Planned:
        int64_t n_zones
        const float* free_flow
        const double* size
        const uint64_t* alt
        const int64_t* zone_ids
        double time_coef
        double stop_minutes
        double max_minutes
        int32_t max_stops
        const double* log_share
        const int8_t* period_of_hour
        const float* const* time
        const uint8_t* closed
        uint64_t seed
        int64_t segment

    cdef cppclass DepotTours:
        vector[double] start
        vector[Trip] trips
        int64_t unserved

    void choose(int64_t n_zones, const double* weight, const uint64_t* alt, const uint64_t* keys, int64_t n,
                int32_t* zone)
    void fill_factors(int64_t n_zones, const float* time, float coef, float coef_end, float* onward, float* homeward)
    vector[Trip] c_advance "simplefreight::advance"(const Sequential& d, const Vehicles& v, int64_t n_vehicles)
    vector[DepotTours] c_plan "simplefreight::plan"(const Planned& d, const int64_t* stops)


def set_num_threads(int n):
    """Set the number of threads of the kernels; 0 = all cores"""
    omp_set_num_threads(n if n > 0 else omp_get_num_procs())


def chooser_keys(uint64_t seed, uint64_t step, int64_t segment, const int64_t[::1] zone_id, const int64_t[::1] number):
    """uint64[n] keys of vehicles for a step, from their segment, the id of their zone and their number in it"""
    cdef Py_ssize_t i, n = zone_id.shape[0]
    out = np.empty(n, np.uint64)
    cdef uint64_t[::1] key = out
    for i in prange(n, nogil=True):
        key[i] = chooser_key(seed, step, segment, zone_id[i], number[i])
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
            const float[:, ::1] onward, const float[:, ::1] homeward, const double[:, ::1] size,
            const uint8_t[::1] charged, const uint64_t[::1] alt, double go_on_constant, double go_on_hours,
            double stop_minutes, double max_minutes):
    """Move the vehicles of `state` on through a period; its trips as (tour, origin, destination, departure)"""
    cdef const uint64_t[::1] key = state.key
    cdef const int32_t[::1] end = state.end
    cdef const double[::1] start = state.start
    cdef int32_t[::1] zone = state.zone, stops = state.stops
    cdef double[::1] clock = state.clock
    cdef uint8_t[::1] paid = state.paid, active = state.active
    cdef Vehicles v = Vehicles(&key[0], &end[0], &start[0], &zone[0], &clock[0], &stops[0], &paid[0],
                               &active[0])
    cdef Sequential d = Sequential(time.shape[0], &time[0, 0], &onward[0, 0], &homeward[0, 0], &size[0, 0],
                                   &charged[0], &alt[0], go_on_constant, go_on_hours, stop_minutes, max_minutes, period,
                                   &period_of_hour[0])
    cdef vector[Trip] trips
    with nogil:
        trips = c_advance(d, v, key.shape[0])
    return _trips(trips)


def plan(const int64_t[::1] stops, const float[:, ::1] free_flow, const double[::1] size, const uint64_t[::1] alt,
         const int64_t[::1] zone_ids, double time_coef, double stop_minutes, double max_minutes, int32_t max_stops,
         const double[::1] log_share, const int8_t[::1] period_of_hour, times, const uint8_t[:, ::1] closed,
         uint64_t seed, int64_t segment):
    """Planned tours from every zone with `stops`: the depot and start of each tour, its trips and the stops unserved"""
    cdef vector[floats] by_period
    cdef const float[:, ::1] time
    for time in times:
        by_period.push_back(&time[0, 0])
    cdef Planned d = Planned(free_flow.shape[0], &free_flow[0, 0], &size[0], &alt[0], &zone_ids[0], time_coef,
                             stop_minutes, max_minutes, max_stops, &log_share[0], &period_of_hour[0], by_period.data(),
                             &closed[0, 0], seed, segment)
    cdef vector[DepotTours] found
    with nogil:
        found = c_plan(d, &stops[0])
    cdef vector[Trip] trips
    cdef vector[double] starts
    cdef vector[int32_t] depots
    cdef Trip trip
    cdef int64_t o, unserved = 0
    cdef size_t i
    cdef int32_t first
    for o in range(<int64_t> found.size()):
        first = <int32_t> starts.size()
        for i in range(found[o].start.size()):
            depots.push_back(<int32_t> o)
            starts.push_back(found[o].start[i])
        for i in range(found[o].trips.size()):
            trip = found[o].trips[i]
            trip.tour += first
            trips.push_back(trip)
        unserved += found[o].unserved
    return np.array(depots, np.int32), np.array(starts, np.float64), _trips(trips), unserved
