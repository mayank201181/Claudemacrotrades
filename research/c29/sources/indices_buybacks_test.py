"""Offline checks on the TDnet event output and its evidence ledger."""
import csv
from datetime import date, timedelta
from pathlib import Path
import unittest

if __package__:
    from . import indices_buybacks as jp
else:
    import indices_buybacks as jp


HERE = Path(__file__).resolve().parent


def table(name):
    with (HERE / name).open(encoding='utf-8') as f:
        return list(csv.DictReader(f))


class TestBuybacks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events = table('indices_buybacks.csv')
        cls.windows = table('indices_buybacks_windows.csv')
        cls.lookup = {(r['filing'], r['kind']): r for r in cls.events}

    def test_terms(self):
        # ENEOS 14 May and 18 December, in the notation used in the filings.
        self.assertEqual(jp.numeric('8千2百万'), 82_000_000)
        self.assertEqual(jp.numeric('1億4千3十万'), 140_300_000)
        self.assertEqual(jp.numeric('1.3兆'), 1_300_000_000_000)
        self.assertEqual(jp.numeric('1億9000万'), 190_000_000)
        self.assertEqual(jp.pair(jp.compact('② 666000株（上限）③ 800000000円（上限）'))[:2],
                         (666_000, 800_000_000))
        self.assertEqual(jp.ymd('令和8年', '12', '末'), date(2026, 12, 31))

    def test_japan_sessions(self):
        self.assertEqual(jp.executable(date(2026, 12, 31), -1), date(2026, 12, 30))
        self.assertEqual(jp.executable(date(2027, 1, 1), 1), date(2027, 1, 4))
        self.assertEqual(jp.executable(date(2027, 1, 11), 1), date(2027, 1, 12))
        self.assertEqual(jp.executable(date(2027, 2, 28), -1), date(2027, 2, 26))

    def test_event_integrity(self):
        self.assertEqual(len(self.lookup), len(self.events))
        self.assertEqual(len({r['event_id'] for r in self.events}), len(self.events))
        for row in self.events:
            session = date.fromisoformat(row['date'])
            self.assertEqual(session, jp.executable(session, 1))
            self.assertLessEqual(session, jp.THROUGH)
            self.assertLessEqual(row['known_date'], row['date'])
            self.assertLessEqual(row['metric_known'], row['date'])
            self.assertLessEqual(row['programme_start'], row['date'])
            self.assertLessEqual(row['date'], row['programme_end'])
            self.assertTrue(row['source'].startswith(jp.BASE))
            self.assertTrue(row['known_source'].endswith('/manifest.json'))
            self.assertGreater(int(row['amount']), 0)
            self.assertGreater(int(row['gross_limit']), 0)
            self.assertFalse(row['realised_cash'] or row['realised_shares'])
            if row['flow_status'] == 'cancelled':
                self.assertEqual(row['kind'], 'buyback_end')
                self.assertEqual(row['sign'], '0')
                self.assertTrue(row['revision_source'].startswith(jp.BASE))
                self.assertLessEqual(row['known_date'], row['revision_date'])
                self.assertLessEqual(row['revision_date'], row['date'])
            if row['date'] < jp.FROM.isoformat():
                self.assertEqual(row['metric_known'], row['known_date'])

    def test_amendments_and_early_exit(self):
        # Mitsui's previous January deadline moved to March.
        prior = self.lookup['140120260731505429', 'buyback_end']
        self.assertEqual(prior['revision_date'], '2026-12-18')
        self.assertEqual(prior['sign'], '0')
        # CyberAgent's December notice supersedes the January calendar date.
        closed = self.lookup['140120261109570028', 'buyback_end']
        self.assertEqual(closed['date'], '2027-01-29')
        self.assertEqual(closed['revision_date'], '2026-12-17')
        self.assertEqual(closed['sign'], '0')
        # Isetan Mitsukoshi split. The historical start preserves the original cap.
        first = self.lookup['140120260205549181', 'buyback_start']
        last = self.lookup['140120260205549181', 'buyback_end']
        self.assertEqual(first['amount'], '18000000')
        self.assertEqual(last['amount'], '36000000')
        self.assertEqual(last['metric_known'], '2026-08-13')
        self.assertEqual(first['gross_limit'], last['gross_limit'])

    def test_audit_only_execution(self):
        for w in self.windows:
            if not w['progress_disclosed']:
                self.assertFalse(w['realised_shares'] or w['realised_cash'])
                continue
            self.assertGreaterEqual(w['progress_disclosed'], w['known_date'])
            self.assertTrue(w['progress_source'].startswith(jp.BASE))
            self.assertLessEqual(int(w['realised_shares']), int(w['latest_shares']))
            self.assertLessEqual(int(w['realised_cash']), int(w['latest_yen']))

    def test_revised_mixed_window(self):
        # Aisin's 14 January revision moved the deadline and on 28 April
        # the issuer replaced that mandate. Neither old end remained live.
        before = self.lookup['140120260109531297', 'buyback_end']
        after = self.lookup['140120260114534036', 'buyback_end']
        self.assertEqual(before['revision_date'], after['known_date'])
        self.assertEqual((before['date'], after['date']), ('2026-03-31', '2026-04-30'))
        self.assertEqual(after['revision_date'], '2026-04-28')
        self.assertEqual((before['sign'], after['sign']), ('0', '0'))
        self.assertEqual(before['gross_limit'], '120000000000')
        self.assertEqual(after['gross_limit'], '150000000000')


