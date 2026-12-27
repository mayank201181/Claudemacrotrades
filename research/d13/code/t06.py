"""Calendar-year forecasts and realized spot. Run from any directory after shared loaders."""
from functools import lru_cache

import numpy as np
import pandas as pd
from dateutil.easter import easter

from clocks import EXR, ecb
from common import ROOT
from states import panel, nearest, THRESH
from t06_sources import receipts
from event_stats import thin_context

OUT = ROOT/'data'
PAIRS = ('EURUSD','USDJPY','GBPUSD','AUDUSD','USDCNY','USDKRW','USDINR')
TFF = {'EURUSD':'099741','USDJPY':'097741','GBPUSD':'096742','AUDUSD':'232741'}
HORIZONS = {'jan':1, 'q1':3, 'fy':12}
ASOF = pd.Timestamp('2026-12-24')
END = pd.Timestamp('2026-12-25')


def dump(x, key):
    x.to_csv(OUT/f't06_{key}.csv', index=False, float_format='%.8g', date_format='%Y-%m-%d')


def sign(lo, hi, x):
    if pd.isna(lo) or pd.isna(hi) or pd.isna(x):
        return np.nan
    return 1 if lo>x else (-1 if hi<x else 0)


@lru_cache(None)
def prices():
    # Build the reference calendar, independently of whether a leg printed.
    raw = ecb().loc['2003-01-01':END]
    holidays = set()
    for y in range(2003, 2027):
        e = pd.Timestamp(easter(y))
        holidays |= {e-pd.Timedelta(days=2),e+pd.Timedelta(days=1)}
        holidays |= {pd.Timestamp(y,m,d) for m,d in [(1,1),(5,1),(12,25),(12,26)]}
    expected = pd.bdate_range('2003-01-01', END).difference(pd.DatetimeIndex(list(holidays)))
    x = raw.reindex(expected)
    fx = pd.DataFrame(dict(EURUSD=x.USD, USDJPY=x.JPY/x.USD, GBPUSD=x.USD/x.GBP,
                           AUDUSD=x.USD/x.AUD, USDCNY=x.CNY/x.USD,
                           USDKRW=x.KRW/x.USD, USDINR=x.INR/x.USD))
    audit = []
    for name, s in fx.items():
        rec = dict(pair=name, clock='ECB reference date, EUR crosses', source=EXR,
                   first=s.first_valid_index(), last=s.last_valid_index(),
                   missing_since_2005=s.loc['2005':].isna().sum(), tff=TFF.get(name))
        for t in pd.date_range('2026-12-22',END):
            rec[str(t.date())] = s.get(t, 'TARGET holiday')
        audit.append(rec)
    dump(pd.DataFrame(audit), 'dates')
    assert fx.loc['2005':].notna().all().all() and fx.index[-1]==ASOF
    return fx


def change(a,b):
    return 100*(b/a-1)


def calendar(fx):
    rows = []
    for name, s in fx.items():
        states = panel(s, TFF.get(name), early=True)
        for year in range(2005, 2027):
            turn = year<2026
            d = s.loc[f'{year}-12'].index[-1]
            p = s.at[d]
            info = dict(pair=name, year=year, december_status='final' if turn else 'provisional',
                        anchor_date=d, anchor=p, **states.loc[d].to_dict())
            for h, m in HORIZONS.items():
                last = pd.Timestamp(year+1,m,1)+pd.offsets.MonthEnd()
                complete = last<=ASOF
                t = s.loc[:last].index[-1] if complete else pd.NaT
                info[h+'_date'] = t
                info[h+'_spot'] = s.get(t)
                info[h] = change(p, s[t]) if complete else np.nan
            if year==2025:
                info.update(fy_partial_date=ASOF,fy_partial_spot=s.at[ASOF],fy_partial=change(p,s.at[ASOF]))
            rows.append(info)
    frame = pd.DataFrame(rows)
    assert len(frame)==22*7 and (frame[['jan','q1','fy']].count()==[147,147,140]).all()
    return frame


