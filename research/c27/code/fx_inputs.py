"""Unscored close panels. FX columns are USD per unit of the indicated currency."""
import json
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd

from fx_acquire import RAW, INPUTS, NY, PAIRS, END


def calendar():
    dates = pd.bdate_range('2004-06-01',END)
    closed = pd.to_datetime(['2016-12-26','2017-01-02','2022-12-26'])
    return dates[~dates.strftime('%m-%d').isin(['12-25','01-01'])].difference(closed)


def oanda(p):
    paths = sorted(RAW.glob(f'OANDA_{p}_*.parquet'))
    assert len(paths)==3
    f = pd.concat([pd.read_parquet(file) for file in paths],ignore_index=True)
    time = pd.to_datetime(f.time,unit='s',utc=True).dt.tz_convert(NY)
    assert (time.dt.hour.eq(17) & time.dt.minute.eq(0)).all()
    f.index = time.dt.tz_localize(None).dt.normalize()+pd.Timedelta(days=1)  # start stamp
    assert f.index.is_unique and f.index.is_monotonic_increasing and f.close.gt(0).all()
    ok = (f.volume.gt(0) & f.low.gt(0) & f.high.gt(f.low) &
          f.high.ge(f[['open','close']].max(axis=1)) & f.low.le(f[['open','close']].min(axis=1)))
    f.loc[~ok,['low','high']] = np.nan
    return f.loc[:'2026-11-30',['close','high','low']]


def yahoo(name, s, zone=NY):
    obj, = json.loads((RAW/(name+'.json')).read_bytes())['chart']['result']
    assert obj['meta']['symbol'] in (s, s.removeprefix('USD'))
    time = pd.to_datetime(obj['timestamp'],unit='s',utc=True).tz_convert(zone).tz_localize(None)
    result = pd.Series(obj['indicators']['quote'][0]['close'], index=time,dtype=float).dropna()
    return result.loc[result.index < END+pd.Timedelta(hours=17)]


def ny():
    parts,cut = {},[]
    for p in PAIRS:
        h = yahoo(p+'_hour',p+'=X')
        h = h[(h.index.hour==16)&(h.index.minute==0)]
        h.index = h.index.normalize()
        m = yahoo(p+'_minute',p+'=X')
        m = m[(m.index.normalize()==END) & (m.index.hour==16)]
        if not m.empty:
            h.at[END] = m.iloc[-1]
        cut.append(dict(pair=p,date=END.date(),last_ny_bar_start=m.index[-1] if len(m) else '16:00 hourly',
                        value=h.at[END]))
        x = pd.concat([oanda(p).close,h.loc['2026-12':]]).reindex(calendar())
        parts[p[:3] if p.endswith('USD') else p[3:]] = x if p.endswith('USD') else 1/x
    pd.DataFrame(cut).to_csv(INPUTS/'fx_latest.csv',index=False)
    f = pd.DataFrame(parts)
    return f.join(oanda('EURAUD').add_prefix('direct_'))


def rba():
    raw = []
    for file in sorted(RAW.glob('*.xls')):
        d = pd.read_excel(file,'Data',header=None)
        assert d.iloc[10,0]=='Series ID'
        panel = d.iloc[11:,1:].copy()
        panel.index = pd.to_datetime(d.iloc[11:,0])
        panel.columns = [str(x).removeprefix('A$1=') for x in d.iloc[1,1:]]
        raw.append(panel.reindex(columns='USD DEM EUR NZD CHF GBP JPY CAD SEK'.split()))
    d = pd.concat(raw).apply(pd.to_numeric,errors='coerce').loc[:END]
    assert d.index.is_unique and d.index.is_monotonic_increasing
    notes = pd.read_excel(RAW/'1995-1998.xls','Notes',header=None)
    factor = float(notes.loc[notes[0]=='Deutsche Mark',3].item())
    assert factor==1.95583
    d.loc[:'1998','EUR'] = d.loc[:'1998','DEM']/factor
    out = pd.DataFrame({'AUD':d.USD})
    for c in 'EUR NZD CHF GBP JPY CAD SEK'.split():
        out[c] = d.USD/d[c]
    return out.dropna(subset=['EUR','AUD'])


def h10():
    with ZipFile(RAW/'h10.zip') as z:
        text = z.read('H10_data.xml').decode()
    out = {}
    for name,code in zip(PAIRS,'EU UK AL NZ JA SZ CA SD NO'.split()):
        usbase = name.startswith('USD')
        key = 'RXI'+('' if usbase else '$US')+'_N.B.'+code
        section = text.split('SERIES_NAME="'+key+'"',1)[1].split('</kf:Series>',1)[0]
        obs = re.findall('OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"',section)
        x = pd.Series({pd.Timestamp(d):float(v) for v,d in obs}).sort_index().loc['1984':END]
        out[name[3:] if usbase else name[:3]] = 1/x if usbase else x
    return pd.DataFrame(out).sort_index()


def save(frame,name):
    frame.to_csv(INPUTS/(name+'.csv.gz'),float_format='%.15g',index=False,
                 compression={'method':'gzip','mtime':0,'compresslevel':6})


def partners():
    data = {}
    for name, symbol in [('SPX','^GSPC'),('Gold','GC=F'),('Copper','HG=F'),
                         ('China','000001.SS'),('FXI','FXI')]:
        x = yahoo(name,symbol,'Asia/Shanghai' if name=='China' else NY)
        x.index = x.index.normalize()
        x = x[x.index.weekday<5]
        data[name] = x[~x.index.duplicated(keep='last')]
    df = pd.read_csv(RAW/'policy.zip',usecols=[3,4,5,6],low_memory=False)
    df.columns = ['frequency','area','date','rate']
    for cc in ['AU','DE','XM']:
        s = df.loc[df.frequency.eq('D: Daily') & df.area.str.startswith(cc+':')].copy()
        s.index = pd.to_datetime(s.date)
        data[cc] = s.rate.sort_index().loc['1983':END]
    return pd.DataFrame(data).sort_index().rename_axis('date').reset_index()


def build():
    frames = []
    for label, f in [('RBA',rba()),('NY17',ny()),('H10',h10())]:
        assert f.index.is_unique and f.index.is_monotonic_increasing
        f = f.assign(USD=1.,EURAUD=f.EUR/f.AUD,clock=label)
        assert ((f.drop(columns='clock').isna()) | (f.drop(columns='clock')>0)).all().all()
        frames.append(f.rename_axis('date').reset_index())
        print(label,f.index.min(),f.index.max(),f.count().to_dict())
    save(pd.concat(frames,ignore_index=True),'fx_daily')
    save(partners(),'fx_controls')


if __name__=='__main__':
    build()
