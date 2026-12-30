// Evaluate the same calendar shifts for every market. No cross-year splice,
// stitched OHLC path, or imputation across an exchange holiday. Inputs by slot.
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace {
constexpr int K = 5;
constexpr double width[K] = {.5, 1., 1.5, 2., 3.};
constexpr int columns = 6; // n, up, down, finish up, finish down, inside
}

// Test forecast timing by rotating unscaled excursions against fixed dated widths.
// Four universes: all, non-overlapping, conditional drift, positive carry direction.
extern "C" void barrier_counts(int n, int draws, const int32_t* map,
                              const double* paths, const double* scale,
                              const int32_t* subgroup, double* out) {
    for (int r=0; r<draws; ++r) {
        double* dst = out+r*4*K*columns;
        for (int i=0; i<n; ++i) {
            if (!(scale[i] > 0.)) continue;
            int j=map[r*n+i];
            const double* x=paths+3*j;
            if (!std::isfinite(x[0])) continue;
            const int bits=subgroup[i];
            for (int k=0; k<K; ++k) {
                double b=width[k]*scale[i];
                bool u=x[0]>=b, d=x[1]>=b, fu=x[2]>b, fd=-x[2]>b;
                for (int m=0; m<4; ++m) {
                    if (!(bits & (1<<m))) continue;
                    double* z=dst+(m*K+k)*columns;
                    bool flip=m==3 && (bits&16);
                    z[0]+=1.;
                    z[1]+=flip ? d : u;
                    z[2]+=flip ? u : d;
                    z[3]+=flip ? fd : fu;
                    z[4]+=flip ? fu : fd;
                    z[5]+=!(u||d);
                }
            }
        }
    }
}

// Every real level and its paired decoy have exactly the same normalised
// distance. Rotate 10-session paths, not the observed first-hit flags. The
// continuation timer starts again on the shifted first break.
extern "C" void level_counts(int n, int draws, const int32_t* map,
                             const double* paths, int events, const int32_t* slots,
                             const double* distance, double* out) {
    for (int r=0; r<draws; ++r) {
        double* dst=out+10*r;
        for (int i=0; i<events; ++i) {
            int a=map[r*n+slots[2*i]], b=map[r*n+slots[2*i+1]];
            if (!std::isfinite(paths[15*a]) || !std::isfinite(paths[15*b])) continue;
            for (int side=0; side<2; ++side) {
                double* z=dst+5*side;
                const double* p=paths+15*(side ? b : a);
                z[0]+=1.;
                for (int t=0; t<5; ++t) {
                    if (p[t]>distance[i]+1.e-10) {
                        z[1]+=1.;
                        z[2]+=p[t+5]>distance[i]+1.e-10;
                        z[3]+=p[t+10]>distance[i]+1.e-10;
                        z[4]+=p[t+10]>=distance[i]+.5;
                        break;
                    }
                }
            }
        }
    }
}
