// The day of gig workers, with a vehicle of their own: the orders that they took, at their times, and in between parcels
// of a depot, before its vans bring the rest
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <numeric>
#include <utility>
#include <vector>

#include "on_demand.hpp"

namespace simplefreight {

struct Gig {
    Workers workers;  // those who start at a depot first, in order of depot, then the others
    Orders orders;
    const int64_t* first;  // [workers + 1], of the orders that each took, in turn
    const int32_t* order;  // the row of each of these
    const double* arrive;  // when the worker is at its pick-up
    bool stay;             // whether workers wait for orders: they then stay until the end of their hours
    int32_t max_stops;     // of parcels
    double stop_minutes;   // at the customer of a parcel
    // By depot
    int64_t n_depots;
    const int32_t* depot;   // its zone
    const int64_t* starts;  // [depots + 1], the first of the workers who start there
    const int64_t* cells;   // [depots + 1], the first of the zones with stops of each
    // By zone with stops of a depot
    const int32_t* zone;
    const uint8_t* only;  // whether the vans of the depot may not go there
    int32_t* left;        // the stops, less those that workers take

    // Whether a zone is open in some period of the hours of a worker
    bool may_go(int64_t w, int32_t to) const {
        const double start = workers.start[w], end = start + workers.max_minutes[w];
        for (double clock = start; clock < end; clock += 60.0)
            if (!workers.shut(w, clock, to)) return true;
        return false;
    }
};

// What a trip is for: nobody, such as the one home, a parcel, or an order, to its pick-up or to its door
enum What : uint8_t { NOBODY, PARCEL, PICKUP, DOOR };

struct Step {
    Trip trip;  // the tour is the worker
    int32_t order;
    What what;
};

// The part of a day between two fixed points: the start or the door of an order, and the next pick-up or home. Parcels
// go in these, never between a pick-up and its door
struct Gap {
    enum State : uint8_t { OPEN, CLOSED, NEVER };  // closed to the parcels of one pass, or to all
    int32_t from = 0, to = 0;
    int32_t order = -1;   // that is picked up at `to`, -1 for the way home
    int32_t load = -1;    // the depot where the worker loads first, -1 for none
    double begin = 0.0;   // when they are at `from`
    double arrive = 0.0;  // when they have to be at the pick-up
    double km = 0.0;
    State state = OPEN;
    std::vector<int32_t> stops;  // the zones of the parcels
};

struct Day {
    int64_t w;
    std::vector<Gap> gaps;
    double km = 0.0;    // of the way to the place and from each pick-up to its door
    int32_t taken = 0;  // parcels
};

enum Fit { FITS, TOO_LONG, SHUT };

// The way through a gap with these stops, at the times and with the bans of its hours, and its km; with `steps`, also
// its trips
inline Fit way_through(const Gig& g, int64_t w, const Gap& gap, const std::vector<int32_t>& stops, double& km,
                       std::vector<Step>* steps = nullptr) {
    const Workers& v = g.workers;
    const Roads& r = v.roads(w);
    double clock = gap.begin;
    int32_t here = gap.from;
    km = 0.0;
    const auto go = [&](int32_t to, double there, What what, int32_t order) {
        const int p = r.period(clock);
        if (r.shut(v.electric[w], p, to)) return false;
        if (steps) steps->push_back({{static_cast<int32_t>(w), here, to, clock}, order, what});
        const int64_t cell = here * r.n_zones + to;
        km += r.distance[p][cell];
        clock += r.time[p][cell] + there;
        here = to;
        return true;
    };
    if (gap.load >= 0 && !go(gap.load, 0.0, NOBODY, -1)) return SHUT;
    for (const int32_t zone : stops)
        if (!go(zone, g.stop_minutes, PARCEL, -1)) return SHUT;
    if (gap.order >= 0) {
        clock = std::max(clock, g.orders.call[gap.order]);  // nobody leaves for a pick-up before it is asked for
        if (!go(gap.to, 0.0, PICKUP, gap.order)) return SHUT;
        return clock <= gap.arrive ? FITS : TOO_LONG;
    }
    const double start = v.start[w], max_minutes = v.max_minutes[w];
    const float* longest = v.kinds[v.kind[w]].longest;
    const double before = km, far = g.stay ? longest[here * r.n_zones + gap.to] : 0.0;
    if (g.stay) {
        clock = v.opens(w, clock, gap.to);
        if (steps) {  // as late as gets them home by the end of their hours
            const double end = start + max_minutes;
            double leave = std::max(clock, end - v.time(w, end, here, gap.to));
            leave = std::max(clock, end - v.time(w, leave, here, gap.to));
            if (!v.shut(w, leave, gap.to) && leave + v.time(w, leave, here, gap.to) <= end) clock = leave;
        }
    }
    if (!go(gap.to, 0.0, NOBODY, -1)) return SHUT;
    if (g.stay) km = before + far;  // whenever they leave
    return clock - start <= max_minutes ? FITS : TOO_LONG;
}

// The day of a worker with the orders that they took, false for one who can't set out
inline bool fixed_day(const Gig& g, int64_t w, Day& day) {
    const Workers& v = g.workers;
    const Orders& o = g.orders;
    Gap gap;
    if (!v.sets_out(w, gap.begin)) return false;
    day = {w, {}, v.km(w, v.start[w], v.home[w], v.place[w]), 0};
    gap.from = v.place[w];
    for (int64_t i = g.first[w]; i < g.first[w + 1]; ++i) {
        const int32_t order = g.order[i], from = o.from[order], to = o.to[order];
        gap.to = from;
        gap.order = order;
        gap.arrive = g.arrive[i];
        day.gaps.push_back(gap);
        const double leave = gap.arrive + o.pickup_minutes[order];
        day.km += v.km(w, leave, from, to);
        gap.from = to;
        gap.begin = leave + v.time(w, leave, from, to);
        gap.begin += o.stop_minutes[order];
    }
    gap.to = v.home[w];
    gap.order = -1;
    day.gaps.push_back(gap);
    return true;
}

// The trips of a day, none without any delivery
inline void write(const Gig& g, const Day& day, std::vector<Step>& steps) {
    const Workers& v = g.workers;
    const int64_t w = day.w;
    if (!day.taken && g.first[w] == g.first[w + 1]) return;
    steps.push_back({{static_cast<int32_t>(w), v.home[w], v.place[w], v.start[w]}, -1, NOBODY});
    for (const Gap& gap : day.gaps) {
        double km;
        way_through(g, w, gap, gap.stops, km, &steps);
        if (const int32_t order = gap.order; order >= 0) {
            const double leave = gap.arrive + g.orders.pickup_minutes[order];
            steps.push_back({{static_cast<int32_t>(w), gap.to, g.orders.to[order], leave}, order, DOOR});
        }
    }
}

// The parcels of a depot, which its workers take in turn: each puts the zone that adds least to their day where it adds
// least, with all its stops that fit. Zones where the vans may not go come first
class Takers {
public:
    Takers(const Gig& gig, int64_t o)
        : g_(gig), depot_(gig.depot[o]), n_(static_cast<int32_t>(gig.cells[o + 1] - gig.cells[o])),
          zone_(gig.zone + gig.cells[o]), only_(gig.only + gig.cells[o]), left_(gig.left + gig.cells[o]), added_(n_),
          gap_(n_), place_(n_) {}

