// Independent streaming reconstruction of the frozen C09 discovery universe.
// Inputs are dates and signs. Neither ranks, discovery scores nor transfers
// enter any computation. Run via replay_full.py for checks and PCG64 streams.
#include <algorithm>
#include <array>
#include <cassert>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <limits>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <string_view>
#include <utility>
#include <vector>
#include <zlib.h>

namespace {
using namespace std;
constexpr int ND = 47000, NSTRATA = 192, NSLOTS = 256, DRAWS = 1000;
constexpr int MAX_N = 2048;
constexpr int WINDOWS[4][3] = {{30,180,5},{30,270,7},{60,365,7},{90,450,7}};
constexpr int STARTS[3] = {1900,1970,1976};
constexpr double NA = numeric_limits<double>::quiet_NaN();
using Flags = array<int8_t,ND>;
using Row = array<string_view,20>;

int number(string_view field) {
    int n = 0;
    auto decoded = from_chars(field.data(), field.data()+field.size(), n);
    assert(decoded.ec == errc() && decoded.ptr == field.data()+field.size());
    return n;
}

template<class T> void records(const string& path, string_view header, T visit) {
    gzFile stream = gzopen(path.c_str(), "rb");
    assert(stream);
    gzbuffer(stream, 1<<18);
    char line[4096];
    assert(gzgets(stream, line, sizeof(line)));
    assert(string_view(line).substr(0, header.size())==header);
    while (gzgets(stream, line, sizeof(line))) {
        int fields = 0;
        Row parsed;
        const char *from = line;
        for (const char *p=line;;++p) {
            if (*p==',' || *p=='\n' || *p=='\r') {
                assert(fields < int(parsed.size()));
                parsed[fields++] = string_view(from, p-from);
                if (*p!=',') break;
                from = p+1;
            }
            assert(*p!='\0');
        }
        visit(parsed);
    }
    assert(gzeof(stream) && gzclose(stream)==Z_OK);
}

int fold(int year) {
    for (int i=0;i<3;++i) if (year==STARTS[i]) return i;
    abort();
}
struct Date {
    int16_t year, serial_month;
    int8_t month, era;
};
array<Date,ND> days;
int first[127][12], cut;
int day(int y, int m, int d) {
    assert(1900<=y && y<=2026 && 1<=m && m<=12 && 1<=d && d<=31);
    int t=first[y-1900][m-1]+d-1;
    assert(days[t].month==m && days[t].year==y);
    return t;
}
int day(string_view text) {
    if (text.size()==8) {
        int ymd = number(text);
        return day(ymd/10000,(ymd/100)%100,ymd%100);
    }
    assert(text.size()==10);
    return day(number(text.substr(0,4)),number(text.substr(5,2)),number(text.substr(8,2)));
}
void init_days() {
    int t = 0;
    for (int y=1900;y<=2026;++y) {
        int leap=(!(y%4) && ((y%100)!=0 || y%400==0));
        int length[12] = {31,28+leap,31,30,31,30,31,31,30,31,30,31};
        for (int m=1;m<=12;++m) {
            first[y-1900][m-1]=t;
            for (int d=1;d<=length[m-1];++d)
                days[t++]={int16_t(y),int16_t((y-1900)*12+m),int8_t(m),
                           int8_t(y<2000?0:y<2018?1:2)};
        }
    }
    assert(t<ND);
    cut=day(2026,12,16);
}

struct Release { uint16_t day; int8_t side; };
struct Signal {
    int base;
    array<vector<Release>,3> history;
    array<int,3> expected = {-1,-1,-1};
};
struct Point {
    uint16_t day;
    int16_t group;
    int8_t outcome;
    bool within;
};
struct Target {
    string economy, ticker;
    int base, orientation, owner;
    vector<Point> dates;
};
vector<Signal> signals;
vector<Target> targets;
vector<vector<int>> menus;
map<pair<string,string>,array<unique_ptr<Flags>,3>> state;
map<string,array<int16_t,ND>> strata;
vector<int> month_close;

void read_layout(const string& base, const string& phase_file) {
    using Market = tuple<string,string,int>;
    map<Market,int> increasing;
    records(base+"/targets.csv", "target,economy,mode,family,instrument,event,horizon,sign",
            [&](const Row& r) {
        int id=number(r[0]), direction=number(r[7]);
        assert(id==int(targets.size()));
        string location(r[1]), instrument(r[4]);
        int start=location=="USA"?1:0;
        if (instrument=="US2Y" || instrument=="US10Y") start=2;
        assert((direction==0)==(r[2]=="event"));
        Market triple(location,instrument,number(r[6]));
        if (direction==1) assert(increasing.emplace(triple,id).second);
        targets.push_back({location,instrument,start,direction,
                           (direction<0 ? increasing.at(triple) : id),{}});
        strata.try_emplace(location);
    });
    records(base+"/menus.csv", "menu,slot,target", [&](const Row& r) {
        int id=number(r[0]), idx=number(r[1]), target=number(r[2]);
        if (id==int(menus.size())) menus.emplace_back();
        auto& v=menus.at(id);
        assert(idx==int(v.size()));
        if (idx) assert((targets[v[0]].orientation==0)==(targets.at(target).orientation==0));
        v.push_back(target);
    });
    map<string,map<int,string>> transitions;
    set<string> labels;
    records(phase_file,"date,phase,economy", [&](const Row& r) {
        string economy(r[2]);
        if (!strata.count(economy)) return;
        int t=day(r[0]);
        transitions[economy][t]=string(r[1]);
        if (!r[1].empty()) labels.emplace(r[1]);
    });
    assert(labels.size()*12<=NSTRATA);
    for (auto& [country, years] : strata) {
        auto& change=transitions.at(country);
        auto it=change.begin();
        int regime=-1;
        for (int t=0;t<=cut;++t) {
            // Changes dated t affect observations only from t+1 onwards.
            while (it!=change.end() && it->first<t) {
                regime=it->second.empty()?-1:distance(labels.begin(),labels.find(it->second));
                ++it;
            }
            years[t]=int16_t(regime<0?-1:12*regime+days[t].month-1);
        }
    }
}

void read_clocks(const string& base) {
    for (bool later : {false,true}) {
        records(base+(later?"/common_signals.csv":"/signals.csv"),
                "signal,series,economy,transform,rule,origin,discovery_start,n", [&](const Row& r) {
            int id=number(r[0]), f=fold(number(r[6].substr(0,4)));
            if (!later) {
                assert(id==int(signals.size()));
                signals.emplace_back();
                signals.back().base=f;
            }
            auto& sig=signals.at(id);
            assert((!later || f>sig.base) && sig.expected[f]==-1);
            sig.expected[f]=number(r[7]);
            sig.history[f].reserve(sig.expected[f]);
        });
        records(base+(later?"/common_clocks.csv.gz":"/discovery_clocks.csv.gz"),
                (later?"signal,year,month,available,direction,eligible":
                       "signal,month,available,direction,eligible"), [&](const Row& r) {
            auto& sig=signals.at(number(r[0]));
            int f=later?fold(number(r[1])):sig.base;
            int t=day(r[2+later]), sign=number(r[3+later]);
            auto& h=sig.history[f];
            assert(t<=cut && days[t].year>=STARTS[f] && (h.empty() || t>h.back().day));
            assert(sign>=-1 && sign<=1);
            h.push_back({uint16_t(t),int8_t(sign)});
        });
    }
    for (const auto& s : signals)
        for (int f=0;f<3;++f)
            assert(int(s.history[f].size())==max(0,s.expected[f]));
}

void read_outcomes(const string& base) {
    records(base+"/event_masks.csv.gz","target,date,event", [&](const Row& r) {
        int id=number(r[0]), t=day(r[1]), event=number(r[2]);
        auto& target=targets.at(id);
        assert(!target.orientation && t<=cut && days[t].year>=STARTS[target.base]);
        assert(event==0 || event==1);
        auto& dates=target.dates;
        assert(dates.empty() || dates.back().day<t);
        dates.push_back({uint16_t(t),strata.at(target.economy)[t],int8_t(event),false});
    });
    set<int> decisions;
    records(base+"/market_signs.csv.gz","target,date,end,sign", [&](const Row& r) {
        int id=number(r[0]), t=day(r[1]), observed=number(r[3]);
        auto& target=targets.at(id);
        assert(target.orientation==1 && days[t].year>=STARTS[target.base]);
        bool valid=observed!=-9;
        assert(valid==!r[2].empty() && (!valid || abs(observed)<=1));
        int end=valid?day(r[2]):0;
        assert(!valid || (end>t && end<=cut));
        auto& dates=target.dates;
        assert(dates.empty() || dates.back().day<t);
        dates.push_back({uint16_t(t),strata.at(target.economy)[t],int8_t(observed),
                         valid && days[end].era==days[t].era});
        decisions.insert(t);
    });
    month_close.assign(decisions.begin(),decisions.end());
    assert(month_close.size()==1187 && days[month_close[0]].year==1928);
    for (size_t j=1;j<month_close.size();++j)
        assert(days[month_close[j]].serial_month==days[month_close[j-1]].serial_month+1);
    for (const auto& target : targets) {
        if (target.orientation!=1) continue;
        int j=0;
        for (int t : month_close)
            if (days[t].year>=STARTS[target.base]) assert(target.dates.at(j++).day==t);
        assert(j==int(target.dates.size()));
    }
    records(base+"/state_clocks.csv.gz","state,symbol,start,date,value", [&](const Row& r) {
        auto& labels=state[{string(r[0]),string(r[1])}][fold(number(r[2]))];
        if (!labels) {
            labels=make_unique<Flags>();
            labels->fill(-2);
        }
        int t=day(r[3]), value=number(r[4]);
        assert((*labels)[t]==-2 && abs(value)<=1);
        (*labels)[t]=int8_t(value);
    });
}

struct Cursor {
    const vector<Release>& clock;
    int side;
    int a=0, b=0, aligned=0;
    int at(int t, const int *window) {
        while (b<int(clock.size()) && clock[b].day<=t-window[0])
            aligned+=clock[b++].side==side;
        while (a<b && clock[a].day<t-window[1])
            aligned-=clock[a++].side==side;
        return b-a<window[2]?0:1+int(aligned>0);
    }
};

void exposures(int fold_id, bool forward, const int *window, int signal,
               int side, int confirm, int side2, Flags& output) {
    const auto& first_source=signals.at(signal);
    const auto& second_source=signals.at(confirm<0?signal:confirm);
    assert(first_source.expected[fold_id]>=0 && second_source.expected[fold_id]>=0);
    Cursor one{first_source.history[fold_id],side}, two{second_source.history[fold_id],side2};
    auto observe=[&](int t) {
        int v=one.at(t,window);
        if (confirm>=0) v=min(v,two.at(t,window));
        output[t]=int8_t(v);
    };
    int lower=first[STARTS[fold_id]-1900][0];
    if (forward) {
        for (int t : month_close) if (t>=lower) observe(t);
    } else {
        for (int t=lower;t<=cut;++t) observe(t);
    }
}

// Simulate independent ranks in shrinking urns. Slot indices never repeat
// within a question. Across questions reuse common random numbers for speed.
struct alignas(64) Uniform { array<uint16_t,DRAWS> value; };
using Source = array<array<uint32_t,DRAWS>,NSLOTS>;
array<Source,3> raw;
unique_ptr<Uniform> cached[MAX_N+1][NSLOTS];
size_t blocks_used=0;
const uint16_t *ranks(unsigned population, unsigned slot) {
    assert(population>0 && population<=MAX_N);
    slot%=NSLOTS;
    auto& destination=cached[population][slot];
    if (!destination) {
        destination=make_unique<Uniform>();
        ++blocks_used;
        // Exact multiply-high mapping. Reject the low incomplete interval
        // instead of reducing a raw integer modulo the population.
        uint32_t rejection=uint32_t(0-population)%population;
        for (int k=0;k<DRAWS;++k) {
            int attempt=0;
            uint64_t product;
            do {
                assert(attempt<int(raw.size()));
                product=uint64_t(raw[attempt++][slot][k])*population;
            } while (uint32_t(product)<rejection);
            destination->value[k]=uint16_t(product>>32);
        }
    }
    return destination->value.data();
}

struct Bin {
    uint16_t size, good, selected, first_year, last_year;
    void add(int year, bool success, bool selected_here) {
        if (!size) first_year=uint16_t(year);
        last_year=uint16_t(year);
        ++size;
        good+=success;
        selected+=selected_here;
    }
    bool free() const { return size>selected; }
    bool diverse() const { return free() && last_year>first_year; }
};
using Buckets = array<Bin,NSTRATA>;

struct Simulations {
    alignas(64) uint16_t hits[DRAWS]={};
    unsigned slot;
    explicit Simulations(int cell) : slot((149U*cell+31U)%NSLOTS) {}
    void add(int n, int h, int k) {
        // Sort dates by success (hits first) and then by time. Removing
        // the drawn date leaves the hits together, so their count alone
        // suffices to map the next random rank to the correct outcome.
        if (k==1) {
            const uint16_t *u=ranks(n,slot++);
            for (int i=0;i<DRAWS;++i) hits[i]+=uint16_t(u[i]<h);
        } else {
            alignas(64) uint16_t remaining[DRAWS];
            fill_n(remaining,DRAWS,uint16_t(h));
            for (int draw=0;draw<k;++draw) {
                const uint16_t *u=ranks(n-draw,slot++);
                for (int i=0;i<DRAWS;++i)
                    remaining[i]-=uint16_t(u[i]<remaining[i]);
            }
            for (int i=0;i<DRAWS;++i) hits[i]+=uint16_t(h-remaining[i]);
        }
    }
};

long double choose(int n, int k) {
    assert(0<=k && k<=n);
    long double value=1;
    for (int j=1;j<=min(k,n-k);++j) value=value*(n-j+1)/j;
    return value;
}

struct Law {
    long double prob[NSLOTS+1];
    int degree=0;
    Law() { prob[0]=1; }
    void add(int n, int h, int k) {
        assert(degree+k<=NSLOTS);
        if (k==1) {
            long double up=static_cast<long double>(h)/n;
            prob[degree+1]=up*prob[degree];
            for (int i=degree;i>0;--i) prob[i]+=up*(prob[i-1]-prob[i]);
            prob[0]*=(1-up);
        } else {
            int low=max(0,k-(n-h)), high=min(k,h);
            long double factor[NSLOTS+1], denominator=choose(n,k);
            for (int i=low;i<=high;++i)
                factor[i]=choose(h,i)*choose(n-h,k-i)/denominator;
            for (int j=degree+k;j>=0;--j) {
                long double step=0;
                for (int i=max(low,j-degree);i<=min(j,high);++i) step+=factor[i]*prob[j-i];
                prob[j]=step;
            }
        }
        degree+=k;
    }
    double tail(int boundary) const {
        if (boundary<=0) return 1;
        long double result=0;
        for (int j=boundary;j<=degree;++j) result+=prob[j];
        assert(result>=0 && result<=1+1e-13L);
        return double(min(1.L,result));
    }
};

// Kept byte layout is mirrored by the NumPy reader. The stream is private.
struct Output {
    double expected=0,p=1,se=NA,t=NA,sr=NA,skew=NA,kurt=NA,exact_var=0;
    uint32_t cell=0,draw_total=0;
    uint16_t active=0,pool=0,pool_hits=0,n=0,hits=0,multi=0,free=0,exceed=0;
    uint8_t era_ok=0,era_pos=0,batch=0,forward=0,rankable=0,padding[3]={};
};
static_assert(sizeof(Output)==96);

struct Study {
    Buckets strata = {};
    array<Buckets,3> eras = {};
    int era_hits[3]={};
    uint16_t memberships[NSLOTS];
    bool responses[NSLOTS];
    int last_block=-1;
    Output row;
    void enter(const Point& pt, bool success, bool chosen, bool active, bool forward) {
        assert(pt.group>=0 && pt.group<NSTRATA);
        const auto& dt=days[pt.day];
        ++row.pool;
        row.pool_hits+=success;
        row.active+=active;
        strata[pt.group].add(dt.year,success,chosen);
        if (chosen) {
            assert(row.n<NSLOTS && pt.day/270>last_block);
            last_block=pt.day/270;
            responses[row.n]=success;
            memberships[row.n]=uint16_t(pt.group);
            row.hits+=success;
            ++row.n;
        }
        if (forward && pt.within) {
            eras[dt.era][pt.group].add(dt.year,success,chosen);
            era_hits[dt.era]+=success && chosen;
        }
    }
    void dated(const vector<Point>& dates, int start, int length, const Flags& release) {
        int previous=-ND;
        for (const auto& p : dates) {
            if (p.day<start || p.group<0 || !release[p.day]) continue;
            bool selected=p.outcome && (p.day-previous>length);
            if (p.outcome) previous=p.day;   // Join every neighbouring pair transitively.
            enter(p,release[p.day]==2,selected,p.outcome,false);
        }
    }
    void forward(const vector<Point>& dates, int start, int length, const Flags& release,
                 const Flags *regime, int direction) {
        int last_month=-ND, last_kept=-ND;
        for (const auto& p : dates) {
            int t=p.day;
            if (t<start || !release[t]) continue;
            int state_value=regime?(*regime)[t]:1;
            assert(state_value>=-1);
            if (state_value<0) continue;
            bool active=release[t]==2 && state_value==1;
            int month=days[t].serial_month;
            bool fresh=active && month>last_month+1 && t>last_kept+length;
            if (active) last_month=month;
            if (fresh) last_kept=t;
            // A missing price path or prior-day phase cannot release a cooldown.
            if (p.outcome!=-9 && p.group>=0)
                enter(p,p.outcome==direction,fresh,active,true);
        }
    }
    void splits() {
        for (int e=0;e<3;++e) {
            int n=0, multi=0;
            long double expectation=0;
            for (const auto& g : eras[e]) if (g.selected) {
                n+=g.selected;
                if (g.diverse()) multi+=g.selected;
                expectation+=static_cast<long double>(g.selected)*g.good/g.size;
            }
            if (n>=2 && multi>0) {
                row.era_ok|=uint8_t(1U<<e);
                if (era_hits[e]-expectation>n*1e-12L) row.era_pos|=uint8_t(1U<<e);
            }
        }
    }
    void infer() {
        if (!row.n) return;
        if (row.forward) splits();
        long double expected=0, variance=0;
        long double fractions[NSTRATA];
        int fixed=0;
        Simulations mc(row.cell);
        Law law;
        for (int j=0;j<NSTRATA;++j) {
            const auto& g=strata[j];
            if (!g.selected) continue;
            int n=g.size, h=g.good, k=g.selected;
            assert(0<k && k<=n && h<=n);
            if (g.free()) row.free+=k;
            if (g.diverse()) row.multi+=k;
            long double rate=static_cast<long double>(h)/n;
            fractions[j]=rate;
            expected+=k*rate;
            if (n>1) variance+=k*rate*(1-rate)*(n-k)/(n-1);
            if (k==n || !h || h==n) {
                fixed+=k==n?h:(h?k:0);
                mc.slot+=k;
            } else {
                law.add(n,h,k);
                mc.add(n,h,k);
            }
        }
        row.rankable=row.n>=10 && row.multi>=5;
        row.expected=double(expected);
        row.exact_var=double(variance);
        row.p=law.tail(row.hits-fixed);
        unsigned total=0, exceed=0;
        for (int j=0;j<DRAWS;++j) {
            total+=mc.hits[j]+fixed;
            exceed+=mc.hits[j]+fixed>=row.hits;
        }
        row.draw_total=total;
        row.exceed=uint16_t(exceed);
        if (row.n<2) return;
        long double num=row.hits-expected, mean=num/row.n;
        long double ss=0, cube=0, fourth=0;
        bool identical=true;
        const Bin& ref=strata[memberships[0]];
        int first_num=responses[0]*ref.size-ref.good;
        for (int i=0;i<row.n;++i) {
            const auto& g=strata[memberships[i]];
            identical&=(responses[i]*g.size-g.good)*ref.size==first_num*g.size;
            long double r=responses[i]-fractions[memberships[i]]-mean;
            ss+=r*r;
            cube+=r*r*r;
            fourth+=r*r*r*r;
        }
        // Every pair of retained dates is more than 270 days apart.
        // Hence no cell has two observations in one bootstrap block.
        if (identical) ss=0;
        long double norm=sqrt(max(ss,variance));
        if (norm>0) {
            row.t=double(num/norm);
            row.se=double(norm/row.n);
        }
        if (ss>0) {
            row.sr=double(mean/sqrt(ss/(row.n-1)));
            row.skew=double(cube*sqrt(static_cast<long double>(row.n))/(ss*sqrt(ss)));
            row.kurt=double(fourth*row.n/(ss*ss));
        }
    }
};

void replay(const string& base, const set<int>& subset) {
    array<Flags,3> flags;
    int expected_id=0, last_batch=0, count=0;
    records(base+"/grid.csv.gz",
            "first_cell,batch,signal,side,confirm,side2,window,state,menu,size", [&](const Row& r) {
        int first_id=number(r[0]), batch=number(r[1]), sig=number(r[2]), side=number(r[3]);
        int confirm=number(r[4]), other=number(r[5]), window=number(r[6]);
        string regime(r[7]);
        auto& menu=menus.at(number(r[8]));
        assert(expected_id==first_id && number(r[9])==int(menu.size()));
        expected_id+=int(menu.size());
        if (!subset.empty()) {
            auto it=subset.lower_bound(first_id);
            if (it==subset.end() || *it>=expected_id) return;
        }
        if (batch!=last_batch) {
            fprintf(stderr,"batch %d at cell %d, %.1f MB in draw table\n",batch,first_id,
                    blocks_used*sizeof(Uniform)/1e6);
            last_batch=batch;
        }
        assert(0<=window && window<4);
        int min_fold=signals.at(sig).base;
        if (confirm>=0) min_fold=max(min_fold,signals.at(confirm).base);
        if (regime!="all") min_fold=max(min_fold,1);
        if (regime.find("slope_")==0) min_fold=2;
        bool own=regime=="above_ma" || regime=="below_ma" ||
                 regime=="high_rv" || regime=="low_rv";
        int length=max(270,WINDOWS[window][1]-WINDOWS[window][0]);
        bool seen[3]={};
        for (int offset=0;offset<int(menu.size());++offset) {
            int cell=first_id+offset;
            if (!subset.empty() && !subset.count(cell)) continue;
            const auto& target=targets.at(menu[offset]);
            const auto& dates=targets.at(target.owner).dates;
            int f=max(target.base,min_fold), start=first[STARTS[f]-1900][0];
            if (!seen[f]) {
                exposures(f,target.orientation!=0,WINDOWS[window],sig,side,
                          confirm,other,flags[f]);
                seen[f]=true;
            }
            Study sample;
            sample.row.cell=uint32_t(cell);
            sample.row.batch=uint8_t(batch);
            if (target.orientation==0) {
                assert(regime=="all");
                sample.dated(dates,start,length,flags[f]);
            } else {
                sample.row.forward=1;
                const Flags *features=nullptr;
                if (regime!="all") {
                    features=state.at({regime,own?target.ticker:"USA"})[f].get();
                    assert(features);
                }
                sample.forward(dates,start,length,flags[f],features,target.orientation);
            }
            sample.infer();
            assert(fwrite(&sample.row,sizeof(Output),1,stdout)==1);
            ++count;
        }
    });
    assert(expected_id==11350976 && count==(subset.empty()?expected_id:int(subset.size())));
    assert(fflush(stdout)==0);
    fprintf(stderr,"completed %d independent rows, %.1f MB in draw table\n",
            count,blocks_used*sizeof(Uniform)/1e6);
}

void test_law() {
    Law law;
    law.add(4,2,2);
    law.add(5,3,1);
    assert(abs(law.tail(2)-17./30.)<1e-14);
    assert(abs(law.tail(3)-.1)<1e-14);
    assert(law.tail(0)==1 && law.tail(4)==0);
    // The two strata have equal margins but consume separate random ranks.
    Simulations mc(8);
    mc.add(4,2,2);
    mc.add(4,2,2);
    bool odd=false;
    for (int i=0;i<DRAWS;++i) {
        assert(mc.hits[i]<=4);
        if (mc.hits[i]%2) odd=true;
    }
    assert(odd);
}
}  // namespace

int main(int argc, char **argv) {
    assert(argc==4 || argc==5);
    std::ifstream stream(argv[3],std::ios::binary);
    stream.read(reinterpret_cast<char*>(&raw),sizeof(raw));
    assert(stream && stream.peek()==EOF);
    test_law();
    init_days();
    read_layout(argv[1],argv[2]);
    read_clocks(argv[1]);
    read_outcomes(argv[1]);
    std::set<int> subset;
    if (argc==5) {
        records(argv[4],"cell",[&](const Row& row) { assert(subset.insert(number(row[0])).second); });
        assert(subset.size()==195);
    }
    replay(argv[1],subset);
}
