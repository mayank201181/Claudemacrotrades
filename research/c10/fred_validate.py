"""Parse FRED DEXJPUS table pages and compare the Fed's underlying H.10 bulk series.
The text source is https://fred.stlouisfed.org/data/DEXJPUS.txt. The parallel
Exa fetch used maxCharacters=39000 and overlapping offsets 0,38000,...,342000.
The normalized series is pinned so validation needs no Exa token or live URL.
"""
import re, csv, argparse, gzip
from data import *
URL='https://fred.stlouisfed.org/data/DEXJPUS.txt'
F=ROOT/'dexjpus.csv.gz'
def extract():
    obs={}
    for p in sorted((ROOT/'work/fred_exa').glob('part_*.txt')):
        for d,v in re.findall(r'\|\s*(\d{4}-\d\d-\d\d)\s*\|\s*([.\d]+)\s*\|',p.read_text()):
            if d in obs:assert obs[d]==v
            obs[d]=v
    assert obs
    s=pd.Series(obs,name='DEXJPUS').sort_index()
    s.index.name='date'
    F.write_bytes(gzip.compress(s.to_csv().encode(),mtime=0))
def compare_fred():
    s=pd.read_csv(F,index_col=0,parse_dates=[0],na_values='.').DEXJPUS.dropna().loc['1990':str(LAST)]
    h=h10()
    v=pd.concat([s,h.rename('H10')],axis=1)
    v['absolute_difference']=(v.DEXJPUS-v.H10).abs()
    a=dict(source='FRED DEXJPUS',url=URL,start=v.index.min().date(),end=v.index.max().date(),rows=len(v),notes='Noon New York. FRED table via Exa. Overlap with official Board RXI_N.B.JA checked in Python',
        date_mismatches=int(v.isna().any(axis=1).sum()),price_mismatches=int((v.absolute_difference>1e-9).sum()),max_abs_error=v.absolute_difference.max())
    print(a)
    pd.DataFrame([a]).to_csv(ROOT/'fred_check.csv',index=False)
    assert s.index.equals(h.index) and np.allclose(s,h,atol=1e-9,rtol=0)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--extract',action='store_true')
    if parser.parse_args().extract:extract()
    compare_fred()
