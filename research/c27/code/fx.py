"""Calendar, legs and direct-path diagnostics. Run offline from the dated panels."""
from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT/'inputs'
TABLE = ROOT/'tables'
CCY = 'EUR GBP AUD NZD USD CAD CHF NOK SEK JPY'.split()
PAIRS = [''.join(x) for x in combinations(CCY,2)]
assert len(PAIRS)==45
DIRECTIONS = {'EURAUD':-1,'EURNZD':-1,'AUDCHF':1,'NZDCHF':1,
              'GBPAUD':-1,'EURCAD':-1,'EURNOK':-1}
CLASSES = ['target','core','core','core','control','extension','extension']
CATEGORIES = dict(zip(DIRECTIONS,CLASSES))
FRESH = range(1985,2005)
SPENT = range(2005,2026)
MAIN = [('fresh','BIS',FRESH),('spent','NY17',SPENT)]
DAY = pd.Timedelta(1,'D')


def load():
    raw = pd.read_csv(INPUT/'fx_daily.csv.gz',parse_dates=['date'],index_col='date')
    raw = pd.concat([raw,pd.read_csv(INPUT/'fx_europe.csv.gz',parse_dates=['date'],index_col='date')])
    panels = {k:f.sort_index().drop(columns='clock') for k,f in raw.groupby('clock')}
    panels['H10'] = panels['H10'].dropna(subset=['EUR','AUD'])
    ctrl = pd.read_csv(INPUT/'fx_controls.csv.gz',parse_dates=['date'],index_col='date')
    return panels,ctrl


def save(name, data):
    frame = pd.DataFrame(data)
    frame.to_csv(TABLE/(name+'.csv'),index=False,float_format='%.10g',date_format='%Y-%m-%d')
    return frame


def bounds(dates,y,offset=0,day=8):
    """Observed fixings and valid broker dates. Move a non-trading endpoint backward."""
    t = dates.searchsorted(pd.Timestamp(y,12,25),side='right') + offset
    split = dates.searchsorted(pd.Timestamp(y,12,31),side='right')-1
    end = dates.searchsorted(pd.Timestamp(y+1,1,day),side='right')-1
    assert 21<=dates[t].day<=31 and dates[t].month==12 and t<=split<end
    assert dates[end].month==1 and day-dates[end].day<=4
    return t,split,end


def levels(f,p):
    return f[p[:3]].to_numpy()/f[p[3:]].to_numpy()


def pct(a,b):
    return 100*(b/a-1)


def sample_dates(dates,idx):
    i,j,k = idx
    return dict(entry=dates[i],split=dates[j],exit=dates[k],sessions=k-i,
                dec_sessions=j-i,jan_sessions=k-j)


def event_values(x,idx):
    i,j,k = idx
    return dict(start=x[i],boundary=x[j],end=x[k],ret_pct=pct(x[i],x[k]),
                dec_pct=pct(x[i],x[j]),jan_pct=pct(x[j],x[k]))


def first_band(high,low,scale):
    up = np.flatnonzero(high>=scale)
    dn = np.flatnonzero(low<=-scale)
    u,d = (int(up[0])+1 if up.size else None), (int(dn[0])+1 if dn.size else None)
    label = ('neither' if d is None and u is None else 'tie' if d==u else
             'down' if u is None or d is not None and d<u else 'up')
    return label,d,u


