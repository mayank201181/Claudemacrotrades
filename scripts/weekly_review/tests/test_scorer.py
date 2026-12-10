"""Scorer tests: dash.review_inputs (020 body against 036) and the weekly review's standing cuts, on synthetic cards.

Run through run_tests.sh, which builds the two scratch databases. Every expected number below is worked out from
fixtures.sql by hand in the comment beside it; nothing comes from a real book.
"""
import json, os, shlex, subprocess, sys, unittest

PSQL = shlex.split(os.environ['SCORER_PSQL'])
REPO = os.environ['SCORER_REPO']
CUTS = os.path.join(REPO, 'scripts', 'weekly_review', 'cuts.sql')
BASE_COMMIT = '30e5f365'          # main before this change: the cuts query the stored prompt carried


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def q(db, sql):
    r = subprocess.run(PSQL + ['-d', db, '-f', '-'], input=sql, capture_output=True, text=True, cwd='/tmp')
    if r.returncode:
        raise RuntimeError(r.stderr)
    return r.stdout.strip()


def qj(db, sql):
    return json.loads(q(db, sql))


def dates_agree(db):
    return q(db, "select (current_date = (now() at time zone 'Asia/Singapore')::date)::int") == '1'


class Baseline020(unittest.TestCase):
    """The faults, shown on the body the live database runs (md5 read from the live project on 9 Dec 2026)."""

    @classmethod
    def setUpClass(cls):
        cls.lin = qj('scorer_base', "select dash.review_inputs(7)->'trades_linear'->'fable'")

    def test_body_is_the_live_one(self):
        self.assertEqual(q('scorer_base', "select md5(prosrc) from pg_proc where oid = 'dash.review_inputs'::regproc"),
                         '2aedb33cad6c9fa58f679eee478394df')

    def test_fault_void_and_vetoed_counted_as_missed(self):
        self.assertEqual(self.lin['missed'], 4)      # S08, S12 missed + S05 void + S09 vetoed
        self.assertNotIn('void', self.lin)

    def test_fault_flat_close_counted_as_win(self):
        self.assertEqual(self.lin['wins'], 4)        # S02, S03, S11 and the +0.05R flat close S07
        self.assertNotIn('flat', self.lin)

    def test_fault_same_bar_not_marked(self):
        self.assertNotIn('indeterminate', self.lin)


