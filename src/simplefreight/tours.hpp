// The tours of commercial vehicles: sequential ones, that choose a stop at a time, and planned ones, whose stops are
// known beforehand, and the firms that supply these. Times are in minutes, and clocks count them from the midnight that starts the simulated day.
#pragma once

#include <omp.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <functional>
#include <limits>
#include <unordered_map>
#include <utility>
#include <vector>

#include "rng.hpp"

namespace simplefreight {

// Step ids of the keyed draws. Never renumber: a changed id changes every draw that uses it. Those of the Python side
// are in _simulation.py, from 1
constexpr uint64_t GO_ON = 101;
constexpr uint64_t NEXT_STOP = 102;
constexpr uint64_t PLANNED_START = 104;
constexpr uint64_t CLIENTS = 105;
constexpr uint64_t SUPPLIER = 106;
// Stops near each other among which a firm with fewer has its own, as in the tests against surveys and counts
constexpr int64_t NEAR_CLIENTS = 10;

// Zones that each stop of a planned tour is tested for a join with: the nearest ones of the same owner
constexpr size_t NEIGHBOURS = 50;

constexpr double DAY = 24 * 60.0;

// Why a stop is not made; _simulation.py has their names in this order
enum Reason : int8_t { BANNED, RANGE, VEHICLES, FAR };

struct Trip {
    int32_t tour;
    int32_t origin;
    int32_t destination;
    double departure;
};

inline int hour_of(double clock) { return static_cast<int>(static_cast<int64_t>(clock / 60.0) % 24); }

// What the vehicles of a class drive on, and where they may stop. A trip takes the times and rules of the period that it
// starts in
struct Roads {
    int64_t n_zones, n_periods;
    const float* const* time;      // by period, [zones, zones]
    const float* const* distance;  // by period, [zones, zones]
    const uint8_t* closed;         // [2, periods, zones], to combustion vehicles and to electric ones
    const int8_t* period_of_hour;  // [24]

