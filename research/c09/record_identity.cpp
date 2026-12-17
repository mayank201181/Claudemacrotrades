// Compare complete discovery records within each target. The maps compare
// every byte, including embedded zeros. No probability tests are calculated.
#include "c09_core.hpp"
#include <unordered_map>
#include <iomanip>
#include <sstream>

namespace {
using namespace std;
using c09::Job;
using c09::Data;
using c09::Target;
using c09::Tape;

constexpr int MISSING=-10000000;
struct Offset {
    int job, id;
};

using Dict=unordered_map<string,int>;
struct Index {
    Dict counts, members, complete;
    void reserve(size_t n) {
        counts.reserve(n); members.reserve(n); complete.reserve(n);
    }
};

template<class T> void append(string& s,T v) {
    s.append(reinterpret_cast<const char*>(&v),sizeof(v));
}

// These are the actual inputs to the one-sided comparison. A neutral report
// and one of the opposite sign are both non-fires. Compare all fixed shifts.
using Clock = map<tuple<int,int,int>,int>;
Clock identify_clocks(const Data& data) {
    Clock clock;
    Dict canonical;
    for(const auto& [name,tape]:data.signals) {
        for(int side:{-1,1}) {
            string key;
            for(int offset:tape.offset) append(key,offset);
            for(auto& print:tape.values) {
                append(key,print.day);
                key.push_back(char(print.side==side));
            }
            clock[{name.first,name.second,side}]=canonical.emplace(move(key),int(canonical.size())+1).first->second;
        }
    }
    return clock;
}

struct Feed {
    const Tape& tape;
    int side, shift, next=0, last=MISSING;
    int read(int day, const c09::Window& window) {
        const auto& reports=tape.values;
        int n=int(reports.size());
        while(next<n && reports[next].day<=day-window.left) {
            int rotated=next-shift;
            if(rotated<0) rotated+=n;
            assert(rotated>=0 && rotated<n);
            if(reports[rotated].side==side) last=reports[next].day;
            ++next;
        }
        if(next<window.mincount || reports[next-window.mincount].day<day-window.right) return -1;
        return last>=day-window.right;
    }
};

struct Pool {
    uint16_t n=0,hits=0,k=0;
    int year=0;
    void enter(bool correct, bool chosen, int y) {
        ++n; hits+=correct; k+=chosen;
        if(!year) year=y;
        if(year!=y) year=-1;
    }
};
struct Output {
    double expected=0;
    int32_t design=-1, counts=-1, members=-1, complete=-1;
    uint16_t target=0, active=0, pool=0, pool_hits=0, n=0, hits=0, multi=0, support=0;
};
static_assert(sizeof(Output)==40);

// Target ID fixes the calendar, group of each point and the market response.
// For events, the binary response is instead the occurrence of the lead.
struct Study {
    array<Pool,c09::MAX_S> bin{};
    vector<uint16_t> selected;
    string all, used, cases;
    Output r;

    void run(const Data& data,const Job& job,const Target& t,int draw) {
        const int year=max(t.year,job.year);
        auto& s1=data.signals.at({job.id,year});
        bool paired=job.second>=0;
        auto& s2=paired?data.signals.at({job.second,year}):s1;
        Feed a{s1,job.side,s1.offset.at(draw)}, b{s2,job.side2,s2.offset.at(draw)};
        int sym=job.state>=data.own?t.symbol:0;
        auto* regime=job.state?&data.regimes.at({job.state,sym,year}):nullptr;
        const auto& win=data.windows.at(job.window);
        assert(t.obs.size()<65535 && t.id<65535);
        all.resize(t.obs.size());
        r.target=uint16_t(t.id);
        int tick=-1,previous=MISSING,anchor=MISSING;
        for(size_t i=0;i<t.obs.size();++i) {
            const auto& point=t.obs[i];
            if(point.year<year) continue;
            ++tick;
            int u=a.read(point.day,win), v=paired?b.read(point.day,win):1;
            if(u<0 || v<0) continue;
            bool fired=u && v;
            bool active=false,chosen=false,success=false;
            if(t.event) {
                if(point.stratum<0) continue;
                success=fired;
                if((active=point.y>0)) {
                    chosen=point.day-previous>win.gap();
                    previous=point.day;
                }
            } else {
                int state=regime?regime->labels.at(tick):1;
                if(state<0) continue;
                if((active=fired && state)) {
                    chosen=tick>previous+1 && point.day-anchor>win.gap();
                    previous=tick;
                    if(chosen) anchor=point.day;
                }
                if(point.stratum<0 || point.y<0) continue;
                success=point.y;
            }
            // All eligible responses, episode dates and raw active/event flags.
            all[i]=char(1+2*success+4*chosen+8*active);
            bin.at(point.stratum).enter(success,chosen,point.year);
            ++r.pool;
            r.pool_hits+=success;
            r.active+=active;
            r.hits+=chosen && success;
            if(chosen) selected.push_back(uint16_t(i));
        }
        assert(!regime || tick+1==regime->months);
        r.n=uint16_t(selected.size());
        if(!r.n) return;
        long double expected=0;
        for(uint16_t i:selected) {
            auto& g=bin[t.obs[i].stratum];
            append(cases,i);
            cases.push_back(all[i]&2);
            append(cases,g.n); append(cases,g.hits); append(cases,g.k);
            expected+=static_cast<long double>(g.hits)/g.n;
            r.multi+=g.year<0 && g.n>g.k;
        }
        r.expected=double(expected);
        // Nonzero weight under the published conditional comparison. Ignore
        // activation on non-cases here but retain it for the complete record.
        used.resize(all.size());
        for(size_t i=0;i<all.size();++i) {
            if(all[i] && bin[t.obs[i].stratum].k) {
                used[i]=all[i]&7;
                ++r.support;
            }
        }
    }

