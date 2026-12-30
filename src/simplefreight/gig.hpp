// The tours of gig workers, who take parcels of a depot with a car of their own before its vans bring the rest
#pragma once

#include <algorithm>
#include <cstdint>
#include <limits>
#include <vector>

#include "tours.hpp"

namespace simplefreight {

struct Gig {
    Roads roads;
    const float* free_flow;  // [zones, zones], that a tour is made on, and then checked at the times of its hours
    int32_t max_stops;
    double stop_minutes;
    double max_minutes;  // from home to home
    double range;        // km of electric cars
    // By worker, those of a depot in turn
    const int32_t* home;
    const uint8_t* electric;
    const double* start;
    // By depot
    const int32_t* depot;    // its zone
    const int64_t* workers;  // [depots + 1], the first of each
    const int64_t* cells;    // [depots + 1], the first of the zones with stops of each
    // By zone with stops of a depot
    const int32_t* zone;
    const uint8_t* only;  // whether the vans of the depot may not go there
    int32_t* left;        // the stops, less those that workers take
};

// The tours of the workers of a depot. Each in turn starts with the way from the depot home, and puts the zone that adds
// least to it where it adds least, with all its stops that fit. Zones where the vans may not go come first
class Takers {
public:
    Takers(const Gig& gig, int64_t o)
        : g_(gig), depot_(gig.depot[o]), n_(static_cast<int32_t>(gig.cells[o + 1] - gig.cells[o])),
          zone_(gig.zone + gig.cells[o]), only_(gig.only + gig.cells[o]), left_(gig.left + gig.cells[o]), added_(n_),
          place_(n_) {}

    void work(int64_t w, std::vector<Trip>& trips) {
        w_ = w;
        stops_.clear();
        if (day(stops_) != FITS) return;
        open_.clear();
        for (int32_t k = 0; k < n_; ++k)
            if (left_[k] && may_go(zone_[k])) {
                open_.push_back(k);
                look(k);
            }
        for (const bool only : {true, false})
            while (add(only)) {
            }
        if (!stops_.empty()) day(stops_, &trips);
    }

private:
    enum Day { FITS, TOO_LONG, SHUT };

    // Whether a zone is open in some period of the hours that the worker has
    bool may_go(int32_t zone) const {
        const double start = g_.start[w_], end = start + g_.max_minutes;
        for (double clock = start; clock < end; clock += 60.0)
            if (!g_.roads.shut(g_.electric[w_], g_.roads.period(clock), zone)) return true;
        return false;
    }

    double time(int32_t from, int32_t to) const { return g_.free_flow[from * g_.roads.n_zones + to]; }
    int32_t before(size_t place) const { return place ? stops_[place - 1] : depot_; }
    int32_t after(size_t place) const { return place < stops_.size() ? stops_[place] : g_.home[w_]; }

    // Where a zone adds the fewest free-flow minutes to the tour
    void look(int32_t k) {
        added_[k] = std::numeric_limits<double>::infinity();
        for (size_t place = 0; place <= stops_.size(); ++place) look(k, place);
    }
    void look(int32_t k, size_t place) {
        const int32_t from = before(place), to = after(place), zone = zone_[k];
        if (place && place < stops_.size() && from == to) return;
        const double more = time(from, zone) + time(zone, to) - time(from, to);
        if (more < added_[k]) {
            added_[k] = more;
            place_[k] = place;
        }
    }

    // What a day with these stops is like, at the times and with the bans of its hours
    Day day(const std::vector<int32_t>& stops, std::vector<Trip>* trips = nullptr) const {
        const Roads& r = g_.roads;
        const bool electric = g_.electric[w_];
        const int32_t home = g_.home[w_], tour = static_cast<int32_t>(w_);
        const double start = g_.start[w_];
        const int p = r.period(start);
        const int64_t cell = home * r.n_zones + depot_;
        if (r.shut(electric, p, home) || r.shut(electric, p, depot_)) return SHUT;
        if (trips) trips->push_back({tour, home, depot_, start});
        const Driven way = drive(r, electric, depot_, stops.data(), static_cast<int64_t>(stops.size()), g_.stop_minutes,
                                 start + r.time[p][cell], trips, tour, home);
        if (way.end < 0.0) return SHUT;
        const bool far = electric && r.distance[p][cell] + way.km > g_.range;
        return far || !(way.end - start <= g_.max_minutes) ? TOO_LONG : FITS;
    }

    // Take stops of one more zone, false once no other fits
    bool add(bool only) {
        while (static_cast<int32_t>(stops_.size()) < g_.max_stops) {
            size_t best = open_.size();
            for (size_t i = 0; i < open_.size(); ++i)
                if (static_cast<bool>(only_[open_[i]]) == only &&
                    (best == open_.size() || added_[open_[i]] < added_[open_[best]]))
                    best = i;
            if (best == open_.size()) return false;
            const int32_t k = open_[best], zone = zone_[k];
            open_[best] = open_.back();
            open_.pop_back();
            // As many as fit, between those that do and the fewest that don't
            int32_t fit = 0, over = std::min(left_[k], g_.max_stops - static_cast<int32_t>(stops_.size())) + 1;
            const size_t place = place_[k];
            Day last = FITS;
            for (int32_t n = over - 1; over - fit > 1; n = (fit + over) / 2) {
                trial_ = stops_;
                trial_.insert(trial_.begin() + place, n, zone);
                last = day(trial_);
                (last == FITS ? fit : over) = n;
            }
            if (!fit && last == TOO_LONG) return false;  // all the others add more
            if (!fit) continue;
            stops_.insert(stops_.begin() + place, fit, zone);
            left_[k] -= fit;
            for (const int32_t j : open_) {
                if (place_[j] == place) {
                    look(j);
                } else {
                    if (place_[j] > place) place_[j] += fit;
                    look(j, place);
                    look(j, place + fit);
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
    int64_t w_ = 0;
    std::vector<double> added_;
    std::vector<size_t> place_;
    std::vector<int32_t> stops_, trial_, open_;
};

// The trips of the workers, whose tours have the number of the worker
inline std::vector<Trip> gig(const Gig& g, int64_t n_depots) {
    std::vector<std::vector<Trip>> found(n_depots);
#pragma omp parallel for schedule(dynamic, 1)
    for (int64_t o = 0; o < n_depots; ++o) {
        Takers takers(g, o);
        for (int64_t w = g.workers[o]; w < g.workers[o + 1]; ++w) takers.work(w, found[o]);
    }
    std::vector<Trip> trips;
    for (const auto& of : found) trips.insert(trips.end(), of.begin(), of.end());
    return trips;
}

}  // namespace simplefreight
