"""Offline Chromium check. Run with python tests/test_asiaflows_history_browser.py."""
import base64
from copy import deepcopy
import datetime as dt
import gzip
import json
from pathlib import Path
import re
import unittest
from urllib.parse import parse_qs, urlsplit

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # The daily job does not install a browser.
    sync_playwright = None

SITE = Path(__file__).resolve().parents[1] / "site"
LOOKS = ("1Y", "2Y", "5Y", "10Y", "20Y", "Max")
ID = "kr_foreign_kospi"
SHORT = "kr_res_us_equity"
WEEK = "jp_nonres_equity"
AS_OF = "2026-12-24"
PEAK = "2026-03-24"


def fixture():
    """All flows, moves and private bars here are generated."""
    panel = dict(id=ID, name="Foreigners in KOSPI", country="Korea", ccy="KRW", freq="daily",
                 as_of=AS_OF, last=75, sum_short=-4200, sum_mid=11200, sum_long=-55000,
                 pct_last=12, pct_short=2, pct_mid=66, pct_long=6, n_short=5,
                 fx_sign=1, read="Latest -4.2bn (2nd pct since 2019-01).")
    live = dict(built_at="2026-12-27T01:10:00Z", series=[panel])
    ranks = dict(as_of=AS_OF, first="2005-01-03", windows={})
    history = dict(version=1, id=ID, as_of=AS_OF, first="2005-01-03", sources=["Generated from 2005-01-03."],
                   gaps=2, index="KOSPI", fx="KRW", unit="%", index_first="2005-01-03", noon_first="2005-01-03",
                   ny_first="2024-03-13", chart=dict(index="KOSPI", fx="USDKRW"), windows={})

    def band(n):
        ix = [[-1.1, 40, n, -1.2, 44, n, -1.1], [.4, 50, n, .3, 51, n, .4], [.18, 53, n, .32, 59, n, .12]]
        fx = [[.07, 58, n, .08, 40, n, .07]] * 3
        return dict(days=n*2, share=n/10, times=n, ix=ix, fx=fx, same=[n, 73, n, 55], verdict="none")

    for width, amount, size, pct, b in [(1, 75, 2, 90, 8), (5, -4200, 3.1, 97, 4),
                                         (20, 11200, 4, 99, 9), (60, -55000, .7, 42, 1)]:
        p = {look: pct if look == "Max" else 43 for look in LOOKS}
        ranks["windows"][width] = dict(sum=amount, size=size, pct=p)
        event = [PEAK, "2026-03-18", 3242, 3.7, 6, 1.2, .8, -.4, 1, .5, 0, "2025-09-03", .4, .2, .1, -.7,
                 None, None, "2026-03-13", "2026-03-27"]
        old = ["2015-08-24", "2015-08-18", -3150, 4.2, 3, 0, 2, 0, 0, .02, 0, None, None, None, None, None]
        looks = {look: dict(first="2005-01-03" if look == "Max" else "2025-12-24", pct=p[look], dollar_pct=86,
                            n=129, dollar_n=142, b=[band(41 if i < 9 else 7) for i in range(10)], all=band(450))
                 for look in LOOKS}
        history["windows"][width] = dict(sum=amount, size=size, band=b, looks=looks, events=[old, event],
                                          during=[0, .42] if width == 5 else [None, None])
    return live, dict(version=1, lines={ID: ranks}), history


def extra_lines(live, ranks, history):
    panel = live["series"][0]
    short = deepcopy(history)
    short.update(id=SHORT, first="2026-01-01", index="SPX", chart=dict(index="SPX", fx="USDKRW"))
    for width, w in short["windows"].items():
        w.update(size=None, band=None, events=[])
        for look in w["looks"].values():
            look.update(first=short["first"], pct=None, n=37)
    live["series"].append(dict(panel, id=SHORT, name="Koreans buying US stocks", sum_long=None))
    short["windows"][60]["sum"] = None
    ranks["lines"][SHORT] = dict(first=short["first"], as_of=AS_OF, windows={
        width: dict(sum=w["sum"], size=None, pct={look: None for look in LOOKS})
        for width, w in short["windows"].items()})

    weekly = deepcopy(history)
    weekly.update(id=WEEK, index="N225", fx="JPY", as_of="2026-12-19", known=AS_OF, chart=dict(index="N225", fx="USDJPY"))
    weekly["windows"] = {w: weekly["windows"][d] for w, d in [(1, 1), (4, 5), (13, 20)]}
    for w in weekly["windows"].values():
        event = w["events"][0]
        event[:2] = ["2026-03-21", "2026-02-28"]
        # Saturday report with a Friday index holiday. The two chart days differ.
        w["events"] = [event + ["2026-03-19", "2026-03-20"]]
    live["series"].append(dict(panel, id=WEEK, name="Foreigners in Japanese stocks", ccy="JPY", country="Japan",
                               freq="weekly", as_of=weekly["as_of"], n_short=1, sum_short=75,
                               sum_mid=-4200, sum_long=11200))
    # Different as_of even with matching sums must suppress the table rank.
    ranks["lines"][WEEK] = dict(as_of="2026-12-12", first=history["first"], windows={
        w: ranks["lines"][ID]["windows"][d] for w, d in [(1, 1), (4, 5), (13, 20)]})
    return {ID: history, SHORT: short, WEEK: weekly}


