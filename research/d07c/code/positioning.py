"""Current crowding context only. Normalize D07's CFTC net futures counts by open interest."""
import os
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from pins import ROOT, verify

HISTORY = ROOT/'sources/position_history.csv.gz'
SUMMARY = ROOT/'positioning.csv'
CODES = {'299741':'EURGBP', '099741':'EURUSD', '096742':'GBPUSD', '088691':'Gold'}
LAST, SPECIAL = '2026-12-16', '2026-12-14'


def reconstruct():
    source = Path(os.environ['D07_WORK'])
    assert not source.resolve().is_relative_to(ROOT.parents[1])
    receipts = pd.read_csv(ROOT/'sources/market.csv.gz').set_index('file')
    output = []
    for token, prefix in [('tff','Lev_Money'), ('mm','M_Money')]:
        rename = {'CFTC_Contract_Market_Code':'contract','As_of_Date_In_Form_YYMMDD':'stamp',
                  'Open_Interest_All':'oi','FutOnly_or_Combined':'market_type',
                  **{f'{prefix}_Positions_{k}_All':k.lower() for k in ['Long','Short','Spread']}}
        for yr in range(2023,2027):
            f = source/'cache'/f'{token}{yr}.zip'
            assert receipts.at[f.name,'url'].startswith('https://www.cftc.gov/')
            a = pd.read_csv(f, encoding='latin1', dtype=str, usecols=rename.keys()).rename(columns=rename)
            a['contract'] = a.contract.str.strip()
            a = a[a.contract.isin(CODES)].copy()
            assert (a.contract=='088691').eq(token=='mm').all()
            assert a.market_type.str.strip().eq('FutOnly').all()
            a['report'] = pd.to_datetime(a.stamp.str.strip(), format='%y%m%d').dt.strftime('%Y-%m-%d')
            a['asset'] = a.contract.map(CODES)
            a['source'] = f.name
            a['category'] = prefix
            for c in ['long','short','spread','oi']:
                a[c] = a[c].astype(int)
            output.append(a[(a.report > '2023-12-16') & (a.report <= LAST)])
    rows = pd.concat(output, ignore_index=True)
    ref = pd.read_csv(source/'prices/positions.csv', dtype={'contract':str})
    ref = ref[ref.asset.isin(CODES.values()) & ref.report.gt('2023-12-16') & ref.report.le(LAST)]
    x = rows.merge(ref, on=['asset','contract','report'], how='outer', validate='one_to_one')
    assert len(x)==len(rows)==len(ref) and x['net'].eq(x.long-x.short).all()
    assert x.released.le('2026-12-18').all() and x.released.gt(x.report).all()
    x = x.sort_values(['asset','report']).reset_index(drop=True)
    x['rank_pool'] = x.report.ne(SPECIAL)
    x['net_oi'] = 100*x.net / x.oi
    cols = ['asset','contract','category','report','released','source','long','short','spread',
            'oi','net','net_oi','rank_pool']
    return x[cols], ref[ref.report.eq(LAST)].set_index('asset')


def rank(series):
    return 100 * (series.lt(series.iloc[-1]).sum() + .5*series.eq(series.iloc[-1]).sum()) / len(series)


def summarize(h):
    for asset,g in h.groupby('asset'):
        assert g.contract.map(CODES).eq(asset).all() and len(g) == 158
        assert g.report.is_unique and g.report.is_monotonic_increasing
        assert g[['long','short','spread']].min().min() >= 0 and g.oi.gt(0).all()
        assert g[['long','short']].max(axis=1).add(g.spread).le(g.oi).all()
        assert g.net.eq(g.long - g.short).all()
        np.testing.assert_allclose(g.net_oi,100*g.net/g.oi,atol=1e-12)
        assert g.rank_pool.equals(g.report.ne(SPECIAL))
        ref = g[g.rank_pool]
        assert len(ref)==157 and ref.report.iloc[-2]=='2026-12-08'
        current, prev = g.iloc[-1], g.iloc[-2]
        assert current.report==LAST and current.released=='2026-12-18' and prev.report==SPECIAL
        yield dict(asset=asset, report=current.report, released=current.released, n=len(ref),
                   net=current.net, oi=current.oi, net_oi=current.net_oi, contracts_pctile=rank(ref.net),
                   oi_pctile=rank(ref.oi), net_oi_pctile=rank(ref.net_oi),
                   last_week=ref.report.iloc[-2], net_last_week=ref.net.iloc[-2],
                   weekly_change=current.net-ref.net.iloc[-2], prior_report=prev.report, prior_net=prev.net,
                   spread_prior=prev.spread, spread_now=current.spread, oi_prior=prev.oi,
                   oi_change_pct=100*(current.oi/prev.oi-1))


def main():
    verify()
    if sys.argv[1:] == ['--build']:
        x, ref = reconstruct()
        if HISTORY.exists():
            prior = pd.read_csv(HISTORY, dtype={'contract':str})
            pd.testing.assert_frame_equal(prior, x, atol=1e-10, rtol=1e-10)
        x.to_csv(HISTORY, index=False, float_format='%.15g', compression=dict(method='gzip',mtime=0))
    elif sys.argv[1:]:
        raise SystemExit('Use --build or no arguments')
    h = pd.read_csv(HISTORY, dtype={'contract':str})
    table = pd.DataFrame(summarize(h))
    if sys.argv[1:]:
        rr = ref.reindex(table.asset)
        np.testing.assert_array_equal(table.n,rr.rank_n)
        np.testing.assert_array_equal(table.weekly_change,rr.change)
        np.testing.assert_allclose(table.contracts_pctile,rr.pctile,atol=.000001,rtol=0)
        table.to_csv(SUMMARY, index=False, float_format='%.15g')
    pd.testing.assert_frame_equal(pd.read_csv(SUMMARY), table, atol=1e-10, rtol=1e-10)
    q = table.set_index('asset')
    uk = pd.read_csv(ROOT/'uk/state.csv').set_index('asset')
    gold = pd.read_csv(ROOT/'gold/current.csv').iloc[0]
    for key in ['EURGBP','GBPUSD']:
        assert q.at[key,'net'] == uk.at[key,'net']
        assert abs(q.at[key,'contracts_pctile'] - uk.at[key,'rank']) < 1e-6
    assert q.at['Gold','net'] == gold.late_net
    assert abs(q.at['Gold','contracts_pctile'] - gold.late_pctile) < 1e-6
    print('Verified CFTC open interest and net futures for four contracts, 157 reports per rank.')


if __name__ == '__main__':
    main()
