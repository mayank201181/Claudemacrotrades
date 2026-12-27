"""Run without a network or raw downloads. Add --raw to verify cached feeds."""
from __future__ import annotations

import argparse
from hashlib import sha256

import numpy as np
import pandas as pd

from design import ROOT, ZONE
from market_clock import MIN, NY, UTC, carver_start
from market_sources import CACHE, urls
from market_tapes import Tape, daily
from markets import LOCAL, controls, exact, full_pre, inputs, load, observe, short_drift, table, utc


def fixture():
    t=pd.Timestamp('2024-03-11 12:30',tz=UTC)
    prior=pd.Timestamp('2024-03-08 13:30',tz=UTC)
    clocks=pd.DatetimeIndex([t])
    i=pd.date_range(prior-60*MIN,prior+90*MIN,freq='5min')
    j=pd.date_range(t-60*MIN,t+90*MIN,freq='5min')
    p=pd.Series(np.arange(len(i)+len(j)),index=i.union(j),dtype=float)
    grid=Tape('fixture',('ca',),'fixture',p,5)
    q=observe(grid,t,NY)
    assert q['pre60']==12 and q['30m']==6 and q['60m']==12
    assert observe(grid,t+MIN,NY) is None
    assert short_drift(prior,t,NY) and not short_drift(prior,t+pd.Timedelta(days=1),NY)
    c=controls(grid,t,NY,set(),clocks,q)
    assert c['30m']==(prior,prior+30*MIN,6)
    assert not controls(grid,t,NY,{prior.date()},clocks,q)
    same_day=pd.DatetimeIndex([prior+10*MIN,t])
    assert not controls(grid,t,NY,set(),same_day,q)
    hole=Tape('fixture',('ca',),'fixture',p.drop(t+35*MIN),5)
    assert observe(hole,t,NY)['30m']==6
    assert pd.isna(observe(hole,t,NY)['60m'])
    # Even a temporary change with identical endpoint labels is a roll.
    ids=pd.Series(1,index=p.index)
    ids.loc[t+15*MIN]=2
    rolled=Tape('fixture',('ca',),'fixture',p,5,contract=ids)
    assert pd.isna(exact(rolled,t,t+60*MIN)) and observe(rolled,t,NY) is None
    assert full_pre(grid,prior+MIN,t)['start']==prior
    assert full_pre(grid,prior,t)['kind']=='bar'
    assert full_pre(grid,t,t) is None

    # Federal Friday afternoon may be followed by a Monday noon fixing.
    noon=pd.Series([100,102,99,110],index=pd.to_datetime(
        ['2024-03-07','2024-03-08','2024-03-11','2024-03-13']))
    v=daily('fixture',('ca',),'fixture',noon,NY,'12:00')
    friday=pd.Timestamp('2024-03-08 18:00',tz=UTC)
    assert observe(v,friday,NY)['daily']==-3
    assert observe(v,v.p.index[1],NY) is None
    assert observe(v,pd.Timestamp('2024-03-12 17:00',tz=UTC),NY) is None
    assert full_pre(v,prior,v.p.index[2])['change']==-3
    # The two clock regimes disagree on the March transatlantic DST gap.
    x=pd.to_datetime(['2019-01-16 08:00','2019-03-15 08:00','2019-07-15 08:00','2023-03-15 08:00'])
    assert list(carver_start(x,15).hour)==[8,7,7,8]
    assert list(carver_start(x,60).hour)==[8,8,7,8]


def sources(raw):
    manifest=pd.read_csv(table('sources'))
    assert manifest.file.is_unique and not manifest.isna().any().any()
    assert manifest.set_index('file').url.to_dict()==urls()
    assert manifest.url.str.startswith('https://').all() and manifest.bytes.gt(0).all()
    assert manifest.sha256.str.fullmatch('[a-f0-9]{64}').all()
    if raw:
        for row in manifest.itertuples():
            target=CACHE/row.file
            assert target.stat().st_size==row.bytes, row.file
            with target.open('rb') as fp:
                digest=sha256()
                for chunk in iter(lambda:fp.read(2**20),b''):
                    digest.update(chunk)
            assert digest.hexdigest()==row.sha256, row.file
    audited=pd.read_csv(table('fx_clock')).dropna()
    best=audited.loc[audited.groupby(['asset','zone','width'])['corr'].idxmax()]
    assert (best.shift_min==0).all()
    assert set(best.asset)==set(audited.asset)
    minute=pd.read_csv(table('minute_clock'))
    timed=minute.loc[minute.groupby(['asset','expiry','width'])['corr'].idxmax()]
    assert len(timed)==12 and timed.shift_min.eq(0).all() and timed['corr'].gt(.40).all()
    late=pd.read_csv(table('late_clock'))
    assert late.loc[late.asset.eq('FGBL'),'corr'].gt(.98).all()
    hourly=pd.read_csv(table('clock'))
    valid=hourly[(hourly.asset=='BUND')&(hourly.width==15)&(hourly.zone=='mixed')]
    assert (valid[valid.clock_shift_min==15]['corr']>.98).all()
    assert len(valid)>0


