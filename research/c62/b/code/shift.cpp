// Destination tape indexed by market and weekday on a common Saturday ring.
// All three estimates and both subsamples use the identical state offset.
#include <vector>
#include <cmath>
struct Mean {
    int n=0;
    double sum=0;
    void push(double v){n++;sum+=v;}
};
struct Week {
    Mean paired, range[2], touch[2];
};
extern "C" void rotate_b(int n,int W,int nshift,const int *shift,
   const int *origin,const int *lookup,const int *tags,const double *response,double *output){
   int days=W*7;
   std::vector<int> market(n),day(n);
   for(int i=0;i<n;i++){day[i]=origin[i]%days;market[i]=origin[i]-day[i];}
   for(int v=0;v<nshift;v++){
      std::vector<Week> table(3*W);
      int advance=7*shift[v];
      for(int i=0;i<n;i++){
          const int *s=tags+4*i;  // era, weekly sign, arm (0 conflict, 1 agreement, -1 missing), P10 target
          if(s[2]<0 && !s[3]) continue;
          int dest=day[i]+advance;
          if(dest>=days) dest-=days;
          int j=lookup[market[i]+dest];
          if(j<0) continue;
          const double *r=response+5*j; // paired diff, required direction, range, up, down
          int k=dest/7;
          Week &a=table[k], &b=table[k+tags[4*j]*W];
          if(s[3] && s[3]==r[1] && std::isfinite(r[0])){
              a.paired.push(r[0]);b.paired.push(r[0]);
          }
          if(s[2]>=0 && std::isfinite(r[2])){
              double z=r[s[1]==1?3:4];
              a.range[s[2]].push(r[2]);b.range[s[2]].push(r[2]);
              a.touch[s[2]].push(z);b.touch[s[2]].push(z);
          }
      }
      for(int p=0;p<3;p++){
          Mean w[5];
          for(int t=p*W;t<(p+1)*W;t++){
              auto &q=table[t];
              if(q.paired.n) w[0].push(q.paired.sum/q.paired.n);
              for(int a=0;a<2;a++){
                  if(q.range[a].n){
                      w[1+a].push(q.range[a].sum/q.range[a].n);
                      w[3+a].push(q.touch[a].sum/q.touch[a].n);
                  }
              }
          }
          auto avg=[&](int k){return w[k].sum/w[k].n;};
          double *out=output+v*9+3*p;
          out[0]=avg(0);out[1]=avg(1)-avg(2);out[2]=avg(3)-avg(4);
      }
   }
}
