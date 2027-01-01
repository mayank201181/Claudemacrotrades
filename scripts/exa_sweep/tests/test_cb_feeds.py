"""Tests for cb_feeds.py. No network: urlopen is replaced by a function that fails the test if anything calls it.

    python3 -I scripts/exa_sweep/tests/test_cb_feeds.py -v

The samples in tests/samples/ are synthetic (see its README.txt). "Now" is 2026-12-09 13:30 UTC throughout.
"""
import sys
sys.dont_write_bytecode = True
import datetime as dt
import importlib.util
import io
import os
import subprocess
import time
import unittest
import urllib.request
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, '..', 'cb_feeds.py')
SAMPLES = os.path.join(HERE, 'samples')
spec = importlib.util.spec_from_file_location('cb_feeds', SCRIPT)
cb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cb)

NOW = dt.datetime(2026, 12, 9, 13, 30, tzinfo=dt.timezone.utc)


def _no_network(*a, **k):
    raise AssertionError('a test tried to open the network')


def feed(fid='t', bank='Fed', kind='xml', tz=cb.UTC, date_only=False):
    return (fid, bank, 'test feed', 'https://www.federalreserve.gov/feeds/t.xml', kind, tz, date_only)


def rss(items):
    body = ''.join('<item><title>%s</title><link>%s</link><pubDate>%s</pubDate></item>' % i for i in items)
    return ('<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>%s</channel></rss>' % body).encode()


def run(feeds, bodies, **kw):
    res = cb.gather(feeds, lambda f: bodies[f[0]]() if callable(bodies[f[0]]) else bodies[f[0]])
    return cb.build_block(res, NOW, feeds=feeds, **kw)


class Base(unittest.TestCase):
    def setUp(self):
        self._urlopen = urllib.request.urlopen
        urllib.request.urlopen = _no_network

    def tearDown(self):
        urllib.request.urlopen = self._urlopen


