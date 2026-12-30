"""Shared public Seoul close and KTB observations for topics 1 and 11."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import pandas as pd
import requests

from sources import WORK, CODE, END

FILES = {
    'djadbwls08-gif_data_raw.json':
        'djadbwls08-gif/korea-won-dashboard/f41d7c253d80044c21b667f48ad00defd258ceb5/data/raw.json',
    'rates.csv':
        'dlrjsdndlsepdy/rate-dashboard/0cede46bda36f535a66b23d7ad8d74bb2de72970/data/rates.csv',
}


def build():
    sources = []
    dest = WORK / 'prior'
    dest.mkdir(exist_ok=True, parents=True)
    for name, key in FILES.items():
        path = dest / name
        url = 'https://raw.githubusercontent.com/' + key
        if not path.exists():
            r = requests.get(url, timeout=60, allow_redirects=False,
                             headers={'User-Agent': 'D10-public-research/1.0'})
            assert r.status_code == 200
            path.write_bytes(r.content)
        sources.append(dict(file=name,url=url,sha256=sha256(path.read_bytes()).hexdigest(),
                            fetched_utc=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat(timespec='seconds')))
    manifest = CODE / 'seoul_sources.csv'
    if manifest.exists():
        assert pd.read_csv(manifest).sha256.tolist()==[s['sha256'] for s in sources]
    else:
        pd.DataFrame(sources).to_csv(manifest,index=False)
    raw = json.loads((dest / 'djadbwls08-gif_data_raw.json').read_text())['usdkrw_d']
    assert raw['meta']['stat']=='731Y003' and raw['meta']['items']==['0000003']
    spot = pd.Series({pd.Timestamp(d):v for d,v in raw['obs']}, name='USDKRW').loc[:END]
    assert len(raw['obs']) == len(spot) and spot.notna().all()
    rates = pd.read_csv(dest/'rates.csv',parse_dates=['date'],index_col='date').loc[:END]
    ktb = rates.ktb2.dropna()
    assert spot.index.max()==ktb.index.max()==END
    assert spot.index.is_monotonic_increasing and ktb.index.is_monotonic_increasing and ktb.index.is_unique
    return spot, ktb


if __name__=='__main__':
    for s in build():
        print(s.name,len(s),s.index.min(),s.index.max(),s.iloc[-1])
