// Orders that gig workers bring from door to door: where each is picked up, and which worker goes. The rules follow the
// meal delivery routing problem of Reyes et al. (2018), but each order gets its worker at once, when it asks for one, and
// goes on its own
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <utility>
#include <vector>

#include "tours.hpp"

namespace simplefreight {

// Zones around that of a pick-up that are searched for a worker before all the others are
constexpr int64_t AROUND = 256;

// The zone where each order is picked up, by its size in the period of the order and exp(coef * minutes from there),
// among those from which it takes at most `longest` minutes; -1 without any. Orders are sorted by period and zone, `to`
inline void origins(const Roads& r, const double* size, double coef, double longest, const uint64_t* alt, int64_t n,
                    const int8_t* period, const int32_t* to, const uint64_t* key, int32_t* zone) {
    const int64_t Z = r.n_zones;
    std::vector<int64_t> first;
    for (int64_t i = 0; i < n; ++i)
        if (!i || to[i] != to[i - 1] || period[i] != period[i - 1]) first.push_back(i);
    first.push_back(n);
#pragma omp parallel
    {
        std::vector<int32_t> open;
        std::vector<uint64_t> open_alt;
        std::vector<double> weight;
#pragma omp for schedule(dynamic, 8)
        for (int64_t g = 0; g < static_cast<int64_t>(first.size()) - 1; ++g) {
            const int64_t i = first[g];
            const float* time = r.time[period[i]] + to[i];
            const double* here = size + period[i] * Z;
            open.clear(), open_alt.clear(), weight.clear();
            for (int64_t j = 0; j < Z; ++j)
                if (here[j] > 0.0 && time[j * Z] <= longest) {
                    open.push_back(static_cast<int32_t>(j));
                    open_alt.push_back(alt[j]);
                    weight.push_back(here[j] * std::exp(coef * time[j * Z]));
                }
            const auto m = static_cast<int64_t>(open.size());
            choose(m, weight.data(), open_alt.data(), key + i, first[g + 1] - i, zone + i);
            for (int64_t k = i; k < first[g + 1]; ++k)
                if (zone[k] >= 0) zone[k] = open[zone[k]];
        }
    }
}

// What the vehicles of a class drive on, and how far they get
struct Kind {
    Roads roads;
    const float* free_flow;  // [zones, zones], without congestion
    const float* longest;    // [zones, zones], the km in the period in which they are most
    double range;            // km of electric vehicles
};

// Gig workers, each with a vehicle of one of the kinds, from home to home
struct Workers {
    const Kind* kinds;
    int64_t n_kinds, n;
    const int32_t* kind;  // [n], of each
    const int32_t* home;
    const int32_t* place;  // where they go first
    const uint8_t* electric;
    const double* start;
    const double* max_minutes;  // from leaving home until they are back

    const Roads& roads(int64_t w) const { return kinds[kind[w]].roads; }
    bool shut(int64_t w, double clock, int32_t zone) const {
        return roads(w).shut(electric[w], roads(w).period(clock), zone);
    }
    double time(int64_t w, double clock, int32_t from, int32_t to) const {
        return roads(w).time[roads(w).period(clock)][from * roads(w).n_zones + to];
    }
    double km(int64_t w, double clock, int32_t from, int32_t to) const {
        return roads(w).distance[roads(w).period(clock)][from * roads(w).n_zones + to];
    }
    // The first time from `clock` when a zone is open to a worker, within a day
    double opens(int64_t w, double clock, int32_t zone) const {
        for (int hour = 0; hour < 24 && shut(w, clock, zone); ++hour) clock = 60.0 * (std::floor(clock / 60.0) + 1.0);
        return clock;
    }
    // Whether a worker can set out, and when they are then at their place
    bool sets_out(int64_t w, double& there) const {
        there = start[w] + time(w, start[w], home[w], place[w]);
        return !shut(w, start[w], home[w]) && !shut(w, start[w], place[w]) && std::isfinite(there);
    }
};

// Orders, in order of when they ask for a worker
struct Orders {
    int64_t n;
    const int32_t* from;
    const int32_t* to;
    const double* call;
    const double* pickup_minutes;
    const double* stop_minutes;  // at the door
    const double* max_minutes;   // from when it asks for a worker until it is at the door
};

// Which worker takes which order, in the order in which they are given out
struct Assigned {
    std::vector<int32_t> worker, order;
    std::vector<double> arrive;  // of the worker at the pick-up
    std::vector<uint8_t> done;   // by order
};

// Gives each order to the worker who would be the first to pick it up: one who waits where the last delivery ended, or
// who is about to be done with it. One takes it only who is then home by the end of their hours
class Dispatch {
public:
    Dispatch(const Workers& workers, const Orders& orders)
        : w_(workers), o_(orders), Z_(workers.kinds[0].roads.n_zones), K_(workers.n_kinds),
          around_(std::min(AROUND, Z_)), free_(workers.n), km_(workers.n), zone_(workers.n), waiting_(K_ * Z_),
          soonest_(K_ * Z_, NEVER), present_(K_), near_at_(Z_, -1) {
        out_.done.assign(o_.n, 0);
    }

