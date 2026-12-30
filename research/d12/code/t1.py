"""PBoC warnings and interventions. Dated close-to-close descriptions, no generic news proxies."""
import numpy as np
import pandas as pd
from common import states, splits, nearest, DAY
from t1_inputs import checks, panels, TABLES, CODE

HORIZONS = ('D0','D+1','D+2')
BSTART = pd.Timestamp('2020-01-01')


def save(table, name):
    table.to_csv(TABLES/f't1_{name}.csv',index=False,float_format='%.10g',date_format='%Y-%m-%d')


def summary(x, prefix=''):
    v = x.dropna()
    values = dict(n=len(v),up_n=int((v>0).sum()),up_pct=100*(v>0).mean(),median=v.median())
    return {prefix+k:val for k,val in values.items()}


def grid(px, is_yield):
    """Reindex on every possible pre mark. All comparable dates keep the same own-close horizons."""
    days = px.index.to_series()
    out = pd.DataFrame(index=px.index)
    for step,h in enumerate(HORIZONS,1):
        end = px.shift(-step)
        dates = days.shift(-step)
        # No short event in the matched inventory spans a year boundary.
        ok = dates.dt.year.eq(days.dt.year) & days.shift(-1).ge(BSTART)
        out[h] = (100*(end-px) if is_yield else 100*(end/px-1)).where(ok).round(8)
        out[h+'_date'] = dates.where(ok)
    return out


def low_scan(px):
    """Strict new closing low vs 21 marks ending at pre, evaluated over the following 60 marks.

    Keep the same threshold on both sides of a December boundary. Pre and every future
    session must be present, even when the low has already been broken.
    """
    idx, prices = px.index, px.to_numpy()
    rows=[]
    for i in range(max(20,idx.searchsorted(BSTART)-1),len(px)-60):
        low = min(prices[i-20:i+1])
        pre, end = idx[i], idx[i+60]
        split = idx.searchsorted(pd.Timestamp(pre.year,12,31),side='right')-1
        cut = min(i+60,split)
        left = prices[i+1:cut+1]
        right = prices[cut+1:i+61]
        assert len(left)+len(right)==60 and np.isfinite(prices[i-20:i+61]).all()
        first = bool(len(left) and min(left)<low)
        second = bool(len(right) and min(right)<low)
        found=np.flatnonzero(prices[i+1:i+61]<low)
        rows.append(dict(pre=pre,ref_start=idx[i-20],low_pct=low,first_start=pre,first_end=idx[cut],
                         first_n=len(left),first_min_pct=min(left) if len(left) else np.nan,
                         first_below=int(first),second_start=idx[cut] if len(right) else pd.NaT,
                         second_end=end if len(right) else pd.NaT,second_n=len(right),
                         second_min_pct=min(right) if len(right) else np.nan,
                         second_below=int(second) if len(right) else np.nan,
                         first_break=idx[i+1+found[0]] if len(found) else pd.NaT,
                         within_60=int(first or second)))
    return pd.DataFrame(rows).set_index('pre')


def build():
    checks()
    assets,y2 = panels()
    calendar = pd.read_csv(CODE/'t1_calendar.csv',parse_dates=['date'])
    calendar = calendar[calendar.group!='Context'].set_index('date').sort_index()
    assert calendar.index.is_unique and calendar.group.iloc[-1]=='Target'
    short,pre,near,results,low_ledger,low_summary=[],[],[],[],[],[]
    for asset,px in assets.items():
        is_yield=asset.startswith('CGB')
        kind='yield' if is_yield else 'price'
        unit='bp' if is_yield else '%'
        d=grid(px,is_yield)
        # Date-only reports are explicitly same-date proxies. The target is after local marks.
        pos=px.index.searchsorted(calendar.index)-1
        pos[-1]=len(px)-1
        starts=pd.Series(px.index[pos],index=calendar.index,name='pre')
        assert px.index[pos[:-1]+1].equals(calendar.index[:-1])
        values=d.reindex(starts).set_axis(calendar.index)
        assert values.iloc[:-1].notna().all().all() and values.iloc[-1].isna().all()
        # CSI close precedes the same-date ChinaBond fixing. Lag its CGB 2y control by one date.
        rates=y2
        if asset=='CSI300':
            rates=y2.iloc[:-1].copy()
            rates.index+=DAY
        st=states(px,starts,y2=rates,kind=kind,tff=asset if asset=='USDCNH' else None)
        assert st[['w','m','ma50','ma200','rv']].notna().all().all()
        raw=calendar[['group']].join(starts).join(values).join(st)
        r=raw.copy()
        r['asset'],r['unit']=asset,unit
        r['start_level']=px.reindex(starts).values
        short.append(r.rename_axis('event').reset_index())
        past=raw[raw.group!='Target']
        matched=nearest(st.iloc[:-1],st.iloc[-1],values.iloc[:-1][list(HORIZONS)])
        assert len(matched)==5
        matched.insert(0,'rank',range(1,6))
        matched.insert(0,'target_pre',starts.iloc[-1])
        matched.insert(0,'unit',unit)
        matched.insert(0,'asset',asset)
        matched=matched.join(past[['group','pre']+[h+'_date' for h in HORIZONS]])
        near.append(matched.rename_axis('event').reset_index())
        if is_yield:
            lows=low_scan(px)
            joined=past[['group','pre']].join(lows,on='pre')
            assert joined.within_60.notna().all()
            joined.insert(0,'asset',asset)
            low_ledger.append(joined.rename_axis('event').reset_index())
        for label in ['Words','Actions','All']:
            g=past[past.group==label] if label!='All' else past
            split=splits(st.loc[g.index],g[list(HORIZONS)])
            split.insert(0,'group',label)
            split.insert(0,'unit',unit)
            split.insert(0,'asset',asset)
            split=split.rename(columns={'base_n':'group_n','base_up_pct':'group_up_pct',
                                        'base_median':'group_median'})
            for h in HORIZONS:
                base=summary(d[h],'base_')
                results.append(dict(asset=asset,unit=unit,group=label,horizon=h,**summary(g[h]),**base))
                for key,v in base.items():
                    split.loc[split.horizon==h,key]=v
            pre.append(split)
            if is_yield:
                # Every event and base window belongs to one of these mutually exclusive
                # outcomes. A second-leg first break must not count a repeat break.
                def counts(x,prefix):
                    total=len(x)
                    turn=x.second_n.gt(0)
                    return {prefix+k:v for k,v in dict(
                        n=total,crossing_n=int(turn.sum()),
                        same_year_break_n=int(x.loc[~turn,'within_60'].sum()),
                        to_dec_close_first_break_n=int(x.loc[turn,'first_below'].sum()),
                        after_dec_close_first_break_n=int(((x.first_below==0)&(x.second_below==1)).sum()),
                        within_60_n=int(x.within_60.sum()),within_60_pct=100*x.within_60.mean()).items()}
                low_summary.append(dict(asset=asset,group=label,**counts(joined.loc[g.index],''),
                                        **counts(lows,'base_')))
    save(pd.concat(short),'reactions')
    save(pd.DataFrame(results),'summary')
    save(pd.concat(pre),'pre')
    save(pd.concat(near),'nearest')
    save(pd.concat(low_ledger),'lows')
    save(pd.DataFrame(low_summary),'low_summary')


if __name__=='__main__':
    from t1_plot import plot
    build()
    plot()
