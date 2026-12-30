// Who works today: people for each depot, or for each zone of senders of orders, more likely the nearer they live
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <utility>
#include <vector>

#include "tours.hpp"

namespace simplefreight {

struct People {
    int64_t n;
    const int64_t* household;  // [n], its row
    const double* draw;        // [n], uniform
    // By household
    int64_t n_households;
    const int32_t* zone;
    const uint8_t* electric;
    uint8_t* at_home;  // 0 for those with a worker already, or without anybody who may be one
};

struct Jobs {
    Roads roads;
    const float* free_flow;   // [zones, zones]
    const float* longest;     // [zones, zones], the km in the period in which they are most
    const uint8_t* starts;    // [periods], whether workers may start in them
    double time_coef;         // per minute from home
    double stop_minutes;
    double max_minutes;       // from home to home, with a stop
    double range;             // km of electric vehicles
    int64_t n_depots;
    const int32_t* depot;    // [n_depots], its zone
    const int64_t* wanted;   // [n_depots], workers
};

struct Hired {
    std::vector<int64_t> person, depot;  // rows
};

// The likeliest people for each depot in turn, by coef * minutes + gumbel. People whose homes have the same zone and fuel
// only differ in their draw, so each of these groups is a heap of its people by draw, and a depot has one of the groups
inline Hired hire(const Jobs& j, const People& p) {
    const int64_t Z = j.roads.n_zones, n_groups = 2 * Z, batch = 64;
    constexpr float NEVER_THERE = -std::numeric_limits<float>::infinity();
    const auto group = [&](int64_t person) {
        const int64_t h = p.household[person];
        return p.electric[h] * Z + p.zone[h];
    };
    std::vector<int64_t> first(n_groups + 1, 0), end(n_groups);
    for (int64_t i = 0; i < p.n; ++i) first[group(i) + 1] += p.at_home[p.household[i]];
    for (int64_t g = 0; g < n_groups; ++g) first[g + 1] += first[g];
    std::copy_n(first.begin(), n_groups, end.begin());
    std::vector<int64_t> people(first[n_groups]);
    for (int64_t i = 0; i < p.n; ++i)
        if (p.at_home[p.household[i]]) people[end[group(i)]++] = i;
    const auto less = [&](int64_t a, int64_t b) { return p.draw[a] < p.draw[b] || (p.draw[a] == p.draw[b] && a > b); };
#pragma omp parallel for schedule(dynamic, 64)
    for (int64_t g = 0; g < n_groups; ++g) std::make_heap(people.begin() + first[g], people.begin() + end[g], less);

    // The draw of the likeliest of a group who is still at home, once those before are taken out
    const auto top = [&](int64_t g) {
        while (end[g] > first[g] && !p.at_home[p.household[people[first[g]]]]) {
            std::pop_heap(people.begin() + first[g], people.begin() + end[g], less);
            --end[g];
        }
        return end[g] > first[g] ? -std::log(-std::log(p.draw[people[first[g]]])) : -INFINITY;
    };
    std::vector<double> best(n_groups);
    for (int64_t g = 0; g < n_groups; ++g) best[g] = top(g);

    const auto near = [&](int64_t g, int64_t depot) {
        const int64_t home = g % Z, electric = g / Z, there = home * Z + depot, back = depot * Z + home;
        if (j.free_flow[there] + j.free_flow[back] + j.stop_minutes > j.max_minutes) return NEVER_THERE;
        if (electric && j.longest[there] + j.longest[back] > j.range) return NEVER_THERE;
        for (int64_t q = 0; q < j.roads.n_periods; ++q)
            if (j.starts[q] && !j.roads.shut(electric, q, home) && !j.roads.shut(electric, q, depot))
                return static_cast<float>(j.time_coef) * j.free_flow[there];
        return NEVER_THERE;
    };
    Hired found;
    std::vector<float> nearness(batch * n_groups);
    std::vector<std::pair<double, int64_t>> open;  // the groups with someone for a depot, by how likely; then the first
    for (int64_t from = 0; from < j.n_depots; from += batch) {
        const int64_t to = std::min(from + batch, j.n_depots);
#pragma omp parallel for schedule(static)
        for (int64_t g = 0; g < n_groups; ++g)
            for (int64_t d = from; d < to; ++d)
                nearness[(d - from) * n_groups + g] = end[g] > first[g] ? near(g, j.depot[d]) : NEVER_THERE;
        for (int64_t d = from; d < to; ++d) {
            const float* now = &nearness[(d - from) * n_groups];
            open.clear();
            for (int64_t g = 0; j.wanted[d] && g < n_groups; ++g)
                if (now[g] + best[g] > -INFINITY) open.push_back({now[g] + best[g], -g});
            std::make_heap(open.begin(), open.end());
            for (int64_t k = 0; k < j.wanted[d] && !open.empty(); ++k) {
                std::pop_heap(open.begin(), open.end());
                const int64_t g = -open.back().second, person = people[first[g]];
                open.pop_back();
                found.person.push_back(person);
                found.depot.push_back(d);
                p.at_home[p.household[person]] = 0;
                best[g] = top(g);
                if (best[g] > -INFINITY) {
                    open.push_back({now[g] + best[g], -g});
                    std::push_heap(open.begin(), open.end());
                }
            }
        }
    }
    return found;
}

}  // namespace simplefreight