    // Add parcels to the day of a worker, who `loads` at the depot unless they start there
    void fill(Day& day, bool loads) {
        day_ = &day;
        std::vector<Gap>& gaps = day.gaps;
        const auto n_gaps = static_cast<int32_t>(gaps.size());
        // The gaps as they are without parcels, which no other can be open to if it doesn't fit like that
        for (int32_t i = 0; i < n_gaps; ++i) {
            Gap& gap = gaps[i];
            if (fit(gap, gap.stops, gap.km) != FITS || (!i && g_.workers.shut(day.w, gap.begin, gap.from)))
                gap.state = Gap::NEVER;
        }
        if (loads && !load()) return;
        open_gaps_ = static_cast<int32_t>(
            std::count_if(gaps.begin(), gaps.end(), [](const Gap& gap) { return gap.state == Gap::OPEN; }));
        if (!open_gaps_) return;
        barred_.clear();
        open_.clear();
        for (int32_t k = 0; k < n_; ++k)
            if (left_[k] && g_.may_go(day.w, zone_[k])) {
                open_.push_back(k);
                look(k);
            }
        for (const bool only : {true, false}) {
            bool closed = false;
            for (Gap& gap : gaps)
                if (gap.state == Gap::CLOSED) {
                    gap.state = Gap::OPEN;
                    ++open_gaps_;
                    closed = true;
                }
            if (closed)
                for (const int32_t k : open_) look(k);
            while (add(only)) {
            }
        }
        if (!day.taken)
            for (Gap& gap : gaps) gap.load = -1;  // no parcels, and then they don't go
    }

private:
    // Go to the depot in the first gap with time for that, and take parcels from then on
    bool load() {
        for (Gap& gap : day_->gaps) {
            if (gap.state == Gap::NEVER) continue;
            gap.load = depot_;
            double km;
            if (fit(gap, gap.stops, km) == FITS) {
                gap.km = km;
                return true;
            }
            gap.load = -1;
            gap.state = Gap::NEVER;
        }
        return false;
    }

