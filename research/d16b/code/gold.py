"""D16b item 3. Run after the main freeze and the JGB decision commit."""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
from io import BytesIO
import json
from subprocess import check_output
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from gold_inputs import dukascopy, silver_minutes, CACHE, D16, ROOT, daily_context, fetch, reports, scan, services, silver, spot, yahoo
from gold_chance import chance
from jobs_fx import basket

COST = .30


def save(x, name):
    x.to_csv(ROOT/f'gold_{name}.csv', index_label='date', float_format='%.7f')


def roster():
    panel = scan('reactions')
    assert not panel.duplicated(['asset','date']).any()
    g = panel[panel.asset.eq('Gold')].set_index('date').sort_index()
    e = scan('events').set_index('date')
    assert g.index.equals(e.index[e.market_ok])
    g = g.join(e[['headline_actual','headline_poll','prices_actual','prices_poll','ff_utc']])
    g['other_at_1000'] = reports().reindex(g.index).fillna('')
    g['dxy_bp'] = panel[panel.asset.eq('DXY')].set_index('date').m30
    g['dx_bp'] = panel[panel.asset.eq('DX')].set_index('date').m30
    assert np.allclose(g.headline, g.headline_actual-g.headline_poll)
    assert np.allclose(g.prices, g.prices_actual-g.prices_poll)
    g.index = pd.to_datetime(g.index)
    g['condition'] = (g.headline>0) & (g.prices<0)
    g['case'] = g.condition & g.m30.notna()
    g['mirror'] = (g.headline<0) & (g.prices>0)
    g['lower'] = g.m30.lt(0).where(g.m30.notna())
    assert g.condition.equals(g.cell.eq('beat_miss'))
    assert g.mirror.equals(g.cell.eq('miss_beat'))
    for v,n,k in [(g[g.case].m30,24,20), (g[g.headline>0].m30,52,36),
                  (g.m30,113,60), (g.loc[g.case,'next'],24,11)]:
        assert v.count()==n and v.lt(0).sum()==k
    policy = pd.read_csv(BytesIO(check_output(
        ['git','show',f'{D16}:research/d16/details/t05_policy.csv'],cwd=ROOT)),
        index_col='date',parse_dates=True).sort_index().decision_bp
    policy_day = policy.index.to_series().reindex(g.index-pd.Timedelta(days=1),method='ffill')
    g['fed_date'] = policy_day.values
    g['fed_action'] = np.sign(policy.loc[policy_day.values]).map({1:'hike',0:'hold',-1:'cut'}).values
    assert (g.fed_date<g.index).all()
    return panel, g


def slice_bars(tape,d,width):
    times = pd.date_range(d+pd.Timedelta('10h'),d+pd.Timedelta('10h30min'),freq=f'{width}min')
    return tape.reindex(times)


def bars(name,step):
    q = yahoo(name)
    q = q[(q.volume>0) & q.close.between(q.low,q.high) & q.low.gt(0)]
    q.index += pd.Timedelta(minutes=step)
    return q


def move(v):
    return (v.iloc[-1]/v.iloc[0]-1)*1e4 if v.notna().all() else np.nan


