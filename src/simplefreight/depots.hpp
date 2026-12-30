// Where to put depots that nobody has listed
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <vector>

namespace simplefreight {

// The sites for `number` more depots, besides those of `chosen`, that keep the parcels times the square root of their
// minutes from the nearest depot least. The root cares less for the farthest zones than the minutes would, and has more
// depots where parcels are dense, as real networks do.
//
// One by one, each where it saves most, and then the best move of one of them as long as there is one (Teitz and Bart,
// 1968), with the savings of all moves of a depot to a site from one pass over the zones (Whitaker, 1983)
inline std::vector<int32_t> locate(int64_t n_zones, const float* time, const double* parcels, const int32_t* sites,
                                   int64_t n_sites, std::vector<int32_t> chosen, int64_t number) {
    constexpr float FAR = 1e6f;  // minutes, where there is no path
    const auto cost = [=](int64_t o, int64_t j) {
        return static_cast<double>(std::sqrt(std::min(time[o * n_zones + j], FAR)));
    };
    const int32_t n_known = static_cast<int32_t>(chosen.size());
    std::vector<double> first(n_zones), second(n_zones);  // the costs of the two nearest depots
    std::vector<int32_t> nearest(n_zones);                // the index in `chosen` of the first
    std::vector<uint8_t> taken(n_zones);

    const auto assign = [&]() {
        std::fill(first.begin(), first.end(), 2.0 * std::sqrt(FAR));
        std::fill(second.begin(), second.end(), 2.0 * std::sqrt(FAR));
        std::fill(taken.begin(), taken.end(), 0);
        for (int32_t d = 0; d < static_cast<int32_t>(chosen.size()); ++d) {
            taken[chosen[d]] = 1;
            for (int64_t j = 0; j < n_zones; ++j) {
                const double c = cost(chosen[d], j);
                if (c < first[j]) {
                    second[j] = first[j];
                    first[j] = c;
                    nearest[j] = d;
                } else {
                    second[j] = std::min(second[j], c);
                }
            }
        }
    };

    struct Move {
        double saving = -std::numeric_limits<double>::infinity();
        int32_t from = -1;  // the depot that moves
    };
    std::vector<Move> moves(n_sites);
    // The best site and, with `move`, the depot to move there. Ties go to the first site
    const auto best = [&](bool move) {
#pragma omp parallel for schedule(static)
        for (int64_t s = 0; s < n_sites; ++s) {
            moves[s] = Move();
            if (taken[sites[s]]) continue;
            double gain = 0.0;
            std::vector<double> loss(move ? chosen.size() : 0);  // of the zones of each depot that leaves
            for (int64_t j = 0; j < n_zones; ++j) {
                const double c = cost(sites[s], j);
                if (c < first[j])
                    gain += parcels[j] * (first[j] - c);
                else if (move)
                    loss[nearest[j]] += parcels[j] * (std::min(second[j], c) - first[j]);
            }
            if (move) {
                const auto least = std::min_element(loss.begin() + n_known, loss.end());
                moves[s] = {gain - *least, static_cast<int32_t>(least - loss.begin())};
            } else {
                moves[s] = {gain, -1};
            }
        }
        return std::max_element(moves.begin(), moves.end(),
                                [](const Move& a, const Move& b) { return a.saving < b.saving; }) -
               moves.begin();
    };

    assign();
    for (int64_t k = 0; k < number; ++k) {
        chosen.push_back(sites[best(false)]);
        assign();
    }
    while (number > 0) {
        double total = 0.0;
        for (int64_t j = 0; j < n_zones; ++j) total += parcels[j] * first[j];
        const int64_t s = best(true);
        if (!(moves[s].saving > 1e-9 * total)) break;
        chosen[moves[s].from] = sites[s];
        assign();
    }
    return chosen;
}

}  // namespace simplefreight
