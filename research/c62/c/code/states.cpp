// Independent streaming implementation from the two freezes and the public
// technicals catalogue. A pending bar is a trial on a copy of yesterday's
// completed recursion. No reference state arrays enter this program.
#include <cmath>
#include <algorithm>
#include <vector>
using namespace std;
int sgn(double x){return (x>0)-(x<0);}
int zone(double x,double lo,double hi){return (x>hi)-(x<lo);}
struct Filter{
    int n=0;
    double v=0;
    double add(double x,int k,bool ema=false,int seed=0){
        if(!isfinite(x))return NAN;
        double a=ema?2./(k+1):1./k;
        if(++n<=(seed?seed:k)){
            v+=x;
            if(n<(seed?seed:k))return NAN;
            v/=k;
        } else v=(1-a)*v+a*x;
        return v;
    }
};
struct Rolling{
    double total=0,err1=0,err2=0;
    void step(double v, double &error){
        double y=v-error;
        double next=total+y;
        error=(next-total)-y;
        total=next;
    }
    double mean(double x,int i,int k,double outgoing){
        if(i>=k)step(-outgoing,err2);
        step(x,err1);
        return i>=k-1?total/k:NAN;
    }
};
struct Bar{
    int day;
    double h,l,c,range=0,fast=0,lead1=0,lead2=0;
};
struct Reading{double t=0,m=0,v=0,mac=0,rsi=0;};
struct Engine{
    Rolling prices[5],width,stoch,typ;
    Filter up,dn,ema12,ema26,sig,ema20,ema50,atr,dm1,dm2,adx;
    double sar=0,ext=0,af=0,cap=0,floor=0,bound=0,span=0,c8=0;
    int ps=0,super=-1,setup=0,run=0,active=0,count=0,m=0;
    Reading push(vector<Bar>& b,bool weekly,double band){
        int i=b.size()-1;
        Bar &x=b[i];
        const int lengths[5]={5,20,35,50,200};
        double av[201]={};
        for(int j=0;j<5;j++){
            int k=lengths[j];
            av[k]=prices[j].mean(x.c,i,k,i>=k?b[i-k].c:0);
        }
        double tp=(x.h+x.l+x.c)/3;
        double tmean=typ.mean(tp,i,20,i>=20?(b[i-20].h+b[i-20].l+b[i-20].c)/3:0);
        if(!i){width.mean(x.h-x.l,0,20,0);x.range=x.h-x.l;return {};}
        const Bar &p=b[i-1];
        double c=x.c,dc=c-p.c,dh=x.h-p.h,dl=p.l-x.l;
        x.range=max(x.h,p.c)-min(x.l,p.c);
        auto mid=[&](int k,int lag=0){
            double h=-INFINITY,l=INFINITY;
            for(int j=i-lag;j>=0 && j>i-lag-k;j--){
                h=max(h,b[j].h);l=min(l,b[j].l);
            }
            return (h+l)/2;
        };
        auto mean=[&](int k){return av[k];};
        double a=mean(5),z=a-mean(35);
        double w=width.mean(x.range,i,20,i>=20?b[i-20].range:0);
        if(i>=34){
            double hi=-INFINITY,lo=INFINITY;
            for(int j=i-5;j<i;j++) {hi=max(hi,b[j].h);lo=min(lo,b[j].l);}

            if(c<lo)m=-2;
            else if(c>hi)m=2;
            else if(c<a-band*w)m=-1;
            else if(c>a+band*w)m=1;
            else if(m==-2 && c>a)m=-1;
            else if(m==2 && c<a)m=1;
        }
        // Wilder, MACD with synchronous seeds, directional strength
        double u=up.add(max(0.,dc),14),d=dn.add(max(0.,-dc),14);
        double rsi=u+d==0?0:100*u/(u+d);
        if(i==1){ema26.add(p.c,26,true);ema20.add(p.c,20,true);ema50.add(p.c,50,true);}
        double mac=ema12.add(i>=14?c:NAN,12,true)-ema26.add(c,26,true);
        double hist=mac-sig.add(mac,9,true), ma=ema20.add(c,20,true),mb=ema50.add(c,50,true);
        double plus=dm1.add(dh>dl && dh>0?dh:0,14,false,13);
        double minus=dm2.add(dl>dh && dl>0?dl:0,14,false,13);
        double strength=adx.add(i<14?NAN:(plus+minus==0?0:100*abs(plus-minus)/(plus+minus)),14);
        // Trailing stops
        if(i==1){ps=dl>0 && dl>dh?-1:1;sar=ps>0?p.l:p.h;ext=ps>0?x.h:x.l;af=.02;}
        double localhi=i==1?x.h:max(x.h,p.h),locallo=i==1?x.l:min(x.l,p.l);
        if(ps>0?x.l<=sar:x.h>=sar){
            ps=-ps; sar=ps>0?min(ext,locallo):max(ext,localhi);
            ext=ps>0?x.h:x.l;af=.02;
        }else if(ps>0?x.h>ext:x.l<ext){ext=ps>0?x.h:x.l;af=min(.2,af+.02);}
        sar+=af*(ext-sar);
        sar=ps>0?min(sar,locallo):max(sar,localhi);
        double tr=atr.add(x.range,10),center=(x.h+x.l)/2;
        if(i>=10){
            if(i==10||p.c>cap||center+3*tr<cap)cap=center+3*tr;
            if(i==10||p.c<floor||center-3*tr>floor)floor=center-3*tr;
            if(i>10 && (super==1?c<floor:c>cap))super=-super;
        }
        // Sequential setup and countdown
        int td=0;
        if(i>=5){
            int side=sgn(b[i-4].c-c);
            if(side && setup==side)run++;
            else if(side && side==sgn(p.c-b[i-5].c)){setup=side;run=1;}
            else run=setup=0;
            if(run==9)td=setup;
            if(active && ((td && td!=active)||(active>0?min(x.l,p.c)>bound:max(x.h,p.c)<bound)))active=count=0;
            if(td||(active && run==22 && active==setup)){
                double h=-INFINITY,l=INFINITY;
                for(int j=i-8;j<=i;j++){h=max({h,b[j].h,b[j-1].c});l=min({l,b[j].l,b[j-1].c});}
                if(!active||run==22||(h-l>=span && h-l<=2*span)){
                    active=setup;count=0;span=h-l;bound=active>0?h:l;
                }
            }
            if(active && (active>0?c<=b[i-2].l:c>=b[i-2].h) &&
               (count!=12||(active>0?x.l<=c8:x.h>=c8))){
                if(++count==8)c8=c;
                if(count==13){td=active;active=count=0;}
            }
        }
        double h=-INFINITY,l=INFINITY;
        for(int j=max(0,i-13);j<=i;j++){h=max(h,b[j].h);l=min(l,b[j].l);}
        x.fast=h==l?0:100*(c-l)/(h-l);
        double kslow=i>=13?stoch.mean(x.fast,i-13,3,i>=16?b[i-3].fast:0):NAN;
        double ten=mid(9),base=mid(26);
        x.lead1=(ten+base)/2;x.lead2=mid(52);
        Reading r;
        if(i>=34)r={round(z*1e11)==0?0.:double(sgn(z)),double(m),0,double(sgn(hist)),double(sgn(rsi-50))};
        if(i<(weekly?199:252))return r;
        int v=zone(rsi,30,70)+sgn(hist)+td+super+ps+sgn(ma-mb)+(strength>25?sgn(plus-minus):0);
        v+=sgn(c-mid(20,1))+sgn(c-mid(55,1))+sgn(mean(50)-mean(200))+sgn(z)+sgn(c-mean(200));
        const Bar &old=b[i-26];
        v+=(c>max(old.lead1,old.lead2)&&ten>base&&c>old.c)-(c<min(old.lead1,old.lead2)&&ten<base&&c<old.c);
        v+=(dl>0&&c>p.h)-(dh>0&&c<p.l)+(dl>0&&dc>0)-(dh>0&&dc<0);
        v+=zone(kslow,20,80)+zone(h==l?0:-100*(h-c)/(h-l),-80,-20);
        int len=52;
        if(!weekly){len=0;while(i>len && b[i-len-1].day>=x.day-364)len++;}
        if(weekly||x.day-b[0].day>=364)v+=sgn(c-mid(len,1));
        v+=sgn(c-b[i-(weekly?52:252)].c)+zone(c,ma-2*tr,ma+2*tr);
        double typical[20],avg=0,dev=0,var=0,bb=mean(20);
        for(int j=0;j<20;j++){
            Bar &y=b[i-j];typical[j]=(y.h+y.l+y.c)/3;avg+=typical[j];
            var+=(y.c-bb)*(y.c-bb);
        }
        avg/=20; for(double y:typical)dev+=abs(y-avg);
        v+=zone((typical[0]-tmean)/(.015*(dev/20)),-100,100)+zone(c,bb-2*sqrt(var/20),bb+2*sqrt(var/20));
        r.v=v;return r;
    }
};
extern "C" void build(int n,double *in,double *out,double band){
    Engine d,w,trial;
    vector<Bar> daily,weekly;
    Reading last,now;
    for(int i=0;i<n;i++,in+=4,out+=15){
        Bar b{int(in[0]),in[1],in[2],in[3]};
        daily.push_back(b);
        Reading today=d.push(daily,false,band);
        if(i && weekly.back().day/7==b.day/7){
            b.h=max(b.h,weekly.back().h);b.l=min(b.l,weekly.back().l);
            weekly.pop_back();
        }else if(i){w=trial;last=now;}
        weekly.push_back(b);trial=w;
        now=trial.push(weekly,true,band);
        Reading live=now;
        // A screen can sum the three stochastic readings directly on a
        // pending weekly candle. Do not commit this transient reading.
        if(b.day%7!=6 && weekly.size()>=200){
            int j=weekly.size()-1;
            double raw=(weekly[j-2].fast+weekly[j-1].fast+weekly[j].fast)/3;
            live.v+=zone(raw,20,80)-zone(trial.stoch.total/3,20,80);
        }
        int k=0;
        for(Reading a:{today,b.day%7==6?now:last,live})
            for(double y:{a.t,a.m,a.v,a.mac,a.rsi})out[k++]=y;
    }
}