def dated_calls(rows, fx):
    # De-duplicate by source and pair. Separate the direct numeric panel from wording.
    for i, row in rows.iterrows():
        s = fx[row.pair]
        year = int(row.issue[:4])
        close = s.loc[f'{year}-12'].iloc[-1]
        if len(row.issue)==10:
            old = s.loc[:pd.Timestamp(row.issue)-pd.Timedelta(days=1)]
            before = old.iloc[-1]
            rows.loc[i,'pre_issue_date'] = old.index[-1].date().isoformat()
            rows.loc[i,'pre_issue_spot'] = before
            rows.loc[i,'pre_issue_side'] = sign(row.min_target,row.max_target,before)
            field = 'pre_issue_to_dec_pct' if year<2026 else 'pre_issue_to_24dec_pct'
            rows.loc[i,field] = change(before,close)
        rows.loc[i,'dec_date'] = s.loc[f'{year}-12'].index[-1].date().isoformat()
        rows.loc[i,'dec_spot'] = close
        rows.loc[i,'level_side_vs_dec'] = sign(row.min_target,row.max_target,close)
    rows['year'] = rows.issue.str[:4].astype(int)
    rows = rows.sort_values(['issue','pair','id']).reset_index(drop=True)
    # Retain near-year and implied-cross spot paths separately, without grading
    # those thresholds, paths or bands as year-end forecasts.
    for i,r in rows.iterrows():
        s = fx[r.pair]
        for h, m in HORIZONS.items():
            if r.year == 2026:
                continue
            t = pd.Timestamp(r.year+1,m,1) + pd.offsets.MonthEnd()
            end = s.loc[:min(ASOF,t)].index[-1]
            label = h if t<=ASOF else 'fy_partial'
            rows.at[i,label+'_date'] = end.date().isoformat()
            rows.at[i,label+'_pct'] = change(r.dec_spot,s.loc[end])
        if r.id=='R25I':
            rows.at[i,'other_horizon_date'] = '2026-11-30'
            rows.at[i,'other_horizon_spot'] = s.loc['2026-11-30']
        if r.id=='R24I':
            rows.at[i,'other_horizon_date'] = '2025-06-05'
            rows.at[i,'other_horizon_spot'] = s.loc['2025-06-05']
    dump(rows,'sources')

    sel = rows[rows.use.isin(['numeric','poll text','individual text','individual level','house subset'])]
    calls = []
    for (pair, year), group in sel.groupby(['pair','year']):
        kind = group.use.iat[0]
        assert group.use.nunique()==1 and (len(group)==1 or kind=='house subset')
        a, b = (group.min_target.median(),group.max_target.median()) if group.min_target.notna().all() else (np.nan,np.nan)
        p = group.dec_spot.iat[0]
        side = group.quoted_sign.iat[0] if pd.isna(a) else sign(a,b,p)
        record = dict(pair=pair, year=year, category=kind, ids=' '.join(group.id), call_sign=side,
                      target_low=a, target_high=b, implied_low_pct=change(p,a), implied_high_pct=change(p,b))
        if kind=='house subset':
            record.update(subset_n=len(group), subset_up=(group.level_side_vs_dec>0).sum(),
                          subset_down=(group.level_side_vs_dec<0).sum())
        calls.append(record)
    return pd.DataFrame(calls)


def call_labels(df):
    return (r.pair+'/'+str(r.anchor_date)[:10] for r in df.itertuples())


