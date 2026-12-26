"""Checks against the two signed C18 legs and the independent fixing clocks."""
from io import BytesIO
import subprocess
import pandas as pd
import numpy as np
from fx import ROOT,TABLE,load,save
from fx_acquire import C18


def reference():
    data = subprocess.check_output(['git','show',f'{C18}:research/c18/tables/turns.csv'],cwd=ROOT)
    d = pd.read_csv(BytesIO(data))
    x = d[d.asset.isin(['EURUSD','AUDUSD']) & d.window.isin(['W1b','W2']) & (d.entry>='2005')]
    z = x.pivot(index=['entry','end','window'],columns='asset',values='pct').reset_index()
    # C18 signs both quoted changes negatively, in the direction of USD strength.
    z['cross_pct'] = 100*((1-z.EURUSD/100)/(1-z.AUDUSD/100)-1)
    z['year'] = pd.to_datetime(z.entry).dt.year
    assert len(z)==42
    return z


def audit():
    x = pd.read_csv(TABLE/'fx_turns.csv')
    y = x[x.pair=='EURAUD']
    ref = reference()
    df = y[y.clock=='NY17'].set_index('year')
    out = []
    for yr,row in df.iterrows():
        c18 = ref[ref.year==yr].set_index('window')
        pre,post = c18.loc['W1b'],c18.loc['W2']
        assert pre.entry==row.entry and pre.end==post.entry==row.split and post.end==row.exit
        combined = 100*((1+pre.cross_pct/100)*(1+post.cross_pct/100)-1)
        out.append(dict(year=yr,entry=row.entry,exit=row.exit,c18_dec=pre.cross_pct,c18_jan=post.cross_pct,
                        c18_composed_pct=combined,computed_pct=row.ret_pct,error_bp=100*(row.ret_pct-combined)))
    check = save('fx_c18_replay',out)
    assert check.error_bp.abs().max()<.001
    # Keep the clock comparison on explicitly intersected anchors.
    overlap = y.pivot(index='year',columns='clock',values=['ret_pct','entry','exit'])
    overlap.columns = ['_'.join(k) for k in overlap.columns]
    save('fx_clocks',overlap.reset_index())


if __name__=='__main__':
    audit()
