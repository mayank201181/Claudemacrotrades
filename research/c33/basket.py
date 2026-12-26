"""Clustered breadth. A date with three markets has the same weight as one with 56."""
from __future__ import annotations

import numpy as np

from rules import HORIZONS, STUDY

SHARDS = 4
LABELS = HORIZONS + ('fade',)


class Basket:
    def __init__(self, shape):
        # Number of markets, event and control sums of z and hits.
        self.panel = np.zeros((len(LABELS), 5, *shape))
        self.cost = np.zeros((len(LABELS), 2, shape[1]))

    def add(self, label, z, control, hit, base, fee, base_fee):
        a = LABELS.index(label)
        keep = np.isfinite(z) & np.isfinite(control)
        self.panel[a,0] += keep
        for j,v in enumerate((z,control,hit,base)):
            self.panel[a,j+1] += np.where(keep, v, 0.)
        self.cost[a,0] += np.where(keep[0],fee,0.)
        self.cost[a,1] += np.where(keep[0],base_fee,0.)

    def save(self, index):
        np.savez(STUDY/f'basket{index}.npz', panel=self.panel, cost=self.cost)

    def reduce(self):
        for k in range(SHARDS):
            with np.load(STUDY/f'basket{k}.npz') as a:
                self.panel += a['panel']
                self.cost += a['cost']

    def evaluate(self, records, collector, tired, rho):
        for i, h in enumerate(LABELS):
            n = self.panel[i,0]
            den = np.where(n>=3, n, np.nan)
            gross, matched, hits, base = self.panel[i,1:]/den
            fee, control_fee = self.cost[i]/den[0]
            for _,group in records.groupby('kind'):
                span = slice(group.index[0],group.index[-1]+1)
                if h == 'fade':
                    collector.evaluate(group,'BASKET',h,'probability',hits[:,span],base[:,span])
                    continue
                targets = {h:None}
                if h == 'close':
                    targets['tired'] = tired[:,span]
                    valid = rho[:,span]
                    targets['positive_sb'] = np.where(np.isfinite(valid),(valid>0).astype(float),np.nan)
                for test,flag in targets.items():
                    for measure,x,b in [('median',gross,matched),('hit',hits,base)]:
                        collector.evaluate(group,'BASKET',test,measure,x[:,span],b[:,span],
                                           gross[0,span],fee[span],flag,control_fee[span])
