// All distinct positive and negative arms, including sparse and direction-free
// comparisons. Identical subsets within one cell/cut share an arm number.
#include "scan.hpp"

using Events = Mapped<Event>;
using Days = Mapped<Daily>;

static vector<string> names() {
    vector<string> result;
    for (string m : {"i", "e"}) {
        for (int a = 1; a <= 7; ++a) result.push_back(m + std::to_string(a));
        for (int a = 1; a <= 7; ++a)
            for (int b = a+1; b <= 7; ++b)
                result.push_back(m + std::to_string(a) + "+" + std::to_string(b));
        result.push_back(m + "3+");
    }
    return result;
}
const auto tests = names();

string keys_header() {
    string head = "series,cut,all";
    for (auto &test : tests) head += "," + test + "," + test + "_no";
    return head;
}

string iso(int day) {
    std::time_t t = std::time_t(day)*86400;
    std::tm parts{};
    char text[16];
    if (!gmtime_r(&t, &parts) || !std::strftime(text, sizeof(text), "%Y-%m-%d", &parts))
        throw std::runtime_error("Invalid day");
    return text;
}

// Linear interpolation at (n-1)*q, matching NumPy's default quantiles.
double quantile(vector<double> &v, double q) {
    if (v.empty()) return missing;
    if (q == .5) return median(v);
    double x = (v.size()-1)*q;
    int i = int(x);
    std::nth_element(v.begin(), v.begin()+i, v.end());
    if (x == i) return v[i];
    double hi = *std::min_element(v.begin()+i+1, v.end());
    return v[i] + (x-i)*(hi-v[i]);
}

struct Summary {
    int n = 0, dates = 0, up = 0, down = 0;
    double mean = missing, med = missing, mfe = missing, mae = missing, date_med = missing;
    double hit(int side) const {
        return side && n ? 100. * (side > 0 ? up : down) / n : missing;
    }
    void append(CSV &out, int side) const {
        out.cols(n, dates, up, down, hit(side), mean, med, mfe, mae, date_med);
    }
};

struct Horizon {
    Summary all, first, second;
    int start = 0, split = 0, end = 0;
    string read, date_read;
    bool thin() const { return all.n < 20 || all.dates < 10; }
    string describe(double med, int side, const Triple &b) const {
        if (thin()) return "thin";
        if (!side) return "nothing";
        if (!isfinite(b[1])) return "unavailable";
        int label = read_sign(med, side, b);
        return label == 0 ? "nothing" : label > 0 ? "continuation" : "reversal";
    }
};

string stats_header(const string &prefix) {
    string out;
    for (string field : {"n", "dates", "up", "down", "hit_pct", "mean", "median", "mfe", "mae", "date_median"})
        out += "," + prefix + field;
    return out;
}

struct StartBook {
    int n = 0, up = 0, down = 0, contracts = 0, absent = 0;
    double mean = missing, mfe = missing, mae = missing;
    Triple quartiles{missing, missing, missing};
    void append(CSV &out) const {
        out.cols(n, up, down, mean, quartiles[0], quartiles[1], quartiles[2], mfe, mae, contracts, absent);
    }
};
using Reference = array<StartBook, 3>;
using Stats = array<Horizon, 3>;

// Count each distinct contract-year at most once in a horizon's reference.
// Reuse that same distribution across both arms of every catalyst contrast.
struct Controls {
    const Days &book;
    vector<std::pair<int,int>> ranges;
    vector<double> values, high, low;
    explicit Controls(const Days &b) : book(b) {
        for (int i = 0, j; i < int(b.size); i = j) {
            int key = b[i].contract;
            require(key >= int(ranges.size()), "Unsorted controls");
            j = i+1;
            while (j < int(b.size) && b[j].contract == key) ++j;
            ranges.resize(key + 1);
            ranges[key] = {i,j};
        }
    }
    Reference compute(const Events &events, const Indices &ids, int side) {
        Reference base;
        Indices keys;
        for (int h = 0; h < 3; ++h) {
            auto &s = base[h];
            values.clear(); high.clear(); low.clear(); keys.clear();
            for (int i : ids)
                if (isfinite(events[i].paths[h][0])) keys.push_back(events[i].contract);
            std::sort(keys.begin(), keys.end());
            keys.erase(std::unique(keys.begin(), keys.end()), keys.end());
            s.contracts = int(keys.size());
            double total = 0.;
            for (int key : keys) {
                int before = s.n;
                if (key < int(ranges.size())) {
                    auto [i,j] = ranges[key];
                    for (; i < j; ++i) {
                        const auto &p = book[i].paths[h];
                        if (!isfinite(p[0])) continue;
                        ++s.n;
                        s.up += p[0] > 0;
                        s.down += p[0] < 0;
                        total += p[0];
                        values.push_back(p[0]);
                        high.push_back(side < 0 ? -p[2] : p[1]);
                        low.push_back(side < 0 ? -p[1] : p[2]);
                    }
                }
                s.absent += before == s.n;
            }
            if (s.n) {
                s.mean = total / s.n;
                s.quartiles = {quantile(values, .25), median(values), quantile(values, .75)};
                s.mfe = median(high);
                s.mae = median(low);
            }
        }
        return base;
    }
};

