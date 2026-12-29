// The tours of commercial vehicles: sequential ones, that choose a stop at a time, and planned ones, whose stops are
// known beforehand. Times are in minutes, and clocks count them from the midnight that starts the simulated day.
#pragma once

#include <omp.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <utility>
#include <vector>

#include "rng.hpp"

namespace simplefreight {

// Step ids of the keyed draws. Never renumber: a changed id changes every draw that uses it. Those of the Python side
// are in _simulation.py, from 1
constexpr uint64_t GO_ON = 101;
constexpr uint64_t NEXT_STOP = 102;
constexpr uint64_t PLANNED_STOP = 103;
constexpr uint64_t PLANNED_START = 104;

// Zones that each stop of a planned tour is tested for a join with: the nearest ones of the same depot
constexpr size_t NEIGHBOURS = 50;

struct Trip {
    int32_t tour;
    int32_t origin;
    int32_t destination;
    double departure;
};

inline int hour_of(double clock) { return static_cast<int>(static_cast<int64_t>(clock / 60.0) % 24); }

// argmax over zones of ln weight(j) + gumbel_j; -1 when every weight is 0. It is the argmin of -ln(u_j) / weight(j),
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
    const float* onward;     // of fill_factors
    const float* homeward;   // of fill_factors
    const double* size;      // [2, zones], before and after the vehicle pays the daily charge: 0 where closed
    const uint8_t* charged;  // [zones]: whether a stop pays the daily charge
    const uint64_t* alt;     // [zones]
    double go_on_constant;
    double go_on_hours;  // per hour since the start
    double stop_minutes;
    double max_minutes;
    int period;
    const int8_t* period_of_hour;  // [24]
};

// The state of the vehicles, changed in place
struct Vehicles {
    const uint64_t* key;
    const int32_t* end;
    const double* start;
    int32_t* zone;
    double* clock;
    int32_t* stops;
    uint8_t* paid;  // whether they have paid the daily charge
    uint8_t* active;
};

// Move n vehicles on until they finish or their clocks leave the period. A trip's period is the one that it starts in,
// whose times and zone rules it takes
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
                if (!go) {
                    const double worked = v.clock[i] - v.start[i];
                    const double utility = d.go_on_constant + d.go_on_hours * worked / 60.0;
                    go = worked < d.max_minutes &&
                         uniform(chooser_key(v.key[i], GO_ON, n), 0) < 1.0 / (1.0 + std::exp(-utility));
                }
                int32_t next = -1;
                if (go) {
                    const double* size = d.size + v.paid[i] * Z;
                    const float *onward = d.onward + here * Z, *homeward = d.homeward + v.end[i] * Z;
                    next = draw_zone(Z, d.alt, chooser_key(v.key[i], NEXT_STOP, n),
                                     [=](int64_t j) { return size[j] * onward[j] * homeward[j]; });
                }
                if (next < 0) {  // finished, or nowhere to go
                    if (n > 0 || here != v.end[i])
                        found[b].push_back({static_cast<int32_t>(i), here, v.end[i], v.clock[i]});
                    v.active[i] = 0;
                    break;
                }
                found[b].push_back({static_cast<int32_t>(i), here, next, v.clock[i]});
                v.paid[i] |= d.charged[next];
                v.clock[i] += d.time[here * Z + next] + d.stop_minutes;
                v.zone[i] = next;
                ++v.stops[i];
            }
        }
    }
    std::vector<Trip> trips;
    for (const auto& block : found) trips.insert(trips.end(), block.begin(), block.end());
    return trips;
}

// ---- Planned tours

struct Planned {
    int64_t n_zones;
    const float* free_flow;  // [zones, zones]: the tours are planned on it
    const double* size;      // [zones]: 0 where closed in the periods of every hour that tours start in
    const uint64_t* alt;     // [zones]
    const int64_t* zone_ids;
    double time_coef;
    double stop_minutes;
    double max_minutes;
    int32_t max_stops;
    const double* log_share;       // [24] of the tours that start in each hour, -inf for none
    const int8_t* period_of_hour;  // [24]
    const float* const* time;      // by period, [zones, zones]
    const uint8_t* closed;         // [periods, zones]
    uint64_t seed;
    int64_t segment;
};

struct DepotTours {
    std::vector<double> start;
    std::vector<Trip> trips;  // whose tour is an index of `start`
    int64_t unserved = 0;
};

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

// Joins stops into tours from one depot, in the order of what each join saves (Clarke and Wright, 1964), as in the
// truck tours of the Queensland Freight Model. A node is the stops of a zone that don't fill a tour of their own
class Savings {
public:
    Savings(const Planned& d, int64_t depot) : d_(d), out_(d.free_flow + depot * d.n_zones), depot_(depot) {}