def bars():
    dates = [dt.date(2026, 1, 1) + dt.timedelta(days=i) for i in range(181)]
    days = [d.isoformat() for d in dates if d.weekday() < 5]
    n = len(days)
    meta = [dict(id=k, name=k, asset_class="FX" if k.startswith("USD") else "Equities", unit="price",
                 rows=n, first=days[0], last=days[-1], sha256="b"*64) for k in ("KOSPI", "USDKRW", "N225", "USDJPY")]
    data = dict(d=days, o=[None]*n, h=[None]*n, l=[None]*n, c=[50 + (j % 10) / 10 for j in range(n)])
    return dict(version=1, series=meta), data


def desk(browser, width, dark, shared, live, rank, details, *, preview=False, scan=None):
    """Exercise app.js from a cold start, with only the test server and generated data."""
    page = browser.new_page(viewport=dict(width=width, height=844), color_scheme="dark" if dark else "light")
    page.set_default_timeout(6000)
    page.add_init_script("""
      localStorage.setItem('tab','asiaflows');
      localStorage.setItem('theme2',matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
      Date.now = () => Date.parse('2026-12-27T02:00:00Z');
      window.DASH_CONFIG = {};
      const session = {user:{id:'test'},access_token:'fixture'};
      window.sdkCalls = 0;
      window.supabase = {createClient: () => { window.sdkCalls++; return {
        auth: {getSession:async () => { window.sdkCalls++; return {data:{session}}; },onAuthStateChange() {}},
        rpc:async name => ({data:name === 'dash_all_access' ? 'approved' :
          ['dash_index','dash_share_all'].includes(name) ? {digests:[],book:{}} : []})
      }; }};
    """)
    html = re.sub(r"<script[^>]*></script>|<link[^>]*>", "", (SITE / "index.html").read_text())
    html = html.replace("</head>", '<script src="app.js"></script><link rel="stylesheet" href="style.css"></head>')
    html = html.replace("</body>", '<script src="asiaflows.js"></script><script src="chart-data.js"></script></body>')
    index, data = bars()
    requests, errors = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def route(r):
        url = urlsplit(r.request.url)
        path = url.path
        requests.append(path)
        if url.hostname == "desk.invalid":
            if path == "/":
                return r.fulfill(content_type="text/html", body=html)
            if path == "/api/history/read":
                assert not shared and r.request.headers.get("authorization") == "Bearer fixture"
                k = parse_qs(url.query).get("id", [None])[0]
                return r.fulfill(json=dict(data, id=k) if k else index)
            if path in ("/app.js", "/style.css", "/asiaflows.js", "/asiaflows-history.js",
                        "/asiaflows-scan.js", "/asiaflows-scan.css",
                        "/chart-data.js", "/history-chart.js") or path.endswith("/lightweight-charts.standalone.production.js"):
                return r.fulfill(path=SITE / path.lstrip("/"))
        if url.hostname == "raw.githubusercontent.com":
            assert not {"authorization", "referer", "cookie"}.intersection(r.request.headers)
            if path.endswith("/asiaflows.json"):
                return r.fulfill(json=live)
            if path.endswith("/flows_scan.json") and scan is not None:
                return r.fulfill(json=scan)
            if path.endswith("/flows_rank.json"):
                return r.fulfill(json=rank)
            if "/flows_history/" in path:
                payload = details[Path(path).stem]
                if dark:
                    blob = base64.b64encode(gzip.compress(json.dumps(payload).encode())).decode()
                    return r.fulfill(json=dict(version=1, gzip=blob))
                return r.fulfill(json=payload)
        return r.fulfill(status=404)

    page.route("**/*", route)
    args = (["view=all", "k=fixture"] if shared else []) + (["flowscan=1"] if preview else [])
    page.goto("https://desk.invalid/" + ("?" + "&".join(args) if args else ""))
    page.locator(".asf-cell").first.wait_for()
    return page, requests, errors


