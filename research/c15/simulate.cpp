// Apply the SAME 500 date permutations across series, cuts and conditions.
// Store the scan-wide distribution in scratch, never a public daily tape.
#include "scan.hpp"

using Draw = array<uint32_t, draws>;
using Replicates = array<double, draws>;
using Medians = array<Replicates, 3>;
struct Source {
    const Mapped<Event> &events;
    const Mapped<Draw> &permutations;
    const Mapped<Daily> &book;
    // Adjacent cases often reuse almost every event. Cache only this series.
    int series = -1;
    std::map<int, Medians> paths;
    const Medians *get(int location) {
        const auto &e = events[location];
        if (e.series != series) {
            series = e.series;
            paths.clear();
        }
        auto found = paths.find(e.ticket);
        if (found != paths.end()) return &found->second;
        const auto &p = permutations[e.ticket];
        if (p[0] == UINT32_MAX) return nullptr;
        Medians &result = paths[e.ticket];
        for (int k = 0; k < draws; ++k) {
            const auto &day = book[p[k]];
            if (day.contract != e.contract) throw std::runtime_error("Mixed contract-years");
            for (int h = 0; h < 3; ++h) result[h][k] = day.paths[h][0];
        }
        return &result;
    }
};

// Tile across replicates to keep the working set small even for broad cells.
bool simulated(Source &source, const Indices &ids, Medians &dest) {
    vector<const Medians *> cache;
    for (int i : ids) {
        auto *p = source.get(i);
        if (!p) return false;
        cache.push_back(p);
    }
    constexpr int width = 16;
    vector<double> scratch(ids.size()*width);
    for (int h = 0; h < 3; ++h) {
        vector<const double *> rows;
        for (size_t i = 0; i < ids.size(); ++i) {
            if (isfinite(source.events[ids[i]].paths[h][0])) {
                rows.push_back((*cache[i])[h].data());
                require(isfinite(rows.back()[0]), "Truncated draw");
            }
        }
        int n = int(rows.size());
        for (int t = 0; t < draws; t += width) {
            int batch = std::min(width, draws-t);
            for (int j = 0; j < n; ++j) {
                const double *x = rows[j] + t;
                for (int k = 0; k < batch; ++k) scratch[k*n+j] = x[k];
            }
            for (int k = 0; k < batch; ++k)
                dest[h][t+k] = median(scratch.data()+k*n, n);
        }
    }
    return true;
}

void run(const fs::path &root, const string &part) {
    auto scratch = root/"scratch";
    Mapped<Event> events(scratch/(part+".events"));
    Mapped<Draw> permutations(scratch/"draws.bin");
    Mapped<Daily> days(scratch/"daily.bin");
    Source source{events, permutations, days, -1, {}};
    CSV result(root/"results"/"grid"/part/"null.csv.gz",
        "series,cut,arm,draws,gap,beats,beats2,beats5,beats10,null_consistent,null_as_strong");
    std::ifstream input(scratch/(part+".cases"), std::ios::binary);
    std::ofstream dist(scratch/(part+".distribution"), std::ios::binary);
    require(input.is_open() && dist.is_open(), "Opening simulation file");
    dist.exceptions(std::ios::badbit | std::ios::failbit);
    Case entry{};
    Indices ids;
    int done = 0, missing_cases = 0;
    while (input.read(reinterpret_cast<char *>(&entry), sizeof(entry))) {
        require(entry.n >= 20 && entry.n <= int(events.size), "Invalid sample length");
        ids.resize(entry.n);
        require(bool(input.read(reinterpret_cast<char *>(ids.data()), ids.size()*sizeof(int))), "Short sample");
        for (int i : ids) if (events[i].series != entry.series)
            throw std::runtime_error("Stale input offsets");
        Medians simulated_medians;
        double gap = common_gap(entry.observed, entry.bounds);
        if (!simulated(source, ids, simulated_medians)) {
            result.cols(entry.series, entry.cut, entry.arm, 0, gap, "", "", "", "", "", "");
            ++missing_cases;
        } else {
            Replicates scores;
            array<uint8_t, draws> consistent;
            int beats = 0, n_consistent = 0, as_strong = 0;
            array<int, 3> marginal{};
            for (int j = 0; j < draws; ++j) {
                Triple med{};
                int total = 0;
                for (int h = 0; h < 3; ++h) {
                    med[h] = simulated_medians[h][j];
                    const auto &b = entry.bounds[h];
                    if (!isfinite(med[h])) throw std::runtime_error("Missing null median");
                    total += read_sign(med[h], 1, b);
                    marginal[h] += std::abs(med[h]-b[1]) < std::abs(entry.observed[h]-b[1]);
                }
                scores[j] = common_gap(med, entry.bounds);
                beats += scores[j] < gap;
                consistent[j] = std::abs(total) == 3;
                n_consistent += consistent[j];
                as_strong += consistent[j] && scores[j] >= gap;
            }
            result.cols(entry.series, entry.cut, entry.arm, draws, gap, beats,
                        marginal[0], marginal[1], marginal[2], n_consistent, as_strong);
            dist.write(reinterpret_cast<char *>(scores.data()), sizeof(scores));
            dist.write(reinterpret_cast<char *>(consistent.data()), sizeof(consistent));
        }
        result.end();
        ++done;
    }
    require(input.eof() && input.gcount() == 0, "Truncated comparison header");
    result.finish();
    dist.close();
    std::cout << part << " " << done << " comparisons, " << missing_cases << " without all calendars\n";
}

int main(int argc, char **argv) {
    try {
        require(argc == 3, "Usage: simulate ROOT PART");
        run(argv[1], argv[2]);
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