struct Samples {
    const Events &events;
    vector<double> values, high, low, per_date, within;
    Indices valid;
    explicit Samples(const Events &e) : events(e) {}
    Summary section(int left, int right, int h) {
        Summary s;
        s.n = right-left;
        if (!s.n) return s;
        values.clear(); high.clear(); low.clear(); per_date.clear(); within.clear();
        double total = 0.;
        int last = events[valid[left]].day;
        for (int j = left; j < right; ++j) {
            const auto &event = events[valid[j]];
            const auto &p = event.paths[h];
            if (event.day != last) {
                per_date.push_back(median(within));
                within.clear();
                last = event.day;
            }
            within.push_back(p[0]);
            total += p[0];
            s.up += p[0] > 0;
            s.down += p[0] < 0;
            values.push_back(p[0]);
            high.push_back(p[1]);
            low.push_back(p[2]);
        }
        per_date.push_back(median(within));
        s.dates = int(per_date.size());
        s.mean = total / s.n;
        s.med = median(values);
        s.date_med = median(per_date);
        s.mfe = median(high);
        s.mae = median(low);
        return s;
    }
    Stats compute(const Indices &ids, const Reference &base, int side) {
        Stats stats;
        for (int h = 0; h < 3; ++h) {
            auto &r = stats[h];
            valid.clear();
            for (int i : ids) if (isfinite(events[i].paths[h][0])) valid.push_back(i);
            if (!valid.empty()) {
                int n = int(valid.size()), half = n/2;
                r.start = events[valid.front()].day;
                r.split = events[valid[half]].day;
                r.end = events[valid.back()].day;
                while (half > 0 && events[valid[half-1]].day == r.split) --half;
                r.all = section(0, n, h);
                r.first = section(0, half, h);
                r.second = section(half, n, h);
            }
            r.read = r.describe(r.all.med, side, base[h].quartiles);
            r.date_read = r.describe(r.all.date_med, side, base[h].quartiles);
        }
        return stats;
    }
};

struct Grid {
    const Events &events;
    Samples samples;
    Controls controls;
    CSV keys, arms, reference, review;
    std::ofstream cases;
    size_t ncases = 0;
    Grid(const Events &e, const Days &d, const fs::path &path, const fs::path &input)
        : events(e), samples(e), controls(d),
          keys(path/"keys.csv.gz", keys_header()),
          arms(path/"arms.csv.gz", "series,cut,arm,h" + stats_header("") +
               ",read,date_read,start,second_start,end,first_n,first_dates,first_median"
               ",second_n,second_dates,second_median"),
          reference(path/"base.csv.gz", "series,cut,h,n,up,down,mean,q25,median,q75,mfe,mae,contracts,absent"),
          review(path/"review.csv.gz", "series,cut,test,arm,other,h" + stats_header("") +
                 ",read,date_read,first_n,first_dates,first_median,second_n,second_dates,second_median"
                 ",without_n,without_dates,without_median,without_read,unknown_n,all_n,all_median,all_read"
                 ",base_n,base_q25,base_median,base_q75,base_absent"),
          cases(input, std::ios::binary) { cases.exceptions(std::ios::badbit | std::ios::failbit); }