    int period(double clock) const { return period_of_hour[hour_of(clock)]; }
    bool shut(bool electric, int p, int64_t zone) const {
        return closed[(electric * n_periods + p) * n_zones + zone];
    }
};

// argmax over zones, or members of a list, of ln weight(j) + gumbel_j; -1 when every weight is 0. It is the argmin of -ln(u_j) / weight(j),
// and as 1 - u <= -ln(u), most zones are ruled out without a log
template <class Weight>
inline int32_t draw_zone(int64_t n_zones, const uint64_t* alt, uint64_t chooser, Weight weight) {
    double best = std::numeric_limits<double>::infinity();
    int32_t arg = -1;
    for (int64_t j = 0; j < n_zones; ++j) {
        const double w = weight(j);
        const double u = uniform(chooser, alt[j]);
        if (1.0 - u < w * best) {  // never for w = 0, as 0 * inf is nan
            const double ratio = -std::log(u) / w;
            if (ratio < best) {
                best = ratio;
                arg = static_cast<int32_t>(j);
            }
        }
    }
    return arg;
}

inline int32_t draw_member(int64_t n, const double* weight, const uint64_t* alt, uint64_t key) {
    return draw_zone(n, alt, key, [=](int64_t j) { return weight[j]; });
}

// onward[o, j] = exp(coef * time[o, j]) and homeward[e, j] = exp(coef_end * time[j, e]), 0 where there is no path
inline void fill_factors(int64_t n_zones, const float* time, float coef, float coef_end, float* onward,
                         float* homeward) {
    constexpr int64_t B = 64;
#pragma omp parallel for schedule(static)
    for (int64_t first = 0; first < n_zones; first += B) {
        const int64_t last = std::min(first + B, n_zones);
        for (int64_t i = first; i < last; ++i)
            for (int64_t j = 0; j < n_zones; ++j) {
                const float t = time[i * n_zones + j];
                onward[i * n_zones + j] = std::isfinite(t) ? std::exp(coef * t) : 0.0f;
            }
        for (int64_t block = 0; block < n_zones; block += B)
            for (int64_t j = block; j < std::min(block + B, n_zones); ++j)
                for (int64_t e = first; e < last; ++e) {
                    const float t = time[j * n_zones + e];
                    homeward[e * n_zones + j] = std::isfinite(t) ? std::exp(coef_end * t) : 0.0f;
                }
    }
}

// ---- Sequential tours

// A segment in a period
struct Sequential {
    int64_t n_zones;
    const float* time;       // [zones, zones]
    const float* distance;   // [zones, zones]
    const float* longest;    // [zones, zones], the km in the period in which they are most
    const float* onward;     // of fill_factors
    const float* homeward;   // of fill_factors
    const double* size;      // [2, 2, zones], for combustion vehicles and electric ones, before and after paying the
                             // daily charge: 0 where closed to them
    const uint8_t* closed;   // [2, zones], to combustion vehicles and to electric ones
    const uint8_t* charged;  // [2, zones]: whether a stop of these pays the daily charge
    const uint64_t* alt;     // [zones]
    double go_on_constant;
    double go_on_hours;  // per hour since the start
    double stop_minutes;
    double max_minutes;
    double range;  // km a day of electric vehicles
    int period;
    const int8_t* period_of_hour;  // [24]
};

// The state of the vehicles, changed in place
struct Vehicles {
    const uint64_t* key;
    const int32_t* end;
    const double* start;
    const uint8_t* electric;
    int32_t* zone;
    double* clock;
    double* km;
    int32_t* stops;
    uint8_t* paid;  // whether they have paid the daily charge
    uint8_t* active;  // 0 once the day is over, and 2 for those that wait to go back
};

// Move n vehicles on until they finish or their clocks leave the period. A trip's period is the one that it starts in,
// whose times and bans it takes
inline std::vector<Trip> advance(const Sequential& d, const Vehicles& v, int64_t n_vehicles) {
    constexpr int64_t BLOCK = 256;
    const int64_t n_blocks = (n_vehicles + BLOCK - 1) / BLOCK, Z = d.n_zones;
    std::vector<std::vector<Trip>> found(n_blocks);
#pragma omp parallel for schedule(dynamic)
    for (int64_t b = 0; b < n_blocks; ++b) {
        for (int64_t i = b * BLOCK; i < std::min(n_vehicles, (b + 1) * BLOCK); ++i) {
            while (v.active[i] && d.period_of_hour[hour_of(v.clock[i])] == d.period) {
                const int32_t here = v.zone[i], n = v.stops[i];
                bool go = n == 0;
                if (!go && v.active[i] == 1) {
                    const double worked = v.clock[i] - v.start[i];
                    const double utility = d.go_on_constant + d.go_on_hours * worked / 60.0;
                    go = worked < d.max_minutes &&
                         uniform(chooser_key(v.key[i], GO_ON, n), 0) < 1.0 / (1.0 + std::exp(-utility));
                }
                int32_t next = -1;
                if (go) {
                    const double* size = d.size + (2 * v.electric[i] + v.paid[i]) * Z;
                    const float *onward = d.onward + here * Z, *homeward = d.homeward + v.end[i] * Z;
                    const auto weight = [=](int64_t j) { return size[j] * onward[j] * homeward[j]; };
                    const auto reaches = [&](int64_t j) {  // and the way to where the day ends
                        return v.km[i] + d.longest[here * Z + j] + d.longest[j * Z + v.end[i]] <= d.range;
                    };
                    const uint64_t key = chooser_key(v.key[i], NEXT_STOP, n);
                    next = draw_zone(Z, d.alt, key, weight);
                    if (next >= 0 && v.electric[i] && !reaches(next))
                        next = draw_zone(Z, d.alt, key, [&](int64_t j) { return reaches(j) ? weight(j) : 0.0; });
                }
                if (next < 0) {  // finished, or nowhere to go, and then it stays where it is
                    if (n > 0 && d.closed[v.electric[i] * Z + v.end[i]]) {
                        v.active[i] = 2;
                        v.clock[i] = 60.0 * (std::floor(v.clock[i] / 60.0) + 1.0);
                        continue;
                    }
                    if (n > 0)
                        found[b].push_back({static_cast<int32_t>(i), here, v.end[i], v.clock[i]});
                    v.active[i] = 0;
                    break;
                }
                found[b].push_back({static_cast<int32_t>(i), here, next, v.clock[i]});
                v.paid[i] |= d.charged[v.electric[i] * Z + next];
                v.clock[i] += d.time[here * Z + next] + d.stop_minutes;
                v.km[i] += d.distance[here * Z + next];
                v.zone[i] = next;
                ++v.stops[i];
            }
        }
    }
    std::vector<Trip> trips;
    for (const auto& block : found) trips.insert(trips.end(), block.begin(), block.end());
    return trips;
}

// ---- The suppliers of deliveries

// The firms that may supply a segment of goods. In a mask, bits 2 c and 2 c + 1 stand for the combustion vehicles and
// the electric ones of its class c
struct Supply {
    int64_t n_zones, n_classes, n_firms;
    const float* const* time;     // by class, [zones, zones], without congestion
    const float* const* longest;  // by class, [zones, zones], the km in the period in which they are most
    const double* range;          // by class, km a day of electric vehicles
    const uint8_t* open;          // [zones], the mask of the vehicles that may stop there at some hour
    const int64_t* first;         // [zones + 1], of the firms of each zone
    const int32_t* spare;         // [2 classes, firms], their vehicles with time left, by bit
    const double* weight;         // [firms], that of each if it had one vehicle
    const int64_t* ids;           // [firms]
    const uint64_t* firm_alt;     // [firms]
    const uint64_t* zone_alt;     // [zones]
    double vehicles_power;
    double time_coef;
    double max_minutes;  // of the way to a stop and back
    uint64_t seed;
    int64_t segment;
};

// The firm that brings each delivery, -1 for none, and the class of the vehicle. `to` has their zones, in order, and
// `key` those of their draws. A delivery draws the zone of its supplier and then the firm, by the vehicles that may
// make a tour to it. The firms of a zone then share out those that came to them, so that each has clients near each
// other: in an order of chance, each takes as many as chose it, those nearest to one of them, or some of the nearest
// NEAR_CLIENTS. Only deliveries that the same vehicles may make change hands
inline void suppliers(const Supply& d, int64_t n, const int32_t* to, const uint64_t* key, int64_t* firm,
                      int8_t* of_class, int8_t* reason) {
    using Mask = uint32_t;
    const int64_t Z = d.n_zones, bits = 2 * d.n_classes, all = (int64_t{1} << bits) - 1;
    const double none = std::numeric_limits<double>::infinity();
    std::vector<double> power(1);  // of a number of vehicles
    for (int64_t f = 0; f < d.n_firms; ++f) {
        int64_t total = 0;
        for (int64_t b = 0; b < bits; ++b) total += d.spare[b * d.n_firms + f];
        while (static_cast<int64_t>(power.size()) <= total)
            power.push_back(std::pow(static_cast<double>(power.size()), d.vehicles_power));
    }
    const auto weight = [&](int64_t f, Mask mask) {
        int64_t has = 0;
        for (int64_t b = 0; b < bits; ++b)
            if (mask >> b & 1) has += d.spare[b * d.n_firms + f];
        return d.weight[f] * power[has];
    };
    std::vector<double> of_zone((all + 1) * Z);
    std::vector<Mask> there_are(Z);  // the vehicles that the firms of each zone have
#pragma omp parallel for schedule(dynamic, 64)
    for (int64_t i = 0; i < Z; ++i)
        for (int64_t f = d.first[i]; f < d.first[i + 1]; ++f) {
            for (Mask mask = 1; mask <= all; ++mask) of_zone[mask * Z + i] += weight(f, mask);
            for (int64_t b = 0; b < bits; ++b)
                if (d.spare[b * d.n_firms + f]) there_are[i] |= Mask{1} << b;
        }
    std::vector<int32_t> with;  // the zones with suppliers
    std::vector<uint64_t> alt;
    for (int32_t i = 0; i < Z; ++i)
        if (of_zone[all * Z + i] > 0.0) {
            with.push_back(i);
            alt.push_back(d.zone_alt[i]);
        }

    // Of the vehicles `open`, those with the time and the range for a stop from i to j, and the minutes of the class of
    // these that the segment prefers
    const auto way = [&](int64_t i, int64_t j, Mask open, bool ranges) {
        std::pair<Mask, double> found{0, none};
        for (int64_t c = 0; c < d.n_classes; ++c) {
            Mask fuels = open >> 2 * c & 3;
            const double there = d.time[c][i * Z + j];
            if (!fuels || !(there + d.time[c][j * Z + i] <= d.max_minutes)) continue;
            if (ranges && d.longest[c][i * Z + j] + double(d.longest[c][j * Z + i]) > d.range[c]) fuels &= 1;
            if (fuels && !found.first) found.second = there;
            found.first |= fuels << 2 * c;
        }
        return found;
    };
    std::vector<int64_t> group;  // the first delivery of each zone
    for (int64_t e = 0; e < n; ++e)
        if (e == 0 || to[e] != to[e - 1]) group.push_back(e);
    group.push_back(n);
    std::vector<int32_t> from(n, -1);
    std::vector<Mask> may(n);
#pragma omp parallel for schedule(dynamic)
    for (int64_t g = 0; g < static_cast<int64_t>(group.size()) - 1; ++g) {
        const int64_t j = to[group[g]], m = static_cast<int64_t>(with.size());
        std::vector<double> size(m);
        std::vector<Mask> mask(m);
        for (int64_t k = 0; k < m; ++k) {
            const auto [fuels, minutes] = way(with[k], j, d.open[j] & there_are[with[k]], true);
            mask[k] = fuels;
            if (fuels) size[k] = of_zone[fuels * Z + with[k]] * std::exp(d.time_coef * minutes);
        }
        const auto any = [&](Mask open) {
            return std::any_of(with.begin(), with.end(),
                               [&](int32_t i) { return of_zone[way(i, j, open, false).first * Z + i] > 0.0; });
        };
        for (int64_t e = group[g]; e < group[g + 1]; ++e) {
            const int32_t k = draw_zone(m, alt.data(), key[e], [&](int64_t k) { return size[k]; });
            if (k < 0) {
                const Reason why = !any(static_cast<Mask>(all)) ? VEHICLES : any(d.open[j]) ? RANGE : BANNED;
                std::fill(reason + group[g], reason + group[g + 1], why);
                break;
            }
            from[e] = with[k];
            may[e] = mask[k];
        }
    }

    std::vector<int64_t> first(Z + 1), order(n);  // the deliveries of the suppliers of each zone
    for (int64_t e = 0; e < n; ++e)
        if (from[e] >= 0) ++first[from[e] + 1];
    for (int64_t i = 0; i < Z; ++i) first[i + 1] += first[i];
    std::vector<int64_t> next(first.begin(), first.end() - 1);
    for (int64_t e = 0; e < n; ++e)
        if (from[e] >= 0) order[next[from[e]]++] = e;
    std::fill(firm, firm + n, -1);
#pragma omp parallel for schedule(dynamic)
    for (int64_t i = 0; i < Z; ++i) {
        if (first[i] == first[i + 1]) continue;
        const int64_t F = d.first[i], n_firms = d.first[i + 1] - F;
        std::vector<Mask> masks;
        std::vector<std::vector<double>> size;
        std::vector<int32_t> seat(first[i + 1] - first[i]);  // the mask of each delivery, among those
        std::vector<int64_t> seed(n_firms, -1);              // the delivery of each firm around which it takes the others
        for (int64_t at = first[i]; at < first[i + 1]; ++at) {
            const int64_t e = order[at];
            auto m = std::find(masks.begin(), masks.end(), may[e]) - masks.begin();
            if (m == static_cast<int64_t>(masks.size())) {
                masks.push_back(may[e]);
                auto& of_firm = size.emplace_back(n_firms);
                for (int64_t f = 0; f < n_firms; ++f) of_firm[f] = weight(F + f, may[e]);
            }
            const int32_t f = draw_member(n_firms, size[m].data(), d.firm_alt + F, chooser_key(key[e], SUPPLIER, 0));
            seat[at - first[i]] = static_cast<int32_t>(m);
            firm[e] = F + f;
            if (seed[f] < 0 || key[e] < key[seed[f]]) seed[f] = e;
        }
        std::vector<std::pair<double, int64_t>> turns;
        for (int64_t f = 0; f < n_firms; ++f)
            if (seed[f] >= 0)
                turns.emplace_back(uniform(chooser_key(d.seed, CLIENTS, d.segment, d.ids[F + f]), alt_key(0)), f);
        std::sort(turns.begin(), turns.end());
        const float* time = d.time[0];
        for (size_t m = 0; m < masks.size() && turns.size() > 1; ++m) {
            struct Open {
                int32_t zone;
                size_t first, end;  // of its deliveries that nobody has taken yet, in `mine`
            };
            std::vector<Open> open;
            std::vector<int64_t> mine;
            std::vector<int64_t> need(n_firms);
            for (int64_t at = first[i]; at < first[i + 1]; ++at) {
                const int64_t e = order[at];
                if (seat[at - first[i]] != static_cast<int32_t>(m)) continue;
                if (open.empty() || open.back().zone != to[e]) open.push_back({to[e], mine.size(), 0});
                mine.push_back(e);
                open.back().end = mine.size();
                ++need[firm[e] - F];
            }
            std::vector<std::pair<double, size_t>> away;  // positions of `open`
            struct Near {
                double chance;
                size_t zone;  // position of `open`
                int64_t delivery;
                bool operator<(const Near& other) const { return chance < other.chance; }
            };
            std::vector<Near> near;
            for (const auto& [chance, f] : turns) {
                if (!need[f]) continue;
                const int64_t at = to[seed[f]];
                away.clear();
                for (size_t k = 0; k < open.size(); ++k)
                    if (const int64_t j = open[k].zone; open[k].first < open[k].end)
                        away.emplace_back(j == at ? -1.0 : double(time[at * Z + j]) + time[j * Z + at], k);
                std::make_heap(away.begin(), away.end(), std::greater<>());
                const uint64_t draws = chooser_key(d.seed, CLIENTS, d.segment, d.ids[F + f]);
                const auto wanted = static_cast<size_t>(need[f]), enough = std::max<size_t>(wanted, NEAR_CLIENTS);
                near.clear();  // with a draw that tells which the firm takes
                while (near.size() < enough && !away.empty()) {
                    std::pop_heap(away.begin(), away.end(), std::greater<>());
                    const size_t k = away.back().second;
                    away.pop_back();
                    for (size_t s = open[k].first; s < open[k].end && near.size() < enough; ++s)
                        near.push_back({uniform(draws, key[mine[s]]), k, mine[s]});
                }
                std::nth_element(near.begin(), near.begin() + (wanted - 1), near.end());
                for (size_t s = 0; s < wanted; ++s) {
                    auto& left = open[near[s].zone];
                    const auto from = mine.begin() + left.first, to = mine.begin() + left.end;
                    left.end = static_cast<size_t>(std::remove(from, to, near[s].delivery) - mine.begin());
                    firm[near[s].delivery] = F + f;
                }
            }
        }
        for (int64_t at = first[i]; at < first[i + 1]; ++at) {
            const int64_t e = order[at];
            int8_t c = 0;
            while (!((may[e] >> 2 * c & 1 && d.spare[2 * c * d.n_firms + firm[e]]) ||
                     (may[e] >> 2 * c & 2 && d.spare[(2 * c + 1) * d.n_firms + firm[e]])))
                ++c;
            of_class[e] = c;
        }
    }
}

// ---- Planned tours

struct Planned {
    Roads roads;
    const float* free_flow;  // [zones, zones]: the tours are planned on it
    const float* longest;    // [zones, zones], the km in the period in which they are most, null without a range
    const uint8_t* banned;   // [zones]: 1 where combustion vehicles are banned all day, and 2 where all are
    const int64_t* zone_ids;
    double stop_minutes;  // the longest of any owner; those of each are in `Owners`, as the most stops
    double max_minutes;   // of a tour
    double range;         // km of a tour of electric vehicles
    int32_t max_stops;
    const double* log_share;  // [24] of the tours that start in each hour, -inf for none
    uint64_t seed;
    int64_t segment;
};

// Who makes the tours, firms or depots, and their stops
struct Owners {
    int64_t n;
    const int32_t* zone;         // [n]
    const int64_t* id;           // [n], that tells them apart in the draws
    const int32_t* electric;     // [n], their electric vehicles
    const uint8_t* others;       // [n], whether they have others
    const int32_t* max_stops;    // [n], of a tour
    const double* stop_minutes;  // [n]
    const int64_t* first;        // [n + 1], of the stops of each
    const int32_t* stops;        // their zones, in order for each owner
};

struct Undone {
    int32_t of;    // an owner, or a tour
    int32_t zone;  // -1 for a stop without a zone to go to
    Reason reason;
};

// A tour before it has a vehicle
struct Draft {
    double start;
    std::vector<int32_t> stops;
};

struct OwnerPlan {
    std::vector<Draft> tours;
    std::vector<Undone> undone;
};

// What a tour takes, `end` -1 if a zone is closed to the trip to it, or the first one to the start; with `trips`, also
// those. It ends where it starts, unless there is a zone `to`
struct Driven {
    double end, km;
};
inline Driven drive(const Roads& r, bool electric, int32_t from, const int32_t* stops, int64_t n, double stop_minutes,
                    double clock, std::vector<Trip>* trips = nullptr, int32_t tour = 0, int32_t to = -1) {
    double km = 0.0;
    int32_t here = from;
    if (r.shut(electric, r.period(clock), from)) return {-1.0, 0.0};
    for (int64_t k = 0; k <= n; ++k) {
        const int32_t next = k < n ? stops[k] : to < 0 ? from : to;
        const int p = r.period(clock);
        if (r.shut(electric, p, next)) return {-1.0, 0.0};
        if (trips) trips->push_back({tour, here, next, clock});
        const int64_t cell = here * r.n_zones + next;
        km += r.distance[p][cell];
        clock += r.time[p][cell] + (k < n ? stop_minutes : 0.0);
        here = next;
    }
    return {clock, km};
}

using Counts = std::vector<std::pair<int32_t, int32_t>>;  // the zones with stops, in order, and how many

// The bits of a float, which for those of 0 or more have the order of the floats
inline uint32_t bits_of(float value) {
    uint32_t bits;
    std::memcpy(&bits, &value, sizeof(bits));
    return bits;
}

// Two stops of a depot that a tour could make one after the other
struct Pair {
    uint32_t key;  // falls as the saving rises
    int32_t from, to;
};

// Sort by key; ties keep their order. A radix sort, 11 bits at a time
inline void sort_pairs(std::vector<Pair>& pairs) {
    constexpr uint32_t SIZE = 2048;
    std::vector<uint32_t> at(3 * SIZE);
    for (const Pair& p : pairs)
        for (int pass = 0; pass < 3; ++pass) ++at[pass * SIZE + (p.key >> 11 * pass) % SIZE];
    std::vector<Pair> sorted(pairs.size());
    for (int pass = 0; pass < 3; ++pass) {
        uint32_t* start = &at[pass * SIZE];
        for (uint32_t digit = 0, before = 0; digit < SIZE; ++digit) before += std::exchange(start[digit], before);
        for (const Pair& p : pairs) sorted[start[(p.key >> 11 * pass) % SIZE]++] = p;
        pairs.swap(sorted);
    }
}

// Joins the stops of an owner into tours from its zone, in the order of what each join saves (Clarke and Wright, 1964).
// It is the truck tour model of Camargo and Moss (A normative approach to truck-tours formation for large-scale freight
// models, Australasian Transport Research Forum 2025), which also joins tours to each other here. A node is the stops
// of a zone that don't fill a tour of their own. Tours with a stop that only electric vehicles may make are within their
// range, or all are, with `electric`
class Savings {
public:
    Savings(const Planned& d, int64_t depot, bool electric)
        : d_(d), n_zones_(d.roads.n_zones), out_(d.free_flow + depot * n_zones_), depot_(depot), all_(electric) {}

