// Check every matched subset in the existing discovery replay against
// actual dates. Retain totals only. No new random stream or foreign inputs.
#include "c09_core.hpp"
#include <iomanip>
#include <memory>
#include "replica_draws.hpp"

namespace {
using namespace std;
constexpr int UNIX_DAY = 25567; // 1 Jan 1970 measured from 1 Jan 1900
constexpr int NS = c09::MAX_S;
constexpr int B = replica::DRAWS;
constexpr int NONE = -10000000;

struct Episode {
    uint16_t day;
    uint8_t hit, selected;
    uint16_t good, size;
};
static_assert(sizeof(Episode)==8);
struct Candidate {
    int day;
    uint16_t stratum;
    uint8_t success, selected;
};
struct Pool {
    vector<Candidate> good, bad;
    int taken=0;
    void reset() {good.clear(); bad.clear(); taken=0;}
    int count() const {return int(good.size()+bad.size());}
    void add(int date,int label,bool success,bool chosen) {
        auto& bin=success?good:bad;
        assert(bin.empty() || bin.back().day<date);
        bin.push_back({date,uint16_t(label),uint8_t(success),uint8_t(chosen)});
        taken+=chosen;
    }
};
struct Totals {
    uint64_t cells=0, nonempty=0, episodes=0, fixed_full=0, fixed_sign=0;
    uint64_t informative=0, shared=0, released=0, hits=0, one_sided=0;
    long double expected_shared=0;
    void add(const Totals& q) {
        cells+=q.cells;
        nonempty+=q.nonempty;
        episodes+=q.episodes;
        fixed_full+=q.fixed_full;
        fixed_sign+=q.fixed_sign;
        informative+=q.informative;
        shared+=q.shared;
        released+=q.released;
        hits+=q.hits;
        one_sided+=q.one_sided;
        expected_shared+=q.expected_shared;
    }
    void print(ostream& out,int batch,int cell) const {
        assert(episodes==fixed_full+fixed_sign+informative);
        out<<batch<<','<<cell<<','<<cells<<','<<nonempty<<','<<episodes<<','
           <<fixed_full<<','<<fixed_sign<<','<<informative<<','<<released<<','
           <<nonempty*B<<','<<episodes*B<<','<<hits<<','<<one_sided<<','
           <<setprecision(18)<<expected_shared<<','<<shared<<'\n';
    }
};

// One pass over each tape, maintaining only the last eligible observation
// and the last aligned turn. Earlier releases cannot be used a second time.
struct AsOf {
    const vector<c09::Release>& clock;
    const int side;
    int next=0, last=NONE, consumed=NONE;
    int observe(int date,const c09::Window& w) {
        while(next<int(clock.size()) && clock[next].day<=date-w.left) {
            if(clock[next].side==side) last=clock[next].day;
            ++next;
        }
        if(next<w.mincount || clock[next-w.mincount].day<date-w.right) return -1;
        return last>=date-w.right;
    }
    void consume(int date,const c09::Window& w) {
        // Check every qualifying release for reuse, not just the last one.
        assert(date-w.right>consumed && date-w.right<=last && last<=date-w.left);
        consumed=last;
    }
};

// Rebuild independent uniform ranks from integer variates. Ranks are shared
// across cells, but never between two selections in the same comparison.
using Ranks = array<uint16_t,B>;
unique_ptr<Ranks> table[replica::MAX_N+1][replica::NSLOTS];
const Ranks& position(int size,int slot) {
    assert(size>0 && size<=replica::MAX_N);
    auto& p=table[size][slot%replica::NSLOTS];
    if(!p) {
        p=make_unique<Ranks>();
        constexpr uint64_t space=uint64_t(1)<<32;
        for(int i=0;i<B;i++) {
            uint64_t x;
            int a=0;
            do {
                x=uint64_t(size)*replica::raw.at(a++).at(slot%replica::NSLOTS)[i];
            } while(x%space<space%size);
            p->at(i)=uint16_t(x/space);
        }
    }
    return *p;
}

struct Match {
    array<Pool,NS> pools;
    array<int,replica::NSLOTS> labels;
    array<Candidate,replica::MAX_N> dates;
    array<Ranks,replica::NSLOTS> used;
    Ranks actual;

    void subset(const Pool& group,int s,replica::Simulations& fast,int& fixed,Totals& total) {
        const int k=group.taken,n=group.count(),h=int(group.good.size());
        assert(k>0 && k<=n && n<=replica::MAX_N);
        copy(group.bad.begin(),group.bad.end(),copy(group.good.begin(),group.good.end(),dates.begin()));
        if(k==n) total.fixed_full+=k;
        else if(!h || h==n) total.fixed_sign+=k;
        else total.informative+=k;
        total.expected_shared+=static_cast<long double>(k)*k/n;
        // Draw the integer rank of the next date from the diminishing list.
        // Reinsert previously removed positions in ascending order to get an
        // index into the initial list. Keep a sorted copy for the next step.
        for(int j=0;j<k;j++) {
            Ranks picked=position(n-j,fast.slot+j);
            for(int a=0;a<j;a++)
                for(int i=0;i<B;i++) picked[i]+=picked[i]>=used[a][i];
            uint64_t overlap=0;
            for(int i=0;i<B;i++) {
                assert(picked[i]<n);
                const auto& date=dates[picked[i]];
                assert(date.stratum==s);
                actual[i]+=date.success;
                overlap+=date.selected;
            }
            total.shared+=overlap;
            if(j+1<k || j) {
                // Distinct ordinals here mean distinct calendar days because
                // Data::load rejects any repeated target observation date.
                for(int a=0;a<j;a++) {
                    for(int i=0;i<B;i++) {
                        const auto old=used[a][i];
                        assert(old!=picked[i]);
                        used[a][i]=min(old,picked[i]);
                        picked[i]=max(old,picked[i]);
                    }
                }
                used[j]=picked;
            }
        }
        if(k==n || !h || h==n) {
            fixed+=k==n?h:(h?k:0);
            fast.slot+=k;
        } else fast.add(n,h,k);
    }

