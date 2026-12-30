// Orders that couriers bring from door to door: where each is picked up, and which courier goes. The rules follow the
// meal delivery routing problem of Reyes et al. (2018), but each order gets its courier at once, when it asks for one
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <numeric>
#include <vector>

#include "tours.hpp"

namespace simplefreight {

// Zones around that of a pick-up that are searched for a courier before all the others are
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

struct OnDemand {
    Roads roads;
    const float* longest;  // [zones, zones], the km in the period in which they are most
    int32_t max_orders;    // that a courier takes at once
    double pickup_minutes;
    double stop_minutes;
    double max_minutes;  // from when an order asks for a courier until it is there
    double range;        // km of electric vehicles
    // By courier
    int64_t n_couriers;
    const int32_t* home;
    const int32_t* place;  // where they wait for their first order
    const uint8_t* electric;
    const double* start;
    const double* shift;  // minutes
    // By order, in order of when they ask for a courier
    int64_t n_orders, n_senders;
    const int32_t* from;
    const int32_t* sender;
    const int32_t* to;
    const double* call;
};

struct Brought {
    std::vector<Trip> trips;      // the tour is the courier
    std::vector<int32_t> order;   // of each trip, -1 for those to the first place and home
    std::vector<uint8_t> pickup;  // whether it goes to pick the order up
    std::vector<float> waited;    // minutes from when the order asks for a courier until it is there
    std::vector<uint8_t> done;    // by order
};

// Gives each order to the courier who would be the first to pick it up: one who waits where the last delivery ended, or
// who is about to be done with it. If one is still to leave the same sender, and takes less time for the way on from the
// other customers than another courier for the whole of it, that one takes it along
class Dispatch {
public:
    explicit Dispatch(const OnDemand& d)
        : d_(d), r_(d.roads), Z_(d.roads.n_zones), around_(std::min(AROUND, Z_)), free_(d.n_couriers), km_(d.n_couriers), zone_(d.n_couriers),
          load_of_(d.n_couriers, -1), load_from_(d.n_senders, -1), next_(d.n_orders, -1), waiting_(Z_),
          soonest_(Z_, NEVER), near_at_(Z_, -1) {
        out_.done.assign(d.n_orders, 0);
    }

    Brought run() {
        for (int64_t c = 0; c < d_.n_couriers; ++c) begin(static_cast<int32_t>(c));
        for (int64_t i = 0, end; i < d_.n_orders; i = end) {
            const int p = r_.period(d_.call[i]);
            for (end = i + 1; end < d_.n_orders && r_.period(d_.call[end]) == p;) ++end;
            look_around(p, i, end);
            for (int64_t o = i; o < end; ++o) give(static_cast<int32_t>(o), p);
        }
        write();
        return std::move(out_);
    }

private:
    static constexpr double NEVER = std::numeric_limits<double>::infinity();
    struct Load {
        int32_t courier, first, n;  // its first order, and how many
        double depart, leave;       // to the sender, and from there
        double km;                  // of the courier when leaving it
    };
    struct End {
        double clock, km;
        bool late;  // the deadline of an order, rather than a ban or the range, is what it misses
        bool fits() const { return clock >= 0.0; }
    };
    struct Found {
        int32_t courier = -1;
        double depart = 0.0, arrive = NEVER;
        End end{};
    };

    double time(double clock, int32_t from, int32_t to) const { return r_.time[r_.period(clock)][from * Z_ + to]; }
    double km(double clock, int32_t from, int32_t to) const { return r_.distance[r_.period(clock)][from * Z_ + to]; }
    bool shut(int32_t c, double clock, int32_t zone) const { return r_.shut(d_.electric[c], r_.period(clock), zone); }

    // Couriers wait in the order in which they are done with what they have
    void wait(int32_t c) {
        auto& here = waiting_[zone_[c]];
        here.insert(std::upper_bound(here.begin(), here.end(), free_[c],
                                     [&](double clock, int32_t other) { return clock < free_[other]; }),
                    c);
        soonest_[zone_[c]] = free_[here.front()];
    }
    void stop_waiting(int32_t c) {
        auto& here = waiting_[zone_[c]];
        const auto at = std::find(here.begin(), here.end(), c);
        if (at != here.end()) here.erase(at);
        soonest_[zone_[c]] = here.empty() ? NEVER : free_[here.front()];
    }

    void begin(int32_t c) {
        const double start = d_.start[c], way = time(start, d_.home[c], d_.place[c]);
        if (shut(c, start, d_.home[c]) || shut(c, start, d_.place[c]) || !std::isfinite(way)) return;
        zone_[c] = d_.place[c];
        free_[c] = start + way;
        km_[c] = km(start, d_.home[c], d_.place[c]);
        wait(c);
    }

