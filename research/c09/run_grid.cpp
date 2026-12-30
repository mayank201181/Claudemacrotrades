// Run the fixed menus for one discovery batch. Output statistics and influence vectors,
// plus one top three for every null grid. Run time never enters the score.
#include "c09_core.hpp"
#include <omp.h>
#include <iomanip>
using namespace c09;

struct Weight{
    Span span;
    double mass;
};
struct PoolRow{
    Span span;
    int group,anchor;
};

// Conditional on the clock, the event case and control weights do not depend on
// any sign. Collapse exactly equal release ranges before recomputing all rolls.
void retrospective(const Data& d,const Job& j,const Target& target,int cell,Stat& r,Worker& worker){
    int year=max(j.year,target.year);
    Switch sig(d,j,year);
    const auto& w=sig.window;
    Counts count;
    int last=-10000000;
    vector<PoolRow> rows;
    rows.reserve(target.obs.size());
    for(auto& v:target.obs){
        if(v.year<year || v.stratum<0) continue;
        Span span=sig.next(v.day);
        if(!span.usable(w)) continue;
        bool hit=sig.on(span,0);
        count.group[v.stratum].add(v.year,hit);
        r.pool++; r.pool_hits+=hit;
        bool first=v.y && v.day-last>w.gap();
        if(v.y){
            r.n_active++;
            last=v.day;
            if(first) count.add(v.stratum,v.block,hit);
        }
        rows.push_back({span,v.stratum,int(first)});
    }
    finish(count,r,worker.residual,worker.id);
    worker.observe(cell,r);
    Audit* audit=worker.request(cell,d);
    if(!r.ranked()) return; // Every draw has the same event anchors and usable slots.
    vector<Weight> terms;
    terms.reserve(2048);
    for(auto& v:rows){
        auto& g=count.group[v.group];
        if(g.selected==0) continue;
        double mass=v.anchor-double(g.selected)/g.size;
        if(!terms.empty() && terms.back().span==v.span) terms.back().mass+=mass;
        else terms.push_back({v.span,mass});
    }
    Draw result{};
    auto& a=sig.a; auto& b=sig.b;
    const auto& h=a.tape->since[a.sign<0];
    const auto& k=a.tape->offset;
    for(auto& term:terms){
        if(term.mass==0) continue;
        auto& x=term.span.first;
        auto& y=term.span.second;
        if(b.tape){
            const auto& u=b.tape->since[b.sign<0];
            const auto& l=b.tape->offset;
            #pragma omp simd
            for(int z=0;z<D;z++){
                bool hit=(h[x.last-k[z+1]]<x.width) & (u[y.last-l[z+1]]<y.width);
                result[z]+=hit?term.mass:0.;
            }
        }else{
            #pragma omp simd
            for(int z=0;z<D;z++) result[z]+=(h[x.last-k[z+1]]<x.width)?term.mass:0.;
        }
    }
    for(int z=0;z<D;z++) worker.score(cell,z+1,r,result[z]/(r.n+10),audit);
}

