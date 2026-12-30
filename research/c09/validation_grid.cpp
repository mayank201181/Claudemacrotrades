// Aggregate-only companion check of non-shortlisted projections.
// Missing source and destination clocks never produce a zero-return observation.
#include "c09_core.hpp"
#include <omp.h>
using namespace c09;

namespace validation {
constexpr int FOLDS=3;
constexpr int MAX_TARGET=1024;
int fold(int year){
    if(year==1900) return 0;
    if(year==1970) return 1;
    if(year==1976) return 2;
    throw runtime_error("Unregistered partition");
}
struct Panel{
    int event;
    vector<Entry> rows;
    vector<int8_t> states;
    int ns;
};
struct Sample{
    int code;
    int year;
    int available;
    int label;
};
struct TaskMap{
    int dst[2][MAX_TARGET][FOLDS];
    vector<Panel> panels;
    void load(const string& file,Data& d){
        ifstream f(file,ios::binary);
        if(take<int>(f)!=MAGIC) throw runtime_error("Invalid transfer file");
        for(int n=take<int>(f);n>0;n--){
            int id=take<int>(f),year=take<int>(f);
            Tape& t=d.signals.at({id,year});
            read_v(f,t.values,take<int>(f));
            t.offset.fill(0);
            t.init();
        }
        panels.resize(take<int>(f));
        for(auto& p:panels){
            p.event=take<int>(f);
            int n=take<int>(f);
            p.ns=take<int>(f);
            read_v(f,p.rows,n);
            read_v(f,p.states,n*p.ns);
            int last=-999999;
            for(auto& z:p.rows){
                assert(last<z.day && z.block>=0 && z.block<d.blocks && z.stratum<MAX_S);
                last=z.day;
            }
        }
        memset(dst,-1,sizeof(dst));
        for(int n=take<int>(f);n>0;n--){
            int spill=take<int>(f),target=take<int>(f),year=take<int>(f),idx=take<int>(f);
            assert(target<MAX_TARGET && idx<int(panels.size()));
            dst[spill][target][fold(year)]=idx;
        }
        if(take<int>(f)!=MAGIC || f.peek()!=EOF) throw runtime_error("Misaligned transfer file");
    }
};

struct Pooled {
    double expected=0;
    uint64_t blocks[3]={};
    int active=0,n=0,hits=0,multi=0;
    uint16_t mapped=0,covered=0,observed=0,positive=0;
    void join(const Pooled& x){
        expected+=x.expected;
        for(int k=0;k<3;k++) blocks[k]|=x.blocks[k];
        active+=x.active; n+=x.n; hits+=x.hits; multi+=x.multi;
        mapped+=x.mapped; covered+=x.covered; observed+=x.observed; positive+=x.positive;
    }
};
static_assert(sizeof(Pooled)==56);

Pooled compute(const Data& d,const Job& j,const Panel& panel,int year){
    Pooled out;
    out.mapped=1;
    Switch s(d,j,year);
    if(int(s.a.tape->values.size())<s.window.mincount ||
       (s.b.tape && int(s.b.tape->values.size())<s.window.mincount)) return out;
    if(panel.rows.empty()) return out;
    int gap=s.window.gap();
    array<Group,MAX_S> counts{};
    int last=-10000000;
    bool previous=false;
    size_t m=panel.rows.size();
    if(j.state && panel.ns<=j.state) throw runtime_error("Missing conditioning state");
    for(size_t i=0;i<m;i++){
        auto& r=panel.rows[i];
        int state=j.state?panel.states[j.state*m+i]:1;
        Span z=s.next(r.day);
        bool eligible=z.usable(s.window) && state>=0;
        bool valid=eligible && r.y>=0 && r.stratum>=0;
        bool on=eligible && s.on(z,0);
        int hit;
        bool anchor;
        if(panel.event){
            if(!valid) continue;
            hit=on;
            if(r.y) out.active++;
            anchor=r.y && r.day-last>gap;
            if(r.y) last=r.day;
        }else{
            on=on && state==1;
            anchor=on && !previous && r.day-last>gap;
            if(anchor) last=r.day;
            previous=on;
            if(!valid) continue;
            hit=r.y;
            if(on) out.active++;
        }
        out.covered=1;
        Group& g=counts[r.stratum];
        g.add(r.year,hit);
        if(anchor){
            out.n++; out.hits+=hit;
            g.selected++;
            out.blocks[r.block/64]|=uint64_t(1)<<(r.block%64);
        }
    }
    if(out.n){
        out.observed=1;
        for(auto& g:counts) if(g.selected>0){
            out.expected+=g.prob()*g.selected;
            if(g.size>g.selected && g.year<0) out.multi+=g.selected;
        }
        out.positive=(out.hits-out.expected)>EPS*out.n;
    }
    return out;
}

struct Project{
    Data d;
    vector<Pooled> results;
    vector<int> eligible;
    void process(const string& path,int workers){
        TaskMap inputs;
        inputs.load(path,d);
        #pragma omp parallel for num_threads(workers) schedule(dynamic,32)
        for(size_t ix=0;ix<d.jobs.size();ix++){
            const Job& j=d.jobs[ix];
            const auto& menu=d.menus[j.menu];
            int spill=(j.batch==6);
            // The national mapping often sends several source tickers to the same index.
            // Compute that exact counterpart once, then attach it to each question.
            array<int,128> keys;
            array<Pooled,128> cache;
            int stored=0;
            for(int k=0;k<j.size;k++){
                int cell=j.cell+k;
                if(!eligible[cell]) continue;
                const Target& t=d.targets[menu[k]];
                int yr=max(t.year,j.year);
                int mapped=inputs.dst[spill][t.id][fold(yr)];
                if(mapped<0) continue;
                int key=mapped*FOLDS+fold(yr);
                int i=0;
                while(i<stored && keys[i]!=key) ++i;
                if(i==stored){
                    assert(stored<128);
                    cache[i]=compute(d,j,inputs.panels[mapped],yr);
                    keys[i]=key;
                    stored++;
                }
                results[cell].join(cache[i]);
            }
        }
    }
    void run(int argc,char** argv){
        d.load(argv[1]);
        size_t total=d.jobs.back().cell+d.jobs.back().size;
        results.resize(total);
        eligible.assign(total,1);
        ifstream excluded(argv[2]);
        int k,count=0;
        while(excluded>>k){
            if(eligible.at(k)!=1) throw runtime_error("Duplicate omission");
            eligible[k]=0; count++;
        }
        if(!count || count>20) throw runtime_error("Missing seal");
        for(int i=5;i<argc;i++){
            process(argv[i],stoi(argv[4]));
            cout<<"Closed "<<i-4<<" of "<<argc-5<<" transfer panels"<<endl;
        }
        ofstream out(argv[3],ios::binary);
        write_n(out,results.data(),results.size());
        out.close();
        if(!out) throw runtime_error("Could not persist the aggregate fold");
    }
};
} // namespace validation
int main(int argc,char** argv){
    try{
        if(argc<6) throw runtime_error("validation_grid discovery exclusions output threads panel...");
        validation::Project project; project.run(argc,argv);
        return 0;
    }catch(const exception& e){
        cerr<<e.what()<<endl;
        return 1;
    }
}