    // Whether a gap has the time, and the whole day the range, for these stops
    Fit fit(const Gap& gap, const std::vector<int32_t>& stops, double& km) const {
        const int64_t w = day_->w;
        const Fit found = way_through(g_, w, gap, stops, km);
        if (found != FITS || !g_.workers.electric[w]) return found;
        double total = day_->km;
        for (const Gap& other : day_->gaps)
            if (&other != &gap) total += other.km;
        return total + km > g_.workers.kinds[g_.workers.kind[w]].range ? TOO_LONG : FITS;
    }

    bool barred(int32_t k, int32_t i) const {
        return std::find(barred_.begin(), barred_.end(), std::make_pair(k, i)) != barred_.end();
    }

    // Where a zone adds the fewest free-flow minutes to the day
    void look(int32_t k) {
        added_[k] = std::numeric_limits<double>::infinity();
        gap_[k] = -1;
        for (int32_t i = 0; i < static_cast<int32_t>(day_->gaps.size()); ++i)
            if (day_->gaps[i].state == Gap::OPEN && !barred(k, i))
                for (size_t place = 0; place <= day_->gaps[i].stops.size(); ++place) look(k, i, place);
    }
    void look(int32_t k, int32_t i, size_t place) {
        const Gap& gap = day_->gaps[i];
        const int32_t from = place ? gap.stops[place - 1] : gap.load >= 0 ? gap.load : gap.from;
        const int32_t to = place < gap.stops.size() ? gap.stops[place] : gap.to, zone = zone_[k];
        if (place && place < gap.stops.size() && from == to) return;
        const double more = time(from, zone) + time(zone, to) - time(from, to);
        if (more < added_[k]) {
            added_[k] = more;
            gap_[k] = i;
            place_[k] = place;
        }
    }
    double time(int32_t from, int32_t to) const {
        const Kind& kind = g_.workers.kinds[g_.workers.kind[day_->w]];
        return kind.free_flow[from * kind.roads.n_zones + to];
    }

    // Take stops of one more zone, false once no other fits
    bool add(bool only) {
        while (day_->taken < g_.max_stops) {
            size_t best = open_.size();
            for (size_t i = 0; i < open_.size(); ++i)
                if (static_cast<bool>(only_[open_[i]]) == only && gap_[open_[i]] >= 0 &&
                    (best == open_.size() || added_[open_[i]] < added_[open_[best]]))
                    best = i;
            if (best == open_.size()) return false;
            const int32_t k = open_[best], zone = zone_[k], at = gap_[k];
            open_[best] = open_.back();
            open_.pop_back();
            Gap& gap = day_->gaps[at];
            // As many as fit, between those that do and the fewest that don't
            int32_t fits = 0, over = std::min(left_[k], g_.max_stops - day_->taken) + 1;
            const size_t place = place_[k];
            Fit last = FITS;
            double km = 0.0, km_fits = 0.0;
            for (int32_t n = over - 1; over - fits > 1; n = (fits + over) / 2) {
                trial_ = gap.stops;
                trial_.insert(trial_.begin() + place, n, zone);
                last = fit(gap, trial_, km);
                if (last == FITS) {
                    fits = n;
                    km_fits = km;
                } else {
                    over = n;
                }
            }
            if (!fits && last == TOO_LONG) {
                if (open_gaps_ == 1) return false;  // all the others add more
                // The gap has no room for those that add more either: they look at the other gaps
                gap.state = Gap::CLOSED;
                --open_gaps_;
                open_.push_back(k);
                for (const int32_t j : open_)
                    if (gap_[j] == at) look(j);
                continue;
            }
            if (!fits) {  // banned at these hours: perhaps not at those of another gap
                if (day_->gaps.size() > 1) {
                    barred_.emplace_back(k, at);
                    open_.push_back(k);
                    look(k);
                }
                continue;
            }
            gap.stops.insert(gap.stops.begin() + place, fits, zone);
            gap.km = km_fits;
            left_[k] -= fits;
            day_->taken += fits;
            for (const int32_t j : open_) {
                if (gap_[j] == at && place_[j] == place) {
                    look(j);
                } else {
                    if (gap_[j] == at && place_[j] > place) place_[j] += fits;
                    if (!barred(j, at)) {
                        look(j, at, place);
                        look(j, at, place + fits);
                    }
                }
            }
            return true;
        }
        return false;
    }

