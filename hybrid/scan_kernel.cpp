// Numeric kernel for scanner.py. All output is derived and contains no price paths.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <random>
#include <vector>

namespace {
constexpr int draws = 199;
constexpr int columns = 30;
const double missing = std::numeric_limits<double>::quiet_NaN();
using Ints = std::vector<int>;
using Floats = std::vector<double>;

double quantile(const Floats& sorted, double p) {
    if (sorted.empty()) return missing;
    double h = (sorted.size() - 1) * p;
    int i = int(h);
    return sorted[i] + (h-i) * (sorted[std::min(i+1, int(sorted.size())-1)] - sorted[i]);
}

// Keep the May app's .01 floor, early-stop midpoint and round-half-up behavior.
// The caller passes percentage-point differences for rates, preserving comparisons
// at the original quote precision. Displayed and scored strikes are both in bp.
struct Calibrator {
    Floats signed_sorted;
    int n, side;
    bool rate;
    Calibrator(const double* moves, const uint8_t* valid, int begin, int end, bool is_rate)
        : n(end-begin), side(1), rate(is_rate) {
        double zero = rate ? .01/100 : .01;
        int up = 0, down = 0;
        for (int i=begin; i<end; ++i) if (valid[i]) {
            up += moves[i]>=zero; down += moves[i]<=-zero;
        }
        side = up >= down ? 1 : -1;
        for (int i=begin; i<end; ++i)
            if (valid[i]) signed_sorted.push_back(side*moves[i]);
        std::sort(signed_sorted.begin(), signed_sorted.end());
    }
    double hr(double strike) const {
        const double threshold = rate ? strike/100 : strike;
        return (signed_sorted.end()-std::lower_bound(signed_sorted.begin(),signed_sorted.end(),threshold))/double(n);
    }
    double fit(double target) const {
        if (n==0 || !std::isfinite(target)) return missing;
        if (hr(.01)<=target) return .01;
        double lo=0,hi=rate?200:30;
        for (int i=0;i<20;++i) {
            double mid=(lo+hi)/2, actual=hr(mid);
            if (actual>target) lo=mid; else hi=mid;
            if (std::abs(actual-target)<.01) break;
        }
        return std::floor((lo+hi)*5+.5)/10;
    }
};

// Identical block draws across parameter settings reduce Monte Carlo noise in comparisons.
// Local coordinates deliberately depend only on the sample size, tenor, and fixed base seed.
struct Draws {
    int n, t, nblocks, final_width;
    Ints start;
    Draws(int n_,int t_,int seed):n(n_),t(t_),nblocks((n+t-1)/t),final_width(n-(nblocks-1)*t) {
        std::seed_seq keys{seed,n,t};
        std::mt19937 rng(keys);
        for (int i=0;i<draws*nblocks;++i) start.push_back(int(uint64_t(rng())*uint64_t(n)>>32));
    }
};

void intervals(const Ints& A,const Ints& J,const Draws& b,double* dst) {
    const int n=b.n, k=A[n], j=J[n], t=b.t;
    if (n<2*t || j==0 || j==n) return;
    const double pj=double(j)/n, pc=k?double(j)/k:0;
    double sumj=0,sumc=0;
    // Zero-padded moving sums yield exactly Bartlett HAC with lag tenor-1.
    for (int end=1;end<n+t;++end) {
        int x=std::max(0,end-t),y=std::min(end,n);
        double dj=J[y]-J[x], da=A[y]-A[x];
        sumj+=std::pow(dj-pj*(y-x),2); sumc+=std::pow(dj-pc*da,2);
    }
    if (sumj>0) dst[0]=std::min(double(n),pj*(1-pj)*n*n*t/sumj);
    if (k>j && sumc>0) dst[1]=std::min(double(k),pc*(1-pc)*k*k*t/sumc);
    Floats joint, cond;
    for (int d=0;d<draws;++d) {
        int jstar=0,astar=0;
        for (int h=0;h<b.nblocks;++h) {
            int s=b.start[d*b.nblocks+h], width=h+1==b.nblocks?b.final_width:t;
            jstar+=J[s+width]-J[s]; astar+=A[s+width]-A[s];
        }
        joint.push_back(double(jstar)/n);
        if (astar>0) cond.push_back(double(jstar)/astar);
    }
    std::sort(joint.begin(),joint.end());
    dst[2]=quantile(joint,.025); dst[3]=quantile(joint,.975);
    if (k>j && cond.size()>=.8*draws) {
        std::sort(cond.begin(),cond.end());
        dst[4]=quantile(cond,.025); dst[5]=quantile(cond,.975);
    }
}
}