class Samples(Base):
    @classmethod
    def setUpClass(cls):
        res = cb.gather(cb.FEEDS, lambda f: cb.read_sample(SAMPLES, f[0]))
        cls.block = cb.build_block(res, NOW)
        cls.lines = cls.block.splitlines()
        cls.items = [l for l in cls.lines if l.count(' | ') == 4 and not l.startswith('Each line')]

    def test_frame(self):
        self.assertTrue(self.lines[0].startswith("CENTRAL BANKS, PRIMARY (the banks' own feeds; items of the last 36 hours to 2026-12-09 13:30 UTC / 2026-12-09 21:30 SGT)"))
        self.assertEqual(self.lines[-1], 'END CENTRAL BANKS, PRIMARY')
        self.assertIn('feeds: 11 of 17 answered; items: 14 shown', self.lines)
        self.assertIn('no feed: BoC, PBoC (English), MAS, BoT, BSP, BNM', self.lines)

    def test_every_item_is_bank_utc_sgt_title_url(self):
        self.assertEqual(len(self.items), 14)
        for l in self.items:
            bank, utc, sgt, title, url = l.split(' | ')
            self.assertIn(bank, cb.DOMAINS)
            self.assertRegex(utc, r'^\d{4}-\d{2}-\d{2} (\d{2}:\d{2} UTC|\(date only\))$')
            self.assertRegex(sgt, r'^\d{4}-\d{2}-\d{2} (\d{2}:\d{2} SGT|\(date only\))$')
            self.assertTrue(title and len(title) <= cb.TITLE_MAX)
            self.assertTrue(url.startswith('https://'))

    def test_times_convert(self):
        self.assertIn('Fed | 2026-12-08 19:00 UTC | 2026-12-09 03:00 SGT | Sample Board issues synthetic statement A | '
                      'https://www.federalreserve.gov/newsevents/pressreleases/sample20261208a.htm', self.items)
        self.assertTrue(any(l.startswith('ECB | 2026-12-08 07:30 UTC | 2026-12-08 15:30 SGT') for l in self.items))    # +0100
        self.assertTrue(any(l.startswith('BoJ | 2026-12-09 04:00 UTC | 2026-12-09 12:00 SGT') for l in self.items))    # +0900
        self.assertTrue(any(l.startswith('BoE | 2026-12-08 12:00 UTC') for l in self.items))                          # "Z"
        self.assertTrue(any(l.startswith('RBA | 2026-12-09 00:30 UTC | 2026-12-09 08:30 SGT') for l in self.items))    # ISO, +11:00, no seconds
        self.assertTrue(any(l.startswith('SNB | 2026-12-08 08:00 UTC') for l in self.items))                          # ISO, Z

    def test_time_without_zone_is_the_banks_own(self):
        self.assertTrue(any(l.startswith('RBI | 2026-12-09 13:00 UTC | 2026-12-09 21:00 SGT') for l in self.items))    # 18:30 IST

    def test_rbi_list(self):
        rbi = [l for l in self.items if l.startswith('RBI | ')]
        self.assertEqual(rbi, [
            'RBI | 2026-12-09 13:00 UTC | 2026-12-09 21:00 SGT | Sample Synthetic Press Release, time printed without a zone | https://www.rbi.org.in/press-releases/sample-1',
            'RBI | 2026-12-08 (date only) | 2026-12-08 (date only) | Sample synthetic release, only the day is known | https://www.rbi.org.in/press-releases/sample-2'])
        # an auction result has no page of its own
        got = cb.parse_rbi_json(b'{"items": [{"nid": 7, "title": "t", "slug": null, "date_iso": "2026-12-09T12:00:00"}]}', '', cb._tz(5.5))
        self.assertEqual(got[0][1], 'https://www.rbi.org.in/press-releases#7')
        for body in (b'<html>Request Rejected</html>', b'{}', b'{"items": []}', b'{"items": [{"title": "t", "slug": "s", "date_iso": null}]}', b'[]'):
            with self.assertRaises(cb.FeedError):
                cb.parse_rbi_json(body, '', cb._tz(5.5))
        by_id = {f[0]: f for f in cb.FEEDS}
        self.assertTrue(cb.live_url(by_id['rbi_press'], NOW).endswith('&content_type=press_releases&t=2026120913'))
        self.assertEqual(cb.live_url(by_id['fed_press'], NOW), by_id['fed_press'][3])

    def test_window_edge(self):
        self.assertIn('sample-edge-in.htm', self.block)
        self.assertNotIn('sample-edge-out.htm', self.block)
        self.assertNotIn('sample-nodate.htm', self.block)

    def test_item_dated_ahead_is_dropped(self):
        self.assertNotIn('sample-future', self.block)
        self.assertNotIn('sample-tomorrow', self.block)

    def test_date_only_feeds(self):
        self.assertIn('RBNZ | 2026-12-09 (date only) | 2026-12-09 (date only) | Sample synthetic decision, dated today in Wellington | '
                      'https://www.rbnz.govt.nz/news-and-events/news/2026/12/sample-today', self.items)
        self.assertNotIn('sample-old', self.block)
        self.assertTrue(any(l.startswith('BI | 2026-12-09 (date only)') for l in self.items))
        self.assertNotIn('sp_sample2', self.block)

    def test_no_body_text(self):
        self.assertNotIn('BODY TEXT', self.block)

    def test_link_on_another_site_is_dropped(self):
        self.assertNotIn('example.com', self.block)

    def test_same_page_in_two_feeds_is_one_item(self):
        self.assertEqual(self.block.count('sample20261208a.htm'), 1)

    def test_title_is_one_clean_line(self):
        l = [x for x in self.items if 'sample-messy.htm' in x][0]
        title = l.split(' | ')[3]
        self.assertTrue(title.startswith('Sample & entities, tags / pipes and a line break.'))
        self.assertTrue(title.endswith('...'))
        self.assertTrue(cb.TITLE_MAX - 5 <= len(title) <= cb.TITLE_MAX)
        self.assertNotIn('<', title)

    def test_links(self):
        self.assertIn('https://www.boj.or.jp/en/mopo/sample2612.htm', self.block)             # http made https
        self.assertIn('https://www.ecb.europa.eu/press/inter/', self.block)                   # "//press" mended
        self.assertIn('| Sample synthetic press release |', self.block)                       # SNB date prefix off

    def test_each_failing_bank_prints_one_feed_fail_line(self):
        fails = [l for l in self.lines if l.startswith('FEED FAIL ')]
        self.assertEqual([l.split()[2] for l in fails], ['Fed', 'BoE', 'SNB', 'BoK', 'RBI'])
        self.assertIn('FEED FAIL BoK (press releases: xml: no element found: line 1, column 162)', fails)        # cut-off file
        self.assertIn('FEED FAIL BoE (speeches: not a feed (root <html>))', fails)                               # error page, status 200
        self.assertIn('FEED FAIL SNB (speeches: not a feed (document type declaration))', fails)                 # entity bomb refused unparsed
        self.assertIn('FEED FAIL RBI (speeches: no sample; notifications: no sample)', fails)
        # a bank with one dead feed still shows its other feed's items
        self.assertTrue(any(l.startswith('SNB | ') for l in self.items))
        self.assertTrue(any(l.startswith('RBI | ') for l in self.items))
        self.assertTrue(any(l.startswith('BoE | ') for l in self.items))
        self.assertIn('RBA | 2026-12-09 09:45 UTC | 2026-12-09 17:45 SGT | Speech: Sample synthetic speech | https://www.rba.gov.au/speeches/2026/sample-sp.html', self.items)   # RSS 1.0 (RDF)


