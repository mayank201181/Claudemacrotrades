"""Synthetic tests of sign, calendar, paths, sampling unit, and pre-entry factor fit."""
import unittest
import numpy as np
import pandas as pd
from fx import bounds, first_band, PAIRS, DIRECTIONS, levels, pct
from fx_inputs import calendar
from fx_search import bh, exact_tail, controls
from fx_factors import fit


class Mechanics(unittest.TestCase):
    def test_broker(self):
        d = calendar()
        for y,start,last in [(2016,'2016-12-27','2017-01-06'),(2022,'2022-12-27','2023-01-06'),
                             (2025,'2025-12-26','2026-01-08')]:
            i,_,j = bounds(d,y)
            self.assertEqual(d[i],pd.Timestamp(start))
            self.assertEqual(d[j],pd.Timestamp(last))

    def test_side(self):
        a = np.array([.3,1.1])
        b = np.array([-.4,-1.2])
        self.assertEqual(first_band(a,b,1),('tie',2,2))
        self.assertEqual(first_band(a,b,2),('neither',None,None))
        self.assertEqual(first_band(a,b,.4),('down',1,2))
        self.assertEqual(first_band(a,b,.3),('tie',1,1))

    def test_pair(self):
        self.assertEqual(len(set(PAIRS)),45)
        self.assertTrue(set(DIRECTIONS).issubset(PAIRS))
        x = levels(pd.DataFrame(dict(EUR=[1,1],AUD=[.5,.55])),'EURAUD')
        self.assertLess(pct(*x),0)

    def test_exact(self):
        self.assertAlmostEqual(exact_tail([.2,.4],1),.52)
        np.testing.assert_allclose(bh([.6,.001,.1]),[.6,.003,.15])

    def test_no_overlap(self):
        dates = calendar()
        f = pd.DataFrame(index=dates)
        valid = np.ones(len(f),bool)
        valid[dates.get_loc('2019-03-08')] = False
        i,k,a = controls(f,2019,valid)
        self.assertTrue((a+k-i<=i).all())
        self.assertTrue(all(valid[u:u+k-i+1].all() for u in a))

    def test_factor(self):
        x = np.arange(400,dtype=float)
        z = np.array([2*np.sin(x),np.sin(x)]).T
        z[300,0] += 8
        n,_,b,_,r,_ = fit(z,np.diff(z,axis=0,prepend=np.nan),292,300)
        self.assertEqual(n,252)
        self.assertAlmostEqual(b[0],2.)
        self.assertAlmostEqual(r,8.)


if __name__=='__main__':
    unittest.main()