    void assign(Index& index,int id) {
        if(!r.n) return;
        r.counts=index.counts.emplace(move(cases),id).first->second;
        r.members=index.members.emplace(move(used),id).first->second;
        r.complete=index.complete.emplace(move(all),id).first->second;
    }
};

struct Roster {
    vector<vector<Offset>> by_target;
    vector<Offset> by_cell;
    vector<Output> result;
    explicit Roster(const Data& data) {
        by_target.resize(data.targets.size());
        for(int k=0;k<int(data.jobs.size());++k) {
            const auto& job=data.jobs[k];
            assert(int(by_cell.size())==job.cell);
            for(int target:data.menus.at(job.menu)) {
                by_target.at(target).push_back({k,int(by_cell.size())});
                by_cell.push_back({k,target});
            }
        }
        result.resize(by_cell.size());
    }

    void process(const Data& data,const Clock& clock,int target) {
        const auto& t=data.targets[target];
        Index index;
        auto& links=by_target[target];
        index.reserve(links.size());
        map<array<int,5>,int> designs;
        for(const auto& link:links) {
            const auto& job=data.jobs[link.job];
            int year=max(job.year,t.year);
            int a=clock.at({job.id,year,job.side});
            int b=job.second<0?0:clock.at({job.second,year,job.side2});
            array<int,5> description{year,job.window,job.state,min(a,b),max(a,b)};
            Study sample;
            sample.r.design=designs.emplace(description,link.id).first->second;
            sample.run(data,job,t,0);
            sample.assign(index,link.id);
            result[link.id]=sample.r;
        }
    }

    void leaders(const Data& data,const string& input, const string& output) {
        ifstream f(input);
        ofstream out(output);
        out<<setprecision(17);
        int draw,cell,last=-1;
        map<int,Index> indices;
        while(f>>draw>>cell) {
            if(last!=draw) {
                assert(last+1==draw);
                last=draw;
                indices.clear();
            }
            auto ref=by_cell.at(cell);
            const auto& t=data.targets[ref.id];
            const auto& job=data.jobs[ref.job];
            Study s;
            s.run(data,job,t,draw);
            s.assign(indices[t.id],cell);
            const auto& r=s.r;
            assert(r.n>=10 && r.multi>=5);
            out<<draw<<','<<cell<<','<<r.target<<','<<result[cell].design<<','<<r.counts<<','
               <<r.members<<','<<r.complete<<','<<r.n<<','<<r.hits<<','<<r.expected<<','
               <<(r.hits-r.expected)/(r.n+10);
            for(int i:s.selected) out<<','<<t.obs[i].day;
            out<<'\n';
        }
        assert(f.eof() && last==c09::D && out.good());
    }
};

} // namespace

int main(int argc,char** argv) {
    if(argc!=4) return 2;
    Data data;
    data.load(argv[1]);
    auto labels=identify_clocks(data);
    Roster roster(data);
    string dir=argv[3];
    int n=int(data.targets.size());
    vector<int> order(n);
    iota(order.begin(),order.end(),0);
    auto load=[&](int i){return data.targets[i].obs.size()*roster.by_target[i].size();};
    sort(order.begin(),order.end(),[&](int i,int j){return load(i)>load(j);});
    size_t total=0;
    for(int i:order) total+=load(i);
    cerr<<n<<" targets, "<<roster.by_cell.size()<<" cells, "<<total<<" opportunity rows before date checks\n";
    #pragma omp parallel for schedule(dynamic,1)
    for(int i=0;i<n;++i) roster.process(data,labels,order[i]);
    ofstream records(dir+"/records.bin",ios::binary);
    c09::write_n(records,roster.result.data(),roster.result.size());
    records.close();
    roster.leaders(data,argv[2],dir+"/leaders.csv");
    return 0;
}
