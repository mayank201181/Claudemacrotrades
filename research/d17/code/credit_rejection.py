"""Reject a seemingly continuous pre-1997 debt proxy. Never enters the study."""
import json
import re
import pandas as pd
from common import CACHE, D, fetch

BASE = 'https://raw.githubusercontent.com/danieldf/bubble-detector/07eba01f5d13d16a93ddfc6a4ae626a4b2a545e9/'
p = fetch('nyse_arc.txt', BASE+'bubble_detector/data/etl_finra.py')
q = fetch('nyse_arc.parquet', BASE+'data/provenance/finra_margin_debt.parquet')
src = p.read_text()
assert '.interpolate(method="linear")' in src
anchors = re.findall(r'"(19\d\d-\d\d-01)"', src.split('NYSE_HISTORICAL_ANCHORS = [')[1].split(']')[0])
assert len(anchors)==12
series = pd.read_parquet(q)
series.index = pd.to_datetime(series.Date).dt.to_period('M') - 1  # The archive adds 21 days.
assert len(series.loc[:'1996-12'])==456
z = pd.read_csv(D/'cases/t03_legacy.csv').drop_duplicates('month').query("month < '1997-01'").set_index('month')
z.index = pd.PeriodIndex(z.index, freq='M')
proxy = 1000*series.FINRA_Margin_Debt.reindex(z.index)
a = z[['broker_credit_usd_mn']].copy()
a['abs_gap_pct'] = (proxy/a.broker_credit_usd_mn-1).abs()*100
a['same_nearest_million'] = proxy.round(0).eq(a.broker_credit_usd_mn)
assert len(a)==12 and not a.same_nearest_million.any()
a['decision'] = 'exclude interpolation'
a.to_csv(D/'cases/credit_interpolation_check.csv', float_format='%.6f')
pd.DataFrame([json.loads((CACHE/(f.name+'.meta')).read_text()) for f in (p,q)]).to_csv(
    D/'cases/credit_interpolation_sources.csv',index=False)
