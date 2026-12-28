"""FX confirmation. Run from research/d14b after fx_inputs.py. Outputs in per cent."""
import csv
import io
import json
import zipfile

import numpy as np
import pandas as pd
from fx_inputs import DIR, WORK, D14, FX, LEGACY, home, price, paths
import t12_freeze
from t12_check import annual_turns

T = DIR/'tables'
H = (1, 3, 5, 10, 20)
MA = (20, 50, 100, 200)
CUTS = (5, 10, 20, 33)
G10 = FX[:9]
ASIA = FX[9:19]
COST = 0.05  # round trip, percentage points
Y0 = '1990-01'
END = '2026-12'


def save(df, name):
    df.to_csv(T/('2_'+name+'.csv'), index=False, date_format='%Y-%m-%d', float_format='%.10g')


def read(name):
    return pd.read_csv(D14/'tables'/('12_'+name+'.csv'))


def daily_bis(name, pick):
    out = {}
    with zipfile.ZipFile(WORK/name) as z, z.open(z.namelist()[0]) as f:
        rows = csv.reader(io.TextIOWrapper(f, encoding='utf-8-sig'))
        header = next(rows)
        cols = [i for i,d in enumerate(header) if len(d)==10 and d[4]=='-' and d[7]=='-' and '1970'<=d<='2026-12-25']
        dates = pd.to_datetime([header[i] for i in cols])
        for row in rows:
            if row[0]!='D':
                continue
            key = pick(row)
            if key:
                assert key not in out
                out[key] = pd.to_numeric(pd.Series([row[i] for i in cols], index=dates), errors='coerce').dropna()
    return out


def yahoo_file(name):
    record = json.loads((WORK/name).read_text())['chart']['result'][0]
    zone = record['meta']['exchangeTimezoneName']
    ix = pd.to_datetime(record['timestamp'], unit='s', utc=True).tz_convert(zone).tz_localize(None).normalize()
    data = pd.DataFrame(record['indicators']['quote'][0], index=ix)
    return data.loc[~data.index.duplicated() & (data.index.weekday<5)].sort_index()


def dxy():
    # Keep D14's venue calendar on the overlap. Earlier history uses available dated closes.
    dx = price('LIVE_DX-Y.NYB')
    early = yahoo_file('dx1970').close.dropna()
    return pd.concat([early.loc[early.index<dx.index.min()],dx],verify_integrity=True)


def adr(cc):
    # Independent high-low proxy, never used to determine signal or sign.
    if cc in LEGACY or not (WORK/('ranges_'+cc)).exists():
        return pd.Series(dtype=float,index=pd.DatetimeIndex([]))
    q = yahoo_file('ranges_'+cc)
    valid = (q.low>0) & q.high.gt(q.low) & q.high.lt(1.5*q.low)
    span = 100*(q.high/q.low-1).where(valid)
    a = span.dropna()
    return a.rolling(20).mean().where(a.index.to_series().diff(19).dt.days<=40)


def lagged(s, when, maxage=6):
    return s.reindex(when-pd.Timedelta(days=1), method='ffill',
                     tolerance=pd.Timedelta(days=maxage)).set_axis(when.index)