@unittest.skipUnless(sync_playwright, "Browser check requires Playwright and Chromium")
class HistoryBrowser(unittest.TestCase):
    def test_history(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                for width in (390, 1280):
                    for dark in (False, True):
                        with self.subTest(width=width, dark=dark):
                            self.check_view(browser, width, dark)
            finally:
                browser.close()

    def check_view(self, browser, width, dark):
        live, ranks, history = fixture()
        details = extra_lines(live, ranks, history)
        page, requests, errors = desk(browser, width, dark, False, live, ranks, details)

        def fits():
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            clipped = page.locator(".asf-grid, .asf-cell, .asf-rank, .asf-sheet, .asf-sheet :is(td, th, button)").evaluate_all(
                "els => els.filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.slice(0,80))")
            self.assertEqual(clipped, [])

        row = page.locator(f'tr[data-id="{ID}"]')
        cell = row.locator('[data-window="5"]')
        sheet = page.locator(".asf-sheet")
        chart = page.locator(".history-chart")
        page.locator(".asf-rarest").first.wait_for()
        self.assertFalse(any("history" in path for path in requests))
        self.assertIn("3.1x usual, 97th", cell.text_content())
        self.assertIn("5-day", cell.get_attribute("aria-label"))
        self.assertEqual(row.locator(".asf-rare").count(), 3)
        self.assertEqual(row.locator(".asf-rarest").count(), 1)
        self.assertTrue(row.evaluate("""r => {
            const badge = getComputedStyle(r.querySelector('.asf-rare'));
            const strong = getComputedStyle(r.querySelector('.asf-rarest'));
            return badge.color === strong.backgroundColor && badge.backgroundColor !== strong.backgroundColor &&
              ![...r.querySelectorAll('.asf-cell span')].some(s => getComputedStyle(s).color === badge.color);
        }"""))
        self.assertNotIn("2nd pct", page.locator(".asf-read").first.text_content())
        fits()
        cell.press("Enter")
        sheet.locator(".asf-bands").wait_for()
        self.assertIn("Foreigners sold $4.20bn", sheet.text_content())
        self.assertIn("No difference that stands out", sheet.text_content())
        self.assertIn("41 separate cases", sheet.text_content())
        self.assertIn("Dollars 86th", sheet.text_content())
        self.assertIn("KOSPI 0.00% · KRW vs USD +0.42%", sheet.text_content())
        self.assertEqual(sheet.locator("[aria-current]").get_attribute("data-band"), "4")
        self.assertIn("few cases", sheet.locator('[data-band="9"]').text_content())
        self.assertTrue(sheet.locator('[data-band="9"]').evaluate(
            "r => getComputedStyle(r).color === getComputedStyle(r.querySelector('small')).color"))
        self.assertEqual(sheet.evaluate("d => d.clientHeight === innerHeight && d.clientWidth === innerWidth"), width == 390)
        self.assertIn("+0.18%", sheet.locator("[aria-current]").text_content())
        self.assertIn("+0.32%", sheet.locator("[aria-current]").text_content())
        self.assertEqual(sheet.locator(".asf-dates button").all_text_contents(), ["24 Mar 2026", "24 Aug 2015"])
        self.assertIn("Episode from 13 Mar 2026 to 27 Mar 2026", sheet.text_content())
        self.assertFalse(any("/api/" in path for path in requests))
        fits()

        def select(group, name):
            sheet.get_by_role("group", name=group).get_by_role("button", name=name, exact=True).click()

        # The earlier event is outside private chart coverage. No substitution.
        sheet.locator(".asf-dates button").last.click()
        sheet.get_by_text("No chart on this date").wait_for()
        self.assertEqual(chart.count(), 0)
        select("Window", "20d")
        self.assertEqual(sheet.locator("[aria-current]").get_attribute("data-band"), "9")
        self.assertNotIn("During this window", sheet.text_content())
        select("Window", "5d")
        select("Lookback", "1Y")
        self.assertEqual(sheet.locator(".asf-dates button").count(), 1)
        self.assertIn("43%", sheet.locator(".asf-summary").text_content())
        select("Period", "Next 2d")
        self.assertIn("+0.40%", sheet.locator("[aria-current]").text_content())
        select("Statistic", "% up")
        self.assertIn("50%", sheet.locator("[aria-current]").text_content())
        select("Market", "Next 5 reports")
        self.assertIn("73%", sheet.locator("[aria-current]").text_content())
        for name in ("KOSPI", "KRW"):
            select("Market", name)
            sheet.locator(".asf-dates button").first.click()
            chart.locator('[data-state="ready"]').wait_for()
            self.assertEqual(chart.locator("time").get_attribute("datetime"), PEAK)
            self.assertEqual(chart.locator("h2").text_content(), "KOSPI" if name == "KOSPI" else "USDKRW")
            self.assertIn("Daily", chart.locator("[data-frame]").text_content())
            page.go_back()
            chart.wait_for(state="detached")
            self.assertTrue(sheet.is_visible())
        page.go_back()
        sheet.wait_for(state="detached")
        self.assertTrue(cell.evaluate("e => e === document.activeElement"))
        self.assertIn("43rd", cell.text_content())
        short = page.locator(f'tr[data-id="{SHORT}"]')
        self.assertIn("Only since 1 Jan 2026", short.text_content())
        self.assertIn("live pct 2", short.locator('[data-window="5"]').text_content())
        short.locator('[data-window="5"]').press("Space")
        sheet.locator(".asf-bands").wait_for()
        self.assertIn("History too short", sheet.text_content())
        self.assertEqual(sheet.locator("[aria-current]").count(), 0)
        select("Window", "60d")
        self.assertIn("No complete sum", sheet.text_content())
        fits()
        page.keyboard.press("Escape")
        sheet.wait_for(state="detached")
        week = page.locator(f'tr[data-id="{WEEK}"]')
        self.assertEqual(week.locator(".asf-cell").count(), 3)
        self.assertEqual(week.locator(".asf-rank").all_text_contents(), ["—"]*3)
        week.locator('[data-window="4"]').click()
        sheet.locator(".asf-bands").wait_for()
        self.assertIn("in 4 weeks", sheet.text_content())
        self.assertIn("Available 24 Dec 2026", sheet.text_content())
        self.assertEqual(sheet.locator('[aria-label="Window"] button').all_text_contents(), ["1w", "4w", "13w"])
        fits()
        self.assertIn("Chart 19 Mar 2026", sheet.text_content())
        select("Episodes", "JPY")
        self.assertIn("Chart 20 Mar 2026", sheet.text_content())
        sheet.locator(".asf-dates button").first.click()
        chart.locator('[data-state="ready"]').wait_for()
        self.assertEqual(chart.locator("time").get_attribute("datetime"), "2026-03-20")
        self.assertEqual(chart.locator("h2").text_content(), "USDJPY")
        page.go_back()
        chart.wait_for(state="detached")
        page.go_back()
        sheet.wait_for(state="detached")
        if width == 390 and not dark:
            # A wrong chart id or a stale detail must never show as this window.
            history["chart"]["index"] = "USDJPY"
            history["windows"][5]["sum"] += 1
            before = requests.count("/api/history/read")
            cell.click()
            sheet.locator(".asf-bands").wait_for()
            self.assertIn("No matching history", sheet.text_content())
            self.assertEqual(sheet.locator("[aria-current]").count(), 0)
            self.assertIn("No daily chart", sheet.text_content())
            self.assertEqual(sheet.locator(".asf-dates button").count(), 0)
            self.assertEqual(requests.count("/api/history/read"), before)
        self.assertEqual(errors, [])
        page.close()

        ranks["lines"][ID]["windows"][5]["sum"] += 1
        page, requests, errors = desk(browser, width, dark, True, live, ranks, {ID: history})
        page.locator(".asf-rarest").first.wait_for()
        self.assertEqual(page.locator('[data-window="5"] .asf-rank').first.text_content(), "—")
        initial = page.evaluate("window.sdkCalls")
        page.locator('[data-window="5"]').first.click()
        page.get_by_text("The chart needs the desk login", exact=False).first.wait_for()
        self.assertEqual(page.locator(".asf-dates button").count(), 0)
        self.assertFalse(any("/api/" in path for path in requests))
        self.assertEqual(page.evaluate("window.sdkCalls"), initial)
        self.assertEqual(errors, [])
        page.close()


if __name__ == "__main__":
    unittest.main()