    // The stops of each tour, in order, from the number of stops of each zone
    std::vector<std::vector<int32_t>> tours(const Counts& counts) {
        std::vector<std::vector<int32_t>> found;
        for (const auto [j, count] : counts) {
            const double again = d_.stop_minutes + time(j, j);
            const double room = d_.max_minutes - out_[j] - back(j) - d_.stop_minutes;
            const bool electric = all_ || d_.banned[j];
            const double away = km(depot_, j) + km(j, depot_);
            double more = std::min(d_.max_stops - 1.0, room / again);
            if (electric) more = std::min(more, (d_.range - away) / km(j, j));
            const int32_t most = 1 + static_cast<int32_t>(more);
            for (int32_t full = count / most; full > 0; --full) found.emplace_back(most, j);
            if (const int32_t rest = count % most) {
                zone_.push_back(j);
                load_.push_back(rest);
                minutes_.push_back(out_[j] + back(j) + d_.stop_minutes + (rest - 1) * again);
                km_.push_back(away + (rest - 1) * km(j, j));
                electric_.push_back(electric);
            }
        }
        join();
        for (int32_t r = 0; r < static_cast<int32_t>(zone_.size()); ++r) {
            if (route_[r] != r) continue;
            auto& tour = found.emplace_back();
            for (int32_t node = r; node >= 0; node = next_[node]) tour.insert(tour.end(), stops_[node], zone_[node]);
        }
        return found;
    }

private:
    double time(int64_t i, int64_t j) const { return d_.free_flow[i * n_zones_ + j]; }
    double km(int64_t i, int64_t j) const { return d_.longest ? d_.longest[i * n_zones_ + j] : 0.0; }
    double back(int64_t j) const { return time(j, depot_); }

