// Exact nearest five in signed daily distance and (optionally) volatility rank.
// Scan each candidate stratum in ascending date order. Strict comparisons keep
// the earlier date on a distance tie. Global row ids index the unmodified panel.
#include <cmath>
#include <limits>
#include <vector>
#include <algorithm>
extern "C" void nearest(int n,const double *x,const double *r,const int *id,
                         const int *donor,const int *recipient,int *out){
    std::vector<std::vector<int>> groups(1+*std::max_element(id,id+n));
    for(int i=0;i<n;i++){
        if(i>=61 && donor[i-61]) groups[id[i-61]].push_back(i-61);
        if(!recipient[i]) continue;
        auto &q=groups[id[i]];
        if(q.size()<5) continue;
        double d[5]; std::fill(d,d+5,std::numeric_limits<double>::infinity());
        int *row=out+5*i;
        for(int j:q){
            double a=x[i]-x[j], b=r[i]-r[j], z=a*a+b*b;
            if(z>=d[4]) continue;
            int k=4;
            while(k>0 && z<d[k-1]){
                row[k]=row[k-1];d[k]=d[k-1];--k;
            }
            row[k]=j;d[k]=z;
        }
    }
}