def ledgers():
    e,w=inputs()
    d,y,_=load(e,w)
    assert set(d.release)==set(ZONE)
    intraday=d.horizon.isin(['30m','60m','close'])
    assert (d.loc[intraday,'start']==d.loc[intraday,'time_utc']).all()
    assert not d.loc[intraday,'date_only'].any()
    assert (d.loc[intraday,'end']-d.loc[intraday,'time_utc']<=pd.Timedelta(days=1)).all()
    assert all(short_drift(r.time_utc,r.end,ZONE[r.release])
               for r in d[~intraday&d.date_only.eq(0)].itertuples())
    assert d.ordinary.isna().equals(d.control_start.isna())
    assert d.ordinary.isna().equals(d.control_end.isna())
    paired=d[d.ordinary.notna()]
    assert (paired.control_start<paired.control_end).all()
    timed=paired[paired.horizon.isin(['30m','60m'])]
    assert ((timed.end-timed.start)==(timed.control_end-timed.control_start)).all()
    assert (y.oriented==y.lean*y.change*y.polarity).all()
    z=pd.read_csv(table('leans'))
    assert (z.calls_n==z.right_n+z.wrong_n+z.tie_n).all()
    assert (z.pre_n==z.priced_n+z.unpriced_n).all()
    assert (z.hour_n==z.hour_aligned_n+z.hour_other_n).all()
    split=pd.read_csv(table('sides'))
    for side in ['right','wrong','tie']:
        assert z[f'{side}_n'].sum()==split[f'{side}_count'].sum()
    eras=pd.read_csv(table('periods'))
    total=eras[eras.run.eq('all')&eras.era.eq('full')]
    assert len(total)==len(z)
    assert total.right.sum()==z.right_n.sum() and total.wrong.sum()==z.wrong_n.sum()
    b=pd.read_csv(table('brief'))
    assert not b.duplicated(['release','model']).any()
    assert set(zip(w.release,w.model))==set(zip(b.release,b.model))
    m=pd.read_csv(table('missing'))
    assert (m.polled==m.kept+m.missing_price+m.missing_clock).all()
    assert m.kept.sum()==d.surprise.count() and (m.kept>=m.matched).all()
    u=pd.read_csv(table('euro_unanimous'))
    assert u.unanimous3.isin([-1,1]).all() and (utc(u.last_input_utc)<utc(u.time_utc)).all()
    s=pd.read_csv(table('states'))
    assert (utc(s.first_utc)<=utc(s.batch_utc)).all() and (utc(s.batch_utc)<utc(s.time_utc)).all()
    f=pd.read_csv(table('full_drift'))
    assert (utc(f.start)<utc(f.end)).all()
    print(f'{len(e)} release records, {len(d)} event windows, {len(paired)} controls, '
          f'{len(b)} release/rule summaries. All checks passed.')


def report():
    """Reconcile each number in the cross-market table to saved ledgers."""
    doc=(ROOT/'markets.md').read_text().splitlines()
    rows=[line.split('|')[2:7] for line in doc
          if line.startswith('| ') and not line.startswith('| Release ')]
    assert len(rows)==len(ZONE)
    reference=pd.read_csv(table('summary')).set_index(['release','asset','horizon'])
    for k,row in zip(ZONE,rows):
        currency=LOCAL[k]
        assert row[0].strip()==currency
        for asset,cell in zip([currency,currency+' peers'],row[1:3]):
            v=reference.loc[(k,asset,'60m')]
            expected=f'{v.releases_abs:.1f} / {v.control_abs:.1f} ({v.releases_n})'
            assert cell.strip()==expected,(k,asset,expected)
        for tenor,cell in zip([2,10],row[3:]):
            code='DE' if k in ('de','ea','ec') else k.upper()
            h={'DE':'DE midday','CN':'CN curve','FR':'FR TEC'}.get(code,'daily')
            if k=='es' and tenor==10:
                h='Spain reference'
            idx=(k,f'{code}{tenor}Y',h)
            expected='—'
            if idx in reference.index:
                v=reference.loc[idx]
                expected=f'{v.releases_abs:.1f} ({v.releases_n})'
            assert cell.strip()==expected,(idx,expected)
    print('Cross-market table agrees with the 14 release records.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw',action='store_true')
    p.add_argument('--report',action='store_true',help='Verify the numeric market coverage table')
    args=p.parse_args()
    fixture()
    sources(args.raw)
    ledgers()
    if args.report:
        report()


if __name__=='__main__':
    main()
