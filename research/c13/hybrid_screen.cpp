// Scan matured prefixes with the live strike fitter and the live paired
// block kernel. Only skip a draw if no flag is possible or its score has
// no chance of entering the publication at that same observation date.
#include "../../hybrid/scan_kernel.cpp"
#include "../../hybrid/evolving_kernel.cpp"
#include <map>

namespace {
Counts difference(const Counts& a, const Counts& b) {
    return {a[0]-b[0], a[1]-b[1], a[2]-b[2]};
}
double joint(Counts x, int n) {
    return double(x[2])/n;
}
double excess(Counts x, int n) {
    return joint(x, n) - (double(x[0])/n)*(double(x[1])/n);
}

// Cache prefix counts for strikes previously needed on this pair. A refit
// can change direction and strike on any session. Never append future rows.
struct Contract {
    std::vector<uint8_t> a, c;
    std::vector<Counts> sums{{0,0,0}};
    void extend(const Floats& x, const Floats& y, double cut, double strike, int adir, int bdir) {
        for (size_t i=a.size(); i<x.size(); ++i) {
            a.push_back(adir*x[i] >= cut);
            c.push_back(bdir*y[i] >= strike);
            Counts v = sums.back();
            sums.push_back({v[0]+a[i], v[1]+c[i], v[2]+a[i]*c[i]});
        }
    }
    // Charts.pctl reads completed month ends followed by today's partial
    // month, at today's fixed strikes. Ties including today get half weight.
    std::pair<double,double> ranks(double j, double ex, const int32_t* lo,
                                   const int32_t* hi, int months, bool only_extreme) const {
        if (months < 23) return {missing, missing};
        int n=1, jp=1, xp=1;
        for (int m=0; m<months; ++m) {
            int w=hi[m]-lo[m];
            if (w < 20) continue;
            Counts v = difference(sums[hi[m]], sums[lo[m]]);
            double jm=joint(v,w), xm=excess(v,w);
            jp += 2*(jm<j) + (jm==j);
            xp += 2*(xm<ex) + (xm==ex);
            ++n;
            // With at most months + 1 values, neither tail remains in reach
            // once both sides exceed 2% of that maximum, including half ties.
            if (only_extreme && 25*jp > months+1 && 25*(2*n-jp) > months+1)
                return {missing,missing};
        }
        if (n < 24) return {missing,missing};
        return {50.*jp/n,50.*xp/n};
    }
};

double rarity(double pc) { return std::isfinite(pc) ? std::abs(pc-50)/50 : .5; }
}

extern "C" int screen(int n, int tenor, int x_rate, int y_rate, int seed, int draws,
                      const double* x, const double* y, const uint8_t* valid, const uint8_t* entry,
                      const int32_t* first, const double* targets, const double* drho,
                      const int32_t* lo, const int32_t* hi, const int32_t* months,
                      const double* threshold, double* out) {
    // The fill pass can finish as soon as its last open date has closed.
    while (n && threshold[n-1] > 100) --n;
    // Calibrator::fit uses sorted signed moves and the native target. The
    // calibration denominator includes all covered windows, unlike the
    // chart and block samples, which exclude zero price endpoints (zero yields are valid).
    Calibrator fit(y, entry, 0, 0, y_rate);
    const double cut = x_rate ? .25 : 5., floor = y_rate ? .01/100 : .01;
    int up=0, down=0, keep=0;
    Floats xv, yv;
    Ints counts(n+1);
    std::map<std::array<int,3>, Contract> cache;
    for (int i=0; i<n; ++i) {
        fit.n = i + 1;
        if (entry[i]) {
            up += y[i] >= floor;
            down += y[i] <= -floor;
            int side = up >= down ? 1 : -1;
            auto& v = fit.signed_sorted;
            if (side != fit.side) {
                std::reverse(v.begin(), v.end());
                for (auto& value : v) value = -value;
                fit.side = side;
            }
            v.insert(std::lower_bound(v.begin(), v.end(), side*y[i]), side*y[i]);
        }
        counts[i+1] = counts[i] + valid[i];
        if (!valid[i]) continue;
        xv.push_back(x[i]); yv.push_back(y[i]);
        int nf=counts[i+1], old=counts[first[i]], nr=nf-old;
        if (threshold[i] > 100 || nf < 50 || nr < 2*tenor) continue;
        bool flip = std::abs(drho[i]) >= .29999;
        // Without two old blocks, intervals (and all other flags) are absent.
        if (old < 2*tenor && !flip) continue;
        for (int d=0; d<2; ++d) {
            double strike = fit.fit(targets[2*i+d]);
            if (!std::isfinite(strike)) continue;
            auto& hist = cache[{d,fit.side,int(std::round(100*strike))}];
            hist.extend(xv, yv, cut, y_rate ? strike/100 : strike, d ? -1 : 1, fit.side);
            Counts full=hist.sums.back(), tail=difference(full,hist.sums[old]);
            if (tail[2] == 0 || tail[2] == nr) continue; // no effective N
            double jf=joint(full,nf), jr=joint(tail,nr);
            if (std::max(jf,jr) < .03) continue;
            double xf=excess(full,nf), xr=excess(tail,nr);
            double dj=std::abs(jr-jf), dx=std::abs(xr-xf);
            bool cross=xf*xr <= 0 && dx >= .04999;
            bool only_extreme = dj < .19999 && !flip && !cross;
            // Maxima: significance 30, rarity 20, depth 15. An extreme's
            // bound uses the joint change even when its z came from excess.
            double mag=std::max({dj/.5, cross ? dx/.25 : 0., std::abs(drho[i])});
            if (35*mag + 65.1 < threshold[i]) continue;
            auto [pj,px] = hist.ranks(jr,xr,lo,hi,months[i],only_extreme);
            // Conservative bounds for every possible headline. Leave room
            // for six-decimal rho, interval and effective-sample rounding.
            double bound=-100;
            if (dj >= .19999 || pj >= 98 || pj <= 2)
                bound = 35*std::min(1.,dj/.5) + 20*rarity(pj);
            if (cross)
                bound = std::max(bound,35*std::min(1.,dx/.25) + 20*rarity(px));
            if (flip)
                bound = std::max(bound,35*std::min(1.,std::abs(drho[i])) + 20*rarity(px));
            if (bound+45.1 < threshold[i]) continue;
            int starts[] = {0, old};
            double result[28];
            std::fill(result, result+28, missing);
            // For one cohort starting at zero the live kernel skips draws.
            // This is enough to bound depth by recent effective N.
            cohort_stats(hist.a.data()+old, hist.c.data()+old, nr, starts, 1,
                         tenor, seed, draws, result);
            if (!(result[4] >= 7.99999) || bound + 30.1 + std::min(15.,result[4]/2) < threshold[i])
                continue;
            std::fill(result, result+28, missing);
            cohort_stats(hist.a.data(), hist.c.data(), nf, starts, 2,
                         tenor, seed, draws, result);
            if (!(result[4] >= 7.99999)) continue;
            // At most two output records per expiry. The canonical Python
            // evaluator applies exact gates, precedence and score rounding.
            double* row = out + 20*keep++;
            row[0]=i; row[1]=d; row[2]=fit.side; row[3]=strike; row[4]=pj; row[5]=px;
            std::copy_n(result, 5, row+6);
            std::copy_n(result+14, 5, row+11);
            std::copy_n(result+24, 4, row+16);
        }
    }
    return keep;
}