    Assigned run() {
        for (int64_t c = 0; c < w_.n; ++c) begin(static_cast<int32_t>(c));
        for (int64_t o = 0; o < o_.n; ++o)
            shortest_ = std::min(shortest_, o_.pickup_minutes[o] + o_.stop_minutes[o]);
        const Roads& r = w_.kinds[0].roads;
        for (int64_t i = 0, end; i < o_.n; i = end) {
            const int p = r.period(o_.call[i]);
            for (end = i + 1; end < o_.n && r.period(o_.call[end]) == p;) ++end;
            look_around(p, i, end);
            for (int64_t o = i; o < end; ++o) give(static_cast<int32_t>(o), p);
        }
        return std::move(out_);
    }

private:
    static constexpr double NEVER = std::numeric_limits<double>::infinity();
    struct End {
        double clock, km;
        bool late;  // the deadline of the order, rather than a ban, the hours or the range, is what it misses
        bool fits() const { return clock >= 0.0; }
    };
    struct Found {
        int32_t worker = -1;
        double depart = 0.0, arrive = NEVER;
        End end{};
    };

    // Workers of a kind wait in a zone in the order in which they are done with what they have
    void wait(int32_t c) {
        const int64_t at = w_.kind[c] * Z_ + zone_[c];
        auto& here = waiting_[at];
        here.insert(std::upper_bound(here.begin(), here.end(), free_[c],
                                     [&](double clock, int32_t other) { return clock < free_[other]; }),
                    c);
        soonest_[at] = free_[here.front()];
    }
    void stop_waiting(int32_t c) {
        const int64_t at = w_.kind[c] * Z_ + zone_[c];
        auto& here = waiting_[at];
        here.erase(std::find(here.begin(), here.end(), c));
        soonest_[at] = here.empty() ? NEVER : free_[here.front()];
    }

    void begin(int32_t c) {
        if (!w_.sets_out(c, free_[c])) return;
        zone_[c] = w_.place[c];
        km_[c] = w_.km(c, w_.start[c], w_.home[c], w_.place[c]);
        present_[w_.kind[c]] = 1;
        wait(c);
    }

    // What it takes to bring an order to its door, from when the worker leaves with it
    End bring(int32_t c, int32_t o, double leave, double so_far) const {
        constexpr End NO{-1.0, 0.0, false}, LATE{-1.0, 0.0, true};
        const int32_t from = o_.from[o], to = o_.to[o], home = w_.home[c];
        if (w_.shut(c, leave, to)) return NO;
        double clock = leave + w_.time(c, leave, from, to);
        if (!(clock <= o_.call[o] + o_.max_minutes[o])) return LATE;
        clock += o_.stop_minutes[o];
        const double off = w_.opens(c, clock, home);
        if (w_.shut(c, off, home) || !(off + w_.time(c, off, to, home) - w_.start[c] <= w_.max_minutes[c])) return NO;
        if (w_.electric[c]) {  // the km count only for the range
            const Kind& kind = w_.kinds[w_.kind[c]];
            so_far += w_.km(c, leave, from, to);
            if (!(so_far + kind.longest[to * Z_ + home] <= kind.range)) return NO;
        }
        return {clock, so_far, false};
    }

    // The zones nearest to those with pick-ups among orders of a period, from the nearest on, for each kind of vehicle.
    // The search goes by these times also for workers who leave once the next period has begun, and may miss one who is
    // then a little faster
    void look_around(int p, int64_t first, int64_t last) {
        std::vector<int32_t> pickups;
        std::fill(near_at_.begin(), near_at_.end(), -1);
        for (int64_t o = first; o < last; ++o)
            if (near_at_[o_.from[o]] < 0) {
                near_at_[o_.from[o]] = static_cast<int32_t>(pickups.size());
                pickups.push_back(o_.from[o]);
            }
        near_.resize(pickups.size() * K_ * around_);
#pragma omp parallel
        {
            std::vector<std::pair<float, int32_t>> all(Z_);
#pragma omp for schedule(dynamic, 16)
            for (int64_t i = 0; i < static_cast<int64_t>(pickups.size()) * K_; ++i) {
                const int64_t k = i % K_;
                if (!present_[k]) continue;
                const float* time = w_.kinds[k].roads.time[p];
                for (int64_t z = 0; z < Z_; ++z) all[z] = {time[z * Z_ + pickups[i / K_]], static_cast<int32_t>(z)};
                std::partial_sort(all.begin(), all.begin() + around_, all.end());
                std::copy_n(all.begin(), around_, near_.begin() + i * around_);
            }
        }
    }