def build():
    dx = dxy()
    d = pd.DataFrame({'dx_date':dx.index,'dx':dx,'dx_ma50':dx.rolling(50).mean()})
    eer = daily_bis('bis_eer.zip', lambda r: r[4] if r[2]=='N' and r[6]=='US' else None)
    leg = daily_bis('bis_fx.zip', lambda r: r[2] if r[2] in LEGACY.values() else None)
    pol = daily_bis('t06_bis.zip', lambda r:r[2])
    # Apply the D14 formation function to BIS legacy quotes as well as the scan universe.
    primary = {cc:home(cc) for cc in FX}
    series = {**primary, **{c:1/leg[geo].loc[:'1999-03-31'] for c,geo in LEGACY.items()}}
    output,turns = [],[]
    old_load = t12_freeze.load
    try:
        t12_freeze.load = lambda asset: series[asset[5:]]
        for cc,x in series.items():
            stop = '1998-12' if cc in LEGACY else END
            f,_ = t12_freeze.formation(('HOME_'+cc,cc,'FX',pd.Period('1972-01','M'),pd.Period(stop,'M')),d)
            f = f[f.status.eq('ok')].copy()
            for row in f[f.dec|f.location.le(33)|f.location.ge(90)].itertuples():
                turns.extend(annual_turns(cc,x.loc[row.range_start:row.date]))
            for k in MA:
                f['gap'+str(k)] = lagged(100*(dx/dx.rolling(k).mean()-1),f.date)
            for key,a in eer.items():
                f['tw'+key] = lagged(100*(a/a.rolling(50).mean()-1),f.date)
            f['adr20'] = lagged(adr(cc), f.date)
            f['mean_abs20'] = (100*x.pct_change(fill_method=None).abs().rolling(20).mean()).reindex(f.date).values
            p = paths(x,[h-1 for h in H+(2,4)]).shift(-1)
            for h in H+(2,4):
                k = 'd'+str(h-1)
                f['r'+str(h)] = p[k].reindex(f.date).values
                for suff in ('date','dec','jan'):
                    f['r'+str(h)+'_'+suff] = p[k+'_'+suff].reindex(f.date).values
            area = LEGACY.get(cc, 'XM' if cc=='EUR' else cc[:2])
            f['usd_rate'] = lagged(pol['US'], f.date)
            f['rate'] = lagged(pol[area],f.date) if area in pol else np.nan
            years = (f.r5_date-f.date).dt.days/365
            f['carry_pp'] = 100*(1+f.r5/100)*((1+f.rate*years/100)/(1+f.usd_rate*years/100)-1)
            f['inc_carry'] = f.r5+f.carry_pp
            f['legacy'] = cc in LEGACY
            output.append(f)
    finally:
        t12_freeze.load = old_load
    save(pd.DataFrame(turns),'range_turns')
    panel = pd.concat(output,ignore_index=True)
    panel['year'] = panel.date.dt.year
    panel['m'] = panel.date.dt.month
    # Side-by-side timing. A final US dollar close can come after a local FX fixing.
    # D14 uses the lag to avoid that look-ahead. The closing specification is descriptive.
    closing = panel.copy()
    def last(a):
        final = a.groupby(a.index.strftime('%Y-%m')).tail(1)
        final.index = final.index.strftime('%Y-%m')
        return closing.month.map(final)
    closing['dx_date'] = last(dx.index.to_series())
    closing['dx'] = last(dx)
    closing['dx_ma50'] = last(dx.rolling(50).mean())
    closing['dxy'] = np.select([closing.dx>closing.dx_ma50,closing.dx<closing.dx_ma50,
                                closing.dx==closing.dx_ma50],['above','below','flat'],'unknown')
    for k in MA:
        closing['gap'+str(k)] = last(100*(dx/dx.rolling(k).mean()-1))
    for key,a in eer.items():
        closing['tw'+key] = last(100*(a/a.rolling(50).mean()-1))
    # A sparse, self-contained replay panel for the complete FX grid and controls.
    columns = ['month','date','symbol','legacy','location','move','dx_date','dx','dx_ma50',
               'gap20','gap50','gap100','gap200','twB','twN','adr20','mean_abs20','rate','usd_rate',
               'carry_pp','inc_carry','r1','r2','r3','r4','r5','r5_date','r5_dec','r5_jan',
               'r10','r10_date','r10_dec','r10_jan','r20','r20_date','r20_dec','r20_jan']
    core = closing[closing.dec|closing.location.le(33)|closing.location.ge(90)][columns].copy()
    for key in ['dx_date','dx','dx_ma50','gap20','gap50','gap100','gap200','twB','twN']:
        core['lag_'+key] = panel[key]
    # Keep a compact panel for all replayed search cells. A December observation
    # contributes its entire forward return to the January leg by construction.
    for h in H:
        valid = closing.dec & closing['r'+str(h)].notna()
        assert closing.loc[valid,'r'+str(h)+'_dec'].eq(0).all()
        np.testing.assert_allclose(closing.loc[valid,'r'+str(h)+'_jan'],closing.loc[valid,'r'+str(h)])
    save(core,'panel')
    return closing,panel,dx


def chosen(f, cutoff=10, avg=50, mirror=False, trend=None):
    gap = f[trend or ('gap'+str(avg))]
    if mirror:
        return f[f.location.ge(100-cutoff) & f.move.gt(0) & gap.lt(0)]
    return f[f.location.le(cutoff) & f.move.lt(0) & gap.gt(0)]


def baskets(g,h=5,field=None):
    r = field or 'r'+str(h)
    valid = g.dropna(subset=[r])
    out = valid.groupby('month').agg(
        date=('date','max'), end=('r'+str(h)+'_date','max'), symbols=('symbol',lambda x:' '.join(sorted(x))),
        size=('symbol','size'),ret=(r,'mean'),location=('location','mean'),gap50=('gap50','mean'),move=('move','mean'))
    out['m'] = out.date.dt.month
    out['hit'] = out.ret.lt(0)
    return out


