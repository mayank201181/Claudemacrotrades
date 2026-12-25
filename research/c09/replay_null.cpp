// Independent C09 selection and state resampling. The runner extracts the
// calendar reader from the signed-panel replay, which the replicator sealed
// before inspecting the numerical inputs to the discovery pipeline.
#include "calendar_reader.hpp"
#include <iomanip>
#include <tuple>

namespace {
using namespace std;
constexpr int ROT = 1000, SIM = ROT+1, WORDS = 19, MONTHS = 1187;
constexpr double EPS = 1.e-12;
struct Rolls { array<int,SIM> shift; };
vector<array<Rolls,3>> all_rolls;
void init_rolls(const string& folder) {
    all_rolls.resize(signals.size());
    ifstream input(folder+"/rolls.f64",ios::binary);
    array<double,ROT> raw;
    for (int i=0;i<int(signals.size());++i) {
        assert(input.read(reinterpret_cast<char*>(raw.data()),sizeof(raw)));
        for (int f=0;f<3;++f) {
            int n=int(signals[i].history[f].size());
            auto& changes=all_rolls[i][f].shift;
            changes.fill(0);
            if (n<2) continue;
            vector<int> short_series;
            if (n<48) {
                for (int s=24;s<24+n;++s) if (s%n) short_series.push_back(s%n);
            }
            for (int d=1;d<SIM;++d) {
                double u=raw[d-1];
                changes[d]=(n>=48?24+int(u*(n-47)):short_series.at(int(u*short_series.size())));
                assert(changes[d]>0 && changes[d]<n);
            }
        }
    }
    assert(input.peek()==EOF);
}

struct Bits {
    uint64_t word[WORDS+1]={};  // Last word accommodates a span ending in the final month.
    void set(int t) { word[t/64]|=uint64_t(1)<<(t%64); }
    bool at(int t) const { return (word[t/64]>>(t%64))&1U; }
};
struct Feature {
    Bits coverage;
    array<Bits,SIM> active;
};
using StateKey = tuple<string,string,int>;
map<StateKey,Feature> states;
Feature unconditional;
array<int,ND> month_id;
int resume_after[4][MONTHS];
int initial_word[3];
void init_months(const string& folder) {
    static_assert(WORDS*64>=MONTHS);
    assert(month_close.size()==MONTHS);
    month_id.fill(-1);
    for (int m=0;m<MONTHS;++m) {
        unconditional.coverage.set(m);
        unconditional.active[0].set(m);
        int t=month_close[m];
        month_id[t]=m;
        for (int w=0;w<4;++w) {
            int horizon=t+max(270,WINDOWS[w][1]-WINDOWS[w][0]);
            resume_after[w][m]=int(upper_bound(month_close.begin(),month_close.end(),horizon)
                                   -month_close.begin());
        }
    }
    for (int f=0;f<3;++f) {
        auto begin=lower_bound(month_close.begin(),month_close.end(),first[STARTS[f]-1900][0]);
        initial_word[f]=int(begin-month_close.begin())/64;
    }
    ifstream stream(folder+"/permutations.u8",ios::binary);
    records(folder+"/regimes.csv","state,symbol,year,chunks", [&](const Row& r) {
        string name(r[0]), symbol(r[1]);
        int f=fold(number(r[2])), blocks=number(r[3]);
        auto& feature=states[{name,symbol,f}];
        const auto& info=*state.at({name,symbol}).at(f);
        vector<int> places;
        vector<bool> labels;
        for (int m=0;m<MONTHS;++m) {
            int d=month_close[m];
            if (info[d]<0) continue;
            places.push_back(m);
            labels.push_back(info[d]);
            feature.coverage.set(m);
            if (info[d]) feature.active[0].set(m);
        }
        assert((int(labels.size())+11)/12==blocks);
        vector<uint8_t> order(blocks);
        for (int sim=1;sim<SIM;++sim) {
            assert(stream.read(reinterpret_cast<char*>(order.data()),blocks));
            int j=0;
            for (int k:order) {
                assert(k<blocks);
                int last=min(int(labels.size()),(k+1)*12);
                for (int from=k*12;from<last;++from,++j)
                    if (labels[from]) feature.active[sim].set(places[j]);
            }
            assert(j==int(places.size()));
        }
    });
    assert(stream.peek()==EOF);
}

struct Span {
    int word=0;
    uint64_t a=0,b=0;
    void mark(Bits& dates) const {
        dates.word[word]|=a;
        dates.word[word+1]|=b;
    }
};
using PulseKey=tuple<int,int,int,int>;
struct Cached {
    long long last;
    unique_ptr<Feature> pulse;
};
map<PulseKey,Cached> month_cache;
long long accesses=0;
const Feature& monthly(int source, int side, int label, int f) {
    if (source<0) return unconditional;
    auto& slot=month_cache[{source,side,label,f}];
    slot.last=++accesses;
    if (slot.pulse) return *slot.pulse;
    if (month_cache.size()>720) {
        auto oldest=min_element(month_cache.begin(),month_cache.end(),
            [](const auto& x,const auto& y) { return x.second.last<y.second.last; });
        month_cache.erase(oldest);
    }
    slot.pulse=make_unique<Feature>();
    auto& out=*slot.pulse;
    const int *window=WINDOWS[label];
    const auto& history=signals.at(source).history[f];
    int n=int(history.size());
    assert(n==signals[source].expected[f]);
    if (!n) return out;
    Cursor availability{history,side};
    for (int i=0;i<MONTHS;++i)
        if (availability.at(month_close[i],window)) out.coverage.set(i);
    vector<Span> spans(n);
    vector<int> aligned;
    // A given slot can activate at most 13 consecutive monthly decisions.
    // Encode those decisions once and move signed releases across the slots.
    for (int j=0;j<n;++j) {
        const auto& p=history[j];
        if (p.side==side) aligned.push_back(j);
        auto a=lower_bound(month_close.begin(),month_close.end(),p.day+window[0]);
        auto b=upper_bound(a,month_close.end(),p.day+window[1]);
        if (a==b) continue;
        int initial=int(a-month_close.begin()), width=int(b-a);
        assert(width>0 && width<64);
        uint64_t mask=(uint64_t(1)<<width)-1;
        int offset=initial%64;
        spans[j]={initial/64,mask<<offset,offset?mask>>(64-offset):0};
    }
    for (int draw=0;draw<SIM;++draw) {
        int turn=all_rolls[source][f].shift[draw];
        auto& mask=out.active[draw];
        for (int j:aligned) {
            int target=j+turn;
            if (target>=n) target-=n;
            spans[target].mark(mask);
        }
        for (int w=0;w<WORDS;++w) mask.word[w]&=out.coverage.word[w];
    }
    return out;
}

struct Candidate { int cell; double value; };
inline bool earlier(const Candidate& a,const Candidate& b) {
    return a.value>b.value || (a.value==b.value && a.cell<b.cell);
}
struct Winners {
    Candidate best[3]={{-1,-1.e10},{-1,-1.e10},{-1,-1.e10}};
    vector<Candidate> ties;
    void consider(int id,double score) {
        if (score<best[2].value-EPS) return;
        Candidate p{id,score};
        ties.push_back(p);
        if (!earlier(p,best[2])) return;
        int k=2;
        while (k && earlier(p,best[k-1])) { best[k]=best[k-1]; --k; }
        best[k]=p;
        if (ties.size()>4096 && ties.size()%1024==0) {
            auto end=remove_if(ties.begin(),ties.end(),
                               [&](const Candidate& v){return v.value<best[2].value-EPS;});
            ties.erase(end,ties.end());
        }
    }
};
array<Winners,SIM> leaders;
struct Counters {
    double observed=NA;
    uint16_t rotations=0, extreme=0, permutations=0, placebo=0;
};
static_assert(sizeof(Counters)==16);
struct Detailed {
    array<double,ROT> shifted, permuted;
    Detailed() { shifted.fill(NA); permuted.fill(NA); }
};
map<int,Detailed> audit;
struct Counter {
    int id=0;
    Detailed *details=nullptr;
    Counters row;
    void initialize(int cell) {
        id=cell;
        auto it=audit.find(id);
        if (it!=audit.end()) details=&it->second;
    }
    void observed(double score) {
        row.observed=score;
        leaders[0].consider(id,score);
    }
    void rotation(int j,double score) {
        ++row.rotations;
        row.extreme+=score>=row.observed-EPS;
        if (details) details->shifted[j-1]=score;
        leaders[j].consider(id,score);
    }
    void permutation(int j,double score) {
        ++row.permutations;
        row.placebo+=score>=row.observed-EPS;
        if (details) details->permuted[j-1]=score;
    }
};

struct Exposure {
    int signal,side,confirm,other,label;
    int minimum;
    string filter;
    bool asset;
    explicit Exposure(const Row& r) {
        signal=number(r[2]); side=number(r[3]);
        confirm=number(r[4]); other=number(r[5]);
        label=number(r[6]);
        filter=string(r[7]);
        minimum=signals.at(signal).base;
        if (confirm>=0) minimum=max(minimum,signals.at(confirm).base);
        if (filter!="all") minimum=max(1,minimum);
        if (filter.find("slope_")==0) minimum=2;
        asset=filter=="above_ma" || filter=="below_ma" || filter=="high_rv" || filter=="low_rv";
    }
    int boundary(const Target& t) const { return max(minimum,t.base); }
};

struct Onsets {
    int n;
    uint16_t months[144];
    void build(const Bits& a, const Bits *b, const Bits *c, int label, int first_word) {
        int allowed=0;
        uint64_t continued=0;
        n=0;
        for (int w=first_word;w<WORDS;++w) {
            uint64_t active=a.word[w];
            if (b) active&=b->word[w];
            if (c) active&=c->word[w];
            uint64_t rising=active & ~((active<<1)|continued);
            continued=active>>63;
            while (rising) {
                int month=w*64+__builtin_ctzll(rising);
                rising&=rising-1;
                if (month<allowed) continue;
                assert(n<144 && month<MONTHS);
                months[n++]=uint16_t(month);
                allowed=resume_after[label][month];
            }
        }
    }
};
array<Onsets,SIM> shifted, shuffled;

struct ForwardGroup {
    int f;
    const Feature *regime;
    vector<int> slots;
};
struct Payoff {
    double up,down;
    uint8_t group,capacity;
};
struct Forecast {
    Payoff paths[MONTHS];
    int month_first=0;
    void prepare(const vector<Point>& dates, const Bits& valid, int f) {
        uint8_t size[NSTRATA]={}, pos[NSTRATA]={}, neg[NSTRATA]={};
        int start=first[STARTS[f]-1900][0];
        month_first=0;
        int j=0;
        while (j<int(dates.size()) && dates[j].day<start) ++j;
        assert(j<int(dates.size()));
        month_first=month_id[dates[j].day];
        assert(month_first>=0);
        for (int m=month_first;m<MONTHS;++m,++j) {
            const auto& p=dates[j];
            auto& record=paths[m];
            record.capacity=0;
            if (!valid.at(m) || p.group<0 || p.outcome==-9) continue;
            int g=p.group;
            record.group=uint8_t(g);
            record.capacity=1;
            record.up=int(p.outcome==1);
            record.down=int(p.outcome==-1);
            ++size[g];
            pos[g]+=p.outcome==1;
            neg[g]+=p.outcome==-1;
        }
        for (int m=month_first;m<MONTHS;++m) {
            auto& record=paths[m];
            if (!record.capacity) continue;
            int g=record.group;
            record.capacity=size[g];
            record.up-=double(pos[g])/size[g];
            record.down-=double(neg[g])/size[g];
        }
    }
    inline bool evaluate(const Onsets& onset,double& plus,double& minus) const {
        if (onset.n<10) return false;
        int n=0, available=0;
        uint8_t taken[NSTRATA]={};
        double a=0,b=0;
        for (int j=0;j<onset.n;++j) {
            auto m=onset.months[j];
            assert(m>=month_first);
            const auto& outcome=paths[m];
            int population=outcome.capacity;
            if (!population) continue;
            ++n;
            a+=outcome.up;
            b+=outcome.down;
            // There is at most one forward opportunity per calendar month
            // in a given year. A spare date therefore implies a second year.
            ++available;
            if (++taken[outcome.group]==population) available-=population;
        }
        if (n<10 || available<5) return false;
        plus=a/(n+10);
        minus=b/(n+10);
        return true;
    }
    void count(Counter& up, Counter& down, bool permute) const {
        double a,b;
        if (evaluate(shifted[0],a,b)) {
            up.observed(a);
            down.observed(b);
        }
        for (int k=1;k<=ROT;++k) if (evaluate(shifted[k],a,b)) {
            up.rotation(k,a);
            down.rotation(k,b);
        }
        if (permute) for (int k=1;k<=ROT;++k) if (evaluate(shuffled[k],a,b)) {
            up.permutation(k,a);
            down.permutation(k,b);
        }
    }
};

void forward(const Exposure& e, const vector<int>& menu, Counter *counters) {
    vector<ForwardGroup> groups;
    for (int k=0;k<int(menu.size());k+=2) {
        const auto& target=targets[menu[k]];
        assert(target.orientation==1 && targets[menu.at(k+1)].owner==menu[k]);
        int f=e.boundary(target);
        auto feature=&unconditional;
        if (e.filter!="all")
            feature=&states.at({e.filter,e.asset?target.ticker:"USA",f});
        auto it=find_if(groups.begin(),groups.end(),
            [&](const ForwardGroup& g){return f==g.f && feature==g.regime;});
        if (it==groups.end()) groups.push_back({f,feature,{k}});
        else it->slots.push_back(k);
    }
    for (auto& group:groups) {
        int f=group.f;
        const auto& a=monthly(e.signal,e.side,e.label,f);
        const auto& b=monthly(e.confirm,e.other,e.label,f);
        const auto& state=*group.regime;
        Bits valid;
        bool condition=e.filter!="all";
        bool pair=e.confirm>=0;
        int word=initial_word[f];
        for (int j=word;j<WORDS;++j)
            valid.word[j]=a.coverage.word[j]&b.coverage.word[j]&state.coverage.word[j];
        for (int k=0;k<SIM;++k) {
            shifted[k].build(a.active[k],pair?&b.active[k]:nullptr,condition?&state.active[0]:nullptr,
                             e.label,word);
            if (condition && k) shuffled[k].build(a.active[0],pair?&b.active[0]:nullptr,
                                                  &state.active[k],e.label,word);
        }
        Forecast market;
        for (int i:group.slots) {
            market.prepare(targets[menu[i]].dates,valid,f);
            market.count(counters[i],counters[i+1],condition);
        }
    }
}

// On the event clock, an assessment enters and leaves a lookback on known
// dates. All intervening days have identical shifted labels, even across
// price calendars. Compress the weighted scores onto those date intervals.
struct TurnPrefix {
    const vector<Release>& data;
    const Rolls& rolls;
    int n,lo=0,hi=0;
    vector<int16_t> prefix;
    TurnPrefix(int source,int side,int f)
        : data(signals[source].history[f]), rolls(all_rolls[source][f]),
          n(int(data.size())), prefix(2*n+1) {
        assert(n==signals[source].expected[f]);
        for (int i=0;i<2*n;++i)
            prefix[i+1]=int16_t(prefix[i]+(data[i%n].side==side));
    }
    void boundaries(const int *window,vector<int>& dates) const {
        for (const auto& report:data) {
            if (report.day+window[0]<=cut) dates.push_back(report.day+window[0]);
            if (report.day+window[1]<cut) dates.push_back(report.day+window[1]+1);
        }
    }
    bool advance(int t,const int *window) {
        while (hi<n && data[hi].day<=t-window[0]) ++hi;
        while (lo<hi && data[lo].day<t-window[1]) ++lo;
        return hi-lo>=window[2];
    }
    bool hit(int k) const {
        int shift=n-rolls.shift[k];
        return prefix[hi+shift]!=prefix[lo+shift];
    }
};

struct Piece {
    uint8_t aligned[SIM];
};
struct Frequency {
    int cases=0, size=0, earliest=0, latest=0;
};
struct EventClock {
    int segment[ND];
    vector<Piece> events;
    vector<long double> weights;
    void build(const Exposure& e, int f) {
        auto window=WINDOWS[e.label];
        TurnPrefix one(e.signal,e.side,f), two(e.confirm<0?e.signal:e.confirm,e.other,f);
        bool pair=e.confirm>=0;
        vector<int> boundary={first[STARTS[f]-1900][0],cut+1};
        one.boundaries(window,boundary);
        if (pair) two.boundaries(window,boundary);
        sort(boundary.begin(),boundary.end());
        boundary.erase(unique(boundary.begin(),boundary.end()),boundary.end());
        events.clear();
        fill(segment,segment+boundary[0],-1);
        for (int j=0;j+1<int(boundary.size());++j) {
            int begin=boundary[j], end=boundary[j+1];
            bool usable=one.advance(begin,window);
            if (pair) usable&=two.advance(begin,window);
            if (!usable) {
                fill(segment+begin,segment+end,-1);
                continue;
            }
            int idx=int(events.size());
            events.emplace_back();
            uint8_t *output=events.back().aligned;
            if (pair) {
                for (int k=0;k<SIM;++k) output[k]=one.hit(k)&two.hit(k);
            } else {
                for (int k=0;k<SIM;++k) output[k]=one.hit(k);
            }
            fill(segment+begin,segment+end,idx);
        }
        weights.resize(events.size());
    }
    void count(const vector<Point>& data,int horizon,Counter& report) {
        Frequency groups[NSTRATA];
        int n=0, previous=-ND;
        int representatives[NSLOTS];
        for (const auto& obs : data) {
            if (obs.group<0 || segment[obs.day]<0) continue;
            auto& group=groups[obs.group];
            if (!group.size++) group.earliest=days[obs.day].year;
            group.latest=days[obs.day].year;
            if (obs.outcome) {
                if (obs.day-previous>horizon) {
                    assert(n<NSLOTS);
                    representatives[n++]=segment[obs.day];
                    ++group.cases;
                }
                previous=obs.day;
            }
        }
        if (n<10) return;
        int available=0;
        long double probability[NSTRATA];
        for (int i=0;i<NSTRATA;++i) {
            const auto& g=groups[i];
            if (g.size>g.cases && g.earliest<g.latest) available+=g.cases;
            probability[i]=g.cases?static_cast<long double>(g.cases)/g.size:0;
        }
        if (available<5) return;
        fill(weights.begin(),weights.end(),0);
        for (int i=0;i<n;++i) weights[representatives[i]]+=1;
        for (const auto& obs:data)
            if (obs.group>=0 && segment[obs.day]>=0 && groups[obs.group].cases)
                weights[segment[obs.day]]-=probability[obs.group];
        alignas(64) double values[SIM]={};
        for (int i=0;i<int(events.size());++i) {
            if (!weights[i]) continue;
            double w=double(weights[i]);
            const auto& piece=events[i];
            for (int k=0;k<SIM;++k) values[k]+=w*piece.aligned[k];
        }
        report.observed(values[0]/(n+10));
        for (int k=1;k<SIM;++k) report.rotation(k,values[k]/(n+10));
    }
};
EventClock event_calendar;
void dated(const Exposure& e,const vector<int>& menu,Counter *output) {
    int horizon=max(270,WINDOWS[e.label][1]-WINDOWS[e.label][0]);
    for (int f=e.minimum;f<3;++f) {
        bool made=false;
        for (int k=0;k<int(menu.size());++k) {
            const auto& market=targets[menu[k]];
            if (e.boundary(market)!=f) continue;
            if (!made) {
                event_calendar.build(e,f);
                made=true;
            }
            event_calendar.count(market.dates,horizon,output[k]);
        }
    }
}

void save(const string& folder) {
    ofstream top(folder+"/leaders.csv");
    ofstream near(folder+"/ties.csv");
    top<<setprecision(17)<<"draw,cell_1,rank_1,cell_2,rank_2,cell_3,rank_3,sum3\n";
    near<<setprecision(17)<<"draw,cell,score\n";
    for (int i=0;i<SIM;++i) {
        const auto& row=leaders[i];
        double combined=0;
        top<<i;
        for (const auto& item:row.best) {
            top<<','<<item.cell<<','<<item.value;
            combined+=item.value;
        }
        top<<','<<combined<<'\n';
        for (const auto& item:row.ties)
            if (item.value>=row.best[2].value-EPS) near<<i<<','<<item.cell<<','<<item.value<<'\n';
    }
    assert(top && near);
    ofstream details(folder+"/detail.f64",ios::binary);
    for (const auto& [id,x]:audit) {
        details.write(reinterpret_cast<const char*>(x.shifted.data()),ROT*sizeof(double));
        details.write(reinterpret_cast<const char*>(x.permuted.data()),ROT*sizeof(double));
    }
    assert(details);
}

void run(const string& base,const string& dir,bool sample) {
    records(base+"/audit_cells.csv","cell",[](const Row& r){audit.try_emplace(number(r[0]));});
    assert(audit.size()==195);
    ofstream counts(dir+"/per_cell.bin",ios::binary);
    int done=0,batch=0,total=0;
    records(base+"/grid.csv.gz","first_cell,batch,signal,side,confirm,side2,window,state,menu,size",
            [&](const Row& r){
        int first_id=number(r[0]), size=number(r[9]);
        assert(first_id==total);
        total+=size;
        if (sample) {
            auto it=audit.lower_bound(first_id);
            if (it==audit.end() || it->first>=total) return;
        }
        if (batch!=number(r[1])) {
            batch=number(r[1]);
            fprintf(stderr,"Entering batch %d after %d cells\n",batch,done);
        }
        const auto& menu=menus.at(number(r[8]));
        assert(int(menu.size())==size && size<=96);
        Exposure e(r);
        array<Counter,96> counters;
        for (int i=0;i<size;++i) counters[i].initialize(first_id+i);
        if (targets[menu[0]].orientation) forward(e,menu,counters.data());
        else dated(e,menu,counters.data());
        for (int i=0;i<size;++i) {
            const auto& report=counters[i];
            if (sample && !report.details) continue;
            counts.write(reinterpret_cast<const char*>(&report.row),sizeof(Counters));
            ++done;
        }
    });
    assert(counts && done==(sample?195:11350976));
    save(dir);
    fprintf(stderr,"Wrote %d null comparisons\n",done);
}
} // namespace

int main(int argc,char** argv) {
    assert(argc==5);
    init_days();
    read_layout(argv[1],argv[2]);
    read_clocks(argv[1]);
    read_outcomes(argv[1]);
    init_rolls(argv[3]);
    init_months(argv[3]);
    run(argv[1],argv[3],string(argv[4])=="sample");
}