    double saving(int32_t from, int32_t to) const {
        return back(zone_[from]) + out_[zone_[to]] - time(zone_[from], zone_[to]);  // -inf without a path
    }

    // The pairs that save time, each stop with its nearest others, from the largest saving down. As a join is only
    // turned down for reasons that stay, one pass over them is enough and none is ever put back
    std::vector<Pair> pairs() const {
        const int32_t n = static_cast<int32_t>(zone_.size());
        std::vector<Pair> found;
        std::vector<uint64_t> near;  // time and number of the nearest stops so far, and some that were near before
        for (int32_t a = 0; a < n; ++a) {
            const float* row = d_.free_flow + zone_[a] * n_zones_;
            uint64_t limit = std::numeric_limits<uint64_t>::max();
            near.clear();
            for (int32_t b = 0; b < n; ++b) {
                const uint64_t key = static_cast<uint64_t>(bits_of(row[zone_[b]])) << 32 | static_cast<uint32_t>(b);
                if (key >= limit || b == a) continue;
                near.push_back(key);
                if (near.size() == 2 * NEIGHBOURS) {
                    std::nth_element(near.begin(), near.begin() + NEIGHBOURS, near.end());
                    limit = near[NEIGHBOURS];
                    near.resize(NEIGHBOURS);
                }
            }
            std::sort(near.begin(), near.end());
            if (near.size() > NEIGHBOURS) near.resize(NEIGHBOURS);
            for (const uint64_t key : near) {
                const int32_t b = static_cast<int32_t>(key & 0xFFFFFFFF);
                const float saved = static_cast<float>(saving(a, b));
                if (saved > 0.0f && load_[a] + load_[b] <= d_.max_stops) found.push_back({~bits_of(saved), a, b});
            }
        }
        sort_pairs(found);
        return found;
    }