    void process(const c09::Data& data,const c09::Job& job,const c09::Target& target,
                 const replica::Output& row,const Episode* episodes, Totals& total) {
        int year=max(target.year,job.year);
        bool pair=job.second>=0;
        AsOf one{data.signals.at({job.id,year}).values,job.side};
        AsOf two{pair?data.signals.at({job.second,year}).values:one.clock,job.side2};
        const auto& w=data.windows.at(job.window);
        int symbol=job.state>=data.own?target.symbol:0;
        const auto *state=job.state?&data.regimes.at({job.state,symbol,year}):nullptr;
        int ix=-1,prev=NONE,last=NONE,size=0,good=0,active=0,taken=0,hits=0;
        for(auto& group:pools) group.reset();
        for(const auto& point:target.obs) {
            if(point.year<year) continue;
            int day=point.day, group=point.stratum;
            ++ix;
            int a=one.observe(day,w);
            int b=pair?two.observe(day,w):1;
            if(a<0 || b<0) continue;
            bool signal=a && b, chosen=false, correct;
            if(target.event) {
                if(group<0) continue;
                correct=signal;
                if(point.y) {
                    ++active;
                    chosen=day-last>w.gap();
                    last=day;
                }
            } else {
                int level=state?state->labels.at(ix):1;
                if(level<0) continue;
                bool on=signal && level;
                if(on) {
                    chosen=prev+1!=ix && day-last>w.gap();
                    prev=ix;
                    if(chosen) last=day;
                }
                if(group<0 || point.y<0) continue;
                active+=on;
                correct=point.y;
            }
            ++size;
            good+=correct;
            pools.at(group).add(day,group,correct,chosen);
            if(!chosen) continue;
            assert(taken<row.n && episodes[taken].day==day+UNIX_DAY && episodes[taken].hit==correct);
            if(signal) {
                one.consume(day,w);
                if(pair) two.consume(day,w);
                total.released+=1+pair;
            }
            labels[taken++]=group;
            hits+=correct;
        }
        assert(!state || ix+1==state->months);
        assert(size==row.pool && good==row.pool_hits && active==row.active && taken==row.n && hits==row.hits);
        ++total.cells;
        if(!taken) {
            assert(row.exceed==0 && row.draw_total==0);
            return;
        }
        ++total.nonempty;
        total.episodes+=taken;
        for(int j=0;j<taken;j++) {
            const auto& pool=pools[labels[j]];
            const auto& record=episodes[j];
            assert(pool.count()==record.size && pool.taken==record.selected && pool.good.size()==record.good);
        }
        actual.fill(0);
        replica::Simulations fast(row.cell);
        int fixed=0;
        const unsigned initial=fast.slot;
        for(int s=0;s<NS;s++)
            if(pools[s].taken) subset(pools[s],s,fast,fixed,total);
        assert(fast.slot==initial+taken && taken<=replica::NSLOTS);
        unsigned sum=0, tail=0;
        for(int i=0;i<B;i++) {
            assert(actual[i]==fast.hits[i]+fixed);
            sum+=actual[i];
            tail+=actual[i]>=hits;
        }
        assert(sum==row.draw_total && tail==row.exceed);
        total.hits+=sum;
        total.one_sided+=tail;
    }
};
}

int main(int argc,char** argv) {
    assert(argc==9);
    string work=argv[1];
    int batch=stoi(argv[2]),first=stoi(argv[3]),stop=stoi(argv[4]);
    uint64_t offset=stoull(argv[5]),end=stoull(argv[6]);
    c09::Data data;
    data.load(work+"/binary/inputs.bin");
    ifstream draw(argv[7],ios::binary), ids(argv[8]);
    c09::read_n(draw,replica::raw.data(),replica::raw.size());
    assert(draw.peek()==EOF && ids);
    set<int> selected;
    for(int id;ids>>id;) selected.insert(id);
    assert(selected.size()==20);
    ifstream orig(work+"/observed/rows.bin",ios::binary), tape(work+"/blocks/episodes.bin",ios::binary);
    orig.seekg(first*sizeof(replica::Output));
    tape.seekg(offset*sizeof(Episode));
    Totals total;
    auto matched=make_unique<Match>();
    for(const auto& job:data.jobs) {
        if(job.cell>=stop) break;
        if(job.cell<first) continue;
        assert(job.batch==batch && job.cell==first+int(total.cells));
        for(int id:data.menus.at(job.menu)) {
            auto row=c09::take<replica::Output>(orig);
            assert(row.cell==first+total.cells && row.batch==batch);
            array<Episode,replica::NSLOTS> records;
            assert(row.n<=records.size());
            c09::read_n(tape,records.data(),row.n);
            auto& target=data.targets.at(id);
            if(selected.count(row.cell)) {
                Totals one;
                matched->process(data,job,target,row,records.data(),one);
                one.print(cout,batch,row.cell);
                total.add(one);
            } else matched->process(data,job,target,row,records.data(),total);
        }
    }
    assert(stop==first+int(total.cells) && end==offset+total.episodes);
    total.print(cout,batch,-1);
}