    void context(int series, int cut, const Indices &all) {
        int side = events[all.front()].side;
        auto base = controls.compute(events, all, side);
        for (int h = 0; h < 3; ++h) {
            reference.cols(series, cut, horizons[h]);
            base[h].append(reference);
            reference.end();
        }
        std::map<Indices, int> cache;
        // Id 0 always denotes the empty arm. Id 1 is the unconditional sample.
        vector<Stats> rows{samples.compute({}, base, side)};
        vector<bool> written{false};
        auto arm = [&](const Indices &ids) -> int {
            if (ids.empty()) return 0;
            auto [p, fresh] = cache.emplace(ids, int(rows.size()));
            int k = p->second;
            if (!fresh) return k;
            rows.push_back(samples.compute(ids, base, side));
            written.push_back(false);
            for (int h = 0; h < 3; ++h) {
                const auto &s = rows[k][h];
                arms.cols(series, cut, k, horizons[h]);
                s.all.append(arms, side);
                arms.cols(s.read, s.date_read, s.all.n ? iso(s.start) : "", s.all.n ? iso(s.split) : "",
                          s.all.n ? iso(s.end) : "");
                arms.cols(s.first.n, s.first.dates, s.first.med, s.second.n, s.second.dates, s.second.med);
                arms.end();
            }
            return k;
        };
        auto inspect = [&](int a, int b, const string &test, const Indices &ids) {
            const auto &stats = rows[a];
            if (stats[0].thin()) return;  // Still in the full arms file.
            bool simulate = side != 0 && !written[a];
            Case entry{series, cut, a, int(ids.size()), {}, {}};
            for (int h = 0; h < 3; ++h) {
                const auto &s = stats[h], &other = rows[b][h], &parent = rows[1][h];
                const auto &ref = base[h];
                int unknown = parent.all.n - s.all.n - other.all.n;
                require(unknown >= 0, "Overlapping arms");
                review.cols(series, cut, test, a, b, horizons[h]);
                s.all.append(review, side);
                review.cols(s.read, s.date_read, s.first.n, s.first.dates, s.first.med,
                            s.second.n, s.second.dates, s.second.med,
                            other.all.n, other.all.dates, other.all.med, other.read,
                            unknown, parent.all.n, parent.all.med, parent.read,
                            ref.n, ref.quartiles[0], ref.quartiles[1], ref.quartiles[2], ref.absent);
                review.end();
                entry.bounds[h] = ref.quartiles;
                entry.observed[h] = s.all.med;
                simulate &= !s.thin() && ref.n && !ref.absent;
            }
            if (simulate) {
                cases.write(reinterpret_cast<const char *>(&entry), sizeof(entry));
                cases.write(reinterpret_cast<const char *>(ids.data()), ids.size()*sizeof(int));
                written[a] = true;
                ncases++;
            }
        };
        int parent = arm(all);
        keys.cols(series, cut, parent);
        inspect(parent, 0, "all", all);
        if (events[all.front()].tagged) {
            Indices yes, no;
            for (int j = 0; j < int(tests.size()); ++j) {
                yes.clear(); no.clear();
                uint64_t mask = uint64_t(1) << j;
                for (int i : all) {
                    if (events[i].yes & mask) yes.push_back(i);
                    if (events[i].no & mask) no.push_back(i);
                }
                int a = arm(yes), b = arm(no);
                keys.cols(a, b);
                inspect(a, b, tests[j], yes);
            }
        } else {
            for (size_t j = 0; j < tests.size(); ++j) keys.cols("", "");
        }
        keys.end();
    }
    void run() {
        for (int i = 0, j; i < int(events.size); i = j) {
            int key = events[i].series;
            std::map<int, Indices> groups;
            for (j = i; j < int(events.size) && events[j].series == key; ++j) {
                const Event &r = events[j];
                require((j == i || events[j-1].day <= r.day) && r.side == events[i].side
                        && r.tagged == events[i].tagged && !(r.yes & r.no), "Mixed series");
                for (int cut : r.cuts) if (cut) groups[cut].push_back(j);
            }
            for (auto &[cut, ids] : groups) context(key, cut, ids);
        }
        keys.finish(); arms.finish(); reference.finish(); review.finish();
        cases.close();
        std::cout << events.size << " inputs, " << ncases << " distinct cases for shuffling\n";
    }
};

int main(int argc, char **argv) {
    try {
        require(argc == 3, "Usage: scan ROOT PART");
        fs::path root = argv[1], scratch = root/"scratch";
        string part = argv[2];
        fs::path path = root/"results"/"grid"/part;
        fs::create_directories(path);
        Events events(scratch/(part + ".events"));
        Days days(scratch/"daily.bin");
        Grid(events, days, path, scratch/(part+".cases")).run();
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