class TestRestrictions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = table('indices_blackouts.csv')
        cls.windows = {r['filing']: r for r in table('indices_buybacks_windows.csv')}
        cls.lookup = {(r['market'], r['date']): r for r in cls.data}

    def test_public_information(self):
        self.assertEqual(len(self.data), len(self.lookup))
        for r in self.data:
            w = self.windows[r['programme_filing']]
            self.assertEqual(w['known_date'], r['programme_known'])
            self.assertEqual(w['market'], r['market'])
            self.assertGreaterEqual(r['known_date'], max(r['programme_known'], r['rule_known']))
            if r['knowledge'] != 'post':
                self.assertLess(r['known_date'], r['date'])
            self.assertFalse(r['amount'] or r['unit'])
            if r['kind'] == 'blackout_end':
                self.assertEqual(r['date'], r['first_eligible'])
                self.assertLess(r['restriction_end'], r['date'])
                self.assertEqual(r['reopen_known'], r['known_date'])
            else:
                start = date.fromisoformat(r['restriction_start'])
                self.assertEqual(str(jp.executable(start, 1)), r['date'])
            if r['flow_status'] == 'cancelled':
                self.assertEqual(r['sign'], '0')
                self.assertLess(r['revision_date'], r['date'])

    def test_rule_and_restart(self):
        # No date assigned to the reopening until the 16:00 results release.
        jan = self.lookup['5122.T', '2026-01-05']
        self.assertFalse(jan['first_eligible'])
        self.assertEqual(jan['knowledge'], 'post')
        resumed = self.lookup['5122.T', '2026-02-12']
        self.assertEqual(resumed['known_date'], '2026-02-10')
        next_jan = self.lookup['5122.T', '2027-01-04']
        self.assertEqual(next_jan['knowledge'], 'rule')
        self.assertEqual(next_jan['known_date'], '2026-11-12')
        self.assertFalse(next_jan['restriction_end'] or next_jan['first_eligible'])
        self.assertEqual(self.lookup['8697.T', '2026-06-23']['sign'], '-1')
        self.assertEqual(self.lookup['8697.T', '2026-09-18']['revision_date'], '2026-07-07')
        self.assertEqual(self.lookup['2734.T', '2026-04-13']['known_date'], '2026-03-02')
        self.assertEqual(self.lookup['9882.T', '2026-11-04']['sign'], '0')