    // What it takes to bring orders of a sender to their customers one after the other, from when the courier leaves
    End bring(int32_t c, double clock, double so_far, int32_t from, const int32_t* orders, size_t n) const {
        constexpr End NO{-1.0, 0.0, false}, LATE{-1.0, 0.0, true};
        for (size_t k = 0; k < n; ++k) {
            const int32_t o = orders[k], to = d_.to[o];
            if (shut(c, clock, to)) return NO;
            so_far += km(clock, from, to);
            clock += time(clock, from, to);
            if (!(clock <= d_.call[o] + d_.max_minutes)) return LATE;
            clock += d_.stop_minutes;
            from = to;
        }
        if (!std::isfinite(time(clock, from, d_.home[c]))) return NO;
        if (d_.electric[c] && !(so_far + d_.longest[from * Z_ + d_.home[c]] <= d_.range)) return NO;
        return {clock, so_far, false};
    }

    // The zones nearest to those with pick-ups among orders of a period, from the nearest on. The search goes by these
    // times also for couriers who leave once the next period has begun, and may miss one who is then a little faster
    void look_around(int p, int64_t first, int64_t last) {
        std::vector<int32_t> pickups;
        std::fill(near_at_.begin(), near_at_.end(), -1);
        for (int64_t o = first; o < last; ++o)
            if (near_at_[d_.from[o]] < 0) {
                near_at_[d_.from[o]] = static_cast<int32_t>(pickups.size());
                pickups.push_back(d_.from[o]);
            }
        near_.resize(pickups.size() * around_);
#pragma omp parallel
        {
            std::vector<std::pair<float, int32_t>> all(Z_);
#pragma omp for schedule(dynamic, 16)
            for (int64_t i = 0; i < static_cast<int64_t>(pickups.size()); ++i) {
                for (int64_t z = 0; z < Z_; ++z)
                    all[z] = {r_.time[p][z * Z_ + pickups[i]], static_cast<int32_t>(z)};
                std::partial_sort(all.begin(), all.begin() + around_, all.end());
                std::copy_n(all.begin(), around_, near_.begin() + i * around_);
            }
        }
    }

    // The courier of a zone who may take an order first, if that is before the best one so far
    void look(int32_t zone, int32_t o, Found& best) {
        auto& here = waiting_[zone];
        const double now = d_.call[o];
        for (size_t i = 0; i < here.size();) {
            const int32_t c = here[i];
            const double depart = std::max(now, free_[c]), off = d_.start[c] + d_.shift[c];
            if (depart > off) {  // no more pick-ups, and none at any later time
                here.erase(here.begin() + i);
                soonest_[zone] = here.empty() ? NEVER : free_[here.front()];
                continue;
            }
            const double arrive = depart + time(depart, zone, d_.from[o]);
            if (!(arrive < best.arrive)) return;  // nor do those who are done later
            ++i;
            if (arrive > off || shut(c, depart, d_.from[o])) continue;
            const double so_far = km_[c] + km(depart, zone, d_.from[o]);
            const End end = bring(c, arrive + d_.pickup_minutes, so_far, d_.from[o], &o, 1);
            if (end.fits()) best = {c, depart, arrive, end};
            if (end.fits() || end.late) return;  // those who leave later are no sooner, nor less late
        }
    }

    Found search(int32_t o, int p) {
        Found best;
        const double now = d_.call[o], latest = d_.max_minutes - d_.pickup_minutes;
        best.arrive = now + latest;
        const auto* near = &near_[near_at_[d_.from[o]] * around_];
        for (int64_t i = 0; i < around_; ++i) {
            if (now + near[i].first >= best.arrive) return best;
            if (std::max(now, soonest_[near[i].second]) + near[i].first < best.arrive) look(near[i].second, o, best);
        }
        const float beyond = near[around_ - 1].first;
        for (int64_t z = 0; around_ < Z_ && z < Z_; ++z)
            if (std::max(now, soonest_[z]) + beyond < best.arrive) {
                const float way = r_.time[p][z * Z_ + d_.from[o]];
                if (way >= beyond && std::max(now, soonest_[z]) + way < best.arrive) look(static_cast<int32_t>(z), o, best);
            }
        return best;
    }

    void give(int32_t o, int p) {
        const Found found = search(o, p);
        if (join(o, found)) return;
        if (found.courier < 0) return;
        const int32_t c = found.courier;
        stop_waiting(c);
        const double leave = found.arrive + d_.pickup_minutes;
        const double there = km_[c] + km(found.depart, zone_[c], d_.from[o]);
        load_of_[c] = load_from_[d_.sender[o]] = static_cast<int32_t>(loads_.size());
        loads_.push_back({c, o, 1, found.depart, leave, there});
        done(c, o, found.end);
        out_.done[o] = 1;
    }

