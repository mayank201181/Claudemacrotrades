// Signed B trial kernel. Calendars, clocks, uniforms and common block weights come from Python.
#pragma once
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <map>
#include <numeric>
#include <set>
#include <stdexcept>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

namespace c09 {
using namespace std;
constexpr int MAGIC=20261217, D=1000, R=2000, MAX_S=512, MAX_B=192;
constexpr double EPS=1e-12, NA=numeric_limits<double>::quiet_NaN();
constexpr double NONE=-1e30;
using Draw=array<double,D>;

template<class T> void read_n(istream& f,T* p,size_t n){
    if(n && !f.read(reinterpret_cast<char*>(p),n*sizeof(T))) throw runtime_error("Short input");
}
template<class T> T take(istream& f){T x; read_n(f,&x,1); return x;}
template<class T> void read_v(istream& f,vector<T>& v,int n){
    if(n<0) throw runtime_error("negative length");
    v.resize(n);
    read_n(f,v.data(),v.size());
}
template<class T> void write_n(ostream& f,const T* p,size_t n){
    if(n && !f.write(reinterpret_cast<const char*>(p),n*sizeof(T))) throw runtime_error("Short write");
}
struct Window{
    int left,right,mincount;
    int gap()const{return max(270,right-left);}
};
struct Release{int day,side;};
struct Tape{
    vector<Release> values;
    array<int,D+1> offset;
    // At each slot, distance since the most recent circular turn of either sign.
    array<vector<int>,2> since;
    void init(){
        int n=values.size();
        for(int side:{1,-1}){
            auto &z=since[side<0];
            z.resize(2*n);
            int gap=n+1;
            for(int i=-n;i<2*n;i++){
                gap=values[i<0 ? i+n : i%n].side==side?0:gap+1;
                if(i>=0) z[i]=gap;
            }
        }
    }
};
struct Entry{
    int day,year,block,stratum,y,end_year;
};
struct Target{
    int id,event,year,symbol;
    vector<Entry> obs;
};
struct Job{
    int cell,batch,id,side,second,side2,window,state,menu,size,year;
};
struct Regime{
    int months=0;
    vector<int8_t> labels;
    const int8_t* path(int k) const {return labels.data()+k*months;}
};
struct Top {
    array<double,3> value{{NONE,NONE,NONE}};
    array<int,3> index{{-1,-1,-1}};
    void add(double x,int id){
        if(x<value[2] || x==NONE) return;
        for(int j=0;j<3;j++) if(x>value[j] || (x==value[j] && id<index[j])){
            for(int k=2;k>j;k--){value[k]=value[k-1]; index[k]=index[k-1];}
            value[j]=x; index[j]=id; break;
        }
    }
    void merge(const Top& a){for(int j=0;j<3;j++) add(a.value[j],a.index[j]);}
};
struct Data{
    int blocks=0,own=0;
    array<Window,4> windows;
    map<pair<int,int>,Tape> signals;
    vector<Target> targets;
    map<tuple<int,int,int>,Regime> regimes;
    vector<vector<int>> menus;
    vector<Job> jobs;
    set<int> audits;
    static int number(istream& f){return take<int>(f);}
    void load(const string& path){
        ifstream f(path,ios::binary);
        if(number(f)!=MAGIC || number(f)!=D) throw runtime_error("Wrong input format");
        blocks=number(f); own=number(f);
        if(blocks>MAX_B) throw runtime_error("Increase calendar storage");
        read_n(f,windows.data(),windows.size());
        for(int k=number(f);k>0;--k){
            int id=number(f),year=number(f);
            auto& s=signals[{id,year}];
            read_v(f,s.values,number(f));
            read_n(f,s.offset.data(),D+1);
            s.init();
        }
        targets.resize(number(f));
        for(auto& t:targets){
            t.id=number(f); t.event=number(f); t.year=number(f); t.symbol=number(f);
            read_v(f,t.obs,number(f));
            int last=-10000000;
            for(auto& z:t.obs){
                if(z.stratum>=MAX_S || z.block>=blocks || z.day<=last || z.block<0)
                    throw runtime_error("Calendar error");
                last=z.day;
            }
        }
        for(int k=number(f);k>0;--k){
            int s=number(f),sym=number(f),yr=number(f),n=number(f);
            Regime& r=regimes[{s,sym,yr}];
            r.months=n;
            read_v(f,r.labels,n*(D+1));
        }
        menus.resize(number(f));
        for(size_t i=0;i<menus.size();++i){
            int id=number(f); read_v(f,menus.at(id),number(f));
        }
        read_v(f,jobs,number(f));
        for(int n=number(f);n>0;n--) audits.insert(number(f));
        if(number(f)!=MAGIC || f.peek()!=EOF) throw runtime_error("Error at end of input");
        int next=0;
        for(auto& j:jobs){
            if(j.size!=int(menus.at(j.menu).size()) || j.cell!=next) throw runtime_error("Invalid menu range");
            next+=j.size;
        }
    }
};
static_assert(sizeof(int)==4 && sizeof(Entry)==24 && sizeof(Job)==44 && sizeof(Window)==12);

struct Stat{
    double expected=0,p=1,t=NA,sr=NA,skew=NA,kurt=NA,se=NA;
    uint64_t offset=0;
    int n_active=0,n=0,hits=0,multi=0,free=0,pool=0,pool_hits=0,era_ok=0,era_pos=0;
    int rot_n=0,rot_ex=0,perm_n=0,perm_ex=0,worker=0,obs_qualifies=0,reserved=0;
    double score()const{return (hits-expected)/(n+10);}
    bool ranked()const{return n>=10 && multi>=5;}
};
static_assert(sizeof(Stat)==128);
#pragma pack(push,1)
struct Influence{double value; uint8_t block;};
#pragma pack(pop)
static_assert(sizeof(Influence)==9);
struct Anchor{int group,block,y;};
struct Group{
    int size=0,hits=0,selected=0,year=0;
    void add(int when,int flag){
        size++; hits+=flag;
        if(year==0) year=when;
        else if(year!=when) year=-1;
    }
    double prob()const{return double(hits)/size;}
};
struct Counts {
    array<Group,MAX_S> group{};
    vector<int> used;
    vector<Anchor> anchor;
    void add(int s,int block,int y){
        if(group[s].selected++==0) used.push_back(s);
        anchor.push_back({s,block,y});
    }
};

// Hypergeometric probabilities via adjacent ratios, normalised within feasible limits.
// The largest draw is one independent episode per calendar block.
inline void convolve(const Group& g,array<double,MAX_B+1>& law,int old){
    int m=g.size,k=g.hits,n=g.selected,lo=max(0,n-m+k),hi=min(k,n);
    assert(old+n<=MAX_B && 0<=lo && lo<=hi);
    if(hi==0) return;
    if(hi==1 && lo==0){
        const double p=double(k)*n/m;
        for(int j=old+1;j>=1;j--) law[j]=law[j]*(1-p)+law[j-1]*p;
        law[0]*=(1-p); return;
    }
    array<double,MAX_B+1> mass{};
    // Anchor the recurrence at the mode, avoiding overflow in sparse tails.
    int mode=clamp(int(double(n+1)*(k+1)/(m+2)),lo,hi);
    mass[mode]=1;
    for(int j=mode;j<hi;j++)
        mass[j+1]=mass[j]*double(k-j)*(n-j)/((j+1.)*(m-k-n+j+1.));
    for(int j=mode;j>lo;j--)
        mass[j-1]=mass[j]*double(j)*(m-k-n+j)/((k-j+1.)*(n-j+1.));
    double sum=accumulate(mass.begin()+lo,mass.begin()+hi+1,0.);
    for(int j=lo;j<=hi;j++) mass[j]/=sum;
    for(int b=old+hi;b>=0;b--){
        double v=0.;
        for(int j=max(lo,b-old);j<=min(hi,b);j++) v+=mass[j]*law[b-j];
        law[b]=v;
    }
}

inline void finish(const Counts& a,Stat& r,vector<Influence>& residual,int worker){
    int n=int(a.anchor.size());
    r.n=n; r.offset=residual.size(); r.worker=worker;
    if(n==0) return;
    double variance=0;
    array<double,MAX_B+1> law{};
    law[0]=1;
    int total=0;
    for(int s:a.used){
        const Group& g=a.group[s];
        int q=g.selected;
        if(q<g.size){
            r.free+=q;
            if(g.year<0) r.multi+=q;
            double p=g.prob();
            variance+=q*p*(1-p)*(g.size-q)/(g.size-1.);
        }
        convolve(g,law,total);
        total+=q;
    }
    assert(total==n);
    double sum=0;
    array<double,MAX_B> diff{};
    for(int i=0;i<n;i++){
        auto& v=a.anchor[i];
        double p=a.group[v.group].prob();
        r.hits+=v.y; r.expected+=p;
        diff[i]=v.y-p;
        sum+=diff[i];
        if(i) assert(v.block>a.anchor[i-1].block);
    }
    r.p=min(1.,accumulate(law.begin()+r.hits,law.begin()+n+1,0.));
    r.obs_qualifies=r.ranked();
    if(n<2) return;
    double d2=0,d3=0,d4=0;
    for(int i=0;i<n;i++){
        double u=diff[i]-sum/n;
        diff[i]=u;
        d2+=u*u; d3+=u*u*u; d4+=u*u*u*u;
    }
    double sigma=sqrt(max(d2,variance));
    if(sigma/n>=EPS){
        r.se=sigma/n; r.t=sum/sigma;
        for(int i=0;i<n;i++)
            residual.push_back({diff[i]/sigma,uint8_t(a.anchor[i].block)});
    }
    if(sqrt(d2/(n-1))>=EPS){
        r.sr=(sum/n)/sqrt(d2/(n-1));
        double sd=sqrt(d2/n);
        r.skew=d3/(n*sd*sd*sd); r.kurt=d4/(n*sd*sd*sd*sd);
    }
}

struct Slice {
    int last,width;
    bool operator==(const Slice& x)const{return last==x.last && width==x.width;}
};
struct Leg{
    const Tape* tape;
    int sign,left=0,right=0;
    Leg(const Tape* t,int side):tape(t),sign(side){}
    Slice range(int date,const Window& w){
        if(!tape) return {0,w.mincount};
        auto& a=tape->values;
        int n=int(a.size());
        while(left<n && a[left].day<date-w.right) ++left;
        while(right<n && a[right].day<=date-w.left) ++right;
        return {n+right-1,right-left};
    }
    bool fires(const Slice& slice,int k)const{
        return !tape || tape->since[sign<0][slice.last-tape->offset[k]]<slice.width;
    }
};
struct Span{
    Slice first,second;
    bool usable(const Window& w)const{return first.width>=w.mincount && second.width>=w.mincount;}
    bool operator==(const Span& x)const{return first==x.first && second==x.second;}
};
struct Switch{
    Leg a,b;
    Window window;
    Switch(const Data& d,const Job& j,int year):
      a(&d.signals.at({j.id,year}),j.side),
      b(j.second<0?nullptr:&d.signals.at({j.second,year}),j.side2),window(d.windows[j.window]){}
    Span next(int day){return {a.range(day,window),b.range(day,window)};}
    bool on(const Span& z,int k)const{return a.fires(z.first,k) && b.fires(z.second,k);}
};

struct Audit{
    int cell;
    Draw shift,perm;
    Audit(int id):cell(id){shift.fill(NA); perm.fill(NA);}
};
struct Worker {
    int id=0;
    array<Top,D+1> top{};
    vector<Influence> residual;
    vector<Audit> audit;
    void observe(int cell,const Stat& r){
        if(r.ranked()) top[0].add(r.score(),cell);
    }
    void score(int cell,int k,Stat& r,double score,Audit* audit,bool state=false){
        if(state){
            if(audit) audit->perm[k-1]=score;
            r.perm_n++;
            if(r.ranked() && score>=r.score()-EPS) r.perm_ex++;
        }else{
            if(audit) audit->shift[k-1]=score;
            r.rot_n++;
            if(r.ranked() && score>=r.score()-EPS) r.rot_ex++;
            top[k].add(score,cell);
        }
    }
    Audit* request(int cell,const Data& d){
        if(!d.audits.count(cell)) return nullptr;
        audit.emplace_back(cell);
        return &audit.back();
    }
};
} // namespace c09