    // Unlike in QFM, a route keeps its whole length, so that no join takes it over the limit
    void join() {
        const int32_t n = static_cast<int32_t>(zone_.size());
        stops_ = load_;
        next_.assign(n, -1);
        for (int32_t r = 0; r < n; ++r) {
            route_.push_back(r);
            last_.push_back(r);
        }
        for (const Pair& p : pairs()) {
            const int32_t a = route_[p.from], b = route_[p.to];
            if (a == b || last_[a] != p.from || b != p.to) continue;
            if (load_[a] + load_[b] > d_.max_stops) continue;
            const double minutes = minutes_[a] + minutes_[b] - saving(p.from, p.to);
            if (minutes > d_.max_minutes) continue;
            const int32_t from = zone_[p.from], to = zone_[p.to];
            const double way = km_[a] + km_[b] - km(from, depot_) - km(depot_, to) + km(from, to);
            if ((electric_[a] || electric_[b]) && way > d_.range) continue;
            next_[p.from] = p.to;
            for (int32_t node = p.to; node >= 0; node = next_[node]) route_[node] = a;
            last_[a] = last_[b];
            load_[a] += load_[b];
            minutes_[a] = minutes;
            km_[a] = way;
            electric_[a] = electric_[a] || electric_[b];
        }
    }