    // Leave a courier where the last order goes
    void done(int32_t c, int32_t last, const End& end) {
        zone_[c] = d_.to[last];
        free_[c] = end.clock;
        km_[c] = end.km;
        wait(c);
    }

    // Take an order along with those that a courier is picking up from the same sender
    bool join(int32_t o, const Found& other) {
        const int32_t at = load_from_[d_.sender[o]];
        if (at < 0) return false;
        Load& load = loads_[at];
        const int32_t c = load.courier;
        if (load.n == d_.max_orders || load_of_[c] != at || d_.call[o] > load.leave) return false;
        route_.clear();
        for (int32_t k = load.first; k >= 0; k = next_[k]) route_.push_back(k);
        End best{-1.0, 0.0, false};
        size_t place = 0;
        for (size_t k = 0; k <= route_.size(); ++k) {
            trial_ = route_;
            trial_.insert(trial_.begin() + k, o);
            const End end = bring(c, load.leave, load.km, d_.from[o], trial_.data(), trial_.size());
            if (end.fits() && (!best.fits() || end.clock < best.clock)) best = end, place = k;
        }
        if (!best.fits()) return false;
        const double more = best.clock - free_[c];
        if (other.courier >= 0 && more > other.end.clock - other.depart - d_.pickup_minutes) return false;
        stop_waiting(c);
        route_.insert(route_.begin() + place, o);
        load.first = route_.front();
        ++load.n;
        for (size_t k = 0; k < route_.size(); ++k) next_[route_[k]] = k + 1 < route_.size() ? route_[k + 1] : -1;
        done(c, route_.back(), best);
        out_.done[o] = 1;
        return true;
    }

    void add(int32_t c, int32_t from, int32_t to, double clock, int32_t order, bool pickup) {
        out_.trips.push_back({c, from, to, clock});
        out_.order.push_back(order);
        out_.pickup.push_back(pickup);
        const double waited = clock + time(clock, from, to) - (order >= 0 ? d_.call[order] : 0.0);
        out_.waited.push_back(order >= 0 && !pickup ? static_cast<float>(waited) : std::nanf(""));
    }

    // The trips by courier: to where they wait for their first order, to each sender and its customers, and home
    void write() {
        std::vector<int32_t> by_courier(loads_.size());
        std::iota(by_courier.begin(), by_courier.end(), 0);
        std::stable_sort(by_courier.begin(), by_courier.end(),
                         [&](int32_t a, int32_t b) { return loads_[a].courier < loads_[b].courier; });
        for (size_t i = 0; i < by_courier.size();) {
            const int32_t c = loads_[by_courier[i]].courier, home = d_.home[c];
            int32_t here = d_.place[c];
            add(c, home, here, d_.start[c], -1, false);
            double clock = 0.0;
            for (; i < by_courier.size() && loads_[by_courier[i]].courier == c; ++i) {
                const Load& load = loads_[by_courier[i]];
                add(c, here, d_.from[load.first], load.depart, load.first, true);
                here = d_.from[load.first];
                clock = load.leave;
                for (int32_t o = load.first; o >= 0; o = next_[o]) {
                    add(c, here, d_.to[o], clock, o, false);
                    clock += time(clock, here, d_.to[o]) + d_.stop_minutes;
                    here = d_.to[o];
                }
            }
            // At the end of the shift, or once a ban at home is over
            clock = std::max(clock, d_.start[c] + d_.shift[c]);
            for (int hour = 0; hour < 24 && shut(c, clock, home); ++hour) clock = 60.0 * (std::floor(clock / 60.0) + 1.0);
            add(c, here, home, clock, -1, false);
        }
    }

    const OnDemand& d_;
    const Roads& r_;
    int64_t Z_, around_;
    // By courier: when and where they are done with what they have, and their last load
    std::vector<double> free_, km_;
    std::vector<int32_t> zone_, load_of_;
    std::vector<int32_t> load_from_;              // the last load of each sender
    std::vector<int32_t> next_;                   // the order brought after each one of a load, -1 for none
    std::vector<std::vector<int32_t>> waiting_;   // the couriers by zone
    std::vector<double> soonest_;                 // when the first of these is done
    std::vector<int32_t> near_at_;                // by zone, the position of its pick-ups in near_
    std::vector<std::pair<float, int32_t>> near_;  // [pickups, around], the minutes from the zones around each
    std::vector<Load> loads_;
    std::vector<int32_t> route_, trial_;
    Brought out_;
};

}  // namespace simplefreight