def paths(f,clock,y,idx,controls):
    i,j,k = idx
    dates = f.index
    prices = levels(f,'EURAUD')
    assert i>=20 and np.isfinite(prices[i-20:k+1]).all()
    vol = np.diff(np.log(prices[i-20:i+1])).std(ddof=1)*100
    em = vol*np.sqrt(k-i)
    r = pct(prices[i],prices[i+1:k+1])
    turn = pct(prices[i],prices[k])
    dec = pct(prices[i],prices[j])
    length = (dates[k]-dates[i]).days
    home = 'DE' if y<=1998 else 'XM'
    rates = controls[['AU',home]].loc[:dates[i]].dropna()
    # Entry policy differential, frozen through expiry. Rate in percent, days ACT/365.
    if len(rates) and (dates[i]-rates.index[-1]).days <= 7:
        diff = rates.AU.iloc[-1]-rates[home].iloc[-1]
        obs = rates.index[-1]
    else:
        diff,obs = np.nan,pd.NaT
    carry = diff*length/365*100
    row = dict(year=y,clock=clock,**sample_dates(dates,idx),days=length,vol20_pct=vol,em_pct=em,
               ret_pct=turn,dec_pct=dec,jan_on_entry_pct=turn-dec,dec_share=dec/turn if abs(turn)>1e-10 else np.nan,
               rate_asof=obs,rate_base=home,au_minus_base_pp=diff,carry_bp=carry,short_gross_bp=-100*turn,
               break_even_roundtrip_bp=carry-100*turn)
    for fee in (0,2,5,10,20):
        row[f'short_net_{fee}bp'] = carry-100*turn-fee
    daily = []
    for step in range(k-i+1):
        t = i+step
        daily.append(dict(year=y,clock=clock,date=dates[t],step=step,sessions=k-i,
                          boundary=t==j,close=prices[t],pct=pct(prices[i],prices[t]),
                          direct_low=f.direct_low.iat[t] if step else np.nan,
                          direct_high=f.direct_high.iat[t] if step else np.nan,em_pct=em))
    for label in ('close','range'):
        if label=='range':
            direct = f[['direct_close','direct_high','direct_low']].iloc[i:k+1]
            if direct.isna().any().any():
                continue
            q = direct.direct_close.iloc[0]
            hi,lo = (pct(q,direct[c].to_numpy()[1:]) for c in ['direct_high','direct_low'])
            em0 = np.diff(np.log(f.direct_close.to_numpy()[i-20:i+1])).std(ddof=1)*100*np.sqrt(k-i)
            if not np.isfinite(em0):
                continue
            row.update(direct_ret_pct=pct(q,direct.direct_close.iloc[-1]),direct_em_pct=em0,
                       direct_entry=q,entry_dislocation_bp=pct(prices[i],q)*100)
        else:
            hi,lo,em0 = r,r,em
        side,d,u = first_band(hi,lo,em0)
        for field,val in [('first',side),('down_day',dates[i+d] if d else pd.NaT),
                          ('up_day',dates[i+u] if u else pd.NaT),('mae_pct',max(0.,hi.max())),
                          ('mae_date',dates[i+1+hi.argmax()] if hi.max()>0 else pd.NaT),
                          ('mfe_pct',max(0.,-lo.min())),('both',d is not None and u is not None)]:
            row[label+'_'+field] = val
    return row,daily


def dist(a,sign=-1):
    x = np.array(a,dtype=float)
    x = x[np.isfinite(x)]
    if not x.size:
        return dict(n=0)
    return dict(n=len(x),down=int((x<0).sum()),in_direction=int((sign*x>0).sum()),
                hit_rate=(sign*x>0).mean(),median_pct=np.median(x),mean_pct=x.mean(),
                min_pct=x.min(),max_pct=x.max())


def years(g):
    return '|'.join(g.year.astype(str))


