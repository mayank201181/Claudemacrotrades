// Join two already-sealed discovery implementations at the individual draw,
// without retaining 11 million by 4,000 floating-point records.
#include "vector_kernels.hpp"
#include <iomanip>

namespace {
struct Episode {
    uint16_t day;
    uint8_t hit, selected;
    uint16_t good, size;
};
static_assert(sizeof(Episode)==8 && sizeof(Output)==96);
static_assert(c09::D==ROT && c09::R==2000);

struct Comparison {
    uint64_t present=0, absent=0;
    double gap=0;
    template<size_t N> void compare(const array<double,N>& a,const array<double,N>& b) {
        for(size_t k=0;k<N;k++) {
            if(isnan(a[k])) {
                assert(isnan(b[k]));
                ++absent;
            } else {
                assert(isfinite(a[k]) && isfinite(b[k]));
                ++present;
                gap=max(gap,abs(a[k]-b[k]));
            }
        }
        assert(gap<1.e-12);
    }
};

struct Stream {
    ifstream observed, simulated, episodes, innovations;
    vector<double> weights;
    Comparison rotations, states, bootstrap;
    int cells=0, rankable=0;
    long long cursor=0;
    Stream(const string& work,int first,long long offset,int blocks):
        observed(work+"/observed/rows.bin",ios::binary),
        simulated(work+"/null/per_cell.bin",ios::binary),
        episodes(work+"/blocks/episodes.bin",ios::binary),
        innovations(work+"/blocks/innovations.bin",ios::binary) {
        observed.seekg(first*sizeof(Output));
        simulated.seekg(first*sizeof(Counters));
        episodes.seekg(offset*sizeof(Episode));
        innovations.seekg(offset*sizeof(double));
        ifstream in(work+"/binary/weights.bin",ios::binary);
        weights.resize(blocks*c09::R);
        c09::read_n(in,weights.data(),weights.size());
        assert(in.peek()==EOF);
    }
    void blocks(const c09::Stat& r,const c09::Worker& worker) {
        array<Episode,c09::MAX_B> entry;
        array<double,c09::MAX_B> residual;
        assert(r.n<=c09::MAX_B);
        c09::read_n(episodes,entry.data(),r.n);
        c09::read_n(innovations,residual.data(),r.n);
        cursor+=r.n;
        if(!isfinite(r.t)) {
            bootstrap.absent+=c09::R;
            return;
        }
        alignas(64) array<double,c09::R> x{},y{};
        for(int j=0;j<r.n;j++) {
            const auto& influence=worker.residual.at(r.offset+j);
            const int group=entry[j].day/270;
            assert(influence.block==group && size_t((group+1)*c09::R)<=weights.size());
            assert(abs(influence.value-residual[j])<1.e-12);
            const double* w=&weights[group*c09::R];
            const double p=influence.value, q=residual[j];
            #pragma omp simd
            for(int k=0;k<c09::R;k++) {
                x[k]+=p*w[k];
                y[k]+=q*w[k];
            }
        }
        bootstrap.compare(x,y);
    }
    void visit(int cell,const c09::Stat& r,const c09::Worker& worker,
               const c09::Audit& a,const Counter& independent) {
        const auto saved=c09::take<Counters>(simulated);
        const auto base=c09::take<Output>(observed);
        const auto& v=independent.row;
        assert(int(base.cell)==cell && a.cell==cell && independent.id==cell && independent.details);
        assert(r.n==base.n && r.hits==base.hits && r.ranked()==base.rankable);
        assert(abs(r.expected-base.expected)<1.e-12 && abs(r.p-base.p)<1.e-12);
        assert(isfinite(r.t)==isfinite(base.t) && (!isfinite(r.t) || abs(r.t-base.t)<1.e-12));
        assert(r.ranked()==isfinite(v.observed) && isfinite(saved.observed)==r.ranked());
        if(r.ranked()) {
            assert(abs(r.score()-v.observed)<1.e-12 && abs(r.score()-saved.observed)<1.e-12);
            ++rankable;
        }
        assert(r.rot_n==v.rotations && r.rot_n==saved.rotations);
        assert(r.rot_ex==v.extreme && r.rot_ex==saved.extreme);
        assert(r.perm_n==v.permutations && r.perm_n==saved.permutations);
        assert(r.perm_ex==v.placebo && r.perm_ex==saved.placebo);
        rotations.compare(a.shift,independent.details->shifted);
        states.compare(a.perm,independent.details->permuted);
        blocks(r,worker);
        ++cells;
    }
    void write(int batch) const {
        cout<<setprecision(17)<<batch<<','<<cells<<','<<rankable<<','<<cursor;
        for(auto& c:{rotations,states,bootstrap}) cout<<','<<c.present<<','<<c.absent<<','<<c.gap;
        cout<<endl;
    }
};
}

int main(int argc,char** argv) {
    assert(argc==8);
    string base=argv[1],work=argv[2];
    int batch=stoi(argv[3]), first_id=stoi(argv[4]), stop=stoi(argv[5]);
    long long start_offset=stoll(argv[6]),stop_offset=stoll(argv[7]);
    init_days();
    read_layout(base,work+"/research/c08/phase_changes.csv.gz");
    read_clocks(base);
    read_outcomes(base);
    init_rolls(work+"/null");
    init_months(work+"/null");
    c09::Data data;
    data.load(work+"/binary/inputs.bin");
    c09::Worker worker;
    worker.audit.reserve(256);
    Stream results(work,first_id,start_offset,data.blocks);
    size_t ordinal=0;
    records(base+"/grid.csv.gz","first_cell,batch,signal,side,confirm,side2,window,state,menu,size",
            [&](const Row& record){
        auto& job=data.jobs.at(ordinal++);
        const int cell=number(record[0]), size=number(record[9]);
        if(cell<first_id || cell>=stop) return;
        assert(cell==job.cell && cell==first_id+results.cells && job.batch==batch && job.size==size);
        auto& menu=menus.at(number(record[8]));
        assert(data.menus[job.menu]==menu && size<=96);
        // The audit list affects only which existing scores are kept in RAM.
        data.audits.clear();
        worker.audit.clear();
        worker.residual.clear();
        audit.clear();
        array<c09::Stat,96> rows;
        array<Counter,96> independent;
        for(int i=0;i<size;i++) {
            data.audits.insert(cell+i);
            audit.try_emplace(cell+i);
            independent[i].initialize(cell+i);
        }
        Exposure x(record);
        if(data.targets.at(menu[0]).event) {
            for(int i=0;i<size;i++)
                original::retrospective(data,job,data.targets[menu[i]],cell+i,rows[i],worker);
            dated(x,menu,independent.data());
        } else {
            original::prospective(data,job,rows.data(),worker);
            forward(x,menu,independent.data());
        }
        assert(int(worker.audit.size())==size);
        // Production groups some forward targets by common start or symbol.
        // All on-disk streams are in cell order, not group traversal order.
        array<const c09::Audit*,96> by_slot{};
        for(const auto& values:worker.audit) {
            int i=values.cell-cell;
            assert(i>=0 && i<size && !by_slot[i]);
            by_slot[i]=&values;
        }
        for(int i=0;i<size;i++) {
            assert(by_slot[i]);
            results.visit(cell+i,rows[i],worker,*by_slot[i],independent[i]);
        }
    });
    assert(ordinal==data.jobs.size() && first_id+results.cells==stop);
    assert(results.cursor==stop_offset-start_offset);
    results.write(batch);
}
