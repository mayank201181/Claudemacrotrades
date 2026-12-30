// One Romano-Wolf stepdown and one consistently recentered SPA over all B batches.
// Traverse increasing observed t. Split draws across workers, never split the family.
#include "c09_core.hpp"
#include <filesystem>
#include <omp.h>
#include <iomanip>

using namespace c09;
namespace fs=std::filesystem;

struct Row{
    double t;
    uint64_t offset;
    int cell,n;
};
struct Outcome{
    uint16_t marginal=R,remaining=R,step=R;
};
static_assert(sizeof(Outcome)==6);
struct Family{
    int count=0,blocks=0;
    vector<double> w;
    vector<Row> test;
    vector<Influence> effects;
    void read(const string& directory,const string& weights,int batches){
        auto bytes=fs::file_size(weights);
        if(bytes%(R*sizeof(double))) throw runtime_error("Bad weight matrix");
        blocks=bytes/(R*sizeof(double));
        w.resize(blocks*R);
        ifstream weights_file(weights,ios::binary);
        read_n(weights_file,w.data(),w.size());
        vector<string> prefixes;
        uint64_t size=0;
        for(int b=1;b<=batches;b++){
            string prefix=directory+"/b"+(b<10?"0":"")+to_string(b);
            prefixes.push_back(prefix);
            size+=fs::file_size(prefix+".influence")/sizeof(Influence);
        }
        effects.reserve(size);
        for(auto& prefix:prefixes){
            ifstream raw(prefix+".stats",ios::binary),inf(prefix+".influence",ios::binary);
            uint64_t before=effects.size(),n=fs::file_size(prefix+".influence")/sizeof(Influence);
            effects.resize(before+n);
            read_n(inf,effects.data()+before,n);
            vector<Stat> rows;
            read_v(raw,rows,fs::file_size(prefix+".stats")/sizeof(Stat));
            uint64_t found=0;
            for(auto& v:rows){
                if(isfinite(v.t)){
                    if(v.n<2 || v.offset+v.n>n) throw runtime_error("Invalid contribution pointer");
                    test.push_back({v.t,before+v.offset,count,v.n});
                    found+=v.n;
                }
                ++count;
            }
            if(found!=n) throw runtime_error("Incorrect contribution count");
        }
        if(test.empty()) throw runtime_error("No estimable rows");
        for(auto& e:effects) if(e.block>=blocks || !isfinite(e.value)) throw runtime_error("Bad influence");
        sort(test.begin(),test.end(),[](const Row& a,const Row& b){
            return a.t!=b.t?a.t<b.t:a.cell<b.cell;
        });
    }
    void solve(const string& prefix,int shards){
        if(shards<1 || shards>R) throw runtime_error("Invalid CPU count");
        const double cut=-sqrt(2.*log(log(double(blocks))));
        vector<Outcome> result(count);
        vector<vector<uint16_t>> raw(shards,vector<uint16_t>(test.size()));
        vector<vector<uint16_t>> marginal(shards,vector<uint16_t>(test.size()));
        vector<double> maxima(R,NONE),spa(R,0.);
        cout<<count<<" cells, "<<test.size()<<" testable, "<<effects.size()<<" contributions"<<endl;
        #pragma omp parallel for num_threads(shards) schedule(static)
        for(int thread=0;thread<shards;thread++){
            const int lo=R*thread/shards,hi=R*(thread+1)/shards;
            alignas(64) array<double,R> draws;
            for(size_t start=0,last;start<test.size();start=last){
                double level=test[start].t;
                last=start+1;
                while(last<test.size() && test[last].t==level) ++last;
                for(size_t i=start;i<last;i++){
                    const Row& x=test[i];
                    fill(draws.begin()+lo,draws.begin()+hi,0.);
                    for(int j=0;j<x.n;j++){
                        auto& z=effects[x.offset+j];
                        const double v=z.value;
                        const double* weights=&w[int(z.block)*R];
                        #pragma omp simd
                        for(int k=lo;k<hi;k++) draws[k]+=weights[k]*v;
                    }
                    int m=0;
                    double drift=level<cut?level:0.;
                    #pragma omp simd reduction(+:m)
                    for(int k=lo;k<hi;k++){
                        m+=draws[k]>=level-EPS;
                        maxima[k]=max(maxima[k],draws[k]);
                        spa[k]=max(spa[k],draws[k]+drift);
                    }
                    marginal[thread][i]=m;
                }
                int exceed=0;
                #pragma omp simd reduction(+:exceed)
                for(int k=lo;k<hi;k++) exceed+=maxima[k]>=level-EPS;
                fill(raw[thread].begin()+start,raw[thread].begin()+last,exceed);
            }
        }
        int running=0;
        for(size_t i=test.size();i-->0;){
            int exceed=0,uncorrected=0;
            for(int a=0;a<shards;a++){
                exceed+=raw[a][i];
                uncorrected+=marginal[a][i];
            }
            running=max(running,exceed);
            if(exceed<uncorrected || running>R) throw runtime_error("Bad stepdown");
            result[test[i].cell]={uint16_t(uncorrected),uint16_t(exceed),uint16_t(running)};
        }
        ofstream dst(prefix+".rw",ios::binary);
        write_n(dst,result.data(),result.size());
        dst.close();
        ofstream draws(prefix+".max");
        draws<<setprecision(17);
        for(int k=0;k<R;k++) draws<<maxima[k]<<' '<<spa[k]<<'\n';
        draws.close();
        if(!dst || !draws) throw runtime_error("Failed writing stepdown results");
    }
};

int main(int argc,char** argv){
    try{
        if(argc!=6) throw runtime_error("stepdown directory weights.bin batches prefix thread_count");
        Family f;
        f.read(argv[1],argv[2],stoi(argv[3]));
        f.solve(argv[4],stoi(argv[5]));
        return 0;
    }catch(const exception& e){
        cerr<<e.what()<<endl;
        return 1;
    }
}
