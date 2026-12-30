"""Funding coverage for the 13 missing D14b FX policy-rate legs only.

Keep the BIS-only run, paired comparisons and ±5 pp stress unchanged. This
separate historical approximation reconstructs every basket at its original
weight. Use November IFS money-market rates, MAS SORA if available (publication
strictly before the fixing), and a separate indicative Taiwan rate. Preserve a
result excluding the visually estimated 1997 TWD input. No effect on grades.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import csv
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

ARCHIVE = Path('.cache/archive')
TABLES = Path('tables')
RAW = 'https://raw.githubusercontent.com/'
TWSE = 'https://www.twse.com.tw/rwd/staticFiles/product/publication/'
PINS = {
    'imf_fimm.csv': (RAW+'Batul2005/Global-Money-Market-Interest-Rate-Analytics/'
                     '54b4446f15c5965981b5e793243b388f5958624d/IMF_IFS_FIMM.csv',
                     'b10129cc4d18fa6075414b8b51e9ea50ea4cd561e07f5c459b5833456ea0d396'),
    'sg_sora.csv': (RAW+'baobao20040405/MFE5209/4c87edb5de398de780c169bfbf3dbdda5f66e2a3/'
                    'data/raw/raw%20sora.csv',
                    '94f68415d3efa01cbfe9b7745b9e0cd55a1141e3492fa14b9e5ac52cc4f19ef6'),
    'tw_rba.pdf': ('https://www.rba.gov.au/publications/bulletin/1998/feb/pdf/bu-0298-1.pdf',
                   'dabb1cf3d6b39585b1e4fcf52901f308e9453c399c87c971e89484d17655a074'),
    'tw_month_85.pdf': (TWSE+'0005000085.pdf',
                        '89614d66ba2e326f17d3ef5d80faaa305fff38094ab748f3d58dd0144e4e906e'),
    'tw_month_91.pdf': (TWSE+'0005000091.pdf',
                        '439bdde3523a2638164f908080792aa7ca003442832ab0c945c310f2558f3014'),
    'tw_month_97.pdf': (TWSE+'0005000097.pdf',
                        '84d1e1e33d9fcb49399ed30c87debc842af6be7e6a88012f1707352203d32ff7'),
}
ISO = dict(JPY='JPN',KRW='KOR',MYR='MYS',SGD='SGP',THB='THA',MXN='MEX')


def source(k):
    url, digest = PINS[k]
    p = ARCHIVE/k
    if not p.exists():
        data = urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=70).read()
        assert sha256(data).hexdigest()==digest
        p.write_bytes(data)
    assert sha256(p.read_bytes()).hexdigest()==digest
    return dict(file=k,url=url,sha256=digest,accessed_utc=datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).isoformat())


def prices():
    rates = pd.read_csv(ARCHIVE/'imf_fimm.csv',low_memory=False)
    rates = rates[rates.FREQ.eq('M')&rates.INDICATOR.eq('IMF_IFS_FIMM')&
                  rates.UNIT_MEASURE_LABEL.eq('Percent per annum')&rates.OBS_STATUS_LABEL.eq('Normal value')]
    rates = rates.set_index(['REF_AREA','TIME_PERIOD']).OBS_VALUE
    with (ARCHIVE/'sg_sora.csv').open() as f:
        rows = [r[3:] for r in csv.reader(f) if len(r)==5 and r[2].isdigit()]
    sora = pd.DataFrame(rows,columns=['published','rate'])
    sora['published'] = pd.to_datetime(sora.published,format='%d %b %Y')
    return rates,sora.sort_values('published')


def allocate(r, rates, sora):
    if pd.notna(r.rate):
        return r.rate,'BIS policy','prior available',False
    if r.symbol=='TWD':
        if r.date.year==1997:
            # RBA Feb 1998, p.4 graph 3. Taiwan line near 8%, read to whole pp
            # immediately before the 1998 tick. Approximation, never a daily fixing.
            return 8.,'RBA 3m chart estimate','late Dec 1997',True
        assert r.date.year==2024
        # TWSE March 2024 p.8 records the 2% rediscount decision. September
        # reports no rise. The March 2025 report confirms 2% unchanged.
        return 2.,'TWSE rediscount carried forward','2024-03-21 decision',False
    if r.symbol=='SGD':
        known = sora[sora.published.lt(r.date)&sora.published.ge(r.date-pd.Timedelta(days=7))]
        if len(known):
            q = known.iloc[-1]
            return float(q.rate),'MAS SORA','published '+str(q.published.date()),False
    period = str(r.date.to_period('M')-1)
    return rates.loc[(ISO[r.symbol],period)],'IMF IFS money market',period,False


def main():
    ARCHIVE.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(3) as pool:
        sources = pd.DataFrame(pool.map(source,PINS))
    sources.to_csv(TABLES/'2_funding_sources.csv',index=False)
    rates,sora = prices()
    base = pd.read_csv(TABLES/'2_members.csv',parse_dates=['date','r5_date'])
    cols = ['month','symbol','date','r5_date','r5','r5_dec','r5_jan','rate','usd_rate','inc_carry']
    a = base.loc[base.month.str.endswith('-12'),cols].sort_values(['month','symbol']).reset_index(drop=True)
    a[['rate_pct','proxy','rate_reference','chart_estimate']] = pd.DataFrame(
        [allocate(r,rates,sora) for r in a.itertuples()])
    assert a.rate.count()==69 and a.rate_pct.count()==len(a)==82 and a.chart_estimate.sum()==1
    assert a.r5_dec.eq(0).all() and a.r5_jan.eq(a.r5).all()
    a['days'] = (a.r5_date-a.date).dt.days
    a['days_dec'] = (pd.to_datetime(a.month+'-31')-a.date).dt.days
    a['days_jan'] = a.days-a.days_dec

    def financing(days, rate):
        return (1+rate*days/36500)/(1+a.usd_rate*days/36500)

    a['total_pct'] = 100*((1+a.r5/100)*financing(a.days,a.rate_pct)-1)
    a['carry_pp'] = a.total_pct-a.r5
    # No post-entry December FX change. Financing can still accrue to 31 Dec
    # when the last market fixing is earlier. Split the gross factor exactly.
    a['funded_dec_pct'] = 100*(financing(a.days_dec,a.rate_pct)-1)
    a['funded_jan_pct'] = 100*((1+a.total_pct/100)/(1+a.funded_dec_pct/100)-1)
    a['total_ex_chart_pct'] = a.total_pct.where(~a.chart_estimate)
    np.testing.assert_allclose(a.total_pct[a.rate.notna()],a.inc_carry.dropna(),atol=1e-8)
    group = a.groupby('month')
    b = group.agg(n=('symbol','size'),bis=('rate','count'),chart=('chart_estimate','sum'),
                  spot_pct=('r5','mean'),funded_pct=('total_pct','mean'),dec_pct=('funded_dec_pct','mean'))
    b['jan_pct'] = 100*((1+b.funded_pct/100)/(1+b.dec_pct/100)-1)
    b['funded_ex_chart_pct'] = b.funded_pct.where(b.chart.eq(0))
    b['carry_pp'] = b.funded_pct-b.spot_pct
    b['net_decline_pct'] = -b.funded_pct-.05
    a.to_csv(TABLES/'2_funding_legs.csv',index=False,float_format='%.10g')
    b.to_csv(TABLES/'2_funding_years.csv',float_format='%.10g')
    print(a.proxy.value_counts())
    for data in [b,b[b.chart.eq(0)]]:
        for name in ['spot_pct','funded_pct']:
            r = data[name]
            print(name,len(r),int((r<0).sum()),r.mean(),r.median(),int((r<-.05).sum()))
    print('Largest absolute change from funding',b.carry_pp.abs().idxmax(),b.carry_pp.abs().max())


if __name__=='__main__':
    main()