def fresh(g, xau, gc):
    xag = silver()
    dates = g.index[g.case]
    cross = g.loc[dates,['dxy_bp','dx_bp']].join(daily_context())
    cross = cross.join(basket(dates,start='10:00',minutes=30))
    cross['silver_bp'] = [move(slice_bars(xag,d,5)) for d in dates]
    cross['xag_source'] = np.where(cross.silver_bp.isna(),'',
                                   np.where(dates.year==2026,'getdata 5m','EPSOFT 5m'))
    duk = dukascopy('silverduk.csv',5)
    alt = pd.Series([move(slice_bars(duk.close,d,5)) for d in dates],index=dates)
    fill = cross.silver_bp.isna() & alt.notna()
    cross.loc[fill,'silver_bp'] = alt[fill]
    cross.loc[fill,'xag_source'] = 'Dukascopy 5m'
    extra = silver_minutes(2023)
    alt = pd.Series([move(slice_bars(extra,d,1)) for d in dates],index=dates)
    fill = cross.silver_bp.isna() & alt.notna()
    cross.loc[fill,'silver_bp'] = alt[fill]
    cross.loc[fill,'xag_source'] = 'Dukascopy 1m'
    # Keep post-run gap fills out of the original grade and the frozen sample.
    backup = pd.concat([silver_minutes(y) for y in range(2019,2023)]).sort_index()
    cross['silver_supplement_bp'] = [move(slice_bars(backup,d,1)) if pd.isna(v) else np.nan
                                     for d,v in cross.silver_bp.items()]
    si = bars('SIH27.CMX.5m.json',5)
    cross['siH27_bp'] = [move(slice_bars(si.close,d,5)) if pd.isna(v) else np.nan
                         for d,v in cross.silver_bp.items()]
    cross['siH27_roll_bp'] = np.where(cross.siH27_bp.notna(),0.,np.nan)
    cross['dx_roll_bp_assumed'] = np.where(cross.dx_bp.notna(),0.,np.nan)
    for key in ['real5','slv']:
        # For a one-session move crossing the year, the previous observation
        # already is the final December mark. Keep both legs explicitly.
        d = cross[key+'_prev']
        turns = d.notna() & (d.dt.year != cross.index.year)
        cross[key+'_to_turn_bp'] = np.where(turns,0.,np.nan)
        cross[key+'_from_turn_bp'] = cross[key+'_bp'].where(turns)
    save(cross,'cross')
    s = services()
    s['case'] = s.surprise.gt(0) & s.surprise_prices.lt(0)
    s['source_gold'] = np.where(s.index<=xau.index.max(),'XAU','GC')
    s['m30_bp'] = [move(slice_bars(xau.close,d,1) if d<=xau.index.max()
                        else slice_bars(gc.close,d,5)) for d in s.index]
    aux = dukascopy('goldduk.csv',1)
    alt = pd.Series([move(slice_bars(aux.close,d,1)) for d in s.index],index=s.index)
    fill = s.m30_bp.isna() & alt.notna()
    s.loc[fill,'m30_bp'] = alt[fill]
    s.loc[fill,'source_gold'] = 'Dukascopy XAU M1'
    s['gc_roll_bp_assumed'] = np.where((s.source_gold=='GC') & s.m30_bp.notna(),0.,np.nan)
    save(s,'services')
    return cross, s


def excursion(v, prefix):
    entry = v.close.iloc[0]
    # Include the cost of an immediate exit. Every subsequent bar is inside.
    future = v.iloc[1:]
    assert v[['close','high','low']].notna().all().all()
    return {prefix+'_entry':entry,
            prefix+'_worst_net':entry-max(entry,future.high.max())-COST,
            prefix+'_best_net':entry-min(entry,future.low.min())-COST,
            prefix+'_exit_net':entry-v.close.iloc[-1]-COST}