def build_turns(panels,controls):
    events,legs,path,days,variants = [],[],[],[],[]
    extra = [('spent_BIS','BIS',SPENT),('spent_RBA','RBA',SPENT),('latter_fresh_H10','H10',range(1999,2005)),
             ('spent_H10','H10',SPENT)]
    for sample,clock,anchors in MAIN + extra:
        f = panels[clock]
        for p,sign in DIRECTIONS.items():
            x = levels(f,p)
            for y in anchors:
                idx = bounds(f.index,y)
                i,j,k = idx
                if not np.isfinite(x[i:k+1]).all():
                    continue
                params = dict(sample=sample,clock=clock,pair=p,year=y,
                              base='DEM' if y<1999 and p.startswith('EUR') else p[:3],
                              role=CATEGORIES[p],direction=sign)
                events.append(dict(**params,**sample_dates(f.index,idx),**event_values(x,idx)))
                if sample not in ['fresh','spent']:
                    continue
                for half,a,b in [('Dec',i,j),('Jan',j,k),('whole',i,k)]:
                    v,w = f[p[:3]].to_numpy(),f[p[3:]].to_numpy()
                    legs.append(dict(**params,half=half,start=f.index[a],end=f.index[b],
                                     base_vs_usd_pct=pct(v[a],v[b]),quote_vs_usd_pct=pct(w[a],w[b]),
                                     base_log_bp=10000*np.log(v[b]/v[a]),quote_log_bp=-10000*np.log(w[b]/w[a]),
                                     pair_log_bp=10000*np.log(x[b]/x[a]),pair_pct=pct(x[a],x[b])))
                if p!='EURAUD':
                    continue
                result,daily = paths(f,clock,y,idx,controls)
                path.append(dict(sample=sample,**result))
                days.extend(daily)
                for off in [-1,0,1]:
                    for day in range(5,13):
                        z = bounds(f.index,y,off,day)
                        variants.append(dict(sample=sample,year=y,clock=clock,offset=off,jan_day=day,
                                             **sample_dates(f.index,z),ret_pct=pct(x[z[0]],x[z[-1]])))
    ev = save('fx_turns',events)
    stats = []
    for (sample,p),group in ev.groupby(['sample','pair'],sort=False):
        for field in ('ret_pct','dec_pct','jan_pct'):
            stats.append(dict(sample=sample,pair=p,role=CATEGORIES[p],field=field,
                              direction=DIRECTIONS[p],**dist(group[field],DIRECTIONS[p]),years=years(group)))
    save('fx_turn_summary',stats)
    legs = save('fx_legs',legs)
    agg = legs.groupby(['sample','pair','half'],sort=False)
    save('fx_leg_summary',[dict(sample=s,pair=p,half=h,n=len(g),
                                 mean_base_contribution_bp=g.base_log_bp.mean(),
                                 mean_quote_contribution_bp=g.quote_log_bp.mean(),
                                 mean_cross_log_bp=g.pair_log_bp.mean(),median_cross_pct=g.pair_pct.median(),
                                 base_up=(g.base_vs_usd_pct>0).sum(),quote_up=(g.quote_vs_usd_pct>0).sum(),
                                 median_base_pct=g.base_vs_usd_pct.median(),median_quote_pct=g.quote_vs_usd_pct.median())
                           for (s,p,h),g in agg])
    path = save('fx_paths',path)
    save('fx_daily_paths',days)
    path_summaries,net = [],[]
    for sample,group in path.groupby('sample'):
        for typ in ['close','range']:
            a = group[group[typ+'_first'].notna()]
            if not len(a):
                continue
            side = a[typ+'_first']
            adverse = a[typ+'_mae_pct']
            path_summaries.append(dict(sample=sample,mode=typ,n=len(a),
                **{s:int((side==s).sum()) for s in ['up','down','neither','tie']},
                both=int(a[typ+'_both'].sum()),median_mae_pct=adverse.median(),worst_mae_pct=adverse.max(),
                worst_mae_date=a.loc[adverse.idxmax(),typ+'_mae_date'],median_mfe_pct=a[typ+'_mfe_pct'].median(),
                median_em_pct=a['direct_em_pct' if typ=='range' else 'em_pct'].median(),
                mean_dec_pct=a.dec_pct.mean(),mean_jan_on_entry_pct=a.jan_on_entry_pct.mean(),
                aggregate_dec_fraction=a.dec_pct.sum()/a.ret_pct.sum(),
                median_dec_share_end_down=a.loc[a.ret_pct<0,'dec_share'].median(),
                down_at_both=int(((a.ret_pct<0)&(a.dec_pct<0)).sum()),
                end_down=int((a.ret_pct<0).sum()),dec_down=int((a.dec_pct<0).sum())))
        for fee in (0,2,5,10,20):
            sub = group.dropna(subset=['carry_bp'])
            g = sub[f'short_net_{fee}bp']
            net.append(dict(sample=sample,roundtrip_bp=fee,n=len(g),positive=(g>0).sum(),
                            median_carry_bp=sub.carry_bp.median(),median_net_bp=g.median(),
                            mean_net_bp=g.mean(),worst_net_bp=g.min(),years=years(sub)))
    save('fx_path_summary',path_summaries)
    save('fx_costs',net)
    grid = save('fx_dates',variants)
    save('fx_date_summary',[dict(sample=s,offset=o,jan_day=d,**dist(g.ret_pct))
                            for (s,o,d),g in grid.groupby(['sample','offset','jan_day'])])
    return ev


