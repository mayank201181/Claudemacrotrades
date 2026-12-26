"""Effective policy steps in Asian intervention jurisdictions.

C05 country mapping, daily frequency, BIS WS_CBPOL bulk archive. These
actions are follow-up labels. Never use an effective date as an announcement.
"""
from __future__ import annotations

import json
import numpy as np
import pandas as pd

from intraday_inputs import ARCHIVE, retrieve
from rules import LAST, ROOT, write_csv

URL = 'https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip'
COUNTRY = {'ID':'IDR','KR':'KRW','MY':'MYR','IN':'INR','CN':'CNH'}
SWITCH = {'ID':'2016-08-19','KR':'2008-03-07','CN':'2019-08-20'}


def inputs():
    file = retrieve('policy.zip', URL)
    # Only identifiers, observation dates and policy levels are read.
    x = pd.read_csv(file, usecols=[3,4,5,6], dtype=str)
    x.columns = [i.split(':')[0] for i in x.columns]
    x['code'] = x.REF_AREA.str.split(':').str[0]
    x = x.loc[x.FREQ.str.startswith('D:') & x.code.isin(COUNTRY)
              & x.TIME_PERIOD.between('2004-12-01',LAST)]
    out, support = [], []
    for k, sub in x.groupby('code'):
        p = pd.to_numeric(sub.set_index('TIME_PERIOD').OBS_VALUE, errors='coerce').dropna().sort_index()
        assert p.index.is_unique
        day = pd.to_datetime(p.index)
        delta = p.diff().mul(100).round(5)
        support.append(dict(entity=COUNTRY[k], first=max('2005-01-01', p.index[0]), last=p.index[-1],
                            observations=len(p), omitted_break=SWITCH.get(k,'')))
        for i in np.flatnonzero(delta.notna() & delta.ne(0)):
            date = p.index[i]
            if date < '2005-01-01' or date == SWITCH.get(k) or (day[i]-day[i-1]).days > 12:
                continue
            out.append(dict(date=date, time_utc='23:59', entity=COUNTRY[k], change_bp=delta.iloc[i],
                            source=URL, evidence='WS_CBPOL D.'+k+' effective date. UTC day-end bound.'))
    write_csv(pd.DataFrame(support), 'sources/asia_policy_coverage.csv')
    write_csv(pd.DataFrame([json.loads((ARCHIVE/'policy.zip.json').read_text())]),'sources/asia_policy_source.csv')
    write_csv(pd.DataFrame(out),'sources/asia_policy.csv')


if __name__ == '__main__':
    inputs()
