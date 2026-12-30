"""Optional verification of hand-coded PBoC dates and independent 09:15 estimate checks."""
import io
import json
import re
import tarfile
import zipfile
import pandas as pd
import pyarrow.parquet as pq
from t07_grid import read, OUT, ROOT, URLS


def archive(name):
    # The large two news archives are shared with 02.
    path=ROOT/'.work'/'02'/name
    if not path.exists():
        return read(name)
    import hashlib
    assert hashlib.sha256(path.read_bytes()).hexdigest()==URLS.loc[name,'sha256']
    return path.open('rb')


def check():
    acts=pd.read_csv(OUT/'07_policy_dates.csv')
    wire=pd.read_csv(OUT/'07_wire_estimates.csv',dtype=str)
    quotes={}
    with archive('archive') as src,tarfile.open(fileobj=src) as tb:
        for f in tb:
            if re.fullmatch(r'.*/data/archive/2026/../.*\.json',f.name):
                for item in json.load(tb.extractfile(f)):
                    quotes[str(item['guid'])]=item
    for rec in wire.itertuples():
        q=quotes[rec.article_id]
        assert rec.publication_day==q['published_at'] and rec.date==q['published_at'][:10]
        assert rec.publication_day[11:16]<'09:15'
        assert f'{float(rec.estimate):.4f}' in q['headline']
    todo=set(acts[acts.key.eq('wire.zip')].locator)
    with archive('wire.zip') as src,zipfile.ZipFile(src) as z:
        for k in z.namelist():
            if '/headlines/' not in k:
                continue
            d=pq.ParquetFile(io.BytesIO(z.read(k))).read(columns=['publication_day','article_id']).to_pandas()
            for row in d[d.article_id.isin(todo)].itertuples():
                assert acts[acts.locator.eq(row.article_id)].announcement.item()==str(row.publication_day)
                todo.remove(row.article_id)
    assert not todo
    rr=json.load(read('ppqaf_dashboard.json'))['fx_rrr_history']
    for r in rr:
        match=acts[(acts.kind=='FX deposit') & (acts.announcement==r['announce'])]
        assert match.effective.item()==r['effective']
    for key in URLS.index[URLS.index.str.startswith('tv')]:
        assert json.load(read(key))


if __name__=='__main__':
    check()