    const Planned& d_;
    int64_t n_zones_;
    const float* out_;
    int64_t depot_;
    bool all_;
    std::vector<int32_t> zone_, stops_, next_, route_;  // by node; a route has the number of its first node
    std::vector<int32_t> last_, load_;                  // by route
    std::vector<double> minutes_, km_;                  // by route
    std::vector<bool> electric_;                        // by route
};

// Gives the tours of an owner their starts
class Schedule {
public:
    Schedule(const Planned& d, const Owners& owners, int64_t o, OwnerPlan& out)
        : d_(d), o_(o), zone_(owners.zone[o]), id_(owners.id[o]), others_(owners.others[o]), out_(out) {}

    // Give a tour its start, in an hour in which every trip of it finds its zone open to electric vehicles or to others.
    // If a zone of it is closed at all the hours that tours start in, it may start at another, the nearest one to its
    // own. A tour without an hour is split in two
    void add(const int32_t* stops, int64_t n) {
        const bool electric = !others_ || only_electric(stops, n);
        const int32_t zone = *std::min_element(stops, stops + n);  // that tells the tours of the owner apart
        const uint64_t key =
            chooser_key(d_.seed, PLANNED_START, d_.segment, id_, d_.zone_ids[zone], tours_with_[zone]++);
        const double minute = 60.0 * uniform(key, alt_key(24));
        const auto works = [&](int hour) {
            return drive(d_.roads, electric, zone_, stops, n, d_.stop_minutes, 60.0 * hour + minute).end >= 0.0;
        };
        double best = -std::numeric_limits<double>::infinity(), most = best;
        int start = -1, own = 0;
        for (int hour = 0; hour < 24; ++hour) {
            if (!std::isfinite(d_.log_share[hour])) continue;
            const double value = d_.log_share[hour] + gumbel(key, alt_key(hour));
            if (value > most) {
                most = value;
                own = hour;
            }
            if (value > best && works(hour)) {
                best = value;
                start = hour;
            }
        }
        const auto never = [&](int32_t j) { return closed_at_starts(electric, j); };
        if (start < 0 && (never(zone_) || std::any_of(stops, stops + n, never)))
            for (int away = 1; away < 24 && start < 0; ++away) {
                if (own >= away && works(own - away))
                    start = own - away;
                else if (own + away < 24 && works(own + away))
                    start = own + away;
            }
        if (start >= 0) {
            out_.tours.push_back({60.0 * start + minute, {stops, stops + n}});
        } else if (n > 1) {
            add(stops, n / 2);
            add(stops + n / 2, n - n / 2);
        } else {
            undone(zone, BANNED);
        }
    }

