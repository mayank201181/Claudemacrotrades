"""Validate the indicator tab's real mobile layout under Chromium.

python tests/technicals/technicals_layout.py --sample sample_out --style site/style.css
"""

import argparse
import re
import json
import shutil
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/technicals-data/"


def fits(page):
    """The chip rail may scroll; the document, controls and data tables must fit."""
    metrics = page.evaluate("""() => ({
        outer: document.documentElement.scrollWidth, width: innerWidth,
        // Wide tables that scroll inside their own wrapper (Market overview) are measured by the wrapper.
        sections: [...document.querySelectorAll('.ti table:not(.ti-ov-wrap table),.ti-ov-wrap,.ti-heading,.ti-nav,.ti-tallies')]
            .map(el => [el.getBoundingClientRect().left, el.getBoundingClientRect().right])
    })""")
    assert metrics["outer"] <= metrics["width"], metrics
    assert all(left >= 0 and right <= metrics["width"] + 1 for left, right in metrics["sections"]), metrics


def trend_case(page, theme):
    """Exercise the shared sheet with generated responses and real two-finger input."""
    from a52_mobile import close_sheet, gestures

    site = ROOT / "site"
    errors, calls = [], []
    page.on("pageerror", lambda error: errors.append(error.name))
    days = [(date(2000, 1, 3) + timedelta(days=i)).isoformat() for i in range(650)
            if (date(2000, 1, 3) + timedelta(days=i)).weekday() < 5]
    cut, last = days[70], days[-1]
    stamp = last + "T23:00:00Z"
    build = "a" * 20
    bars = [[day, i+3, i+5, i+1, i+4] for i, day in enumerate(days)]
    assets = [dict(id=x, daily=last, status="fresh", group="Indices")
              for x in ("SPX", "N225", "NDX", "EUR5YESTR")]
    rows = [dict(asset=x, cls=cls, as_of=stamp, last_bar_date=last, status="fresh",
                 sessions_behind=0, line="Generated row", short="Trend up", ages={"short": {"days": 4}},
                 grid={"mom": 2, "score": 3, "gaps": {"20_100": {"atr": 1, "pct": 95}},
                       "flips": {"5_35": {"atr": 2, "to": -1, "pct": -2}}})
            for x, cls in [("NKY", "equities"), ("NDX_SPX", "ratio"), ("EUR5YESTR", "rates")]]
    files = {"labels.json": dict(generated_utc=stamp, run_date=last, rows=[]),
             "ta_summary.json": dict(schema=1, as_of=stamp, n_rows=len(rows), rows=rows),
             "indicators.json": dict(schema=1, build_id=build, studies=[], assets=assets),
             "h4.json": {"assets": {}}}
    signed_out = False
    meta = dict(id="N225", sha256="d"*64, rows=len(days), first=days[0], last=last,
                source="Yahoo Finance", asset_class="Equities", sub_class="Index", unit="price")

    def route(r):
        u = urlsplit(r.request.url)
        if u.hostname == "raw.githubusercontent.com":
            assert "authorization" not in r.request.headers
            key = u.path.split("/")[-1]
            calls.append(key)
            return r.fulfill(json=files[key], headers={"Access-Control-Allow-Origin": "*"})
        assert u.hostname == "desk.test"
        if u.path == "/":
            return r.fallback()
        if u.path == "/api/technicals/candles":
            q = r.request.post_data_json
            calls.append(q["asset"])
            assert q["build"] == build and q["frame"] == "D"
            if signed_out:
                assert "authorization" not in r.request.headers
                return r.fulfill(status=401, json={})
            assert "authorization" in r.request.headers
            native = bars[70:]
            if "study" in q:
                # A saved study has no entries before the Technicals boundary.
                assert q["study"] == "rsi" and q["horizon"] == "ALL"
                return r.fulfill(json=dict(**q, dates=days[70:], reading=[55]*len(native),
                                           lines={}, events={}))
            feed = dict(**q, unit="points", bars=native, visibleFrom=days[-130],
                        available={"D": ["1M", "6M", "1Y"], "W": []}, status="fresh")
            if q["horizon"] == "ALL":
                feed.update(visibleFrom=cut)
            elif q["horizon"] == "20Y":
                feed.update(horizon="1Y", visibleFrom=days[-260])
            if q["asset"] == "EUR5YESTR":
                feed.update(unit="bp", bars=[[d, None, None, None, c] for d, _, _, _, c in native],
                            printSessions=[[*row, 5] for row in native[-130:]])
            return r.fulfill(json=feed)
        if u.path == "/api/history/read":
            assert "authorization" in r.request.headers
            if not u.query:
                return r.fulfill(json={"version": 1, "series": [meta]})
            assert parse_qs(u.query) == {"id": [meta["id"]], "sha": [meta["sha256"]]}
            return r.fulfill(json=dict(id=meta["id"], **dict(zip("dohlc", zip(*bars)))))
        assert u.path == "/chart-tapes.js" or u.path.startswith("/vendor/lightweight-charts-")
        return r.fulfill(path=site / u.path[1:], content_type="application/javascript")

    page.route("**/*", route)
    page.goto("https://desk.test/")
    page.add_style_tag(path=site / "style.css")
    for name in ("trend", "chart-data", "technical-chart-studies", "technical-charts", "technicals"):
        page.add_script_tag(path=site / (name + ".js"))
    page.evaluate("""theme => {
      document.documentElement.dataset.theme=theme;
      const session={user:{id:'local'},access_token:'fixture'};
      MacroDeskChartData.configure({auth:{getSession:async()=>({data:{session}})}});
      MacroDeskTrend.render(document.querySelector('#scoresBody'),{
        esc:String, active:()=>true, store:()=>'', rpc:async()=>({})
      });
    }""", theme)
    sheet = page.locator("dialog.tc-sheet[open]")
    chart = sheet.locator(".tc-chart")

    def no_scroll():
        assert page.evaluate("""() => [document.documentElement,
          ...document.querySelectorAll('.dr-expand,.tc-sheet,.tc-chart,.tc-horizons')]
          .every(el=>el.scrollWidth <= el.clientWidth + 1)""")

    def ready():
        expect(chart).to_have_attribute("data-state", "ready")
        expect(chart.locator("[data-tc-horizon]")).to_have_count(9)
        assert chart.locator("[data-tc-horizon]").evaluate_all(
            "buttons=>new Set(buttons.map(b=>b.offsetTop)).size<=2")
        assert sheet.evaluate("el=>el.offsetHeight<=innerHeight && el.offsetWidth<=innerWidth")
        no_scroll()

    row = page.locator('[data-desk-asset="NKY"]')
    expect(row).to_be_visible()
    assert "indicators.json" not in calls
    no_scroll()
    row.tap()
    trigger = page.get_by_role("button", name="Open NKY chart")
    expect(trigger).to_be_visible()
    expect(sheet).to_have_count(0)
    no_scroll()
    assert "N225" not in calls
    trigger.tap()
    ready()
    expect(sheet.locator("h2")).to_have_text("N225")
    expect(chart.locator('[data-tc-frame="D"]')).to_have_attribute("aria-pressed", "true")
    expect(chart.locator('[data-tc-horizon="6M"]')).to_have_attribute("aria-pressed", "true")
    gestures(page, page.context.new_cdp_session(page), chart)
    chart.locator("[data-tc-overlay=trend]").tap()
    expect(chart.locator("[data-quote-study]")).to_have_count(5)
    for horizon in ("20Y", "ALL"):
        chart.locator(f'[data-tc-horizon="{horizon}"]').tap()
        ready()
        expect(chart.locator(f'[data-splice="{cut}"]')).to_be_visible()
        # fitContent can round the left edge to the second bar on some Chromium builds.
        expect(chart.locator(".tc-window")).to_contain_text(re.compile("^(" + days[0] + "|" + days[1] + ")"))
        expect(chart.locator(".tc-source-note")).to_contain_text("Historical data")
        ranges = chart.locator(".tc-coverage")
        if horizon == "ALL":
            ranges.locator("summary").tap()
            expect(ranges).to_contain_text(f"Technicals · {len(bars[70:])} bars · {cut} – {last}")
            expect(ranges).to_contain_text(f"Historical data · {len(days)} indexed · {days[0]} – {last}")
            no_scroll()
        else:
            expect(ranges).to_be_hidden()
            chart.locator(".tc-study-picker summary").tap()
            chart.locator("[data-tc-study=rsi]").tap()
        expect(chart.locator("[data-quote-study=rsi]")).to_be_visible()
        expect(chart.locator("[data-tc-study-retry]")).to_have_count(0)
    close_sheet(page, history=True)
    expect(trigger).to_be_focused()
    expect(page.locator(".tg-more")).to_be_visible()
    for symbol, text in (("NDX_SPX", "Close-only ratio"), ("EUR5YESTR", "DTCC 5Y print median")):
        page.locator(f'[data-desk-asset="{symbol}"]').tap()
        page.locator(f'[data-chart="{symbol}"]').tap()
        ready()
        expect(chart).to_contain_text(text)
        if symbol == "NDX_SPX":
            expect(chart.locator(".tc-quote b")).to_have_count(1)
            expect(chart.locator(".tc-study-picker")).to_be_hidden()
        else:
            expect(chart.locator(".tc-unit")).to_contain_text("Yield axis %")
        close_sheet(page)
    signed_out = True
    page.evaluate("MacroDeskChartData.configure(null)")
    trigger.tap()
    expect(chart).to_have_attribute("data-state", "signin")
    expect(chart.get_by_role("link", name="Open desk sign-in")).to_be_visible()
    expect(chart.locator("[data-tc-retry]")).to_have_count(0)
    close_sheet(page, history=True)
    no_scroll()
    assert not errors, errors