def paths(g, xau, gc):
    nov = bars('GCZ26.CMX.5m.json',5)
    dec = bars('GCG27.CMX.5m.json',5)
    minute = bars('GCG27.CMX.1m.json',1)
    aux = dukascopy('goldduk.csv',1)
    out = []
    for d,r in g[g.case].iterrows():
        is_spot = r.source=='Exness XAU M1'
        width = 1 if is_spot else 5
        v = slice_bars(xau if is_spot else gc,d,width)
        p = dict(date=d,source=r.source,bar_minutes=width,exit_1030=v.close.iloc[-1],
                 m30_bp=r.m30,next_bp=r['next'])
        p['path_m30_bp'] = move(v.close)
        if d == pd.Timestamp('2026-12-01'):
            # One discrepancy in Yahoo history. Require the observed two
            # vintages explicitly and reconcile to dated M1 and M5 below.
            assert abs(r.m30+93.5440889)<1e-6
            assert abs(p['path_m30_bp']+94.9037452)<1e-6
        else:
            assert abs(move(v.close)-r.m30)<.01, (d, move(v.close),r.m30)
        assert np.sign(r.m30) == np.sign(p['path_m30_bp'])
        assert d.year == pd.Timestamp(r.next_session).year
        if not is_spot:
            assert r.source=='Yahoo GC 5m' and d.year==2026 and d.month in [11,12]
            cont = 'GCZ26' if d.month==11 else 'GCG27'
            contract = slice_bars(nov if d.month==11 else dec,d,5)
            assert np.allclose(v.close,contract.close,rtol=0,atol=.0005)
            p.update(contract=cont,roll_usd=(v.close.iloc[-1]-v.close.iloc[0])-
                     (contract.close.iloc[-1]-contract.close.iloc[0]))
            nxt = pd.Timestamp(r.next_session)+pd.Timedelta('13h30min')
            follow = (nov if d.month==11 else dec).close.get(nxt,np.nan)
            p['roll_next_usd'] = gc.close.get(nxt,np.nan)-follow
            for key,t in [('m60',d+pd.Timedelta('11h')),('close',d+pd.Timedelta('13h30min')),('next',nxt)]:
                p['path_'+key+'_bp'] = (gc.close[t]/v.close.iloc[0]-1)*1e4
                p['d16_'+key+'_bp'] = r[key]
                assert np.sign(p['path_'+key+'_bp'])==np.sign(r[key])
            assert abs(p['path_next_bp']-r['next'])<.01
            if d.month==12:
                fine = slice_bars(minute,d,1)
                assert np.allclose(v.close,fine.close.reindex(v.index),rtol=0,atol=.0005)
                v = fine
                p['bar_minutes']=1
        p.update(excursion(v,'pre'))
        if p['bar_minutes']==1:
            p.update(excursion(v.iloc[1:],'late'))
            p['late_source'] = r.source if is_spot else cont+' M1'
        else:
            # Entire 10:01–10:30 leg in spot when the dated future has no M1.
            alt = slice_bars(aux,d,1)
            if alt.close.notna().all():
                p.update(excursion(alt.iloc[1:],'late'))
                p['late_source'] = 'Dukascopy XAU M1 (supplement)'
                p['late_spot_exit_1030'] = alt.close.iloc[-1]
        out.append(p)
    x = pd.DataFrame(out).set_index('date')
    for prefix in ['pre','late']:
        keep = x[prefix+'_entry'].notna()
        assert (x.loc[keep,prefix+'_worst_net']<=x.loc[keep,prefix+'_exit_net']).all()
        assert (x.loc[keep,prefix+'_best_net']>=x.loc[keep,prefix+'_exit_net']).all()
    save(x,'paths')
    return x


def pair(g):
    result = []
    controls = g[(g.headline>0)&~g.condition & g.m30.notna()]
    for stage,cases in g[g.case].groupby('fed_action'):
        pool = controls[controls.fed_action==stage]
        cost = np.abs(cases.headline.to_numpy()[:,None]-pool.headline.to_numpy())
        days = np.abs((cases.index.to_numpy()[:,None]-pool.index.to_numpy())/np.timedelta64(1,'D'))
        rows, cols = linear_sum_assignment(cost + days*1e-8)
        lookup = dict(zip(rows,cols))
        for i,(date,c) in enumerate(cases.iterrows()):
            p = dict(date=date,stage=stage,headline=c.headline,case_bp=c.m30)
            if i in lookup:
                ctl = pool.iloc[lookup[i]]
                p.update(control=ctl.name,control_headline=ctl.headline,control_bp=ctl.m30,
                         abs_distance=cost[i,lookup[i]],hit_diff=int(c.m30<0)-int(ctl.m30<0))
            result.append(p)
    pairs = pd.DataFrame(result).set_index('date').sort_index()
    assert pairs.control.dropna().is_unique and len(pairs)==24
    save(pairs,'matches')
    return pairs.dropna(subset=['control'])


def sensitivity(g):
    cases = g[g.case]
    groups = {'Frozen':cases,'2020 onward':cases[cases.index.year>=2020],
              'No other 10:00 US data':cases[cases.other_at_1000.eq('')]}
    for t in (.5,1.):
        groups[f'Both abs gaps >= {t}'] = cases[(cases.headline>=t) & (-cases.prices>=t)]
        groups[f'Headline >= {t}'] = cases[cases.headline>=t]
    x = pd.DataFrame([dict(test=k,n=len(v),hits=v.m30.lt(0).sum(),median_bp=v.m30.median(),
                           next_n=v['next'].count(),next_hits=v['next'].lt(0).sum()) for k,v in groups.items()])
    x.to_csv(ROOT/'gold_fragility.csv',index=False,float_format='%.4f')


