"""Cross-check the fixed list of WTI gaps against explicitly named contracts.

No change to the sample or grading. Compare opening prices to a second archive
with a contract name and time, and normalize the original minute path by the
high-low range in that same delivery for the previous 20 OHLC sessions. Use
the 15-minute session bars for dates they cover. Earlier data are reconstructed
from UTC days (a different boundary), never mixed in a single denominator.
"""
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

from wti_sources import BASE, HERE

# Public, preprocessed Parquet tables stored in Git LFS. Check the exact object
# fingerprints from the pointers at the pinned revision before parsing.
REPO = 'gwino/futures-project-group3'
REV = '332f0fe4f9efe3c07d0e8d1a0757b0f1efcfc91d'
PUBLIC = f'https://github.com/{REPO}/blob/{REV}/data/processed/cl_'
OBJECTS = {
    'daily_contracts': ('fa7557270bdc23cfc6015d69d5c8f5e1a738dce62f581bbe97e4e5c6ca4e557e', 1444359),
    'minute_front_contracts': ('c124ee2ed5ea14fd6fc9bc3e6d4c122e4ead90528efc28bb5949b8ad9ed2d95d', 69855312),
    'intraday_15m_contracts': ('77acf6792fd1d49f067944cfb98a0b6193d3b13bb80b9b5b843a1a903bcefe77', 5260440),
}
NY = 'America/New_York'


def parquet(name, columns):
    target = BASE / (name+'.pq')
    oid, size = OBJECTS[name]
    if not target.exists():
        request = Request(f'https://github.com/{REPO}.git/info/lfs/objects/batch',
                          data=json.dumps(dict(operation='download', transfers=['basic'],
                                               objects=[dict(oid=oid, size=size)])).encode(),
                          headers={'User-Agent':'git-lfs', 'Accept':'application/vnd.git-lfs+json',
                                   'Content-Type':'application/vnd.git-lfs+json'})
        with urlopen(request, timeout=35) as r:
            obj = json.load(r)['objects'][0]
        url = obj['actions']['download']['href']
        parsed = urlsplit(url)
        if obj['oid'] != oid or parsed.scheme != 'https' or parsed.hostname != 'github-cloud.githubusercontent.com':
            raise ValueError('Unexpected GitHub LFS download target')
        with urlopen(url, timeout=120) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() != oid:
            raise ValueError('Changed LFS object')
        target.write_bytes(data)
    if target.stat().st_size != size or hashlib.sha256(target.read_bytes()).hexdigest() != oid:
        raise ValueError('Invalid cache '+name)
    return pd.read_parquet(target, columns=columns)


def range_history(frame):
    groups = frame.groupby(['trade_date', 'contract_id'])
    days = groups.agg(hi=('high', 'max'), lo=('low', 'min'), sound=('ohlc_ok','all'),
                      degraded=('degraded_date','any'))
    usable = days.sound & ~days.degraded & (days.hi > days.lo)
    return (days.hi - days.lo).where(usable).unstack().sort_index()


def main():
    src = pd.read_csv(HERE / 'wti_named.csv', parse_dates=['friday','monday','tuesday'])
    keys = ['trade_date','contract_id','volume','ohlc_ok','degraded_date','high','low']
    daily = parquet('daily_contracts',keys)
    bars = parquet('intraday_15m_contracts',keys+['timestamp','open','instrument_id'])
    bars['timestamp'] = bars.timestamp.dt.tz_convert(NY)
    minute = parquet('minute_front_contracts',keys + ['timestamp','open','instrument_id'])
    minute['timestamp'] = minute.timestamp.dt.tz_convert(NY)
    minute = minute[(minute.volume > 0) & minute.ohlc_ok]
    fixed = [('NY sessions (15 min)',range_history(bars[bars.volume > 0])),
             ('folded UTC days',range_history(daily[daily.volume > 0]))]
    rows = []
    for r in src[src.qualifies].itertuples():
        start = (r.monday - pd.Timedelta(days=1)).tz_localize(NY) + pd.Timedelta(hours=18)
        # A change to local DST during that Sunday can make elapsed hours differ.
        start = start.replace(hour=18)
        ix = (minute.contract_id == r.contract) & minute.timestamp.between(
            start, start+pd.Timedelta(minutes=59))
        obs = minute.loc[ix].sort_values('timestamp')
        row = dict(monday=r.monday, report=r.report, contract=r.contract, opening_usd=r.opening_usd,
                   daily_named_id=False, minute_at_ny='', minute_usd=np.nan, same_minute_price='',
                   named_15min_open_usd=np.nan, range20_basis='unavailable', adr20_named_usd=np.nan,
                   adverse_named_adr=np.nan, favourable_named_adr=np.nan)
        day = daily[(daily.trade_date == r.monday) & (daily.contract_id == r.contract)]
        row['daily_named_id'] = bool(len(day)==1)
        if len(obs):
            first = obs.iloc[0]
            assert first.instrument_id == r.instrument_id
            row.update(minute_at_ny=first.timestamp.isoformat(), minute_usd=first.open,
                       same_minute_price=bool(first.timestamp==pd.Timestamp(r.first_utc) and
                                              abs(first.open-r.opening_usd)<1e-7))
        opening = bars[(bars.contract_id==r.contract) & (bars.timestamp==start+pd.Timedelta(minutes=15))]
        if len(opening):
            assert len(opening)==1 and opening.instrument_id.iloc[0]==r.instrument_id
            row['named_15min_open_usd']=opening.open.iloc[0]
        for definition, ranges in fixed:
            if r.contract not in ranges or r.friday not in ranges.index:
                continue
            prior = ranges.loc[:r.friday,r.contract].tail(20)
            if len(prior)==20 and prior.notna().all():
                scale = prior.mean()
                row.update(range20_basis=definition, adr20_named_usd=scale,
                           adverse_named_adr=r.adverse_usd/scale, favourable_named_adr=r.favourable_usd/scale)
                break
        rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(HERE/'wti_crosscheck.csv',index=False,float_format='%.8f')
    for label, sample in [('reports',out[out.report]),('all',out)]:
        print(label,len(sample),'days',sample.daily_named_id.sum(),'minutes',sample.minute_usd.count(),
              'confirmed',sample.same_minute_price.eq(True).sum(),
              'quarter-hours',sample.named_15min_open_usd.count(),
              'range',sample.range20_basis.value_counts().to_dict())
    print(out[out.report].to_string(index=False))


if __name__ == '__main__':
    main()
