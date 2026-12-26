"""Offline audit copy of the relevant previously published C18 observations."""
import argparse
from hashlib import sha256
from io import BytesIO
import subprocess

import numpy as np
import pandas as pd

from fx import INPUT, ROOT, TABLE
from fx_acquire import C18

FIELDS=['window','asset','entry','end','pct']
FILE='research/c18/tables/turns.csv'
SRC=INPUT/'fx_c18_legs.csv'


def extract():
    raw=subprocess.check_output(['git','show',f'{C18}:{FILE}'],cwd=ROOT)
    x=pd.read_csv(BytesIO(raw),usecols=FIELDS,dtype=str)
    y=x[x.asset.isin(['EURUSD','AUDUSD'])&x.window.isin(['W1b','W2'])&(x.entry>='2005')]
    assert len(y)==84
    y.to_csv(SRC,index=False)
    print('C18 full source SHA-256:',sha256(raw).hexdigest())


def verify():
    df=pd.read_csv(SRC)
    a=pd.read_csv(TABLE/'fx_c18_replay.csv').set_index('year')
    assert len(a)==21 and len(df)==84
    for year,z in df.groupby(df.entry.str[:4].astype(int)):
        assert set(z.window)=={'W1b','W2'}
        t=a.loc[year]
        cumulative=1.
        for w in ['W1b','W2']:
            f=z[z.window==w].set_index('asset')
            assert f.entry.nunique()==f.end.nunique()==1 and len(f)==2
            if w=='W1b':
                assert f.entry.iloc[0]==t.entry
                boundary=f.end.iloc[0]
            else:
                assert f.entry.iloc[0]==boundary and f.end.iloc[0]==t.exit
            q=1-f.pct/100
            sub=q.EURUSD/q.AUDUSD
            np.testing.assert_allclose(100*(sub-1),t.c18_dec if w=='W1b' else t.c18_jan,atol=1e-8)
            cumulative*=sub
        np.testing.assert_allclose(100*(cumulative-1),t.computed_pct,atol=2e-8,rtol=0)
    print('C18 signed USD legs checked:',len(df))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--extract',action='store_true')
    if ap.parse_args().extract:
        extract()
    verify()