def stat(b, label, positive=False):
    x = b.ret
    return dict(test=label,n=len(x),hits=int((x.gt(0) if positive else x.lt(0)).sum()),
                flat=int(x.eq(0).sum()),mean=x.mean(),median=x.median())


def check_d14(f):
    z = read('formation')
    z = z[z['class']=='FX'].merge(read('paths')[['asset','date','d5','d20']],on=['asset','date'],validate='1:1')
    z['date'] = pd.to_datetime(z.date)
    rebuilt = f[f.low|f.dec].merge(z,on=['asset','date'],how='outer',indicator=True,suffixes=('','_d14'))
    assert (rebuilt._merge=='both').all(), rebuilt._merge.value_counts()
    assert (rebuilt.dxy==rebuilt.dxy_d14).all() and (rebuilt.direction==rebuilt.direction_d14).all()
    for h in (5,20):
        np.testing.assert_allclose(rebuilt['r'+str(h)],rebuilt['d'+str(h)],rtol=1e-7,atol=1e-7,equal_nan=True)
    b = baskets(chosen(f))
    for flags,expected in [(b.m.eq(12),(4,15)),(b.m.ne(12),(88,179))]:
        assert (int(b.ret[flags].gt(0).sum()),int(flags.sum()))==expected


def stats(f, panel, prefix):
    rows = []
    fresh = panel[(panel.m==12)&(panel.year<1999)]
    for test,g in [
        ('D14 December',f[f.dec]),('D14 other',f[~f.dec]),
        ('pre-1990 original',fresh[(fresh.year<1990)&~fresh.legacy]),
        ('pre-1990 other',panel[(panel.year<1990)&~panel.legacy&~panel.dec]),
        ('pre-1990 with legacy',fresh[fresh.year<1990]),
        ('pre-1990 with legacy other',panel[(panel.year<1990)&~panel.dec]),
        ('pre-1999 with legacy other',panel[(panel.year<1999)&~panel.dec]),
        ('pre-1999 with legacy',fresh),('pre-1999 legacy only',fresh[fresh.legacy]),
        ('1990-98 with legacy',fresh[fresh.year>=1990]),
        ('June',f[f.m.eq(6)]),('September',f[f.m.eq(9)]),
        ('Asia ex JPY',f[f.dec&f.symbol.isin(ASIA)]),('G10',f[f.dec&f.symbol.isin(G10)]),
        ('Asia other',f[~f.dec&f.symbol.isin(ASIA)]),('G10 other',f[~f.dec&f.symbol.isin(G10)]),
        ('Asia incl JPY',f[f.dec&f.symbol.isin(ASIA+['JPY'])]) ]:
        rows.append(stat(baskets(chosen(g)),test))
    for season,q in [('Dec',f[f.dec]),('other',f[~f.dec])]:
        rows.append(stat(baskets(chosen(q,mirror=True)),season+' mirror up',True))
        for v in ('twB','twN'):
            rows.append(stat(baskets(chosen(q,trend=v)),season+' '+v))
    dec = chosen(f[f.dec]).dropna(subset=['r5']).copy()
    full = dec.groupby('month').inc_carry.transform('count')==dec.groupby('month').symbol.transform('size')
    rows.append(stat(baskets(dec[full],field='inc_carry'),'carry complete'))
    rows.append(stat(baskets(dec[full]),'spot complete'))
    rows.append(stat(baskets(dec,field='inc_carry'),'carry covered names'))
    rows.append(stat(baskets(dec[dec.inc_carry.notna()]),'spot covered names'))
    for spread in (-5,0,5):
        scenario = dec.carry_pp.fillna((1+dec.r5/100)*spread*(dec.r5_date-dec.date).dt.days/365)
        rows.append(stat(baskets(dec.assign(total=dec.r5+scenario),field='total'),f'carry missing spread {spread:+}pp'))
    save(pd.DataFrame(rows),prefix+'fresh')
    # Audit the non-primary tests at their constituent and horizon, including both turn legs.
    other_cases = []
    for label,g in [('mirror',chosen(f,mirror=True)),('broad',chosen(f,trend='twB')),
                    ('narrow',chosen(f,trend='twN')),('pre1999',chosen(panel[panel.year<1999]))]:
        columns = ['month','date','symbol','legacy','location','move','dx_date','gap50','twB','twN',
                   'r5_date','r5','r5_dec','r5_jan']
        other_cases.append(g[columns].assign(condition=label))
    save(pd.concat(other_cases,ignore_index=True),prefix+'control_members')
    extended = chosen(fresh)
    save(baskets(extended).reset_index(),prefix+'legacy_years')