class After036(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ri = qj('scorer_new', "select dash.review_inputs(7)")
        cls.lin = cls.ri['trades_linear']['fable']
        cls.conv = cls.ri['trades_convexity']['fable']

    def test_closed_book_unchanged(self):
        # closed linear: S01 -1.40, S02 +1.50, S03 +0.60, S04 -1.00, S07 +0.05, S11 +2.00
        self.assertEqual(self.lin['closed'], 6)
        self.assertEqual(self.lin['cum_r'], 1.75)
        self.assertEqual((self.lin['open'], self.lin['open_r'], self.lin['pending']), (1, 0.5, 0))

    def test_stop_gap_books_its_full_loss(self):
        self.assertEqual(q('scorer_new', "select result_r from dash.trades where pid = 'S01'"), '-1.40')
        self.assertEqual(self.lin['losses'], 2)      # S01 and S04

    def test_wins_losses_flat_on_the_scorecard_band(self):
        self.assertEqual((self.lin['wins'], self.lin['losses'], self.lin['flat'], self.lin['closed_no_r']), (3, 2, 1, 0))
        self.assertEqual(self.lin['targets'], 2)     # S02, S11

    def test_void_is_not_missed_and_its_r_is_out(self):
        self.assertEqual((self.lin['missed'], self.lin['void'], self.lin['vetoed']), (2, 1, 1))
        # S05 carries -6.00 on a void row: cum_r above is 1.75, not -4.25

    def test_same_bar_r_at_the_stop_and_tagged(self):
        self.assertEqual(self.lin['indeterminate'], 1)
        rows = {r['pid']: r for r in self.ri['trades_closed_recently']}
        self.assertTrue(rows['S04']['indeterminate'])
        self.assertEqual(rows['S04']['result_r'], -1.0)
        self.assertEqual([p for p, r in rows.items() if r['indeterminate']], ['S04'])
        self.assertNotIn('S05', rows)                # a void card is not a closed card

    def test_same_bar_helper(self):
        f = "select dash.card_same_bar(%s)::int"
        self.assertEqual(q('scorer_new', f % "'closed-stop', 'stop; Indeterminate (same bar)', null, null, '{}'"), '1')
        self.assertEqual(q('scorer_new', f % "'closed-stop', 'stop', null, null, '{\"exit_note\":\"indeterminate (same bar)\"}'"), '1')
        self.assertEqual(q('scorer_new', f % "'closed-stop', 'stop', null, null, '{}'"), '0')
        self.assertEqual(q('scorer_new', f % "'open', 'indeterminate', null, null, '{}'"), '0')
        self.assertEqual(q('scorer_new', f % "null, null, null, null, null"), '0')

    def test_option_card_premium_is_one_r_and_stays_out_of_linear(self):
        c = self.conv
        self.assertEqual((c['cards'], c['settled'], c['scored'], c['cum_r']), (1, 1, 1, -1.0))
        self.assertEqual((c['says'], c['paid'], c['price']), (0.3, 0.0, 0.25))
        self.assertEqual(self.lin['cum_r'], 1.75)    # the option's -1R is not in the linear sum


class Cuts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.new = qj('scorer_new', read(CUTS))
        old = subprocess.run(['git', '-C', REPO, 'show', BASE_COMMIT + ':scripts/weekly_review/cuts.sql'], capture_output=True, text=True)
        cls.old = qj('scorer_new', old.stdout) if old.returncode == 0 and old.stdout.strip() else None

    def test_query_fits_the_prompt_builder(self):
        s = read(CUTS)
        self.assertNotIn('$j$', s); self.assertNotIn('`', s)

    def test_book(self):
        b = self.new['book']
        self.assertEqual((b['cards'], b['closed'], b['open'], b['missed'], b['void']), (11, 6, 1, 2, 1))
        self.assertEqual((b['wins'], b['targets'], b['cum_r'], b['same_bar']), (3, 2, 1.75, 1))

    def test_thin_edge(self):
        te = self.new['thin_edge']                   # closed with EV under +0.3R: S02 only
        self.assertEqual((te['closed'], te['wins'], te['targets'], te['cum_r']), (1, 1, 1, 1.5))

    def test_time_stop_is_a_win_but_not_a_target(self):
        row = [c for c in self.new['cuts'] if c['cut'] == 'class' and c['bucket'] == 'tactical'][0]   # S03 +0.60, S04 -1.00
        self.assertEqual((row['closed'], row['wins'], row['targets'], row['cum_r']), (2, 1, 0, -0.4))

    def test_same_bar_left_out_of_the_calibration_only(self):
        cal = self.new['calibration']
        self.assertEqual((cal['closed_with_p'], cal['same_bar_left_out']), (5, 1))
        # p and target: S01 .45/0, S02 .48/1, S03 .50/0, S07 .40/0, S11 .60/1 -> (.2025+.2704+.25+.16+.16)/5 = .2086
        self.assertEqual(cal['brier_target'], 0.209)
        self.assertEqual(sum(b['n'] for b in cal['bands']), 5)
        # avg p 48.6, target rate 40% -> +9 points
        self.assertEqual(cal['p_stated_minus_target_rate_pts'], 9)
        # ... and its R is still in every other cut: side long holds S01, S02, S04, S07, S11 = +1.15
        row = [c for c in self.new['cuts'] if c['cut'] == 'side' and c['bucket'] == 'long'][0]
        self.assertEqual((row['closed'], row['cum_r']), (5, 1.15))

    def test_28_day_counts_on_the_singapore_date(self):
        b = self.new['book']                         # S12 was written 07:30 SGT 28 days ago: inside the window
        self.assertEqual((b['cards_last_28d'], b['missed_or_void_last_28d']), (11, 3))

    def test_old_cuts_showed_the_faults(self):
        if self.old is None:
            self.skipTest('git or commit %s not available' % BASE_COMMIT)
        cal = self.old['calibration']
        self.assertEqual(cal['closed_with_p'], 6)    # the same-bar card S04 scored as a p miss
        self.assertEqual(cal['brier_target'], 0.224)  # (1.0429 + .3025) / 6
        if dates_agree('scorer_new'):                # outside 00:00-08:00 SGT the UTC and Singapore dates are one
            self.assertEqual((self.old['book']['cards_last_28d'], self.old['book']['missed_or_void_last_28d']), (10, 2))
        for k in ('cum_r', 'closed', 'wins', 'targets'):   # nothing else in the book line moved
            self.assertEqual(self.old['book'][k], self.new['book'][k])


class PromptBuilder(unittest.TestCase):
    def test_build(self):
        r = subprocess.run([sys.executable, '-I', os.path.join(REPO, 'scripts', 'weekly_review', 'build_prompt.py')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('same_bar_left_out', r.stdout)
        self.assertIn('<OWNER_EMAIL>', r.stdout)
        self.assertNotIn('first_seen is a UTC date', r.stdout)


if __name__ == '__main__':
    unittest.main()
