from contrasts import *
def main():
    data=Panel()
    x=data.x
    results=[];ctrl=[]; summary=[]
    cuts={c:(data.cls==c) for c in data.classes}
    masks={'all':np.ones(len(x),bool),**cuts}
    ny=data.safe&x.fx.values
    direction=data.t
    years=data.yr
    testlist=list(range(1,13))+[11,12]
    for j,p in enumerate(testlist):
        fresh=j>=12
        name=('Fresh' if fresh else 'P')+str(p)
        print(name,flush=True)
        base=data.design(p)
        forms={'base':base}
        variants=['slow','now','daily']
        if p!=10:variants+=['open']
        if p<=9:variants+=['double','delay']
        if p<=10 or fresh:variants+=['q2','q5']
        if p>10:variants+=['match','marks']
        if p==10:variants+=['stay']
        if p in [1,2,3]:variants+=['price_both']
        for v in variants:forms[v]=data.design(p,v)
        ids={}
        for v,f in forms.items():
            ok=data.eligible(f)
            if fresh:ok&=(x[v+'mom'].values if v in ('q2','q5') else data.t)!=0
            ids[v]=np.flatnonzero(ok)
        for pi,period in enumerate(periods):
            valid=data.period[pi]
            query={k:i[valid[i]] for k,i in ids.items()}
            for group,mask in masks.items():
                if group!='all' and p not in (1,2,3,10,11,12):continue
                scope=valid&mask
                i=query['base'];i=i[mask[i]]
                def save(v,subset,f=base):
                    if not len(subset):return
                    row=dict(test=name,period=period,group=group,attack=v)
                    d,_=data.stat(p,f,subset)
                    results.append(dict(**row,**d))
                save('base',i)
                save('monthly',data.monthly(i))
                for v in variants:
                    if group!='all' and p!=2 and v not in ['slow','daily','match','now','open','double','q2','q5']:continue
                    ii=query[v];ii=ii[mask[ii]]
                    save(v,ii,forms[v])
                    if v=='open':save('close_on_open_sample',i[x.open_available.values[i]])
                    if v in ('slow','now','daily','match','price_both','stay'):
                        s=scope&(data.t!=0) if fresh else scope
                        ctrl.append(dict(test=name,period=period,group=group,method=v,**data.controls(p,base,forms[v],s)))
                if group=='all':
                    for g,keep in cuts.items():save('omit_'+g,i[~keep[i]])
                    for v,ok in [('no_NDX',data.mkt!='NDX'),('timely',data.timely),('verified',data.safe),
                                 ('NY_FX_only',ny),('no_Friday',~x.fri.values),('no_short_release',~x.short.values),
                                 ('ex_2008_2020',~np.isin(years,[2008,2020])),('ex_2021_23',(years<2021)|(years>2023))]:
                        save(v,i[ok[i]])
                    if p>10:save('full_HL',i[x.full.values[i]])
                    if p!=10:
                        side,y,r,c=base
                        # completed judge alone, on days with no accepted turn
                        judge=x.W_last_mom_sign if p in [4,5,6] else x.W_last_vote_sign if p in [7,8,9] else x.W_last_trend
                        val=y if p>10 else judge.values*x['move'+str([5,20,60][(p-1)%3])].values
                        non=(data.t==0)&(x.turn_vote.values==0)&(judge.values!=0)&valid&np.isfinite(val)
                        if not fresh:
                            m,s,_,w=avg(val[non],data.w[non])
                            summary.append(dict(test=name,period=period,n=non.sum(),weeks=w.sum(),value=m,se=hac(s)))
                    else:
                        non=valid&(data.t==0)&(x.turn_vote.values==0)&np.isfinite(base[1])
                        m,s,_,w=avg(base[1][non],data.w[non])
                        summary.append(dict(test=name,period=period,n=non.sum(),weeks=w.sum(),value=m,se=hac(s)))
                if group=='all' or (p==2 and pi==2):
                    for year in np.unique(years[i]):
                        save('omit_'+str(year),i[years[i]!=year])
                        if p==2 and pi==2:save('only_'+str(year),i[years[i]==year])
                if group!='all' and p in (1,2,3):
                    save('up',i[direction[i]>0]);save('down',i[direction[i]<0])
                    if pi==2:
                        high=(years>=2021)&(years<=2023)
                        save('ex_2021_23',i[~high[i]]);save('only_2021_23',i[high[i]])
                        if group in ('metals','yields') or p==2:
                            for m in np.unique(data.mkt[i]):
                                sub=data.mkt[i]==m
                                save('omit_'+m,i[~sub]);save('only_'+m,i[sub])
                                if group in ('metals','yields') and p==2:
                                    save('up_'+m,i[sub&(direction[i]>0)])
                                    save('down_'+m,i[sub&(direction[i]<0)])
                        if group in ('metals','yields'):
                            for sign in [-1,1]:
                                sel=i[direction[i]==sign]
                                save(('up' if sign==1 else 'down')+'_ex_2021_23',sel[~high[sel]])
                            if group=='yields':
                                us=np.char.startswith(data.mkt[i].astype(str),'US')
                                save('no_US',i[~us]);save('only_US',i[us])
                                save('no_US_ex_2021_23',i[~us&~high[i]])
                            for v in ['monthly','slow','delay','q5']:
                                sel=query['base' if v=='monthly' else v]
                                sel=sel[mask[sel]&~high[sel]]
                                save(v+'_ex_2021_23',data.monthly(sel) if v=='monthly' else sel,forms.get(v,base))
    write(results,'attacks.csv')
    write(ctrl,'increments.csv')
    write(summary,'nonturn.csv')
if __name__=='__main__':main()