class TestTenders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = table('indices_tenders.csv')
        cls.audit = table('indices_tenders_terms.csv')
        cls.lookup = {(r['market'], r['kind'], r['date']): r for r in cls.data}

    def test_acceptance_and_dates(self):
        self.assertEqual(len(self.data), len(self.lookup))
        for t in self.audit:
            self.assertLess(t['tender_start'], t['tender_end'])
            self.assertLess(t['tender_end'], t['payment'])
            payment = self.lookup[t['market'], 'buyback_payment', t['payment']]
            self.assertEqual(payment['sign'], '0')
            self.assertLessEqual(payment['metric_known'], payment['date'])
            self.assertLessEqual(payment['tender_yen_known'], payment['date'])
            if t['accepted'] and t['accepted_verified_by'] < t['payment']:
                self.assertEqual(payment['amount'], t['accepted'])
                self.assertEqual(payment['tender_yen'], t['accepted_yen'])
                self.assertEqual(payment['metric_known'], t['accepted_verified_by'])
                self.assertGreaterEqual(int(t['submitted']), int(t['accepted']))
            else:
                self.assertEqual(payment['amount_type'], 'planned tender shares')
                self.assertEqual(payment['amount'], t['target'])
            for key in ('start', 'end'):
                r = self.lookup[t['market'], 'buyback_tender_' + key, t['tender_' + key]]
                self.assertEqual(r['amount'], t['target'])
                self.assertEqual(r['sign'], '0')
                if r['known_date'] > r['date']:
                    self.assertEqual(r['knowledge'], 'post')

    def test_interrupted_offer(self):
        old = self.lookup['2413.T', 'buyback_payment', '2027-01-15']
        updated = self.lookup['2413.T', 'buyback_payment', '2027-02-01']
        self.assertEqual(old['flow_status'], 'cancelled')
        self.assertEqual(old['revision_date'], updated['known_date'])
        self.assertEqual(updated['tender_end'], '2027-01-07')
        self.assertEqual(updated['flow_status'], 'scheduled')
        self.assertEqual(updated['amount_type'], 'planned tender shares')

    def test_proration_and_residual(self):
        # Rounding can place accepted shares slightly over the offered count.
        t = self.lookup['7203.T', 'buyback_payment', '2026-12-29']
        self.assertEqual(t['amount'], '108750800')
        self.assertEqual(t['tender_yen'], '296345930000')
        self.assertEqual(t['metric_known'], '2026-12-08')
        accepted = self.lookup['6676.T', 'buyback_payment', '2027-01-13']
        opening = self.lookup['6676.T', 'buyback_start', '2027-01-14']
        self.assertEqual(int(opening['amount']) + int(accepted['amount']) + 900_000, 4_000_000)
        self.assertEqual(int(opening['gross_limit']) + int(accepted['tender_yen']) + 2_862_000_000,
                         14_000_000_000)
        self.assertEqual(opening['known_date'], '2026-11-13')
        self.assertEqual(opening['metric_known'], '2026-12-18')


