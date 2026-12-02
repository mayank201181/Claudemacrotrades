// Fixed-contract change in lift and conditional HR under paired circular blocks.
// The recent re-draw also enters the re-drawn full-sample estimate.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <vector>

namespace {
using Counts = std::array<int,3>;
struct Generator {
    uint64_t state;
    uint64_t next() {
        uint64_t z=(state+=0x9e3779b97f4a7c15ULL);
        z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
        z=(z^(z>>27))*0x94d049bb133111ebULL;
        return z^(z>>31);
    }
};
Counts draw(const std::vector<Counts>& sums,int lo,int hi,int width,Generator& rng) {
    const int n=hi-lo;
    Counts total{0,0,0};
    for (int seen=0;seen<n;seen+=width) {
        const int start=lo+int(rng.next()%uint64_t(n));
        const int end=start+std::min(width,n-seen);
        const int q=std::min(end,hi);
        for (int k=0;k<3;++k) {
            total[k]+=sums[q][k]-sums[start][k];
            if (end>hi) total[k]+=sums[lo+end-hi][k]-sums[lo][k];
        }
    }
    return total;
}
double quant(const std::vector<double>& x,double p) {
    const double h=(x.size()-1)*p;
    const int i=int(h);
    return x[i]+(h-i)*(x[std::min(i+1,int(x.size())-1)]-x[i]);
}
}

extern "C" void cohort_stats(const uint8_t* a,const uint8_t* b,int n,const int* starts,int ncohort,
                             int tenor,uint64_t seed,int draws,double* result) {
    std::vector<Counts> sums(n+1,Counts{0,0,0});
    for (int i=0;i<n;++i) {
        sums[i+1]={sums[i][0]+a[i],sums[i][1]+b[i],sums[i][2]+a[i]*b[i]};
    }
    for (int i=0;i<ncohort;++i) {
        int begin=starts[i],nr=n-begin;
        int aa=sums[n][0]-sums[begin][0], bb=sums[n][1]-sums[begin][1],jj=sums[n][2]-sums[begin][2];
        double* row=result+i*14;
        row[0]=nr;row[1]=aa;row[2]=bb;row[3]=jj;
        if (nr>=2*tenor && jj>0 && jj<nr) {
            double p=double(jj)/nr, c=double(jj)/aa, wj=0,wc=0;
            for (int e=1;e<nr+tenor;++e) {
                int lo=begin+std::max(0,e-tenor),hi=begin+std::min(e,nr);
                int j=sums[hi][2]-sums[lo][2], ac=sums[hi][0]-sums[lo][0];
                double x=j-p*(hi-lo),y=j-c*ac;
                wj+=x*x;wc+=y*y;
            }
            if (wj>0) row[4]=std::min(double(nr),p*(1-p)*nr*nr*tenor/wj);
            if (jj<aa && wc>0) row[5]=std::min(double(aa),c*(1-c)*aa*aa*tenor/wc);
        }
        if (begin<2*tenor || nr<2*tenor || aa==0 || bb==0) continue;
        Generator rng{seed^(uint64_t(n)<<32)^(uint64_t(nr)<<12)^uint64_t(tenor)};
        std::vector<double> lift,cond,excess,joint;
        for (int d=0;d<draws;++d) {
            Counts old=draw(sums,0,begin,tenor,rng), tail=draw(sums,begin,n,tenor,rng);
            const int a_old=old[0], b_old=old[1], j_old=old[2];
            const int a_new=tail[0], b_new=tail[1], j_new=tail[2];
            if (!a_new) continue;
            const double c1=double(j_new)/a_new, cf=double(j_new+j_old)/(a_new+a_old);
            cond.push_back(c1-cf);
            if (b_new) lift.push_back(c1*nr/b_new-cf*n/(b_new+b_old));
            // Excess joint (joint HR minus the independence product), in probability units.
            joint.push_back(double(j_new)/nr-double(j_new+j_old)/n);
            excess.push_back(double(j_new)/nr-(double(a_new)/nr)*(double(b_new)/nr)
                             -(double(j_new+j_old)/n-(double(a_new+a_old)/n)*(double(b_new+b_old)/n)));
        }
        int index=6;
        for (auto* v : {&lift,&cond,&excess,&joint}) {
            if (v->size()>=.80*draws) {
                std::sort(v->begin(),v->end());
                if (v->front()!=v->back()) {
                    row[index]=quant(*v,.025);row[index+1]=quant(*v,.975);
                }
            }
            index+=2;
        }
    }
}
