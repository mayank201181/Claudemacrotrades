"""Delivery/clock verification only. No changes to frozen eligibility, gate or inference.

Run AFTER gold.py. The archive's PRICE_CONTRACT is the contract it holds, not
necessarily the historic COMEX lead. The filing effective 26 February 2010
specifies the 13:29–13:30 Eastern gold VWAP and Feb/Apr/Jun/Aug/Dec cycle.
https://www.cftc.gov/sites/default/files/stellent/groups/public/@rulesandproducts/documents/ifdocs/rul022210comex001.pdf
The 23 October 2017 filing retains the same five months and refers to First
Position Day. Notice/position cutovers at month end are deliberately unassigned.
https://www.cftc.gov/filings/orgrules/rule092617comexdcm001.pdf
COMEX 25-467 adds October effective 12 January 2026.
https://www.cftc.gov/filings/orgrules/rules12102534239.pdf

Take the next listed base month strictly after the event month. Only check
C0 to C2 wholly inside one month, before the last five scheduled sessions.
Dates before the 2010 filing are a labelled backcast. An archive terminal
mark is not proof of an official print. Its 23:00 label is notional.
https://github.com/robcarver17/pysystemtrade/blob/a62269d27707806ba61f516791b71a9cd14cf268/syscore/dateutils.py#L601-L631
https://github.com/robcarver17/pysystemtrade/blob/a62269d27707806ba61f516791b71a9cd14cf268/docs/data.md#L702-L711
"""
import numpy as np
import pandas as pd
import pandas_market_calendars as mc

from gold import CACHE, COST, CUTOFF, OUT, START, relative, save, yahoo


def lead(date):
    cycle = (2,4,6,8,10,12) if date >= pd.Timestamp('2026-01-12') else (2,4,6,8,12)
    month = next((m for m in cycle if m>date.month), 2)
    year = date.year + int(month <= date.month)
    return year*10000 + month*100


def get_leg(row, cid):
    for field in ('PRICE','CARRY','FORWARD'):
        if row[field+'_CONTRACT'] == cid and row[field]>0:
            return row[field]
    return np.nan


def audit():
    cal = mc.get_calendar('CMEGlobex_PreciousMetals').schedule(START,'2026-12-31').index
    month_end = set(cal.to_series().groupby(cal.to_period('M')).tail(5))
    raw = pd.read_csv(CACHE/'GOLD.csv', parse_dates=['DATETIME'], low_memory=False)
    raw = raw.sort_values('DATETIME').set_index('DATETIME').loc[START:CUTOFF]
    end = raw.groupby(raw.index.normalize()).tail(1).copy()
    end['time_label'] = end.index.strftime('%H:%M:%S')
    end.index = end.index.normalize()
    dates = end.index
    for col in end.columns.drop('time_label'):
        end[col] = pd.to_numeric(end[col],errors='coerce')
    dated = {20261200:yahoo('GCZ26.CMX'), 20270200:yahoo('GCG27.CMX')}
    results = []
    for sample in ('earlier_payrolls','payrolls'):
        records = pd.read_csv(OUT/(sample+'.csv'),index_col='date',parse_dates=['date'])
        for d,r in records.iterrows():
            ref = lead(d)
            result = dict(date=d, sample=sample, group=r.group,
                          basis='backcast' if d<pd.Timestamp('2010-02-26') else 'filed cycle',
                          cycle_delivery=ref, archive_delivery=r.gc_entry_contract, status='unavailable')
            results.append(result)
            if d not in cal:
                result['status'] = 'no metal session'
                continue
            days = cal[cal.get_loc(d):cal.get_loc(d)+3]
            if len(days)!=3 or days[-1]>CUTOFF or days[-1].month!=d.month or any(x in month_end for x in days):
                result['status'] = 'cutover or incomplete'
                continue
            result.update(c1_date=days[1],c2_date=days[2])
            if d <= dates[-1]:
                q = end.reindex(days)
                quotes = np.array([get_leg(bar,ref) for _,bar in q.iterrows()])
                result.update(source='pysystemtrade', all_daily_labels=q.time_label.eq('23:00:00').all())
            elif ref in dated:
                q = dated[ref].reindex(days)
                quotes = q.close.where(q.volume.gt(0)).to_numpy()
                result.update(source='Yahoo dated daily')
            else:
                continue
            if not np.isfinite(quotes).all() or min(quotes)<=0:
                continue
            one,two = relative(quotes[1:], quotes[0])
            if pd.notna(r.gc_c2) and r.gc_entry_contract == ref:
                assert np.isclose(r.gc_c2,two,rtol=0,atol=1e-5)
            result.update(status='same delivery',c1_bp=one,c2_bp=two,roll_bp=0,
                          adverse_close_net_bp=min(one,two,0)-COST,
                          favourable_close_net_bp=max(one,two,0)-COST)
    save(pd.DataFrame(results),'delivery_audit')


if __name__=='__main__':
    audit()