def check(sample, style, executable):
    catalog = json.loads((sample / "indicators.json").read_text())
    titles = {s["id"]: s["name"] for s in catalog["studies"]}
    css = style.read_text()
    suffix = (ROOT / "site/style.css.append").read_text()
    if not css.endswith(suffix):
        css += "\n" + suffix
    script = (ROOT / "site/technicals.js").read_text()
    panels = []

    def route(request):
        url = request.request.url
        if url == "https://desk.test/":
            request.fulfill(content_type="text/html", body=(
                '<!doctype html><html lang="en"><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width, initial-scale=1"></head>'
                '<body><main><section id="view-scores"><div id="scoresBody"></div></section></main></body></html>'))
        elif url.startswith(BASE):
            file = sample / unquote(urlsplit(url[len(BASE):]).path)
            request.fulfill(content_type="application/json", body=file.read_bytes(),
                            headers={"Access-Control-Allow-Origin": "*"})
        else:
            raise AssertionError("Unexpected request to " + url)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, headless=True)
        for theme in ("light", "dark"):
            context = browser.new_context(viewport={"width": 390, "height": 844},
                                          is_mobile=True, has_touch=True, color_scheme=theme)
            page = context.new_page()
            page.route("**/*", route)
            page.goto("https://desk.test/")
            page.add_style_tag(content=css)
            page.add_script_tag(content=script)
            page.evaluate("theme => document.documentElement.dataset.theme = theme", theme)
            page.evaluate("""window.MacroDeskTechnicals.render(document.querySelector('#scoresBody'), {
                esc: s => {const el=document.createElement('span'); el.textContent=s; return el.innerHTML.replaceAll('"','&quot;');},
                active: () => true})""")
            assert page.locator("html").evaluate("el=>getComputedStyle(el).colorScheme") == theme
            expect(page.locator(".ti-intro h2")).to_have_text("Confluence")
            for side in ("bull", "bear", "fresh"):
                expect(page.locator(f'[data-block="{side}"]')).to_be_visible()
            fits(page)
            for heading in page.locator(".ti-leaders thead th:nth-child(-n+5)").all():
                assert heading.evaluate("""el => {
                    const range=document.createRange(); range.selectNodeContents(el);
                    return range.getClientRects().length === 1;
                }"""), f"Header wraps at iPhone width: {heading.inner_text()}"
            for study in ("rsi", "ichimoku", "outside"):
                if study == "outside":
                    page.locator('[data-frame="W"]').click()
                page.locator(f'[data-study="{study}"]').click()
                expect(page.locator(".ti-intro h2")).to_have_text(titles[study])
                if study == "rsi":
                    page.locator('[data-group="FX G10"]').click()
                for key in ("high", "low", "flags"):
                    page.locator(f'[data-jump="{key}"]').click()
                    expect(page.locator(f'[data-block="{key}"] h3')).to_be_focused()
                fits(page)
                first_row = page.locator('[data-block="high"] tr[data-row]').first
                if first_row.count():
                    assert first_row.evaluate("el => getComputedStyle(el).display") == "grid"
                if study == "rsi":
                    page.locator('[data-group="All"]').click()
            for symbol in ("EURUSD", "SPX", "US10Y"):
                page.locator("[data-picker]").select_option(symbol)
                expect(page.locator("[data-card-title]")).to_contain_text(symbol)
                table = page.locator(".ti-card-table")
                expect(table.locator("tbody tr")).to_have_count(len(titles))
                history = table.locator("summary").first
                history.click()
                assert history.evaluate("el => el.parentElement.open")
                fits(page)
            trend_case(page, theme)
            panels.append({"trend_chart": "PASS", "theme": theme, "views": ["Confluence", "RSI", "Ichimoku", "Outside bar (W)",
                                                     "EURUSD", "SPX", "US10Y"], "width": 390, "height": 844,
                           "document_overflow": False})
            context.close()
        browser.close()
    print(json.dumps({"engine": "Chromium", "result": "PASS", "build_id": catalog["build_id"],
                      "as_of": catalog["as_of"], "panels": panels}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, default=ROOT / "sample_out")
    parser.add_argument("--style", type=Path, default=ROOT / "site/style.css")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    check(args.sample, args.style, args.chromium)
