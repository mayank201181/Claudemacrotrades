"""MAS, Singapore government bond and basket sources. Pins from D10 and dated updates."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from hashlib import sha256
from io import BytesIO
import json
import requests
import pandas as pd

from common import D,END,blob

W=D/'.cache/t09'
W.mkdir(exist_ok=True,parents=True)
RAW='https://raw.githubusercontent.com/'
D10='b02281d02cef6b4d55212afa5a958dc34f024bd7'
MAIN='54f1e447c2694bceb622063b98f4bd6398a1f155'
SGD='fcfb5c36ce653da4cbdd83e356c57c29e943c406'


def sources():
    ref=pd.read_csv(BytesIO(blob(D10,'research/d10/code/t09_sources.csv')))
    for r in ref.itertuples():
        if r.file in ['sgs.csv','decisions.csv','schedule.json','mas_next.json','weightsb.xlsx']:
            yield r.file,r.url,r.sha256
    yield 'sgs_now.json',RAW+'jiawenlee297-sggg/Dashboard/'+SGD+'/data/sgd.json',None
    yield 'mps28.json',RAW+'ciaranbelcher10/economic-atlas/fb2889a8c95c9e084632886e3663e2e5a2f2a740/data-calendar-sg.json',None
    yield 'calendar.py',RAW+'ciaranbelcher10/economic-atlas/fb2889a8c95c9e084632886e3663e2e5a2f2a740/fetch_calendar_sg.py',None
    for k,pin in [('early','fabbe08d5016483299e0a68c4fdc52fb02474644'),
                  ('mid21','dbe8eb99b8a170611074cb10e727b6032a286546'),
                  ('mid16','bd447458cc4f01b1b165d1d47f6d24865461955e'),
                  ('mid12','1dae31046b4866d66c7f10c3e3b3a48a5bf4e683'),
                  ('mid10','0b46de309512b5bfc512b75341a43fbded4787af')]:
        yield k+'.json',RAW+'jiawenlee297-sggg/Dashboard/'+pin+'/data/sgd.json',None
    yield 'eer.zip','https://data.bis.org/static/bulk/WS_EER_csv_col.zip',None
    for day,clock in [(15,'14时01分'),(23,'14时56分')]:
        url=RAW+'bobkingdom/TrendRadar/b28079498cd689482d5a458846fd6752fb1b7586/output/'
        yield f'press{day}_{clock}.txt',url+f'2026年12月{day}日/txt/{clock}.txt',None


def fetch(item):
    key,url,pin=item
    dest=W/key
    stamp=W/(key+'.meta')
    if dest.exists() and stamp.exists():
        rec=json.loads(stamp.read_text())
        assert rec['sha256']==sha256(dest.read_bytes()).hexdigest() and rec['url']==url
        return rec
    raw=requests.get(url,headers={'User-Agent':'D15/1.0'},timeout=85,allow_redirects=False)
    if raw.status_code!=200:
        raise RuntimeError(f'HTTP {raw.status_code} for {url}')
    h=sha256(raw.content).hexdigest()
    if pin:assert h==pin,(url,h)
    dest.write_bytes(raw.content)
    out=dict(file=key,url=url,sha256=h,fetched_utc=datetime.now(timezone.utc).isoformat())
    stamp.write_text(json.dumps(out))
    return out


def run():
    with ThreadPoolExecutor(5) as pool:
        tasks={name:pool.submit(fetch,(name,url,pin)) for name,url,pin in sources()}
        receipts=[]
        for name,t in tasks.items():
            rec=t.result()
            assert rec['file']==name
            receipts.append(rec)
    for path in ['research/c47_inputs/events.csv','nextdays/history/SG_MAS.json']:
        receipts.append(dict(file=path,url='https://github.com/mayank201181/Claudemacrotrades/blob/'+MAIN+'/'+path,
                             sha256=sha256(blob(MAIN,path)).hexdigest(),fetched_utc=datetime.now(timezone.utc).isoformat()))
    for root,patterns in [('market',['ecb.csv.meta','OANDA_USDSGD_*parquet.meta','SGD=X_1h_2025.json.meta']),
                          ('common',['par-yield-curve-rates-*.csv.meta','dec21.html.meta','tff*.zip.meta'])]:
        for pat in patterns:
            for p in sorted((D/'.cache'/root).glob(pat)):
                meta=json.loads(p.read_text())
                meta['file']=meta.pop('name',meta.get('file'))
                meta['fetched_utc']=meta.pop('fetched',meta.pop('utc',meta.get('fetched_utc')))
                receipts.append(meta)
    out=D/'t09_sources.csv'
    frame=pd.DataFrame(receipts)
    assert frame.file.is_unique and frame.notna().all().all()
    if out.exists():
        original=pd.read_csv(out).set_index('file')
        for i,r in frame.iterrows():
            if r.file in original.index:
                prior=original.loc[r.file]
                assert (prior.url,prior.sha256)==(r.url,r.sha256), f'Version differs from 28 December vintage: {r.file}'
                frame.at[i,'fetched_utc']=prior.fetched_utc
    frame.to_csv(out,index=False)





def sgs():
    """D10 t09_inputs.sgs with the 28 Dec quote from the same dealer series."""
    import csv
    source={}
    with (W/'sgs.csv').open() as f:
        for row in csv.reader(f):
            header=[i for i,v in enumerate(row) if v.endswith(' 2-Year Bond Yield')]
            if header:
                col,=header
                continue
            if len(row)<4:continue
            if row[0]:year=row[0]
            if row[1]:month=row[1]
            if row[col]:
                source[f'{year}-{month}-{row[2]}']=float(row[col])
    h=pd.Series(source)
    h.index=pd.to_datetime(h.index,format='%Y-%b-%d')
    z=json.loads((W/'sgs_now.json').read_bytes())
    assert pd.Timestamp(z['generated'])<END.tz_localize('America/New_York')+pd.Timedelta(hours=17)
    t=pd.Series(dict(z['series']['SGS2Y']['data'])).rename(index=pd.Timestamp)
    same=t.index.intersection(h.index)
    assert len(same)>650 and h.loc[same].equals(t.loc[same]) and t.index[-1]==END
    print('SGS starts, ends and overlap',h.index[[0,-1]].tolist(),t.index[[0,-1]].tolist(),len(same))
    return t.combine_first(h).sort_index().rename('SGS2')


def broad():
    import csv,io
    from zipfile import ZipFile
    with ZipFile(W/'eer.zip') as z,z.open('WS_EER_csv_col.csv') as f:
        rows=csv.reader(io.TextIOWrapper(f,encoding='utf-8-sig'))
        dates=next(rows)
        for row in rows:
            if row[:7:2]==['D','N','B','SG']:
                return pd.Series({pd.Timestamp(d):float(v) for d,v in zip(dates,row) if len(d)==10 and d>='2009' and d<='2026-12-28'}).rename('BIS')
    raise RuntimeError('Missing BIS broad SGD')


if __name__=='__main__':run()