class Behaviour(Base):
    def test_a_hung_feed_costs_the_deadline_and_no_more(self):
        feeds = [feed('slow', 'Fed'), feed('fast', 'ECB')]
        feeds[1] = ('fast', 'ECB', 'press', 'https://www.ecb.europa.eu/rss/press.html', 'xml', cb.UTC, False)
        bodies = {'slow': lambda: time.sleep(30), 'fast': rss([('Quick one', 'https://www.ecb.europa.eu/a', 'Wed, 09 Dec 2026 10:00:00 GMT')])}
        t0 = time.monotonic()
        res = cb.gather(feeds, lambda f: bodies[f[0]]() if callable(bodies[f[0]]) else bodies[f[0]], deadline_s=0.5)
        self.assertLess(time.monotonic() - t0, 2.0)
        block = cb.build_block(res, NOW, feeds=feeds)
        self.assertIn('FEED FAIL Fed (test feed: no answer in 6 s)', block)
        self.assertIn('ECB | 2026-12-09 10:00 UTC | 2026-12-09 18:00 SGT | Quick one | https://www.ecb.europa.eu/a', block)

    def test_default_limits(self):
        self.assertEqual(cb.TIMEOUT_S, 6.0)
        self.assertLessEqual(cb.gather.__defaults__[0], 6.5)

    def test_any_exception_in_a_feed_is_one_line(self):
        def boom():
            raise RuntimeError('socket\nexploded ' + 'x' * 500)
        block = run([feed()], {'t': boom})
        fail = [l for l in block.splitlines() if l.startswith('FEED FAIL')]
        self.assertEqual(len(fail), 1)
        self.assertLess(len(fail[0]), 120)
        self.assertTrue(block.endswith('END CENTRAL BANKS, PRIMARY\n'))

    def test_caps(self):
        items = [('Item %02d' % i, 'https://www.federalreserve.gov/p/%d' % i, 'Wed, 09 Dec 2026 %02d:00:00 GMT' % (i % 13)) for i in range(12)]
        block = run([feed()], {'t': rss(items)})
        self.assertEqual(sum(1 for l in block.splitlines() if l.startswith('Fed | ')), 8)
        self.assertIn('items: 8 shown, 4 more left out by the cap', block)
        self.assertIn('Item 11', block)                      # 11:00, the newest, is kept ...
        self.assertNotIn('Item 00', block)                   # ... and 00:00, the oldest, is the one left out
        feeds = [feed('a', 'Fed'), ('b', 'ECB', 'press', 'https://www.ecb.europa.eu/rss/press.html', 'xml', cb.UTC, False)]
        eitems = [('E %d' % i, 'https://www.ecb.europa.eu/p/%d' % i, 'Wed, 09 Dec 2026 %02d:00:00 GMT' % i) for i in range(5)]
        block = run(feeds, {'a': rss(items), 'b': rss(eitems)}, max_items=10)
        self.assertEqual(sum(1 for l in block.splitlines() if l.count(' | ') == 4 and not l.startswith('Each')), 10)
        self.assertIn('items: 10 shown, 7 more left out by the cap', block)

    def test_quiet_bank_is_named(self):
        block = run([feed()], {'t': rss([('Old', 'https://www.federalreserve.gov/o', 'Tue, 01 Dec 2026 10:00:00 GMT')])})
        self.assertIn('nothing new: Fed', block)
        self.assertNotIn('FEED FAIL', block)

    def test_hours_option(self):
        body = rss([('Old', 'https://www.federalreserve.gov/o', 'Mon, 07 Dec 2026 14:00:00 GMT')])
        self.assertNotIn('| Old |', run([feed()], {'t': body}))
        self.assertIn('| Old |', run([feed()], {'t': body}, hours=48))

    def test_atom(self):
        body = (b'<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title>t</title><entry><title type="html">Atom one</title>'
                b'<link href="/newsevents/a.htm"/><updated>2026-12-09T08:00:00Z</updated><summary>BODY</summary></entry></feed>')
        block = run([feed()], {'t': body})
        self.assertIn('Fed | 2026-12-09 08:00 UTC | 2026-12-09 16:00 SGT | Atom one | https://www.federalreserve.gov/newsevents/a.htm', block)

    def test_parse_when(self):
        f = cb.parse_when
        self.assertEqual(f('Fri, 4 Dec 2026 21:30:00 GMT', cb.UTC), dt.datetime(2026, 12, 4, 21, 30, tzinfo=cb.UTC))
        self.assertEqual(f('2026-12-09T11:30+10:00', cb.UTC).astimezone(cb.UTC), dt.datetime(2026, 12, 9, 1, 30, tzinfo=cb.UTC))
        self.assertEqual(f('9 December 2026', cb.SGT), dt.datetime(2026, 12, 9, tzinfo=cb.SGT))
        self.assertEqual(f('2026-12-09 18:30:00', cb.SGT).astimezone(cb.UTC), dt.datetime(2026, 12, 9, 10, 30, tzinfo=cb.UTC))
        for bad in ('', None, 'soon', '2026-13-45', '31 Smarch 2026', 'Wed, 99 Dec 2026 18:30:00'):
            self.assertIsNone(f(bad, cb.UTC))

    def test_oversized_body_is_refused(self):
        class R:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, n): return b'x' * n
        urllib.request.urlopen = lambda *a, **k: R()
        with self.assertRaises(cb.FeedError):
            cb.http_get('https://www.federalreserve.gov/feeds/t.xml')

    def test_main_never_raises_and_returns_zero(self):
        old = cb.gather
        cb.gather = lambda *a, **k: (_ for _ in ()).throw(MemoryError('synthetic'))
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cb.main(['--now', '2026-12-09T13:30:00Z'])
        finally:
            cb.gather = old
        self.assertEqual(rc, 0)
        self.assertEqual(buf.getvalue(), 'CENTRAL BANKS, PRIMARY\nFEED FAIL all (MemoryError: synthetic)\nEND CENTRAL BANKS, PRIMARY\n')

    def test_registry(self):
        ids = [f[0] for f in cb.FEEDS]
        self.assertEqual(len(ids), len(set(ids)))
        for fid, bank, what, url, kind, tz, date_only in cb.FEEDS:
            self.assertTrue(url.startswith('https://'))
            self.assertTrue(cb._on_domain(url, bank), url)
            self.assertIn(kind, cb.PARSERS)
            self.assertIn(bank, cb.BANK_ORDER)
        # the sixteen banks asked for are each either read or named as having no feed
        named = {f[1] for f in cb.FEEDS} | {b for b, _ in cb.NO_FEED}
        self.assertEqual(named, set(cb.BANK_ORDER))
        self.assertEqual(len(cb.BANK_ORDER), 16)