class TestOfferLedger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = table('indices_offers.csv')
        cls.by_id = {r['event_id']: r for r in cls.rows}

    def test_publication_clocks(self):
        self.assertEqual(len(self.by_id), len(self.rows))
        for r in self.rows:
            self.assertTrue(r['source'].startswith(jp.BASE))
            self.assertTrue(r['known_source'].endswith('manifest.json'))
            self.assertLessEqual(r['date'], str(jp.THROUGH))
            self.assertLessEqual(r['known_date'], '2026-12-24')
            if r['knowledge'] != 'post':
                self.assertLessEqual(r['known_date'], r['date'])
                self.assertLessEqual(r['metric_known'], r['date'])
            if r['amount']:
                self.assertGreater(int(r['amount']), 0)
                self.assertTrue(r['metric_known'])
            if r['flow_status'] == 'cancelled':
                self.assertEqual(r['sign'], '0')
                self.assertLessEqual(r['known_date'], r['revision_date'])
                self.assertLessEqual(r['revision_date'], r['date'])
                self.assertTrue(r['revision_source'].startswith(jp.BASE))
            if r['proxy_share']:
                self.assertGreater(float(r['proxy_share']), 0)
                self.assertLessEqual(float(r['proxy_share']), 1)
                self.assertLessEqual(r['proxy_known'], r['date'])
                self.assertFalse(r['foreign_share'])
            if r['offer_channel'] in ('class', 'ipo') or r['unit'] == 'JPY':
                self.assertFalse(r['market'])
                self.assertEqual(r['sign'], '0')

    def test_distinct_allocations(self):
        launch = self.by_id['jp_share_sale_7974_20260227']
        delivery = self.by_id['jp_share_settlement_7974_20260316']
        self.assertEqual(launch['amount'], '32697900')
        self.assertFalse(launch['proxy_share'])
        self.assertEqual(delivery['amount'], '23665300')
        self.assertEqual(delivery['known_date'], '2026-03-09')
        self.assertAlmostEqual(float(delivery['proxy_share']), 12_417_200 / 23_665_300)
        global_book = self.by_id['jp_share_settlement_543A_20260729']
        self.assertEqual(global_book['amount'], '787855700')
        self.assertAlmostEqual(float(global_book['proxy_share']), 407_715_300 / 787_855_700)
        self.assertEqual(self.by_id['jp_share_auction_418A_20260522']['revision_date'], '2026-05-22')
        self.assertEqual(self.by_id['jp_share_auction_418A_20260526']['flow_status'], 'scheduled')

    def test_lockups(self):
        for r in self.rows:
            if r['kind'] != 'lock_end' or not r['lock_days']:
                continue
            last = date.fromisoformat(r['lock_through'])
            if r['delivery']:
                anchor = date.fromisoformat(r['delivery'])
                self.assertEqual((last - anchor).days + 1, int(r['lock_days']))
            self.assertLess(r['lock_through'], r['date'])
            self.assertEqual(str(jp.executable(last + timedelta(days=1), 1)), r['date'])
            self.assertEqual(r['sign'], '0' if r['offer_channel'] == 'issuer' else '-1')
            self.assertFalse(r['amount'])
        self.assertEqual(self.by_id['jp_lock_end_6143_20270119']['lock_days'], '90')
        self.assertEqual(self.by_id['jp_lock_end_428A_20270216']['lock_days'], '90')
        self.assertEqual(self.by_id['jp_lock_end_3624_20270104']['revision_date'], '2026-10-22')
        self.assertEqual(self.by_id['jp_lock_end_3624_20261022']['amount'], '45000000')

    def test_tenders_and_placements(self):
        accepted = self.by_id['jp_share_tender_settlement_9475_20261228']
        self.assertEqual(accepted['known_date'], '2026-11-06')
        self.assertEqual(accepted['metric_known'], '2026-12-22')
        self.assertEqual(accepted['amount'], '11070673')
        original = self.by_id['jp_share_tender_settlement_6989_20261230']
        revised = self.by_id['jp_share_tender_settlement_6989_20270120']
        self.assertEqual(original['revision_date'], revised['known_date'])
        self.assertEqual(revised['amount'], original['amount'])
        blank = self.by_id['jp_share_tender_settlement_2612_20270115']
        self.assertFalse(blank['amount'])
        self.assertEqual(self.by_id['jp_share_settlement_7803_20261228']['amount'], '4900000')
        self.assertEqual(self.by_id['jp_share_settlement_7803_20270112']['amount'], '4438500')
        placement = self.by_id['jp_share_subscription_4593_20270112']
        self.assertEqual(placement['amount'], '25709100')
        self.assertAlmostEqual(float(placement['proxy_share']), 2 / 3)
        self.assertEqual(placement['sign'], '0')

    def test_private_placement_vintages(self):
        launch = self.by_id['jp_share_sale_6173_20260130_subscription']
        updated = self.by_id['jp_share_subscription_6173_20260227_subscription']
        self.assertEqual(launch['amount'], '6250000')
        self.assertEqual(updated['amount'], '1250000')
        self.assertEqual(updated['metric_known'], '2026-02-25')
        old = self.by_id['jp_share_subscription_9327_20260202_subscription']
        new = self.by_id['jp_share_subscription_9327_20260218_subscription']
        self.assertEqual(old['revision_date'], new['known_date'])
        self.assertEqual(old['flow_status'], 'cancelled')
        self.assertEqual(new['flow_status'], 'scheduled')
        self.assertFalse(self.by_id['jp_share_settlement_272A_20260717_treasury']['market'])
        self.assertEqual(self.by_id['jp_share_settlement_9621_20260720_treasury']['sign'], '0')
        nanya = self.by_id['jp_share_subscription_unlisted_20260408_nanya']
        self.assertEqual(nanya['amount'], '70000000')
        self.assertEqual(nanya['market'], '2408.TW')
        self.assertEqual(nanya['ccy'], 'TWD')

    def test_separate_classes(self):
        cases = [r for r in self.rows if r['kind'] == 'preferred_redemption' and '8337' in r['label']]
        self.assertEqual(len(cases), 3)
        self.assertEqual(sum(int(r['amount']) for r in cases), 12_335_923_955)
        watami = next(r for r in self.rows if r['kind'] == 'preferred_redemption' and '7522' in r['label'])
        self.assertEqual((watami['known_date'], watami['metric_known']), ('2026-11-13', '2026-12-14'))
        self.assertEqual(watami['amount'], '12387999213')
        self.assertEqual(watami['unit'], 'JPY')
        self.assertEqual(self.by_id['jp_share_settlement_ierae_20270203']['amount'], '2226300')


if __name__ == '__main__':
    unittest.main()