    // The stops of each tour, in order, from the number of stops of each zone
    std::vector<std::vector<int32_t>> tours(const std::vector<int32_t>& count) {
        std::vector<std::vector<int32_t>> found;
        for (int64_t j = 0; j < d_.n_zones; ++j) {
            if (count[j] == 0) continue;
            const double again = d_.stop_minutes + time(j, j);
            const double room = d_.max_minutes - out_[j] - back(j) - d_.stop_minutes;
            const int32_t most = 1 + static_cast<int32_t>(std::min(room / again, d_.max_stops - 1.0));
            for (int32_t full = count[j] / most; full > 0; --full)
                found.emplace_back(most, static_cast<int32_t>(j));
            if (const int32_t rest = count[j] % most) {
                zone_.push_back(static_cast<int32_t>(j));
                load_.push_back(rest);
                minutes_.push_back(out_[j] + back(j) + d_.stop_minutes + (rest - 1) * again);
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
    double time(int64_t i, int64_t j) const { return d_.free_flow[i * d_.n_zones + j]; }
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
            const float* row = d_.free_flow + zone_[a] * d_.n_zones;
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
            next_[p.from] = p.to;
            for (int32_t node = p.to; node >= 0; node = next_[node]) route_[node] = a;
            last_[a] = last_[b];
            load_[a] += load_[b];
            minutes_[a] = minutes;
        }
    }

    const Planned& d_;
    const float* out_;
    int64_t depot_;
    std::vector<int32_t> zone_, stops_, next_, route_;  // by node; a route has the number of its first node
    std::vector<int32_t> last_, load_;                  // by route
    std::vector<double> minutes_;                       // by route
};

class Schedule {
public:
    Schedule(const Planned& d, int64_t depot, DepotTours& out)
        : d_(d), depot_(static_cast<int32_t>(depot)), out_(out), tours_with_(d.n_zones) {}

    // Give a tour its start, in an hour in which every trip of it finds its zone open. A tour without such an hour is
    // split in two; one of a single stop has one, as only zones that are open in some hour are chosen
    void add(const int32_t* stops, int64_t n) {
        const int32_t zone = *std::min_element(stops, stops + n);  // that tells the tours of the depot apart
        const uint64_t key = chooser_key(d_.seed, PLANNED_START, d_.segment, d_.zone_ids[depot_], d_.zone_ids[zone],
                                         tours_with_[zone]++);
        const double minute = 60.0 * uniform(key, alt_key(24));
        double best = -std::numeric_limits<double>::infinity(), start = -1.0;
        for (int hour = 0; hour < 24; ++hour) {
            if (!std::isfinite(d_.log_share[hour])) continue;
            const double value = d_.log_share[hour] + gumbel(key, alt_key(hour));
            if (value > best && run(stops, n, 60.0 * hour + minute, false)) {
                best = value;
                start = 60.0 * hour + minute;
            }
        }
        if (start >= 0.0) {
            run(stops, n, start, true);
            out_.start.push_back(start);
        } else if (n > 1) {
            add(stops, n / 2);
            add(stops + n / 2, n - n / 2);
        } else {
            ++out_.unserved;
        }
    }

private:
    // Whether every zone is open to the trip to it; with `write`, the trips
    bool run(const int32_t* stops, int64_t n, double clock, bool write) {
        const int32_t tour = static_cast<int32_t>(out_.start.size());
        int32_t here = depot_;
        for (int64_t k = 0; k < n; ++k) {
            const int period = d_.period_of_hour[hour_of(clock)];
            if (d_.closed[period * d_.n_zones + stops[k]]) return false;
            if (write) out_.trips.push_back({tour, here, stops[k], clock});
            clock += d_.time[period][here * d_.n_zones + stops[k]] + d_.stop_minutes;
            here = stops[k];
        }
        if (write) out_.trips.push_back({tour, here, depot_, clock});
        return true;
    }

    const Planned& d_;
    int32_t depot_;
    DepotTours& out_;
    std::vector<int32_t> tours_with_;  // [zones]
};

// The zone of n choosers from the same origin, drawn by weight
inline void choose(int64_t n_zones, const double* weight, const uint64_t* alt, const uint64_t* keys, int64_t n,
                   int32_t* zone) {
    for (int64_t i = 0; i < n; ++i) zone[i] = draw_zone(n_zones, alt, keys[i], [=](int64_t j) { return weight[j]; });
}

// The tours of every zone, a depot with stops[zone] stops to make
inline std::vector<DepotTours> plan(const Planned& d, const int64_t* stops) {
    const int64_t Z = d.n_zones;
    std::vector<DepotTours> found(Z);
#pragma omp parallel for schedule(dynamic)
    for (int64_t o = 0; o < Z; ++o) {
        if (stops[o] == 0) continue;
        std::vector<double> weight(Z);
        for (int64_t j = 0; j < Z; ++j) {
            const double there = d.free_flow[o * Z + j], back = d.free_flow[j * Z + o];
            if (there + back + d.stop_minutes <= d.max_minutes) weight[j] = d.size[j] * std::exp(d.time_coef * there);
        }
        std::vector<int32_t> count(Z);
        for (int64_t k = 1; k <= stops[o]; ++k) {
            const uint64_t key = chooser_key(d.seed, PLANNED_STOP, d.segment, d.zone_ids[o], k);
            const int32_t j = draw_zone(Z, d.alt, key, [&](int64_t j) { return weight[j]; });
            if (j < 0)
                ++found[o].unserved;
            else
                ++count[j];
        }
        Schedule schedule(d, o, found[o]);
        for (const auto& tour : Savings(d, o).tours(count)) schedule.add(tour.data(), tour.size());
    }
    return found;
}

}  // namespace simplefreight