    void undone(int32_t zone, Reason reason) { out_.undone.push_back({static_cast<int32_t>(o_), zone, reason}); }

    bool only_electric(const int32_t* stops, int64_t n) const {
        return std::any_of(stops, stops + n, [this](int32_t j) { return d_.banned[j]; });
    }

private:
    bool closed_at_starts(bool electric, int32_t j) const {
        for (int hour = 0; hour < 24; ++hour)
            if (std::isfinite(d_.log_share[hour]) && !d_.roads.shut(electric, d_.roads.period_of_hour[hour], j))
                return false;
        return true;
    }

    const Planned& d_;
    int64_t o_;
    int32_t zone_;
    int64_t id_;
    bool others_;
    OwnerPlan& out_;
    std::unordered_map<int32_t, int32_t> tours_with_;
};

// The zone of n choosers from the same origin, drawn by weight
inline void choose(int64_t n_zones, const double* weight, const uint64_t* alt, const uint64_t* keys, int64_t n,
                   int32_t* zone) {
    for (int64_t i = 0; i < n; ++i) zone[i] = draw_zone(n_zones, alt, keys[i], [=](int64_t j) { return weight[j]; });
}

// The tours of every owner, that knows what its vehicles may do. It makes no stop that none of them may, or beyond the
// range of those that may. If its tours with stops for electric vehicles only are more than these, such stops go into
// tours of their own
inline std::vector<OwnerPlan> plan(const Planned& d, const Owners& owners) {
    const int64_t Z = d.roads.n_zones;
    std::vector<OwnerPlan> found(owners.n);
#pragma omp parallel for schedule(dynamic, 16)
    for (int64_t o = 0; o < owners.n; ++o) {
        const int64_t from = owners.zone[o];
        const bool others = owners.others[o];
        Planned own = d;
        own.max_stops = owners.max_stops[o];
        own.stop_minutes = owners.stop_minutes[o];
        Schedule schedule(own, owners, o, found[o]);
        const auto there_and_back = [&](const float* way, int64_t j) { return double(way[from * Z + j]) + way[j * Z + from]; };
        Counts all, apart[2];
        for (int64_t k = owners.first[o], next = k; k < owners.first[o + 1]; k = next) {
            const int32_t j = owners.stops[k];
            while (next < owners.first[o + 1] && owners.stops[next] == j) ++next;
            const auto stops = static_cast<int32_t>(next - k);
            const bool electric = d.banned[j] || !others;
            const auto leave = [&](Reason reason) {
                for (int32_t s = 0; s < stops; ++s) schedule.undone(j, reason);
            };
            if (d.banned[j] == 2 || (electric && !owners.electric[o])) {
                leave(BANNED);
            } else if (there_and_back(d.free_flow, j) + own.stop_minutes > d.max_minutes) {
                leave(FAR);
            } else if (electric && d.longest && there_and_back(d.longest, j) > d.range) {
                leave(RANGE);
            } else {
                all.push_back({j, stops});
                apart[electric].push_back({j, stops});
            }
        }
        auto tours = Savings(own, from, !others).tours(all);
        if (others && !apart[true].empty() &&
            std::count_if(tours.begin(), tours.end(), [&](const auto& tour) {
                return schedule.only_electric(tour.data(), tour.size());
            }) > owners.electric[o]) {
            tours = Savings(own, from, false).tours(apart[false]);
            for (auto& tour : Savings(own, from, false).tours(apart[true])) tours.push_back(std::move(tour));
        }
        for (const auto& tour : tours) schedule.add(tour.data(), tour.size());
    }
    return found;
}

// ---- The vehicles of planned tours

// The tours of all the segments of a class, in order of owner and, for each, in which they get a vehicle
struct Tours {
    int64_t n;
    const int32_t* owner;
    const double* start;
    const double* stop_minutes;
    const int64_t* first;     // [n + 1], of its stops
    const int32_t* stops;     // their zones
    const uint8_t* electric;  // whether only electric vehicles may make them
};

struct Fleet {
    const int32_t* zone;      // [owners]
    const int64_t* first;     // [owners + 1], of the vehicles of each, null for as many as their tours take
    const uint8_t* electric;  // [vehicles], null if all are
    const int32_t* most;      // [owners], that go out, or more if these don't have the time; null for depots, which send
                              // out a vehicle that is back before another
    double range;             // km a day of electric vehicles
    double max_minutes;       // of the day of a vehicle, unless its first tour is longer
};

struct Crewed {
    std::vector<int32_t> tour, vehicle;  // of those of the owner, from 0
    std::vector<double> start;
    std::vector<Trip> trips;  // whose tour is an index of `start`
    std::vector<Undone> undone;
};

// Gives the tours of an owner their vehicles, one after the other
class Crew {
public:
    Crew(const Roads& roads, const Tours& tours, const Fleet& fleet, int64_t o, Crewed& out)
        : r_(roads), t_(tours), f_(fleet), zone_(fleet.zone[o]), most_(fleet.most ? fleet.most[o] : 0), out_(out) {
        if (!f_.first) return;
        electric_ = f_.electric + f_.first[o];
        day_.resize(f_.first[o + 1] - f_.first[o]);
    }

