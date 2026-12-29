"""Synthetic tests. No historical returns or date selection."""
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import gold


class GoldChecks(unittest.TestCase):
    def setUp(self):
        self.d = pd.bdate_range('2009-01-05',periods=4)
        self.raw = pd.DataFrame({
            'DATETIME':self.d, 'PRICE_CONTRACT':[20090200.,20090400.,20090400.,20090400.],
            'PRICE':[1000.,1020.,1010.,1020.], 'CARRY_CONTRACT':[20090400.,20090200.,20090200.,20090200.],
            'CARRY':[1030.,990.,980.,995.], 'FORWARD_CONTRACT':[20090600.]*4, 'FORWARD':[1090.]*4})
        self.events = pd.DataFrame({
            'c2':[10.,20.,100.,-45.], 'jobs':[-60.,-40.,-25.,80.],
            'group':['miss','ordinary','ordinary','beat'], 'fed':['hike']*4,
            'ma200':[1.,3.,1.,1.], 'h1':[20.,14.,17.,-10.],
            'daily':[np.nan]*4, 'jobless':[.1,.2,.1,0]},index=self.d)

    def fixed(self):
        with patch.object(gold.pd,'read_csv',return_value=self.raw):
            return gold.delivery('SYNTHETIC',self.d)[0]

    def test_roll(self):
        z = self.fixed()
        self.assertAlmostEqual(z.c2.iloc[0], -200.)
        self.assertAlmostEqual(z.roll_bp.iloc[0], 300.)
        self.assertAlmostEqual(z.strip_bp.iloc[0], 100.)
        self.assertEqual(z.fixed_roll_bp.iloc[0], 0)
        self.assertTrue(pd.isna(z.c2.iloc[2]))

    def test_missing_middle(self):
        self.raw.loc[1,'CARRY'] = np.nan
        self.assertTrue(pd.isna(self.fixed().c2.iloc[0]))
        marks = pd.Series([10.,np.nan,12.,14.],index=self.d)
        self.assertTrue(pd.isna(gold.closes(marks).c2.iloc[0]))

    def test_controls_ignore_outcome(self):
        self.assertEqual(gold.matched(self.events).control.iloc[0], self.d[2])
        self.events.loc[self.d[2],'c2'] = -200.
        self.assertEqual(gold.matched(self.events).control.iloc[0], self.d[2])
        self.events.loc[self.d[2],'ma200'] = -1.
        self.assertEqual(gold.matched(self.events).control.iloc[0], self.d[1])
        self.events.loc[self.d[1],'h1'] = -50.
        self.assertEqual(gold.matched(self.events).status.iloc[0], 'outside support')

    def test_annual_and_cost(self):
        self.assertAlmostEqual(self.fixed().adverse_net_bp.iloc[0],-200-gold.COST)
        marks = pd.Series([100.,103.,110.,120.],
                          index=pd.to_datetime(['2009-12-29','2009-12-30','2009-12-31','2010-01-04']))
        z = gold.with_drift(gold.closes(marks))
        self.assertEqual(z.annual_n.iloc[0], 1)
        self.assertAlmostEqual(z.excess_bp.iloc[0], 0.)
        self.assertTrue(pd.isna(z.excess_bp.iloc[1]))

    def test_flat(self):
        rec = gold.stats(pd.Series([0.,np.nan,1.,-1.]))
        self.assertEqual((rec['up'],rec['down'],rec['n']),(1,1,3))


if __name__ == '__main__':
    unittest.main()
