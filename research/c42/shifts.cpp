// The same within-era rotation is applied to every response column, including
// both arms and all markets of a date. Input rows must be sorted on origin.
#include <algorithm>
#include <cmath>
#include <vector>

extern "C" void rotate_test(const double* y, const int* cases, const int rows,
                            const int n, const int split, const int* shifts,
                            const int draws, const int paired, double* totals,
                            int* counts) {
    for (int d=0; d<draws; ++d) {
        double sum[2] = {0.,0.};
        int used[2] = {0,0};
        for (int i=0; i<rows;) {
            const int day = cases[3*i];
            const int era = day >= split;
            const int len = era ? n-split : split;
            const int end = era ? n : split;
            const int offset = shifts[2*d+era];
            int t = day + offset;
            if (t>=end) t-=len;
            double s=0.;
            int k=0;
            do {
                const double* col = y + n*cases[3*i+2];
                double v = col[t];
                if (paired) {
                    int j = cases[3*i+1] + offset;
                    if (j>=end) j-=len;
                    v -= col[j];
                }
                if (std::isfinite(v)) {
                    s += v;
                    ++k;
                }
                ++i;
            } while (i<rows && cases[3*i]==day);
            if (k) {
                sum[era] += s/k;
                ++used[era];
            }
        }
        for (int e=0; e<2; ++e) {
            totals[2*d+e] = sum[e];
            counts[2*d+e] = used[e];
        }
    }
}

// Historical controls only. Inputs are one-dimensional time series. The
// control side is exactly the same expression as the event side. No sorting
// by future outcome. The lower index loses a tie in the size distance.
extern "C" void match_days(int n, int split, const int* origins, int rows,
                           const int* eligible, const double* known,
                           const double* shock, const double* lag, int use_lag,
                           int* result) {
    std::vector<int> candidates;
    for (int j=0; j<n; ++j)
        if (eligible[j] && std::isfinite(shock[j]) && std::isfinite(known[j]))
            candidates.push_back(j);
    for (int r=0; r<rows; ++r) {
        int i=origins[r];
        result[r]=-1;
        double dist=std::max(.30,.10*std::abs(shock[i]));
        auto start=std::lower_bound(candidates.begin(), candidates.end(), i<split ? 0 : split);
        for (; start!=candidates.end() && *start<i; ++start) {
            const int j=*start;
            if (known[j]>=i || shock[j]*shock[i] <= 0) continue;
            double delta=std::abs(shock[i]-shock[j]);
            if (delta > dist) continue;
            if (use_lag && (!std::isfinite(lag[j]) || std::abs(lag[i]-lag[j]) > .50)) continue;
            dist=delta;
            result[r]=j;
        }
    }
}
