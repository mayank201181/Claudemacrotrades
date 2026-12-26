"""Targeted C05 boundary confirmations and new #543 stress cases. Run from the checkout under review."""
import ast
import gzip
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import pandas as pd
import numpy as np
sys.path.insert(0, str(Path.cwd()))
from technicals import feeds, h4
from scripts.trendlabels import trendlabels as tl, trend_stats

SEED=20261216
day=pd.to_datetime(str(SEED),utc=True)
out={}
with TemporaryDirectory() as directory:
    root=Path(directory)
    sym='EURUSD'
    raw=root/'raw'/'yahoo_hour'/sym/'test.json.gz'
    raw.parent.mkdir(parents=True)
    stamps=[int(day.timestamp())+j*3600 for j in (0,1)]
    doc={'meta':dict(symbol=feeds.yahoo_ticker(sym),exchangeTimezoneName='UTC'),
         'timestamp':stamps,'indicators':{'quote':[{k:[1,2] for k in feeds.OHLC}]}}
    raw.write_bytes(gzip.compress(json.dumps({'chart':{'result':[doc]}}).encode()))
    raw.with_suffix('').with_suffix('.fetched').write_text(str(stamps[1]+900))
    bars,_=feeds.yahoo_frame(sym,root,True)
    out['cached_hour']=dict(offered=len(stamps),accepted=len(bars),prior_only=bars.index[-1]==day)
exc=ValueError('provider_detail_fixture')
with patch.object(tl,'ASSETS',tl.ASSETS[:1]), patch.object(tl,'fetch',side_effect=exc):
    public=tl.public_view(tl.build(day.to_pydatetime()))
out['provider_text_absent']=str(exc) not in json.dumps(public)
with patch.object(h4,'hourly',side_effect=exc):
    output=h4.build(now=day,assets=[{'id':'EURUSD'}])
out['h4_provider_text_absent']=str(exc) not in json.dumps(output)
src=Path('technicals/data.py').read_text()
out['rejected_feed_diagnostics']=sum(term in src for term in ['daily chart rejected','hourly chart rejected','Dukascopy chart rejected'])
out['costs_unused_numpy_absent']=not any(a.name=='numpy' for node in ast.walk(ast.parse(Path('technicals/costs.py').read_text())) if isinstance(node,ast.Import) for a in node.names)
xs=np.random.default_rng(SEED).normal(size=180).cumsum()
rows=[(day-pd.Timedelta(days=len(xs)-i),c,None,None) for i,c in enumerate(xs)]
hist=tl.compute({'cls':'fx'},rows)[0]
ers=sorted(x['er60'] for x in hist if x['er60'] is not None)
out['upper_middle']=bool(hist[-1]['er_med']==ers[len(ers)//2] and ers[len(ers)//2]!=ers[len(ers)//2-1])
def make(i,p,**values):
    return {'date':(day+pd.Timedelta(days=i)).date(),'primary':p,'short':1,'level':2,'ma5':2,'ma20':1,'ma35':1,'spread_atr':1,**values}
fixture=[make(0,-1),make(1,0)]
out['flat_marked_aligned']=(trend_stats.stats(fixture,'bp') or {}).get('kind')=='aligned'
out['flat_counted_as_flip']=trend_stats.stats(fixture+[make(2,-1)],'bp')['flipped']
out['native_bp_zero_base_available']=bool(trend_stats.stats([make(0,1,ma35=0)],'bp'))
out['yield_zero_base_available']=bool(trend_stats.stats([make(0,-1,ma20=0)],'rates'))
print(json.dumps(out,indent=2))