inline int era(int year){return year<2000?0:year<2018?1:2;}
struct Base{
    const Target* t;
    int skip,cell;
    Stat* result;
    Audit* audit=nullptr;
    array<Group,MAX_S> group{};
    // y minus matched probability for each valid onset. A negative ID is unavailable.
    struct Candidate{double diff; int group,size;};
    vector<Candidate> dates;
    const Entry& at(int i) const{return t->obs[i+skip];}
    Base(const Target* target,int start_row,int id,Stat* out):
        t(target),skip(start_row),cell(id),result(out){}
    void setup(const Data& d,const vector<int>& valid,const vector<int>& onsets,
               const vector<int>& active,Worker& worker){
        Stat& r=*result;
        audit=worker.request(cell,d);
        array<array<Group,MAX_S>,3> periods{};
        for(int i:valid){
            auto& v=at(i);
            if(v.y<0 || v.stratum<0) continue;
            group[v.stratum].add(v.year,v.y);
            r.pool++; r.pool_hits+=v.y; r.n_active+=active[i];
            int e=era(v.year);
            if(era(v.end_year)==e) periods[e][v.stratum].add(v.year,v.y);
        }
        dates.resize(t->obs.size()-skip,Candidate{0,-1,0});
        for(int i:valid){
            auto& v=at(i);
            if(v.y<0 || v.stratum<0) continue;
            auto& g=group[v.stratum];
            dates[i]={v.y-g.prob(),v.stratum,g.size};
        }
        Counts counts; counts.group=group;
        int n[3]={},h[3]={},m[3]={};
        double expect[3]={};
        for(int i:onsets){
            if(dates[i].group<0) continue;
            auto& v=at(i);
            counts.add(v.stratum,v.block,v.y);
            int e=era(v.year);
            if(era(v.end_year)==e){
                auto& g=periods[e][v.stratum];
                g.selected++;
                n[e]++; h[e]+=v.y; expect[e]+=g.prob();
            }
        }
        for(int e=0;e<3;e++){
            for(auto& g:periods[e])
                if(g.selected<g.size && g.year<0) m[e]+=g.selected;
            if(n[e]>=2 && m[e]){
                r.era_ok|=1<<e;
                if(h[e]-expect[e]>n[e]*EPS) r.era_pos|=1<<e;
            }
        }
        finish(counts,r,worker.residual,worker.id);
        worker.observe(cell,r);
    }
    void score(const vector<int>& cases,int k,Worker& worker,bool perm){
        if(cases.size()<10 || result->pool<10) return;
        int n=0,multi=0;
        double lift=0;
        // There is at most one decision in a given month of a year. More than
        // one pool member therefore means more than one year in this stratum.
        uint8_t used[MAX_S]{};
        for(int i:cases){
            auto& a=dates[i];
            if(a.group<0) continue;
            n++;
            lift+=a.diff;
            if(a.size>1){
                multi++;
                if(++used[a.group]==a.size) multi-=a.size;
            }
        }
        if(n>=10 && multi>=5) worker.score(cell,k,*result,lift/(n+10),audit,perm);
    }
};

struct GroupKey{
    int year,symbol;
    bool operator<(const GroupKey& x) const{return tie(year,symbol)<tie(x.year,x.symbol);}
};

// Same onset vector for all horizons and markets with a common decision clock.
// Coverage of the future path only affects the matched estimate downstream.
void prospective(const Data& d,const Job& j,Stat* out,Worker& worker){
    map<GroupKey,vector<Base>> groups;
    for(int q=0;q<j.size;q++){
        const auto& t=d.targets[d.menus[j.menu][q]];
        int year=max(j.year,t.year),symbol=j.state>=d.own?t.symbol:0;
        int skip=int(lower_bound(t.obs.begin(),t.obs.end(),year,
                  [](const Entry& x,int y){return x.year<y;})-t.obs.begin());
        auto& g=groups[{year,symbol}];
        g.emplace_back(&t,skip,j.cell+q,out+q);
    }
    // Prevent invalidating pointers to per-cell audit vectors during this job.
    if(worker.audit.capacity()<worker.audit.size()+j.size) worker.audit.reserve(worker.audit.size()+2*j.size);
    for(auto& p:groups){
        auto& b=p.second;
        auto& ref=b.front();
        int year=p.first.year;
        int n=int(ref.t->obs.size())-ref.skip;
        for(auto& t:b) assert(int(t.t->obs.size())-t.skip==n);
        const Regime* state=j.state?&d.regimes.at({j.state,p.first.symbol,year}):nullptr;
        if(state && state->months!=n) throw runtime_error("Different state and forecast lengths");
        Switch sig(d,j,year);
        const auto& win=sig.window;
        int cooldown=win.gap();
        vector<Span> terms(n);
        vector<int> valid,active(n),cases,day(n);
        vector<int8_t> raw(n);
        valid.reserve(n); cases.reserve(128);
        for(int i=0;i<n;i++){
            day[i]=ref.at(i).day;
            terms[i]=sig.next(day[i]);
            if(terms[i].usable(win) && (!state || state->path(0)[i]>=0)){
                valid.push_back(i);
                raw[i]=sig.on(terms[i],0);
            }
        }
        for(int pass=0;pass<=(state!=nullptr);pass++){
            bool perm=pass==1;
            for(int k=perm?1:0;k<=D;k++){
                cases.clear();
                int last=-10000000,prev=-2;
                const int8_t* path=state?state->path(perm?k:0):nullptr;
                for(int i:valid){
                    bool on=(perm?raw[i]:sig.on(terms[i],k)) && (!path || path[i]==1);
                    if(!k) active[i]=on;
                    if(!on) continue;
                    if(prev!=i-1 && day[i]-last>cooldown){
                        cases.push_back(i);
                        last=day[i];
                    }
                    prev=i;
                }
                if(!k){
                    for(auto& t:b) t.setup(d,valid,cases,active,worker);
                    if(int(valid.size())<10) break;
                }else if(cases.size()>=10){
                    for(auto& t:b) t.score(cases,k,worker,perm);
                }
            }
        }
    }
}

