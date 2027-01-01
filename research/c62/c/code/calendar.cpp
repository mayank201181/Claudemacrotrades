#include <cmath>
#include <algorithm>
#include <vector>
using namespace std;
// Sorted five nearest, earliest observation wins a tie. Pools may be prefiltered
// by date, segment, daily trend, weekly signs, or any combination of these.
extern "C" void findfive(int n,double *d,double *z,int *seg,int *key,int *elig,int *out){
    vector<int> pool[40];
    for(int i=0;i<n;i++){
        if(!i||seg[i]!=seg[i-1])for(auto &p:pool)p.clear();
        int a=i-61;
        if(a>=0&&seg[a]==seg[i]&&elig[a]&&key[a]>=0)pool[key[a]].push_back(a);
        if(key[i]<0)continue;
        double dist[5]={INFINITY,INFINITY,INFINITY,INFINITY,INFINITY};
        int *idx=out+5*i;
        for(int j:pool[key[i]]){
            double r=(d[i]-d[j])*(d[i]-d[j])+(z[i]-z[j])*(z[i]-z[j]);
            if(r>=dist[4])continue;
            int k=4;
            for(;k>0&&r<dist[k-1];--k){idx[k]=idx[k-1];dist[k]=dist[k-1];}
            dist[k]=r;idx[k]=j;
        }
    }
}
constexpr int W=1409;
struct Dest{double move[3],range,up,dn,delta,opp,late;};
struct Label{int day,market,dir,arm,risk,conf,trend;};
struct Mean{
    double s=0;
    int n=0;
    void add(double v){s+=v;n++;}
};
struct Stat{
    Mean week[W];
    void add(int w,double x){week[w].add(x);}
    double result(){
        Mean a;
        for(auto &m:week)if(m.n)a.add(m.s/m.n);
        return a.s/a.n;
    }
};
extern "C" void circular(int n,Label *l,Dest *r,int ns,int *offset,double *out){
    vector<Dest*> lookup(60*W*7,nullptr);
    for(int i=0;i<n;i++)lookup[l[i].market*W*7+l[i].day]=r+i;
    for(int draw=0;draw<ns;draw++){
        Stat res[3][6][2]={};
        for(int i=0;i<n;i++){
            const auto &a=l[i];
            int day=(a.day+7*offset[draw])%(7*W);
            auto b=lookup[a.market*W*7+day];
            if(!b)continue;
            int k=day/7,e=b->late?2:1;
            if(a.arm)for(int h=0;h<3;h++)if(isfinite(b->move[h])){
                double x=a.dir*b->move[h];
                res[0][h][a.arm<0].add(k,x);res[e][h][a.arm<0].add(k,x);
            }
            if(a.risk && a.risk==b->opp && isfinite(b->delta)){
                res[0][3][0].add(k,b->delta);res[e][3][0].add(k,b->delta);
            }
            if(a.conf&&isfinite(b->range)){
                int j=a.conf<0;
                double u=a.trend>0?b->up:b->dn;
                for(int t:{0,e}){
                    res[t][4][j].add(k,b->range);
                    res[t][5][j].add(k,u>=2*sqrt(20.));
                }
            }
        }
        for(auto &period:res)for(int h=0;h<6;h++)
            *out++=period[h][0].result()-(h==3?0:period[h][1].result());
    }
}