def monthly(panels):
    rows,stats,ordinary = [],[],[]
    for sample,clock,anchors in MAIN:
        f = panels[clock]
        idx = f.index
        month_ends = np.flatnonzero(idx.month!=np.roll(idx.month,-1))
        for p,sign in DIRECTIONS.items():
            x = levels(f,p)
            for j in month_ends:
                m = idx[j]
                if m.year not in anchors or not np.isfinite(x[j-3:j+6]).all():
                    continue
                fam = 'Y' if m.month==12 else 'Q_ex_Y' if m.month%3==0 else 'M_ex_Q'
                rows.append(dict(sample=sample,clock=clock,pair=p,year=m.year,month=m.month,family=fam,
                                 entry=idx[j-3],boundary=m,exit=idx[j+5],ret_pct=pct(x[j-3],x[j+5]),
                                 before_pct=pct(x[j-3],x[j]),after_pct=pct(x[j],x[j+5])))
            if p!='EURAUD':
                continue
            all_i = np.flatnonzero((idx.year>=anchors.start)&(idx.year<anchors.stop))
            # 8-session controls. Exclude all windows sharing a return with a December test.
            avoid = np.zeros(len(f),bool)
            for y in range(anchors.start-1,anchors.stop):
                if idx[0] > pd.Timestamp(y,12,24):
                    continue
                i,_,k = bounds(idx,y)
                avoid[i+1:k+1] = True
            keep = [i for i in all_i if not avoid[i+1:i+9].any()]
            disjoint = []
            for i in keep:
                if not disjoint or i>=disjoint[-1]+8:
                    disjoint.append(i)
            for key,ix in [('rolling_all',all_i),('rolling_ex_turn',keep),('disjoint_ex_turn',disjoint)]:
                a = np.array(ix)
                ordinary.append(dict(sample=sample,clock=clock,rule=key,**dist(pct(x[a],x[a+8]))))
    df = save('fx_months',rows)
    for (sample,p),g in df.groupby(['sample','pair']):
        for label,sub in [('M_ex_Q',g[g.family=='M_ex_Q']),('Q_ex_Y',g[g.family=='Q_ex_Y']),
                          ('Y',g[g.family=='Y']),('all_M',g),('all_Q',g[g.family!='M_ex_Q']),
                          ('all_ex_Y',g[g.family!='Y'])]:
            stats.append(dict(sample=sample,pair=p,family=label,**dist(sub.ret_pct,DIRECTIONS[p])))
        for m,sub in g.groupby('month'):
            stats.append(dict(sample=sample,pair=p,family=f'month_{m:02d}',**dist(sub.ret_pct,DIRECTIONS[p])))
    save('fx_month_summary',stats)
    save('fx_ordinary',ordinary)


if __name__=='__main__':
    TABLE.mkdir(exist_ok=True)
    data,controls = load()
    build_turns(data,controls)
    monthly(data)
