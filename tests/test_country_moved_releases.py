"""Publishers that changed a page around 31 Dec 2026: India's GDP and external debt, Indonesia's money supply."""
import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'countries'), str(ROOT / 'countries' / 'mod')]
import pub35_window
import pub_rbi_debt
import sea35

csv.field_size_limit(10 ** 9)
MAP = {(r['country'], r['indicator']): r for r in csv.DictReader((ROOT / 'countries/source_map.csv').open(encoding='utf-8'))}


def accounts(name, field):
    rows = [dict(base_year='2022-23', series='Current', year=f'{y}-{y - 1999}', indicator=name, frequency='Quarterly',
                 quarter=f'Q{q}', unit='₹ Crore', **{field: str(1000 * (y - 2012))}) for y in (2022, 2023, 2024) for q in range(1, 5)]
    return json.dumps(dict(data=rows, meta_data=dict(totalPages=1))).encode()


class IndiaClosedBase(unittest.TestCase):
    def check(self, indicator, name, field):
        import importlib
        r = dict(MAP['India', indicator])
        self.assertEqual(r['discover'], 'false')
        self.assertIn('base_year=2022-23', r['url'])
        r['params'] = json.loads(r['params'])
        return dict(importlib.import_module(r['module']).parse(accounts(name, field), r))

    def test_no_hole_between_the_bases(self):
        for args in (('real_gdp_yoy', 'Gross Domestic Product', 'constant_price'),
                     ('capex', 'Gross Fixed Capital Formation', 'constant_price'),
                     ('household_consumption', 'Private Final Consumption Expenditure', 'constant_price'),
                     ('inventories', 'Change in Stock', 'current_price')):
            got = self.check(*args)
            days = [f'{y}-{d}' for y in range(2013, 2025) for d in ('03-31', '06-30', '09-30', '12-31')]
            self.assertEqual([d for d in days if d not in got], [], args[0])
        self.assertEqual(got['2022-03-31'], 60399)
        self.assertEqual(got['2022-06-30'], 10000)


def debt_page(link):
    line = '<tr><td>{}</td><td>US $ million</td><td><p>Sep-26</p></td><td>{}</td><td>{}</td><td>1</td></tr>'
    return ('<table><tr><td>I. Total Foreign Assets</td><td>US $ million</td><td>Sep-26</td><td>13,15,464</td><td>11,84,009</td><td>1</td></tr>'
            f'<tr><td><a href="{link}">External Debt</a></td><td></td><td></td><td></td><td></td><td></td></tr>'
            + line.format('9. Short Term Debt', '1,56,925', '1,37,824') + line.format('10. Grand Total (8+9)', '9,19,770', '7,46,896')
            + '<tr><td>1. Rupees per US Dollar</td><td></td><td>December/31/2026</td><td>93.77</td><td>89.92</td><td>1</td></tr></table>').encode()


class IndiaDebt(unittest.TestCase):
    url = 'https://web.rbi.org.in/scripts/BS_NSDPDisplay.aspx'

    def test_ministry_quarter_is_read_from_the_summary(self):
        page = debt_page('https://dea.gov.in/reports-external-debt')
        row = dict(url=self.url, params=dict(kind='gross'))
        self.assertEqual(pub_rbi_debt.discover(page, row), self.url)
        self.assertEqual(pub_rbi_debt.parse(page, row), [('2025-09-30', 746896e6), ('2026-09-30', 919770e6)])
        row['params']['kind'] = 'short'
        self.assertEqual(pub_rbi_debt.parse(page, row), [('2025-09-30', 137824e6), ('2026-09-30', 156925e6)])

    def test_rbi_release_still_wins(self):
        page = debt_page('https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=63700')
        self.assertIn('prid=63700', pub_rbi_debt.discover(page, dict(url=self.url)))

    def test_no_debt_at_all_still_fails(self):
        with self.assertRaises(ValueError):
            pub_rbi_debt.discover(b'<table></table>', dict(url=self.url))


class IndonesiaMoney(unittest.TestCase):
    NOVEMBER = ('<p>As a measure of liquidity in the economy, broad money recorded positive growth in November 2026. The M2 position in '
                'November 2026 reached Rp10,731.4 trillion, representing a growth of 8.5% (yoy), following a growth of 9.3% (yoy) in October 2026. '
                'By component, the latest M2 developments were driven by growth of narrow money (M1) at 7.9% (yoy) and quasi-money at 9.1% (yoy).</p>')

    def read(self, code, text):
        row = dict(params=dict(kind='bi_monetary_first', code=code, workbook='https://x/y'))
        sea35.discover_second(text.encode(), row)
        return row['_bi_monthly_release']

    def test_position_wording(self):
        self.assertEqual(self.read('M2', self.NOVEMBER), {'2026-11-30': 8.5, '2026-10-31': 9.3})
        self.assertEqual(self.read('M1', self.NOVEMBER), {'2026-11-30': 7.9})

    def test_older_wording(self):
        old = '<p>M2 growth in October 2026 stood at 9.3% (yoy), up from 8.0% (yoy) in September 2026.</p>'
        self.assertEqual(self.read('M2', old), {'2026-10-31': 9.3, '2026-09-30': 8.0})


if __name__ == '__main__':
    unittest.main()