def controls(f, dx, prefix):
    g = chosen(f).dropna(subset=['r5'])
    b = baskets(g)
    dec,others = b[b.m.eq(12)].copy(),b[b.m.ne(12)]
    factors = ['location','gap50','move']
    sc = others[factors].std()
    pairs = []
    for ym,r in dec.iterrows():
        dist = (((others[factors]-r[factors])/sc)**2).mean(axis=1)**0.5
        for rank,(label,distance) in enumerate(dist.sort_values(kind='stable').iloc[:3].items(),1):
            v = others.loc[label]
            pairs.append(dict(event=ym,control=label,rank=rank,distance=distance,event_ret=r.ret,
                              **{'event_'+k:r[k] for k in factors},**v.to_dict()))
    p = pd.DataFrame(pairs)
    for k in ['ret','hit']:
        dec['matched_'+k] = p.groupby('event')[k].mean()
    # Match diagnostics include multiplicity from controls reused across different cases.
    p['reuse'] = p.groupby('control').control.transform('size')
    save(p,prefix+'matches')
    # DXY own December calendar and following five dated NY closes. Explicit gaps retained.
    xx = dx.index.to_series()
    dates = xx.groupby(xx.dt.strftime('%Y-%m')).max()
    d = paths(dx,(4,)).shift(-1).reindex(dates)
    d.index = dates.index
    dec['dx_start'] = dates
    dec['dx_entry_level'] = dx.reindex(dates).set_axis(dates.index)
    dec['dx_exit_level'] = d.d4_px
    dec['dx_dates_mismatch'] = (dec.dx_start!=dec.date) | (d.d4_date.reindex(dec.index)!=dec.end)
    for col,source in [('dx_end','d4_date'),('dx_ret','d4'),('dx_dec','d4_dec'),('dx_jan','d4_jan')]:
        dec[col] = d[source]
    dec['vs_inverse_dx'] = 100*((1+dec.ret/100)*(1+dec.dx_ret/100)-1)
    dec['all_fx'] = baskets(f[f.dec]).ret
    dec['unselected_fx'] = baskets(f[f.dec&~f.index.isin(g.index)]).ret
    dec['ex_all_fx'] = dec.ret-dec.all_fx
    dec['dec_leg'] = 0.
    dec['jan_leg'] = dec.ret
    dec['carry_coverage'] = g.groupby('month').inc_carry.count()
    dec['carry_ret'] = baskets(g,field='inc_carry').ret.where(dec.carry_coverage==dec['size'])
    assert dec.dec_leg.eq(0).all() and dec.ret.eq(dec.jan_leg).all()
    save(dec.reset_index(),prefix+'years')
    b['pre_turn'] = g.groupby('month').r5_dec.mean()
    b['post_turn'] = g.groupby('month').r5_jan.mean()
    save(b.reset_index(),prefix+'months')
    leg = g[['month','symbol','date','r5_date','mark','r5','r5_dec','r5_jan','location','move',
             'dx_date','gap50','r1','r2','r3','r4','rate','usd_rate','inc_carry','adr20','mean_abs20']].copy()
    signed = -leg[['r1','r2','r3','r4','r5']]
    leg['worst_net'] = signed.min(axis=1).clip(upper=0)-COST
    leg['best_net'] = signed.max(axis=1).clip(lower=0)-COST
    leg['worst_adr'] = leg.worst_net/leg.adr20
    leg['best_adr'] = leg.best_net/leg.adr20
    save(leg,prefix+'members')
    return dec


def fragility(f, dec, prefix):
    rows = []
    g = f[f.dec]
    for cutoff in CUTS:
        for h in H:
            for ma in MA:
                rows.append(dict(cutoff=cutoff,h=h,ma=ma,omitted='',**stat(baskets(chosen(g,cutoff,ma),h),'grid')))
    for ym in dec.index:
        rows.append(dict(cutoff=10,h=5,ma=50,omitted=ym,**stat(dec.drop(ym),'leave one out')))
    loo = pd.DataFrame(rows)
    loo['largest_absolute_year'] = loo.omitted.eq(dec.ret.abs().idxmax())
    loo['largest_decline_year'] = loo.omitted.eq(dec.ret.idxmin())
    loo['largest_home_gain_year'] = loo.omitted.eq(dec.ret.idxmax())
    save(loo,prefix+'fragility')
    # These are diagnostics. Do not use this grid to nominate another rule.
    active = g[(g.location<=max(CUTS))&(g.move<0)].copy()
    save(active[['month','symbol','date','location','move']+['gap'+str(k) for k in MA]+
                ['r'+str(k)+suf for k in H for suf in ('','_date','_dec','_jan')]],prefix+'grid_members')