void execute(const Data& d,int batch,const string& prefix,int threads,bool audit_only){
    vector<Worker> workers(threads);
    vector<int> ids;
    int first=-1,end=-1;
    for(size_t h=0;h<d.jobs.size();h++){
        auto& j=d.jobs[h];
        if(j.batch!=batch) continue;
        if(first<0) first=j.cell;
        end=j.cell+j.size;
        auto it=d.audits.lower_bound(j.cell);
        if(!audit_only || (it!=d.audits.end() && *it<end)) ids.push_back(int(h));
    }
    if(first<0 || end<=first) throw runtime_error("Empty batch");
    vector<Stat> all(end-first);
    for(int k=0;k<threads;k++){
        workers[k].id=k;
        workers[k].audit.reserve(d.audits.size()+128);
        if(!audit_only) workers[k].residual.reserve(uint64_t(end-first)*12/threads);
    }
    #pragma omp parallel for num_threads(threads) schedule(dynamic,8)
    for(size_t r=0;r<ids.size();r++){
        const auto& j=d.jobs[ids[r]];
        Worker& w=workers[omp_get_thread_num()];
        auto& menu=d.menus[j.menu];
        if(d.targets[menu[0]].event){
            for(int q=0;q<j.size;q++)
                retrospective(d,j,d.targets[menu[q]],j.cell+q,all[j.cell-first+q],w);
        }else prospective(d,j,&all[j.cell-first],w);
    }
    array<Top,D+1> maxes{};
    uint64_t cumulative=0;
    vector<uint64_t> base;
    ofstream residual(prefix+".influence",ios::binary),audit(prefix+".audit",ios::binary);
    for(auto& w:workers){
        for(int k=0;k<=D;k++) maxes[k].merge(w.top[k]);
        for(auto& a:w.audit){
            write_n(audit,&a.cell,1);
            write_n(audit,a.shift.data(),D);
            write_n(audit,a.perm.data(),D);
        }
        write_n(residual,w.residual.data(),w.residual.size());
        base.push_back(cumulative);
        cumulative+=w.residual.size();
    }
    ofstream output(prefix+".stats",ios::binary);
    for(auto& r:all){r.offset+=base[r.worker]; r.worker=0;}
    write_n(output,all.data(),all.size());
    ofstream top(prefix+".top");
    top<<setprecision(17);
    for(auto& x:maxes){
        for(int q=0;q<3;q++) top<<x.index[q]<<' '<<x.value[q]<<' ';
        top<<'\n';
    }
    residual.close(); audit.close(); output.close(); top.close();
    if(!residual || !audit || !output || !top) throw runtime_error("IO failure");
    cout<<"Batch "<<batch<<" coverage ["<<first<<","<<end<<") jobs "<<ids.size()
        <<" contributions "<<cumulative<<endl;
}

int main(int argc,char** argv){
    try{
        if(argc!=6) throw runtime_error("run_grid input batch output_prefix threads audit_only");
        Data d;
        d.load(argv[1]);
        execute(d,stoi(argv[2]),argv[3],stoi(argv[4]),stoi(argv[5])!=0);
        return 0;
    }catch(const exception& e){
        cerr<<e.what()<<endl;
        return 1;
    }
}
