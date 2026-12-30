"""Reconcile extra archive fields on the already scored, unchanged PMI roster.

No months, timestamps or eligibility flags can change. This supplementary
audit writes separate results and uses exactly the original threshold of 50.
"""
from datetime import datetime, timezone
from hashlib import sha256
import re
import pandas as pd
import requests
from t01_inputs import OUT, CACHE

SNAPSHOTS = dict(zip(
    ['2020-07-31','2024-09-30','2025-04-30','2020-08-31','2020-09-30','2020-10-31','2020-11-30'],
    [
    "https://raw.githubusercontent.com/BedtimeNewsStudio/BedtimeNews-Transcripts/7e11047ea7fc66022348a99f57f7df912ceac2bd/snapshots/e6/e6c65507bd42.md",
    "https://raw.githubusercontent.com/BedtimeNewsStudio/BedtimeNews-Transcripts/7e11047ea7fc66022348a99f57f7df912ceac2bd/snapshots/16/169a9f7db44b.md",
    "https://raw.githubusercontent.com/BedtimeNewsStudio/BedtimeNews-Transcripts/7e11047ea7fc66022348a99f57f7df912ceac2bd/snapshots/ed/eddeb2d101c0.md",
    "https://raw.githubusercontent.com/txtcn/data/01779c64c4bc5e7aac827b0a24de0f37345c5276/mt.sohu.com/中新经纬/18505",
    "https://raw.githubusercontent.com/txtcn/data/01779c64c4bc5e7aac827b0a24de0f37345c5276/mt.sohu.com/经济日报/18535",
    "https://raw.githubusercontent.com/txtcn/data/01779c64c4bc5e7aac827b0a24de0f37345c5276/mt.sohu.com/中新经纬/18566",
    "https://raw.githubusercontent.com/txtcn/data/01779c64c4bc5e7aac827b0a24de0f37345c5276/mt.sohu.com/中新经纬/18596"
]
))
SEAL = '4f59205795bf62385f93e44e799cb5ac27b8a9a6f1e98ef5eb24a641dcc04d2a'


def reconcile():
    path = OUT/'t01_events.csv'
    assert sha256(path.read_bytes()).hexdigest() == SEAL
    events = pd.read_csv(path).set_index('period')
    sources, audit = [], []
    for date, url in SNAPSHOTS.items():
        filename = CACHE/('pmi_'+date+'.txt')
        if not filename.exists():
            r=requests.get(url, timeout=25)
            r.raise_for_status()
            filename.write_bytes(r.content)
        data = filename.read_bytes()
        s = data.decode()
        stamp=datetime.fromtimestamp(filename.stat().st_mtime,timezone.utc).isoformat(timespec='seconds')
        is_table = '/snapshots/' in url
        fields = {}
        if is_table:
            # NBS manufacturing tables 1 and 2 each print 13 monthly rows.
            assert '中国采购经理指数运行情况' in s and '新出口' in s
            rows = re.findall(r'(20\d\d)年(\d{1,2})月[\s|]+(\d\d\.\d)[\s|]+(\d\d\.\d)[\s|]+(\d\d\.\d)',s)
            assert len(rows)==52
            for a,b in zip(rows[:13],rows[13:26]):
                assert a[:2] == b[:2]
                month=f'{a[0]}-{int(a[1]):02}'
                assert events.at[month,'official_actual']==float(a[2])
                fields[month]={'new_orders':float(a[4]),'export_orders':float(b[2])}
            assert list(fields)==list(pd.period_range(end=date[:7],freq='M',periods=13).astype(str))
        else:
            # Daily press archive dated in days since 1970. Take the direct quote.
            assert pd.to_datetime(int(url.split('/')[-1]),unit='D').strftime('%Y-%m-%d') == date
            matches = re.findall(r'本月新出口订单指数(?:和进口指数)?为(\d\d\.\d)[%％]',s)
            assert len(matches)==1, (date,matches)
            fields[date[:7]]={'export_orders':float(matches[0])}
        sources.append(dict(release=date,kind='NBS tables' if is_table else 'press quoting NBS',
                            retrieved_utc=stamp,sha256=sha256(data).hexdigest(),url=url))
        for month,values in fields.items():
            for field,value in values.items():
                old=events.at[month,field]
                if pd.notna(old):
                    assert old==value,(month,field,old,value)
                else:
                    events.at[month,field]=value
                audit.append(dict(period=month,source_release=date,field=field,level=value,
                                  action='matched' if pd.notna(old) else 'filled',
                                  eligible=events.at[month,'eligibility']=='pair'))
    pd.DataFrame(sources).to_csv(OUT/'t01_component_sources.csv',index=False)
    pd.DataFrame(audit).to_csv(OUT/'t01_component_audit.csv',index=False)
    assert sha256(path.read_bytes()).hexdigest() == SEAL
    rows=[]
    p=events.loc[events.eligibility=='pair'].copy()
    p['same']=p.official_surprise*p.private_surprise>0
    p['beat']=p.private_surprise>0
    assert (p.same.sum(),len(p),p.beat.sum())==(69,136,70)
    for col in ['new_orders','export_orders']:
        covered=p[p[col].notna()]
        for key,group in [('above 50',p[p[col]>50]),('at 50',p[p[col]==50]),
                          ('below 50',p[p[col]<50]),('covered',covered),('missing',p[p[col].isna()])]:
            n=len(group)
            hits=int(group.same.sum())
            beats=int(group.beat.sum())
            rows.append(dict(component=col,level=key,n=n,same=hits,always_beat=beats,
                             always_miss=n-beats,modal_hits=max(beats,n-beats),
                             covered_same=covered.same.sum(),covered_n=len(covered),
                             all_same=p.same.sum(),all_n=len(p),
                             thin_dates=' '.join(group.index) if n<=10 else ''))
    df=pd.DataFrame(rows)
    df.to_csv(OUT/'t01_component_hits.csv',index=False)
    print(df[['component','level','n','same','always_beat','modal_hits']].to_string(index=False))


if __name__=='__main__':
    reconcile()
