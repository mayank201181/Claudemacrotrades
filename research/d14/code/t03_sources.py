"""Optional replay of the farm headline screen and verification of the frozen citations.

No market data, auto-classification or event-list writes. See 03_events.csv for
the manually adjudicated ledger, including the cited date overrides.
"""
import hashlib
import io
import json
import re
import tarfile
import zipfile

import pandas as pd
import pyarrow.parquet as pq
from common import ROOT, CUT, get

TABLES = ROOT/'tables'
SOURCES = pd.read_csv(TABLES/'03_sources.csv').set_index('key')
EVIDENCE = pd.read_csv(TABLES/'03_evidence.csv',dtype=str)
WHO = 'china|chinese|beijing|trump|cofco|sinograin|xi jinping'
WHAT = ('agricultur|farm|pork|soy|corn|wheat|grain|sorghum|cotton|'
        'chicken|ethanol|meat|food.*pur|phase (?:one|1)')
NOISE = ('futures|cocobod|bitcoin|wind farm|shares|stocks|rall(?:y|ies)|'
         'index|falls|gains|tsmc|slumps|tech|crypto|stock market')


def load(key):
    r = SOURCES.loc[key]
    candidates = [ROOT/'.work'/p/key for p in ('02','03','public')]
    data = next((p.read_bytes() for p in candidates if p.exists()),None)
    if data is None:
        data = get(r.url,'t03_'+key,timeout=200)
    if hashlib.sha256(data).hexdigest() != r.sha256:
        raise ValueError('Changed archive '+key)
    return data


def count(df, provider):
    text = df.headline.fillna('')
    hit = (text.str.contains(WHO,case=False) & text.str.contains(WHAT,case=False) &
           ~text.str.contains(NOISE,case=False))
    used = EVIDENCE[EVIDENCE.provider.eq(provider)]
    assert set(used.locator) <= set(df.article_id[hit].astype(str))
    days = df.publication_day
    return [provider,str(days.min()),str(days.max()),days.nunique(),len(df),int(hit.sum())]


def main():
    rows = []
    with zipfile.ZipFile(io.BytesIO(load('wire.zip'))) as z:
        for name in sorted(z.namelist()):
            if '/headlines/' not in name or re.search('201[67]',name):
                continue
            df = pq.ParquetFile(io.BytesIO(z.read(name))).read(
                columns=['article_id','publication_day','headline']).to_pandas()
            label = name.split('provider=')[1].split('/')[0]+name.split('publication_year=')[1].split('/')[0]
            rows.append(count(df,label))
    records = []
    with tarfile.open(fileobj=io.BytesIO(load('archive'))) as archive:
        for m in archive:
            if re.fullmatch(r'.*/data/archive/2026/../.*\.json',m.name):
                for r in json.load(archive.extractfile(m)):
                    day = pd.Timestamp(r['published_at']).tz_convert('America/New_York').date()
                    if day<=CUT.date():
                        records.append((day,str(r['guid']),r['headline']))
    rows.append(count(pd.DataFrame(records,columns=['publication_day','article_id','headline']),'FJ'))
    saved = pd.read_csv(TABLES/'03_coverage.csv')
    pd.testing.assert_frame_equal(pd.DataFrame(rows,columns=saved.columns),saved,check_dtype=False)
    tweets = pd.read_csv(io.BytesIO(load('trump')),skipinitialspace=True)
    ids = set(tweets['Tweet URL'].str.split('/').str[-1])
    assert set(EVIDENCE[EVIDENCE.key.eq('trump')].locator) <= ids
    ids = {x['id'] for x in json.loads(load('truth'))}
    assert set(EVIDENCE[EVIDENCE.key.eq('truth')].locator) <= ids
    for name in set(EVIDENCE.key)-{'wire.zip','archive','trump','truth'}:
        load(name)


if __name__=='__main__':
    main()
