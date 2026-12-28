"""Same reference month, earlier publication, adjacent changes. No imputed polls."""
from study import *
from prices import yahoo

RAW={'oil':'CL=F','gasoline':'RB=F','copper':'HG=F','steel':'HRC=F'}


def commodities():
    out=[]
    for leg,ticker in RAW.items():
        p=yahoo(ticker,True)
        p=p[p.close.notna()].copy()
        p['period']=p.index.strftime('%Y-%m')
        p['end']=p.index
        z=p.groupby('period',as_index=False).tail(1).copy()
        z['start']=z.end.shift()
        z['base']=z.close.shift()
        z['base_volume']=z.volume.shift()
        z['stamp']=(z.end+pd.Timedelta('23:59:00')).dt.tz_localize(NY).dt.tz_convert('UTC')
        z['change']=(z.close-z.base).round(6).where((z.volume>0)&(z.base_volume>0)
               &(z.period.shift().eq(prior(z.period))))
        z['leg']=leg
        z['ticker']=ticker
        out.append(z[['ticker','leg','period','start','end','base','close','base_volume','volume','stamp','change']])
    d=pd.concat(out,ignore_index=True)
    assert (d.stamp<=CUT).all()
    return save('commodities',d)


def divergences(x,d,f):
    ref=x[x.release=='M'][['period','time_utc','year','day','actual','consensus','change','surprise']].copy()
    ref=ref[ref.period>='2007-01']
    for key,lab in [('DAL','activity'),('DAL.orders','tx_orders'),('DAL.production','tx_production')]:
        z=d[(d.target=='M')&(d.key==key)&d.available].set_index('period')
        ref[lab]=ref.period.map(z.actual)
        ref[lab+'_date']=ref.period.map(z.time_utc)
        ref[lab+'_change']=ref.period.map(z.change)
        if key=='DAL':
            ref['activity_consensus']=ref.period.map(z.consensus)
            ref['activity_error']=(ref.activity-ref.activity_consensus).round(7)
    for key in ['orders','production']:
        z=x[x.release=='M_'+key].set_index('period')
        for col in ['actual','consensus','change','surprise']:
            ref[key+'_'+col]=ref.period.map(z[col])
    ref['covered']=ref[['tx_orders_change','tx_production_change']].notna().all(axis=1)&(
                ref.activity_change.notna()|ref.activity_error.notna())
    ref['down']=ref.activity_change<0
    ref['miss']=ref.activity_error<0
    ref['internals_up']=(ref.tx_orders_change>0)&(ref.tx_production_change>0)
    ref['case']=ref.internals_up&(ref.down|ref.miss)
    ref['status']=np.select([~ref.covered,ref['case']&ref.actual.isna(),ref['case'],~ref.internals_up,
                ref.activity_error.isna()|ref.activity_change.isna()],
                ['missing first or adjacent month','pending','case','internals not both up',
                'one activity comparison missing'],'neither')
    save('B2_months',ref)
    cases=save('B2_dates',ref[ref['case']])
    out=[]
    for label,b in [('either',cases),('down',cases[cases.down]),('miss',cases[cases.miss]),('both',cases[cases.down&cases.miss])]:
        for span,g in [('since_2007',b[b.actual.notna()]),*slices(b[b.actual.notna()])]:
            for target,field in [('headline',''),('orders','orders_'),('production','production_')]:
                for basis in ['change','surprise']:
                    v=g[field+basis]
                    test=f.add('B2',[label,span,target,basis],v,g.day,'both') if span!='since_2007' else ''
                    out.append(dict(condition=label,span=span,target=target,basis=basis,cases=len(g),known=v.count(),
                                    up=(v>0).sum(),down=(v<0).sum(),flat=(v==0).sum(),id=test))
    save('B2_counts',out)


def votes(x,d,raw):
    district=d[(d.key.str.contains(r'\.(?:employment|orders|prices)$'))&d.available&d.change.notna()].copy()
    district['release']=district.target+'_'+district.key.str.split('.').str[1]
    district['leg']=district.key.str.split('.').str[0]
    district=district.rename(columns={'time_utc':'stamp'})
    cols=['period','leg','stamp','change']
    calendars=x[x.release.isin(['M','S'])].copy()
    components=x[x.release.isin(COMP)].copy()
    out=[]
    for label in COMP:
        target=calendars[calendars.release==label[0]][['period','time_utc','year','day']].copy()
        z=components[components.release==label].set_index('period')
        for col in ['actual','consensus','surprise','change','sd']:
            target[col]=target.period.map(z[col])
        sources=[('district',district[district.release==label][cols],2)]
        if label.endswith('prices'):
            sources.append(('commodities',raw[raw.change.notna()][cols],3))
        for rule,legs,minimum in sources:
            a=legs.merge(target[['period','time_utc']],on='period')
            a=a[a.stamp<a.time_utc].copy()
            assert (a.stamp<a.time_utc).all() and not a.duplicated(['period','leg']).any()
            a['sign']=np.sign(a.change)
            b=target.copy()
            b['release']=label
            b['rule']=rule
            b['announced']=b.period.map(a.groupby('period').stamp.max())
            b['legs']=b.period.map(a.groupby('period').leg.agg('|'.join))
            b['changes']=b.period.map(a.assign(change=a.change.map('{:.6g}'.format)).groupby('period').change.agg('|'.join))
            b['n']=b.period.map(a.groupby('period').sign.count()).fillna(0).astype(int)
            b['sum']=b.period.map(a.groupby('period').sign.sum())
            b['vote']=np.sign(b['sum']).where(b.n>=minimum)
            b['correction']=.25*b.sd*b.vote
            b['right']=np.sign(b.surprise)*b.vote.where(b.vote!=0)
            b['gain']=(b.surprise.abs()-(b.surprise-b.correction).abs()).round(8).where(b.vote!=0)
            out.append(b)
    return pd.concat(out,ignore_index=True)


def assess(v,f):
    save('C_dates',v)
    save('C_live',v[v.period=='2026-12'])
    out=[]
    for (label,rule),b in v.groupby(['release','rule']):
        for span,x in slices(b):
            polled=x[x.surprise.notna()]
            g=polled[polled.right.notna()]
            hit=f.add('C',[label,rule,span,'direction'],g.right,g.day)
            score=f.add('C',[label,rule,span,'abs_error_gain'],g.gain,g.day)
            out.append(dict(release=label,rule=rule,span=span,prints=x.actual.count(),polled=len(polled),
                        inputs=polled.vote.count(),voteties=(polled.vote==0).sum(),n=len(g),right=(g.right>0).sum(),
                        wrong=(g.right<0).sum(),exact=(g.right==0).sum(),mean_signed=(g.surprise*g.vote).mean(),
                        base_abs=g.loc[g.gain.notna(),'surprise'].abs().mean(),gain_n=g.gain.count(),
                        gain=g.gain.mean(),improved=(g.gain>0).sum(),hit_id=hit,score_id=score))
    save('C_scores',out)


def run(replay=False):
    d=read('district_inputs')
    d.time_utc=utc(d.time_utc)
    x=read('events')
    x.time_utc=utc(x.time_utc)
    f=Family('macro')
    divergences(x,d,f)
    raw=read('commodities') if replay else commodities()
    raw.stamp=utc(raw.stamp)
    v=votes(x,d,raw)
    assess(v,f)
    f.finish()


if __name__=='__main__':
    run()