def current():
    q = yahoo('GC%3DF.json').close.dropna()
    assert q.index[-1] == pd.Timestamp('2026-12-29')
    trend = scan('state_now').set_index('asset').loc['Gold']
    rows = []
    for n in (50,200):
        v = q.tail(n)
        assert v.index[0].year==v.index[-1].year
        gap = (v.iloc[-1]/v.mean()-1)*100
        rows.append(dict(date=v.index[-1],close=v.iloc[-1],sessions=n,first=v.index[0],mean=v.mean(),
                         pct_gap=gap,d16_pct_gap=trend[f'ma{n}']))
    pd.DataFrame(rows).to_csv(ROOT/'gold_today.csv',index=False,float_format='%.6f')


def draw(x):
    os.environ['MPLCONFIGDIR']=str(CACHE/'mpl')
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    from matplotlib.lines import Line2D
    fig,ax = plt.subplots(figsize=(11,7.8))
    fig.subplots_adjust(left=.14,right=.96,top=.80,bottom=.12)
    navy,slate,blue,red = '#122F42','#526879','#006C76','#B45126'
    fig.text(.045,.943,'Gold after an ISM headline beat and prices miss',fontsize=19,
             fontweight='bold',color=navy)
    fig.text(.046,.90,'Net USD per oz for a short through 10:30 New York. Lines show intrabar extremes, symbols show the exit.',
             fontsize=11,color=slate)
    y = np.arange(len(x))
    ax.axvline(0,color=navy,lw=.85)
    for pos,prefix,color,mark in [(y-.175,'pre',blue,'o'),(y+.175,'late',red,'D')]:
        ax.hlines(pos,x[prefix+'_worst_net'],x[prefix+'_best_net'],color=color,alpha=.53,lw=1.7,zorder=1)
        ax.scatter(x[prefix+'_exit_net'],pos,color=color,s=28,marker=mark,edgecolors='white',linewidths=.5,zorder=3)
    ax.set_xlim(-36,49)
    for k in x.late_exit_net.nlargest(2).index:
        ax.text(x.late_exit_net.loc[k]+1.0,x.index.get_loc(k)+.19,f'{x.late_exit_net.loc[k]:+.2f}',
                fontsize=9,color=red,va='center',bbox=dict(facecolor='white',edgecolor='none',pad=.4))
    ax.set_yticks(y,x.index.strftime('%d %b %Y'),fontsize=9)
    ax.invert_yaxis()
    ax.margins(y=.026)
    ax.grid(axis='x',color='#DFE8ED',lw=.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0,pad=7,colors=slate)
    ax.spines[:].set_visible(False)
    handles = [Line2D([0],[0],marker='o',color=blue,lw=1.5,label='Pre-release anchor'),
               Line2D([0],[0],marker='D',color=red,lw=1.5,label='Entry at 10:01')]
    fig.legend(handles=handles,loc='upper left',bbox_to_anchor=(.036,.88),ncol=3,frameon=False,labelcolor=navy)
    fig.text(.045,.032,'$0.30 round trip. On 2 Nov 2026, the 10:01 leg uses spot. Sources include Exness, Dukascopy and COMEX via Yahoo.',
             fontsize=9,color=slate)
    fig.savefig(ROOT/'gold.png',dpi=155,facecolor='white')
    plt.close(fig)


def direction(v):
    a = v.dropna()
    return float((a>0).mean()) if len(a) else None


def main():
    fetch()
    panel, g = roster()
    xau = spot()
    gc = bars('GC5m.json',5)
    cross,s = fresh(g,xau,gc)
    tests = chance(panel)
    matches = pair(g)
    sensitivity(g)
    path = paths(g,xau,gc)
    current()
    draw(path)
    fields = ['ff_utc','headline_actual','headline_poll','prices_actual','prices_poll','headline','prices',
              'fed_date','fed_action','condition','case','mirror','other_at_1000','source','m30','m60',
              'close','next_session','next','lower']
    save(g[fields],'events')
    evidence = [direction(-cross.silver_bp),direction(-s[s.case].m30_bp)]
    tests.update(fresh=('agree' if all(v is not None and v>.5 for v in evidence) else
                        'reverse' if all(v is not None and v<.5 for v in evidence) else 'mixed'),
                 matched=bool(matches.hit_diff.sum()>0))
    (ROOT/'gold_chance.json').write_text(json.dumps(tests,indent=2)+'\n')
    print(tests)


if __name__=='__main__':
    main()
