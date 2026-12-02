// Horizon-length circular bootstrap for changes in medians and hit frequencies.
// Missing metric values stay at their original position on the chronological grid.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numeric>
#include <vector>

namespace {
using Vec=std::vector<double>;
struct Generator {
    uint64_t s;
    uint64_t next() {
        uint64_t z=(s+=0x9e3779b97f4a7c15ULL);
        z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
        z=(z^(z>>27))*0x94d049bb133111ebULL;
        return z^(z>>31);
    }
};
double quant(const Vec& x,double p){
    double h=(x.size()-1)*p; int lo=int(h);
    return x[lo]+(h-lo)*(x[std::min(lo+1,int(x.size())-1)]-x[lo]);
}
void add_range(std::vector<int>& weights,Vec& counts,const Vec& prefix,int lo,int hi,int width) {
    if(lo>=hi) return;
    weights[lo]++; weights[hi]--;
    for(int k=0;k<width;++k) counts[k]+=prefix[hi*width+k]-prefix[lo*width+k];
}
void resample(Generator& rng,int lo,int hi,int t,const Vec& prefix,int width,
              std::vector<int>& weights,Vec& counts) {
    const int n=hi-lo;
    for(int used=0;used<n;used+=t){
        int s=lo+int(rng.next()%uint64_t(n)),e=s+std::min(t,n-used);
        add_range(weights,counts,prefix,s,std::min(e,hi),width);
        if(e>hi) add_range(weights,counts,prefix,lo,lo+e-hi,width);
    }
}
double weighted_median(const double* data,int k,int cols,const std::vector<int>& sorted,
                       const std::vector<int>& weights,int start,int nvalid){
    if(nvalid==0) return NAN;
    int low=(nvalid-1)/2,high=nvalid/2,count=0;double lower=NAN;
    for(int i:sorted){
        if(i<start) continue;
        int next=count+weights[i];
        if(count<=low && low<next) lower=data[i*cols+k];
        if(high<next) return (lower+data[i*cols+k])/2;
        count=next;
    }
    return NAN;
}
}

extern "C" void vol_stats(const double* data,int n,int cols,const uint8_t* ismedian,
        const int32_t* starts,int periods,int t,int draws,uint64_t seed,double* result){
    if(!n) return;
    int width=cols*2;
    Vec prefix((n+1)*width,0);
    std::vector<std::vector<int>> sorted(cols);
    for(int i=0;i<n;++i)for(int k=0;k<cols;++k){
        double x=data[i*cols+k];
        bool ok=std::isfinite(x);
        prefix[(i+1)*width+2*k]=prefix[i*width+2*k]+int(ok);
        prefix[(i+1)*width+2*k+1]=prefix[i*width+2*k+1]+(ok && !ismedian[k]?x:0.);
        if(ok && ismedian[k])sorted[k].push_back(i);
    }
    for(int k=0;k<cols;++k)
        std::sort(sorted[k].begin(),sorted[k].end(),[&](int i,int j){return data[i*cols+k]<data[j*cols+k];});
    std::vector<int> ones(n,1);
    for(int g=0;g<periods;++g){
        int start=starts[g],nr=n-start;
        for(int k=0;k<cols;++k){
            double* row=result+(g*cols+k)*6;
            int usable=int(prefix[n*width+2*k]-prefix[start*width+2*k]);row[1]=usable;
            if(!usable)continue;
            double val=ismedian[k]?weighted_median(data,k,cols,sorted[k],ones,start,usable):
                  (prefix[n*width+2*k+1]-prefix[start*width+2*k+1])/usable;
            row[0]=val;
            if(g && std::isfinite(result[k*6]))row[3]=val-result[k*6];
            if(usable<2*t)continue;
            double p=val;
            if(ismedian[k]){
                int m=0;for(int i=start;i<n;++i){double x=data[i*cols+k];m+=std::isfinite(x)&&x<=val;}p=double(m)/usable;
            }
            if(p<=0||p>=1)continue;
            Vec acc(nr+1,0);
            for(int i=start;i<n;++i){
                double x=data[i*cols+k],v=0;
                if(std::isfinite(x))v=(ismedian[k]?double(x<=val):x)-p;
                acc[i-start+1]=acc[i-start]+v;
            }
            double sum=0;
            for(int e=1;e<nr+t;++e){
                double v=acc[std::min(nr,e)]-acc[std::max(0,e-t)];sum+=v*v;
            }
            if(sum>0)row[2]=std::min(double(usable),p*(1-p)*usable*usable*t/sum);
        }
        if(!draws||start<2*t||nr<2*t)continue;
        Generator rng{seed^(uint64_t(n)<<32)^(uint64_t(nr)<<12)^uint64_t(t)};
        std::vector<Vec> observed(cols);
        std::vector<int> w(n+1);
        Vec left(width),right(width);
        for(int b=0;b<draws;++b){
            std::fill(w.begin(),w.end(),0);
            std::fill(left.begin(),left.end(),0);std::fill(right.begin(),right.end(),0);
            resample(rng,0,start,t,prefix,width,w,left);
            resample(rng,start,n,t,prefix,width,w,right);
            std::partial_sum(w.begin(),w.end(),w.begin());
            for(int k=0;k<cols;++k){
                if(!right[2*k]||!left[2*k])continue;
                double full,recent;
                if(ismedian[k]){
                    full=weighted_median(data,k,cols,sorted[k],w,0,int(left[2*k]+right[2*k]));
                    recent=weighted_median(data,k,cols,sorted[k],w,start,int(right[2*k]));
                }else{
                    full=(left[2*k+1]+right[2*k+1])/(left[2*k]+right[2*k]);
                    recent=right[2*k+1]/right[2*k];
                }
                if(std::isfinite(full)&&std::isfinite(recent))observed[k].push_back(recent-full);
            }
        }
        for(int k=0;k<cols;++k){
            auto& v=observed[k];
            if(v.size()<draws*.8)continue;
            std::sort(v.begin(),v.end());
            if(v.front()!=v.back()){
                double* row=result+(g*cols+k)*6;
                row[4]=quant(v,.025);row[5]=quant(v,.975);
            }
        }
    }
}