    // The worker of a kind and zone who may take an order first, if that is before the best one so far
    void look(int64_t k, int32_t zone, int32_t o, Found& best) {
        auto& here = waiting_[k * Z_ + zone];
        const double now = o_.call[o];
        for (size_t i = 0; i < here.size();) {
            const int32_t c = here[i];
            const double depart = std::max(now, free_[c]), off = w_.start[c] + w_.max_minutes[c];
            if (depart + shortest_ > off) {  // no time for any order, now or later
                here.erase(here.begin() + i);
                soonest_[k * Z_ + zone] = here.empty() ? NEVER : free_[here.front()];
                continue;
            }
            const double arrive = depart + w_.time(c, depart, zone, o_.from[o]);
            if (!(arrive < best.arrive)) return;  // nor do those who are done later
            ++i;
            if (arrive > off || w_.shut(c, depart, o_.from[o])) continue;
            const double so_far = w_.electric[c] ? km_[c] + w_.km(c, depart, zone, o_.from[o]) : 0.0;
            const End end = bring(c, o, arrive + o_.pickup_minutes[o], so_far);
            if (end.fits()) best = {c, depart, arrive, end};
            if (end.fits() || end.late) return;  // those who leave later are no sooner, nor less late
        }
    }

    void search(int64_t k, int32_t o, int p, Found& best) {
        const double now = o_.call[o];
        const double* soonest = &soonest_[k * Z_];
        const auto* near = &near_[(near_at_[o_.from[o]] * K_ + k) * around_];
        for (int64_t i = 0; i < around_; ++i) {
            if (now + near[i].first >= best.arrive) return;
            if (std::max(now, soonest[near[i].second]) + near[i].first < best.arrive) look(k, near[i].second, o, best);
        }
        const float beyond = near[around_ - 1].first;
        for (int64_t z = 0; around_ < Z_ && z < Z_; ++z)
            if (std::max(now, soonest[z]) + beyond < best.arrive) {
                const float way = w_.kinds[k].roads.time[p][z * Z_ + o_.from[o]];
                if (way >= beyond && std::max(now, soonest[z]) + way < best.arrive)
                    look(k, static_cast<int32_t>(z), o, best);
            }
    }

    void give(int32_t o, int p) {
        // Nobody who is at the pick-up later than this can be at the door in time, whenever they leave with it
        double way = NEVER;
        for (int64_t k = 0; k < K_; ++k)
            for (int64_t q = 0; present_[k] && q < w_.kinds[k].roads.n_periods; ++q)
                way = std::min(way, double(w_.kinds[k].roads.time[q][o_.from[o] * Z_ + o_.to[o]]));
        const double latest = o_.call[o] + o_.max_minutes[o] - o_.pickup_minutes[o];
        Found found;
        found.arrive = std::min(latest, latest - way + 1e-6);
        for (int64_t k = 0; k < K_; ++k)
            if (present_[k]) search(k, o, p, found);
        const int32_t c = found.worker;
        if (c < 0) return;
        stop_waiting(c);
        out_.worker.push_back(c);
        out_.order.push_back(o);
        out_.arrive.push_back(found.arrive);
        out_.done[o] = 1;
        zone_[c] = o_.to[o];
        free_[c] = found.end.clock;
        km_[c] = found.end.km;
        wait(c);
    }

    const Workers& w_;
    const Orders& o_;
    int64_t Z_, K_, around_;
    double shortest_ = NEVER;  // minutes that any order takes, at least
    // By worker: when and where they are done with what they have, and their km by then
    std::vector<double> free_, km_;
    std::vector<int32_t> zone_;
    std::vector<std::vector<int32_t>> waiting_;    // the workers by kind and zone
    std::vector<double> soonest_;                  // when the first of these is done
    std::vector<uint8_t> present_;                 // whether there are workers of each kind
    std::vector<int32_t> near_at_;                 // by zone, the position of its pick-ups in near_
    std::vector<std::pair<float, int32_t>> near_;  // [pickups, kinds, around], the minutes from the zones around each
    Assigned out_;
};

inline Assigned dispatch(const Workers& workers, const Orders& orders) { return Dispatch(workers, orders).run(); }

}  // namespace simplefreight