    const Gig& g_;
    int32_t depot_, n_;
    const int32_t* zone_;
    const uint8_t* only_;
    int32_t* left_;
    Day* day_ = nullptr;
    int32_t open_gaps_ = 0;
    // By zone: the fewest minutes that it adds, in which gap, -1 for none, and where in it
    std::vector<double> added_;
    std::vector<int32_t> gap_;
    std::vector<size_t> place_;
    std::vector<int32_t> trial_, open_;
    std::vector<std::pair<int32_t, int32_t>> barred_;  // the zones and gaps banned at the hours of these
};

struct Days {
    std::vector<Trip> trips;  // by worker; the tour is the worker
    std::vector<int32_t> order;
    std::vector<uint8_t> what;
    std::vector<int32_t> loaded;  // the depot that gave each worker parcels, -1 for none
};

// The days of all workers. Those of a depot take its parcels in turn, and depots run in parallel: first the workers who
// start at each, then those who start elsewhere, at the nearest depot with parcels left
inline Days gig(const Gig& g) {
    const Workers& v = g.workers;
    const int64_t at_depots = g.starts[g.n_depots];
    std::vector<std::vector<Step>> found(v.n);
    std::vector<int64_t> left(g.n_depots);
    Days out;
    out.loaded.assign(v.n, -1);
    for (int64_t o = 0; o < g.n_depots; ++o)
        left[o] = std::accumulate(g.left + g.cells[o], g.left + g.cells[o + 1], int64_t{0});
    const auto run = [&](int64_t w, Takers* takers, int64_t o) {
        Day day;
        if (!fixed_day(g, w, day)) return;
        if (takers && left[o]) takers->fill(day, w >= at_depots);
        if (day.taken) {
            left[o] -= day.taken;
            out.loaded[w] = static_cast<int32_t>(o);
        }
        write(g, day, found[w]);
    };
    const auto turns = [&](const std::vector<std::vector<int64_t>>& of_depot) {
#pragma omp parallel for schedule(dynamic, 1)
        for (int64_t o = 0; o < g.n_depots; ++o) {
            Takers takers(g, o);
            for (const int64_t w : of_depot[o]) run(w, &takers, o);
        }
    };
    std::vector<std::vector<int64_t>> of_depot(g.n_depots);
    for (int64_t o = 0; o < g.n_depots; ++o) {
        of_depot[o].resize(g.starts[o + 1] - g.starts[o]);
        std::iota(of_depot[o].begin(), of_depot[o].end(), g.starts[o]);
    }
    turns(of_depot);
    for (auto& of : of_depot) of.clear();
    std::vector<int64_t> alone;  // those with no parcels to take
    for (int64_t w = at_depots; w < v.n; ++w) {
        int64_t nearest = -1;
        float minutes = std::numeric_limits<float>::infinity();
        const float* from = v.kinds[v.kind[w]].free_flow + v.place[w] * v.roads(w).n_zones;
        for (int64_t o = 0; o < g.n_depots; ++o)
            if (left[o] && from[g.depot[o]] < minutes && g.may_go(w, g.depot[o])) {
                nearest = o;
                minutes = from[g.depot[o]];
            }
        if (nearest < 0)
            alone.push_back(w);
        else
            of_depot[nearest].push_back(w);
    }
    turns(of_depot);
#pragma omp parallel for schedule(dynamic, 64)
    for (int64_t i = 0; i < static_cast<int64_t>(alone.size()); ++i) run(alone[i], nullptr, -1);

    for (const auto& of : found)
        for (const Step& step : of) {
            out.trips.push_back(step.trip);
            out.order.push_back(step.order);
            out.what.push_back(step.what);
        }
    return out;
}

}  // namespace simplefreight
