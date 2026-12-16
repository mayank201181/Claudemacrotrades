"""Use Yahoo public intraday history in memory only. Compare published aggregates to two independent NY grid cuts."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(Path.cwd())]
from snapshot import get

NY = ZoneInfo('America/New_York')
H4 = get('technicals-h4', 'h4.json')
IDX = get('technicals','indicators.json')
UTC = timezone.utc
CUTOFF = datetime.fromisoformat(H4['generated_utc'])
NOW = lambda: datetime.now(UTC).isoformat(timespec='seconds')
HOUR = timedelta(hours=1)

def independent(tape, fx):
    # Label by the wall clock on which the candle ends, excluding the closed FX interval.
    grouped = {}
    metrics = dict(off_grid_hours=0, weekend_hours=0, closed_bars=0)
    for t,o,h,l,c in tape.itertuples():
        start = t.to_pydatetime().astimezone(NY)
        close = start.astimezone(UTC)+HOUR
        if close>CUTOFF: continue
        if fx and (start.minute or start.second):
            metrics['off_grid_hours'] += 1
            continue
        if fx and (start+7*HOUR).weekday()>=5:
            metrics['weekend_hours'] += 1
            continue
        end = close.astimezone(NY)
        # First 01, 05, 09, 13, 17 or 21 NY at/after this hour's end.
        grid = end.replace(minute=0,second=0,microsecond=0)
        while grid<end or grid.hour%4!=1:
            grid+=HOUR
        stamp=grid.astimezone(UTC)
        if stamp>CUTOFF: continue
        if stamp not in grouped: grouped[stamp] = [o,h,l,c]
        row = grouped[stamp]
        row[1:] = max(row[1],h),min(row[2],l),c
    out=pd.DataFrame.from_dict(grouped, orient='index', columns=list(tape.columns)).sort_index()
    metrics.update(closed_bars=len(out), last=out.index[-1].isoformat())
    return out, metrics

def compare(symbol,record):
    from technicals import h4
    source=H4['assets'][symbol]
    sym=source['source'].split()[1]
    url=f'https://query1.finance.yahoo.com/v8/finance/chart/{quote(sym)}?interval=60m&range=730d&includePrePost=false'
    record.update(url=url, captured=NOW())
    with urlopen(Request(url,headers={'User-Agent':'MacroDesk/C06 public data audit'}),timeout=45) as resp:
        doc = json.load(resp)['chart']['result'][0]
    record['received_symbol']=doc['meta']['symbol']
    if doc['meta']['symbol']!=sym: raise ValueError('instrument mismatch')
    tape = pd.DataFrame({k:doc['indicators']['quote'][0][k] for k in ['open','high','low','close']},
                        index=pd.to_datetime(doc['timestamp'],unit='s',utc=True)).dropna()
    tape=tape[tape.close!=0]
    fx = sym.endswith('=X')
    grid, metrics=independent(tape,fx)
    klass='fx' if fx else 'equities'
    prior=h4.four_hour(tape,pd.Timestamp(CUTOFF))
    ny=prior.index.tz_convert(NY)
    def recent_trend(x):
        c = x.close
        diff = c.rolling(5).mean()-c.rolling(35).mean()
        atr = pd.concat([x.high-x.low,(x.high-c.shift()).abs(),(x.low-c.shift()).abs()],axis=1).max(axis=1).rolling(20).mean()
        band = (.5 if fx else .25)*atr
        state = diff.gt(0).astype(int)*2-1
        state = state.where(diff.abs().gt(band)).ffill()
        p = c.tail(20).mean()-c.tail(100).mean()
        return {'p':int(p>0)-int(p<0),'s':int(state.iloc[-1]),'s_bars':int(state.iloc[::-1].eq(state.iloc[-1]).cumprod().sum()),
                'spread_atr':round(float((diff/atr).iloc[-1]),2)}
    out = recent_trend(grid)
    pub = source.get('trend') or {}
    diff = [k for k,v in out.items() if pub.get(k)!=v]
    record.update(metrics, published_end=source['last_bar_end_utc'],published_count=source['bars'],
                  grid_off_label=int(sum(ny.hour%4!=1)),
                  live_trade=datetime.fromtimestamp(doc['meta']['regularMarketTime'],UTC).isoformat(),
                  independent_tl1_diff=diff, n_tl1_fields=len(out))
    # Feed the *same* response through the checkout. No second upstream request.
    from unittest.mock import patch
    asset=next(a for a in IDX['assets'] if a['id']==symbol)
    with patch.object(h4,'get_json',return_value={'chart':{'result':[doc]}}):
        same = h4.one(asset,pd.Timestamp(CUTOFF))
    record.update(checkout_count=same['bars'], checkout_end=same['last_bar_end_utc'],
                  checkout_tl1_diff=[k for k,v in out.items() if same['trend'].get(k)!=v],
                  checkout_vs_published_confluence_diff=[k for k,v in source['confluence'].items() if same['confluence'][k]!=v])
    # Four study states with no ATR scales, independent of the production cross logic.
    c = grid.close
    expected = {
        'sma535': c.tail(5).mean()-c.tail(35).mean(),
        'sma50200': c.tail(50).mean()-c.tail(200).mean(),
        'stretch200': c.iat[-1]-c.tail(200).mean(),
        'momentum12': c.iat[-1]-c.iat[-1513] if len(c)>1512 else None}
    record.update(study_vote_diff=[k for k,v in expected.items() if v is not None and
                  k not in source['bull_studies' if v>0 else 'bear_studies']],study_states=sum(v is not None for v in expected.values()))

if __name__ == '__main__':
    report = dict(cutoff=H4['generated_utc'])
    for symbol in ('EURUSD','USDJPY','N225','SET','SPX'):
        record = report[symbol] = {}
        try:
            compare(symbol,record)
        except HTTPError as e:
            record.update(status=e.code,reason='source_blocked' if e.code in (401,403,429,451) else 'http_error')
            if record['reason']=='source_blocked': break
        except (OSError, LookupError, ValueError, StopIteration) as e:
            record.update(reason=type(e).__name__)
    print(json.dumps(report,indent=2))