def excursion(g, label):
    rows = []
    for month,z in g.dropna(subset=['r5']).groupby('month'):
        marks = z[['r'+str(k) for k in range(1,6)]].mean().values
        net = -np.r_[0.,marks]-COST
        actual = z.adr20.mean(skipna=False)
        basis = z.mean_abs20.mean(skipna=False)
        scale = actual if pd.notna(actual) and actual>0 else basis
        rows.append(dict(sample=label,month=month,symbols=' '.join(sorted(z.symbol)),start=z.date.max(),
                         end=z.r5_date.max(),pre_turn=0.,post_turn=marks[-1],cost=COST,
                         **{f'net{i}':v for i,v in enumerate(net)},worst_net=net.min(),best_net=net.max(),
                         worst_step=net.argmin(),best_step=net.argmax(),adr20=actual,abs20=basis,
                         scale='member H-L' if pd.notna(actual) and actual>0 else 'member absolute close change',
                         worst_units=net.min()/scale,best_units=net.max()/scale,
                         worst_adr=net.min()/actual,best_adr=net.max()/actual,
                         worst_abs=net.min()/basis,best_abs=net.max()/basis))
    return rows


def now(q, dx, prefix):
    a = q.copy()
    a['threshold'] = a.range_lo+0.1*(a.range_hi-a.range_lo)
    a['range_gap_pct'] = 100*(a.threshold/a.mark-1)
    a['prior_month_px'] = a.mark/(1+a.move/100)
    a['month_gap_pct'] = 100*(a.prior_month_px/a.mark-1)
    a['qualifies'] = a.index.isin(chosen(a).index)
    a['to_qualify_pct'] = np.minimum(0,np.minimum(a.range_gap_pct,a.month_gap_pct))
    assert set(a.symbol)==set(FX)
    save(a[['symbol','date','mark','location','move','threshold','range_gap_pct','prior_month_px',
            'month_gap_pct','to_qualify_pct','dx_date','dx','dx_ma50','qualifies']],prefix+'today')
    # x = (prior 49 sum + x)/50. At the lagged D14 fix x is Dec 30, not Dec 31.
    rows = []
    for clock,missing in [('D14 lag, Dec 30',2),('Dec 31 close',3)]:
        known = dx.iloc[-(49-missing):]
        assert known.notna().all()
        rows.append(dict(clock=clock,as_of=dx.index[-1],last=dx.iloc[-1],known=len(known),sum_prior=known.sum(),
                         missing=missing,flat_path_cutoff=(known.sum()+missing*dx.iloc[-1])/49,
                         common_future_close_cutoff=known.mean()))
    save(pd.DataFrame(rows),'switch')


def main():
    closing,lagged_panel,dx = build()
    def modern(x):
        return x[(x.month>=Y0)&(x.month<END)&~x.legacy]
    f,lag = modern(closing),modern(lagged_panel)
    check_d14(lag)
    specs = [('',f,closing),('lag_',lag,lagged_panel)]
    for prefix,frame,panel in specs:
        stats(frame,panel,prefix)
    from fx_chance import randomize
    randomize(f,lag)
    for prefix,frame,panel in specs:
        dec = controls(frame,dx,prefix)
        fragility(frame,dec,prefix)
        rows = excursion(chosen(frame[frame.dec]),'D14')
        for label,select in [('pre-1990',(panel.year<1990)&~panel.legacy),('legacy extension',panel.year<1999)]:
            rows.extend(excursion(chosen(panel[select&panel.dec]),label))
        save(pd.DataFrame(rows),prefix+'paths')
        now(panel[panel.month.eq(END)],dx,prefix)
    files = [json.loads(p.read_text()) for p in WORK.glob('*.json')
             if p.name.startswith(('ECB_FX','H10','exr_more','t06_bis','bis_fx','bis_eer','ranges_','y_','dx1970'))]
    save(pd.DataFrame(files).sort_values('url'),'sources')


if __name__=='__main__':
    main()