class SweepPrompt(unittest.TestCase):
    def test_prompt_runs_the_script_and_appends_its_block(self):
        with open(os.path.join(HERE, '..', 'sweep_prompt.txt'), encoding='utf-8') as f:
            p = f.read()
        self.assertIn('timeout 25 python3 -I /mnt/project-files/exa_sweep/cb_feeds.py > cb_block.txt', p)
        self.assertIn('cat cb_block.txt >> exa_sweep_latest.txt', p)
        self.assertIn('"END CENTRAL BANKS, PRIMARY"', p)
        self.assertLess(p.index('STEP 1b.'), p.index('STEP 2.'))
        self.assertTrue(p.startswith('EXA OVERNIGHT OFFICIAL-ANNOUNCEMENT SWEEP'))
        self.assertIn('EXA SWEEP built: <NOW> SGT', p)          # R40 reads this first line; unchanged
        self.assertIn('Hard cap: 2 + 15 + 3 = 20 Exa calls', p)  # the block adds no Exa call

    def test_exa_refused_keeps_the_free_feeds_and_labels_the_gap(self):
        with open(os.path.join(HERE, '..', 'sweep_prompt.txt'), encoding='utf-8') as f:
            p = f.read()
        self.assertIn('always run STEP 1b, always write the whole file of STEP 5', p)
        self.assertIn('"EXA UNREACHABLE: <the error> | not checked: ', p)
        self.assertNotIn('single body line', p)               # the old text dropped the central banks block


