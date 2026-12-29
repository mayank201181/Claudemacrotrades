"""Synthetic windows for the year boundary and fixed VX delivery rules."""
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
import vix


class VX(unittest.TestCase):
    def setUp(self):
        self.days = pd.to_datetime(['2015-12-28','2015-12-29','2015-12-30','2015-12-31',
                                    '2016-01-04','2016-01-05','2016-01-06','2016-01-07'])
        self.p = pd.DataFrame(dict(VIX=[10,11,12,10,8,9,10,11], eligible=True,
                                   range63=.05, ret5=-.15), index=self.days)
        self.exp = pd.to_datetime(['2016-01-06','2016-02-17','2016-03-16'])
        self.strips = {d: pd.DataFrame({'Settle': np.arange(8) + 15 + i},
                                       index=self.days, dtype=float)
                       for i, d in enumerate(self.exp)}

    def calculate(self):
        with patch.object(vix, 'DAYS', self.days), patch.object(vix, 'contracts', return_value=self.exp):
            return vix.windows(self.p, self.strips)

    def test_expiry_and_year_boundaries(self):
        z = self.calculate()
        self.assertEqual(len(z), 2)
        self.assertTrue(z.start.dt.year.eq(z.end.dt.year).all())
        self.assertEqual(z.iloc[0]['case'], 1)
        self.assertEqual(z.iloc[0].VIX, 0)
        self.assertAlmostEqual(z.iloc[0].Jan, 2.90)
        self.assertTrue(pd.isna(z.iloc[1].Jan))
        self.assertAlmostEqual(z.iloc[1].Feb, 2.90)

    def test_gap_does_not_roll(self):
        self.strips[self.exp[0]].iloc[1, 0] = np.nan
        z = self.calculate()
        self.assertTrue(pd.isna(z.iloc[0].Jan))
        self.assertAlmostEqual(z.iloc[0].Feb, 2.90)


if __name__ == '__main__':
    unittest.main()