def describe_turns(x):
    out = []
    for pair, g in x.groupby('pair'):
        latest = g[g.year==2026].iloc[0]
        c = nearest(g[g.year<2026].set_index('year'), latest)
        c = c.assign(order=range(1,len(c)+1), target_date=latest.anchor_date)
        out.append(c.reset_index())
    dump(pd.concat(out,ignore_index=True), 'nearest')
    stats = []
    for pair,g in list(x.groupby('pair')) + [('all',x)]:
        for h in HORIZONS:
            t = g[g[h].notna()]
            for k, group in [('all', t)] + [
                (f'{col} {cond} {cut}',t[t[col]>cut] if cond=='>' else t[t[col]<=cut])
                for col,cut in THRESH.items() for cond in ('>', '<=')]:
                pred = group[group.call_sign.abs()==1]
                allp = t[t.call_sign.abs()==1]
                numeric = pred[pred.category.isin(['numeric','house subset'])]
                all_numeric = allp[allp.category.isin(['numeric','house subset'])]
                small = thin_context((group[h]>0).sum(),len(group),(t[h]>0).sum(),len(t),
                                     call_labels(group),'turn_')
                for part,full,tag in [(numeric,all_numeric,'numeric_'),(pred,allp,'mixed_')]:
                    small.update(thin_context((part.call_sign*part[h]<0).sum(),len(part),
                                              (full.call_sign*full[h]<0).sum(),len(full),call_labels(part),tag))
                stats.append(dict(pair=pair,horizon=h,split=k,turns=len(group),**small,
                    up=(group[h]>0).sum(), median_pct=group[h].median() if len(group) else None,
                    all_n=len(t), all_up=(t[h]>0).sum(), all_median_pct=t[h].median(),
                    numeric_n=len(numeric), numeric_wrong=(numeric.call_sign*numeric[h]<0).sum(),
                    numeric_all_n=len(all_numeric), numeric_all_wrong=(all_numeric.call_sign*all_numeric[h]<0).sum(),
                    mixed_calls_n=len(pred), mixed_wrong=(pred.call_sign*pred[h]<0).sum(),
                    mixed_all_n=len(allp), mixed_all_wrong=(allp.call_sign*allp[h]<0).sum()))
    dump(pd.DataFrame(stats), 'pre')


def grade(x):
    # Two comparisons: all available and same pair-vintages at every horizon.
    # A fixed view's background wrong rate uses all December closes in its pair.
    stats = []
    for label, pick in [('YE numeric',x.category.isin(['numeric','house subset'])),
                        ('Polls incl text', x.ids.str.match('R|P19I|B22G',na=False)),
                        ('All incl wording', x.call_sign.abs()==1)]:
        for matched in [False,True]:
            subset = x[pick & (x.fy.notna() if matched else True)]
            for h in HORIZONS:
                f = subset[subset[h].notna()].copy()
                base = x[x[h].notna() & (x.fy.notna() if matched else True)]
                if not len(f):
                    continue
                b = f[['pair','call_sign']].merge(base[['pair','year',h]],on='pair',how='left')
                # Repeated pair rows are weights, not independent sample sizes.
                small=thin_context((f[h]*f.call_sign<0).sum(),len(f),(b[h]*b.call_sign<0).sum(),len(b),
                                   call_labels(f))
                stats.append(dict(sample=label,matched_fy=matched,horizon=h,**small,
                    n=len(f), years=f.year.nunique(), wrong=(f[h]*f.call_sign<0).sum(),
                    median_signed_pct=(f[h]*f.call_sign).median(),
                    base_wrong=(b[h]*b.call_sign<0).sum(), base_combinations=len(b),
                    base_unique_pair_years=len(b[['pair','year']].drop_duplicates()),
                    base_median_signed_pct=(b[h]*b.call_sign).median(),
                    ids=' / '.join(f.ids)))
    q = pd.DataFrame(stats)
    dump(q, 'grades')
    return q


def build():
    fx = prices()
    turns = calendar(fx)
    from t06_surveys import survey_panels
    survey_panels(fx,turns,dump)
    tips = dated_calls(receipts(),fx)
    x = turns.merge(tips, how='left',on=['pair','year'],validate='1:1')
    for h in HORIZONS:
        x[h+'_signed_pct'] = x[h]*x.call_sign
        x[h+'_wrong'] = (x[h+'_signed_pct']<0).astype('Int64').where(x[h+'_signed_pct'].notna())
    dump(x,'turns')
    describe_turns(x)
    q = grade(x)
    return x,q


if __name__=='__main__':
    frame, scores = build()
    from t06_chart import plot
    plot(frame)
    print(frame.loc[frame.ids.notna(),['pair','year','ids','call_sign','jan','q1','fy','fy_partial']].round(3).to_string(index=False))
    print(scores[['sample','matched_fy','horizon','n','wrong','base_wrong','base_combinations']].to_string(index=False))