    void give(int64_t t) { give(t, t_.stops + t_.first[t], t_.first[t + 1] - t_.first[t]); }

private:
    struct Day {
        double first = 0.0, back = 0.0, km = 0.0, minutes = 0.0;
        int32_t tours = 0;
    };

    // To the vehicle that can start it first, of those that may make it: at its hour or once it is back, and then once
    // the zones are open. A firm prefers one that hasn't been out, up to the number that go out, and then the one that
    // has been back for longest; the rest of its vehicles go where these can't. A tour that no vehicle has the range
    // for, or no van of a depot the hours, is split in two
    void give(int64_t t, const int32_t* stops, int64_t n) {
        const double hour = t_.start[t], none = std::numeric_limits<double>::infinity();
        const uint8_t* only = t_.electric + (stops - t_.stops);
        const bool only_electric = std::any_of(only, only + n, [](uint8_t one) { return one; });
        const auto waits = [&](size_t v) { return day_[v].tours ? day_[v].back : f_.most ? -none : none; };
        size_t best = day_.size();
        double best_start = none;
        const auto better = [&](double start, size_t v) {
            return start < best_start || (start == best_start && best < day_.size() && waits(v) < waits(best));
        };
        bool far = false, busy = false;
        const auto look = [&](size_t v, bool rest) {
            const bool electric = !electric_ || electric_[v];
            if (only_electric && !electric) return;
            const Day& day = day_[v];
            if (rest ? day.tours > 0 : f_.most && !day.tours && gone_ >= most_) return;
            double start = day.tours ? std::max(hour, day.back) : hour;
            if (!better(start, v)) return;
            const double latest = (day.tours ? day.first : hour) + DAY;
            Driven way = drive(r_, electric, zone_, stops, n, t_.stop_minutes[t], start);
            while (way.end < 0.0 && start < latest) {
                start = 60.0 * (std::floor(start / 60.0) + 1.0);
                way = drive(r_, electric, zone_, stops, n, t_.stop_minutes[t], start);
            }
            if (start >= latest || !better(start, v)) return;
            if (electric && day.km + way.km > f_.range) {
                far = true;
            } else if (day.tours && day.minutes + way.end - start > f_.max_minutes) {
                busy = true;
            } else {
                best = v;
                best_start = start;
            }
        };
        for (size_t v = 0; v < day_.size(); ++v) look(v, false);
        if (f_.most && best == day_.size())
            for (size_t v = 0; v < day_.size(); ++v) look(v, true);
        if (!f_.first && best_start > hour) {
            best = day_.size();
            best_start = hour;
            day_.emplace_back();
        }
        if (best < day_.size()) {
            Day& day = day_[best];
            const auto tour = static_cast<int32_t>(out_.start.size());
            const Driven way = drive(r_, !electric_ || electric_[best], zone_, stops, n, t_.stop_minutes[t], best_start,
                                     &out_.trips, tour);
            if (!day.tours++) {
                day.first = best_start;
                ++gone_;
            }
            day.back = way.end;
            day.km += way.km;
            day.minutes += way.end - best_start;
            out_.tour.push_back(static_cast<int32_t>(t));
            out_.vehicle.push_back(static_cast<int32_t>(best));
            out_.start.push_back(best_start);
        } else if ((far || (busy && !f_.most)) && n > 1) {
            give(t, stops, n / 2);
            give(t, stops + n / 2, n - n / 2);
        } else {
            const Reason reason = only_electric ? BANNED : far ? RANGE : VEHICLES;
            for (int64_t k = 0; k < n; ++k) out_.undone.push_back({static_cast<int32_t>(t), stops[k], reason});
        }
    }

    const Roads& r_;
    const Tours& t_;
    const Fleet& f_;
    int32_t zone_, most_, gone_ = 0;
    const uint8_t* electric_ = nullptr;
    std::vector<Day> day_;
    Crewed& out_;
};

// The vehicles of the tours, by owner
inline std::vector<Crewed> crew(const Roads& roads, const Tours& tours, const Fleet& fleet) {
    std::vector<int64_t> first;
    for (int64_t t = 0; t < tours.n; ++t)
        if (t == 0 || tours.owner[t] != tours.owner[t - 1]) first.push_back(t);
    first.push_back(tours.n);
    std::vector<Crewed> found(first.size() - 1);
#pragma omp parallel for schedule(dynamic, 64)
    for (int64_t i = 0; i < static_cast<int64_t>(found.size()); ++i) {
        Crew crew(roads, tours, fleet, tours.owner[first[i]], found[i]);
        for (int64_t t = first[i]; t < first[i + 1]; ++t) crew.give(t);
    }
    return found;
}

}  // namespace simplefreight