// Result row layout after the four external index columns is in scanner.py.
// For each orientation [up,down], threshold and target, compute all sufficient counts
// and both inference estimands on exactly the same pairwise valid windows.
extern "C" void pair_kernel(int length,int tenor,int recent,int anchor_rate,int cand_rate,
    const double* amove,const double* cmove,const uint8_t* ok,const uint8_t* cand_entry,
    const uint8_t* regime,const int32_t* expiry,const double* sizes,const double* native_target,
    const double* native_recent,int seed,double* out) {
    Calibrator full(cmove,cand_entry,0,length,cand_rate), tail(cmove,cand_entry,recent,length,cand_rate);
    Ints ids;
    for (int i=0;i<length;++i) if (ok[i]) ids.push_back(i);
    int n=int(ids.size());
    if (n<50) return;
    Draws blocks(n,tenor,seed);
    for (int side_idx=0;side_idx<2;++side_idx) for (int kidx=0;kidx<2;++kidx) {
        int group=side_idx*2+kidx, sign=side_idx==0?1:-1;
        double cut=anchor_rate?sizes[kidx]/100:sizes[kidx];
        Ints aflag(n),A(2*n+1,0);
        Floats onanchor;
        for (int x=0;x<n;++x) {
            int i=ids[x];
            aflag[x]=sign*amove[i]>=cut;
            A[x+1]=A[x]+aflag[x];
            if (aflag[x]) onanchor.push_back(cmove[i]*(cand_rate?100:1));
        }
        for (int x=0;x<n;++x) A[n+x+1]=A[n+x]+aflag[x];
        std::sort(onanchor.begin(),onanchor.end());
        for (int hidx=0;hidx<2;++hidx) {
            double* row=out+(group*2+hidx)*columns;
            const double target=hidx? .25:native_target[group];
            const double target1=hidx? .25:native_recent[group];
            double size=full.fit(target), size1=tail.fit(target1);
            double limit=cand_rate?size/100:size, limit1=cand_rate?size1/100:size1;
            int n1=0,a1=0,c1=0,j1=0,nr=0,jr=0,ct=0,cf1=0,jf1=0,cr1=0,jr1=0;
            Ints J(2*n+1,0);
            for (int x=0;x<n;++x) {
                int i=ids[x],a=aflag[x];
                int c=full.side*cmove[i]>=limit, cr=tail.side*cmove[i]>=limit1;
                int j=a*c;
                J[x+1]=J[x]+j; ct+=c; cf1+=cr; jf1+=a*cr;
                if (regime[i]) {++nr; jr+=j;}
                if (i>=recent) {++n1;a1+=a;c1+=c;j1+=j;cr1+=cr;jr1+=a*cr;}
            }
            for (int x=0;x<n;++x) J[n+x+1]=J[n]+J[x+1];
            row[0]=full.side;row[1]=size;row[2]=target;row[3]=n;row[4]=A[n];row[5]=ct;row[6]=J[n];
            row[7]=n1;row[8]=a1;row[9]=c1;row[10]=j1;row[11]=nr;row[12]=jr;
            intervals(A,J,blocks,row+13);
            row[19]=quantile(onanchor,.25);row[20]=quantile(onanchor,.5);row[21]=quantile(onanchor,.75);
            row[22]=expiry[ids.back()];
            if (n1>=20 && a1>=5 && std::isfinite(size1)) {
                row[23]=tail.side;row[24]=size1;row[25]=target1;row[26]=cf1;row[27]=jf1;row[28]=cr1;row[29]=jr1;
            }
        }
    }
}
