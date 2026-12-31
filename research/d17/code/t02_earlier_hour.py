"""Post-registration exact-hour coverage checks on two additional cash tapes."""
import json
from pathlib import Path
from zipfile import ZipFile
import exchange_calendars as xc
import numpy as np
import pandas as pd

from common import AUDIT, CACHE, D, END, daily, fetch, yahoo

C = D/'cases'
SPX = 'https://codeload.github.com/Alexduanran/spx-0dte-archive/zip/fc6aae1df4be1c6e58af05be1f9dbd86c9b13746'


def end_times(cal, zone, dates):
    v = xc.get_calendar(cal, start='2024-01-01',end=END)
    times = v.schedule['close'].reindex(dates).dt.tz_convert(zone).dt.tz_localize(None)
    assert times.notna().all()
    return times


def finish(name, bars, last, hour):
    assert bars.index.equals(hour.index) and hour.between(bars.low,bars.high).all()
    d = bars.close/bars.open - 1
    h = bars.close/hour - 1
    assert h.notna().all() and d.notna().all()
    ref = pd.read_csv(C/'t02_last_hour.csv',parse_dates=['signal']).set_index('signal')
    ref = ref[ref.market==name].hour_bp
    out = pd.DataFrame(dict(market=name,from_local=(last-pd.Timedelta(hours=1)).dt.strftime('%H:%M'),
        to_local=last.dt.strftime('%H:%M'),day_bp=d*1e4,hour_bp=h*1e4,
        overlap_abs_bp=(h*1e4-ref.reindex(h.index)).abs(),
        hour_side=np.sign(d).where(d*h>0,0)))
    if name=='SPX':
        assert len(out)==156 and out.overlap_abs_bp.count()==59 and out.overlap_abs_bp.max()<.001
    else:
        assert len(out)==204
    return out.rename_axis('signal').reset_index()


def spx():
    x = daily('^GSPC').loc['2026-05-19':]
    ends = end_times('XNYS','America/New_York',x.index)
    starts = ends-pd.Timedelta(hours=1)
    hour = {}
    with ZipFile(fetch('spx_5m_hist.zip',SPX)) as z:
        for f in z.namelist():
            if '/spx-5m/' not in f or not f.endswith('.csv'):
                continue
            day = pd.Timestamp(Path(f).stem)
            if day not in x.index:
                continue
            a = pd.read_csv(z.open(f),index_col=0)
            assert a.index.is_unique
            hour[day] = a.at[starts.at[day].strftime('%H:%M'),'open']
    return finish('SPX',x,ends,pd.Series(hour).reindex(x.index))


def tokyo():
    x = daily('^N225').loc['2024-01-05':'2024-11-01']
    ends = end_times('XTKS','Asia/Tokyo',x.index)
    assert ends.dt.hour.eq(15).all() and ends.dt.minute.eq(0).all()
    intraday = yahoo('^N225',True).tz_convert('Asia/Tokyo').tz_localize(None)
    assert not intraday.index.duplicated().any()
    stamp = intraday.close.reindex(ends).to_numpy()
    np.testing.assert_allclose(stamp,x.close,rtol=1e-7)
    hour = intraday.open.reindex(ends-pd.Timedelta(hours=1)).set_axis(x.index)
    return finish('NKY',x,ends,hour)


def save():
    rows = pd.concat([spx(),tokyo()],ignore_index=True)
    rows.to_csv(C/'t02_earlier_hour.csv',index=False,float_format='%.7f')
    receipts = []
    for name,source in [('SPX','spx_5m_hist.zip'),('NKY','Y_^N225_1h.json')]:
        meta = json.loads((CACHE/(source+'.meta')).read_text())
        data = rows[rows.market==name].set_index('signal')
        meta.update(market=name,first=data.index[0],last=data.index[-1],n=len(data))
        for day in AUDIT:
            meta[str(day.date())] = ('outside this check' if day>data.index[-1] else
                                   'observed' if day in data.index else 'closed')
        receipts.append(meta)
    pd.DataFrame(receipts).to_csv(C/'t02_earlier_hour_sources.csv',index=False)
    print('Supplemental cash hours', rows.groupby('market').size().to_dict())


if __name__=='__main__':
    save()