class CommandLine(unittest.TestCase):
    def test_offline_run_prints_the_block_and_exits_zero(self):
        env = dict(os.environ, HTTPS_PROXY='http://127.0.0.1:9', https_proxy='http://127.0.0.1:9')     # nothing listens there
        r = subprocess.run([sys.executable, '-I', SCRIPT, '--from-dir', SAMPLES, '--now', '2026-12-09T13:30:00Z'],
                           capture_output=True, text=True, timeout=30, env=env)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stderr, '')
        self.assertTrue(r.stdout.startswith('CENTRAL BANKS, PRIMARY'))
        self.assertTrue(r.stdout.endswith('END CENTRAL BANKS, PRIMARY\n'))
        self.assertEqual(r.stdout.count('\nFEED FAIL '), 5)

    def test_live_path_with_no_route_fails_every_feed_fast(self):
        env = dict(os.environ, HTTPS_PROXY='http://127.0.0.1:9', https_proxy='http://127.0.0.1:9')     # a closed local port, not the network
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, '-I', SCRIPT], capture_output=True, text=True, timeout=30, env=env)
        self.assertLess(time.monotonic() - t0, 9.0)
        self.assertEqual(r.returncode, 0)
        self.assertIn('feeds: 0 of 17 answered; items: 0 shown', r.stdout)
        self.assertEqual(r.stdout.count('\nFEED FAIL '), 10)                                           # one line a bank
        self.assertTrue(r.stdout.endswith('END CENTRAL BANKS, PRIMARY\n'))


if __name__ == '__main__':
    unittest.main()
