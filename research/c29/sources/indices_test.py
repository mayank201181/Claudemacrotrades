"""Offline checks of the dated takeover and benchmark ledgers."""
import csv
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
import unittest

if __package__:
    from . import deals
else:
    import deals


def read(name):
    with Path(__file__).with_name(name + '.csv').open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


class TestTakeoverStages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read('deals')
        cls.stage = {r['event_id']: r for r in cls.rows}

    def test_threshold_and_no_size_inference(self):
        evidence = read('deals_evidence')
        self.assertEqual({r['label'] for r in self.rows}, {r['label'] for r in evidence})
        self.assertTrue(all(Decimal(r['screen_usd_m']) > 5000 for r in evidence))
        for row in self.rows:
            self.assertFalse(row['amount'] or row['usd_m'] or row['foreign_share'])
            self.assertEqual(row['scale_basis'], 'none')
        rebuilt = [{field: str(r.get(field, '')) for field in deals.FIELDS}
                   for r in deals.build()]
        self.assertEqual(rebuilt, self.rows)

    def test_disclosures_do_not_rewrite_announcement_history(self):
        for row in self.rows:
            day, known = row['date'], row['known_date']
            self.assertEqual(row['knowledge'] == 'unknown', not known)
            if known > day:
                self.assertEqual(row['knowledge'], 'post')
            if row['kind'] == 'takeover_announce' and row['knowledge'] == 'exact':
                self.assertEqual(known, day)
            if row['kind'] in ('takeover_disclosure', 'takeover_cancel'):
                self.assertEqual(row['sign'], '0')
        self.assertIn('deal_firsthorizon_cancel', self.stage)
        self.assertNotIn('deal_firsthorizon_close', self.stage)

    def test_post_only_endpoints_are_mutually_exclusive(self):
        kinds = {'takeover_close', 'takeover_proxy', 'takeover_cancel'}
        endpoints = [r for r in self.rows if r['kind'] in kinds]
        self.assertEqual(len(endpoints), len({r['label'] for r in endpoints}))
        self.assertTrue(all(r['knowledge'] == 'post' for r in endpoints))
        self.assertEqual(self.stage['deal_meda_expected']['date'], '2016-08-05')
        self.assertEqual(self.stage['deal_meda_proxy']['date'], '2016-08-11')
        self.assertNotIn('deal_meda_close', self.stage)
        self.assertEqual(self.stage['deal_aethon_close']['date'], '2026-07-14')
        self.assertEqual(self.stage['deal_aethon_close']['known_date'], '2026-07-15')

    def test_usd_bridge_is_not_evidence_of_usd_purchase(self):
        draw = self.stage['deal_ampere_draw']
        self.assertEqual(self.stage['deal_ampere_finance']['date'], '2025-04-10')
        self.assertEqual(draw['date'], '2025-11-25')
        self.assertEqual(draw['date'], self.stage['deal_ampere_close']['date'])
        self.assertEqual(draw['known_date'], '2026-02-12')
        self.assertEqual((draw['ccy'], draw['sign']), ('USD', '0'))


class TestIndexEvents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read('indices')
        cls.reviews = {r['event_id']: r for r in cls.rows}
        cls.components = read('indices_components')

    def test_msci_signed_only_on_release(self):
        schedule = read('indices_schedule')
        tw = {r['date']: r for r in self.rows if r['label'] == 'MSCI EM Taiwan review'}
        self.assertEqual(set(tw), {r['auction'] for r in schedule})
        for s in schedule:
            row = tw[s['auction']]
            self.assertLessEqual(s['scheduled_by_taipei'], s['signed_in_taipei'])
            self.assertEqual(row['known_date'], s['signed_in_taipei'])
            self.assertLess(row['known_date'], row['date'])
            self.assertLess(row['date'], s['effective_open'])
            delta = Decimal(s['delta_em_pp'])
            self.assertEqual(int(row['sign']), (delta > 0) - (delta < 0))
        last = next(s for s in schedule if s['auction'] == '2026-11-30')
        expected = Decimal('29.01') - Decimal('28.86')
        self.assertEqual(Decimal(last['delta_em_pp']), expected)

    def test_stock_changes_have_no_net_fx_sign(self):
        self.assertEqual({r['review_id'] for r in self.components},
                         {r['event_id'] for r in self.rows if r['ccy'] == 'JPY'})
        for c in self.components:
            aggregate = self.reviews[c['review_id']]
            self.assertEqual(aggregate['sign'], '0')
            for field in ('date', 'known_date', 'knowledge'):
                self.assertEqual(c[field], aggregate[field])
            if c['sign'] == '0':
                self.assertEqual(c['date'], c['effective_open'])
            else:
                self.assertLess(c['date'], c['effective_open'])
        kioxia = next(c for c in self.components if c['ticker'] == '285A.T')
        self.assertEqual((kioxia['known_date'], kioxia['date'], kioxia['effective_open'],
                          kioxia['sign']), ('2026-03-05', '2026-03-31', '2026-04-01', '1'))
        jan = Counter(c['sign'] for c in self.components if c['date'] == '2027-01-12')
        self.assertEqual(jan, {'1': 7, '-1': 7})

    def test_only_published_per_phase_estimates(self):
        sized = [r for r in self.rows if r['amount'] or r['usd_m']]
        self.assertEqual(len(sized), 10)
        for r in sized:
            self.assertEqual((r['label'], r['unit'], r['scale_basis']),
                             ('JPM GBI-EM China', 'USD', 'estimate'))
            self.assertEqual(int(r['amount']), 3000 * 10**6)
            self.assertEqual(int(r['usd_m']), 3000)
        ph = self.reviews['idx_jpm_ph']
        self.assertEqual((ph['date'], ph['knowledge']), ('2027-01-29', 'by'))
        self.assertFalse(ph['amount'] or ph['usd_m'])

    def test_revised_and_retrospective_schedules(self):
        for r in self.rows:
            if date.fromisoformat(r['known_date']) > date.fromisoformat(r['date']):
                self.assertEqual(r['knowledge'], 'post')
            if r['label'] == 'FTSE WGBI China':
                self.assertEqual(r['knowledge'], 'post')
            if r['label'] == 'FTSE WGBI Korea':
                self.assertEqual((r['known_date'], r['knowledge']), ('2025-04-08', 'rule'))


if __name__ == '__main__':
    unittest.main()
