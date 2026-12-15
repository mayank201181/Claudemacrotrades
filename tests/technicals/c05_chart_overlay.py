"""Offline private-chart checks. Run after E2 with Playwright and PYTHONPATH=.

python tests/technicals/c05_chart_overlay.py [--cache CACHE/tech]
Only the synthetic fixture is eligible for screenshots. No network or login.
"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from playwright.sync_api import expect, sync_playwright

from a52_mobile import close_sheet
from a53_mobile import Fixture, SITE, PROBE
from scripts.trendlabels.flip_distances import flip_distances
from technicals.chart_archive import native_rows


SETUP = """([daily, weekly, rsi, expanded, mismatch]) => {
  window.release?.();
  window.requests = [];
  const asset = {id:daily.asset,group:daily.unit==='bp'?'Rates':'Indices',
    daily:daily.bars.at(-1)[0],weekly:weekly.bars.at(-1)[0]};
  const options = {build:daily.build,sessionLag:f => f==='D'?1:2,load:async q => {
    requests.push(q.study || q.frame);
    if (q.study) return rsi;
    if (mismatch) return {...daily, ...mismatch};
    return q.frame==='W' ? weekly : daily;
  }};
  if (expanded) MacroDeskCharts.open(asset,options);
  else window.release = MacroDeskCharts.mount(document.querySelector("main"),asset,options);
}"""
LINES = """() => chartProbe.chart.panes()[0].getSeries().flatMap(s =>
  s.priceLines().map(line => {
    const o = line.options();
    return {title:o.title, price:o.price, color:o.color, y:s.priceToCoordinate(o.price)};
  }))"""


def prepare(browser, width):
    ctx = browser.new_context(viewport=dict(width=width, height=844), is_mobile=width == 390, has_touch=True)
    page = ctx.new_page()
    page.set_default_timeout(7000)
    page.route("**/*", lambda route: route.abort())
    errors = []
    page.on("request", lambda req: errors.append("unexpected network request " + req.method))
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_content('<meta name="viewport" content="width=device-width,initial-scale=1"><main class="ti"></main>')
    page.add_style_tag(path=SITE / "style.css")
    page.add_script_tag(content=PROBE)
    page.add_script_tag(path=SITE / "vendor/lightweight-charts-5.3.0/lightweight-charts.standalone.production.js")
    for script in ("technical-chart-studies.js", "technical-charts.js"):
        page.add_script_tag(path=SITE / script)
    return page, errors


def setup(page, fixture, daily=None, expanded=False, mismatch=None):
    daily = daily or fixture.candle_window("D", "6M")
    page.evaluate(SETUP, [daily, fixture.candle_window("W", "6M"),
                          fixture.study_window("D", "6M", "rsi"), expanded, mismatch])
    chart = page.locator(".tc-chart")
    expect(chart).to_have_attribute("data-state", "error" if mismatch else "ready")
    return chart


def fits(chart):
    assert chart.evaluate("""c => [c, ...c.querySelectorAll('.tc-quote,.tc-overlay,.tc-study-quote,.tc-flips')]
        .every(el => el.scrollWidth <= el.clientWidth + 1)""")


def verify(chart, frame, bp=False, *, yield_rate=False):
    """Compare every line the real chart draws with E2 on this exact tape."""
    expected = flip_distances(frame, signed=bp and not yield_rate, yield_rate=yield_rate)
    chart.locator("[data-tc-flips]").tap()
    panel = chart.locator(".tc-flips")
    expect(panel).to_contain_text("Actual CTA positions are unknown")
    if len(frame) >= 253:
        expect(panel).to_contain_text("t+22")
        ts = expected["tsmom_12_1"]
        label = lambda sign: ("down", "flat", "up")[sign + 1]
        expect(panel).to_contain_text(f"{label(ts['sign'])} now, next sign already fixed {label(ts['next_sign'])}")
    else:
        expect(panel).to_contain_text("needs 253 closes")
    assert "12−1" not in "".join(panel.locator("button").all_text_contents())
    assert len(chart.page.evaluate(LINES)) == sum(bool(expected[s]) for s in ("up", "down"))
    for side, arrow in (("up", "↑"), ("down", "↓")):
        buttons = panel.locator("button").filter(has_text=arrow)
        assert buttons.count() == len(expected[side])
        for i, rung in enumerate(expected[side]):
            target = buttons.nth(i)
            text = target.inner_text()
            assert ("bp" in text if bp else "%" in text) and "ATR" in text
            for name in rung["models"]:
                tag = name.replace("ma5_35", "5/35").replace("ma", "MA").replace("donchian", "Don")
                assert tag in text
            if chart.page.viewport_size["width"] == 390:
                target.tap()
            else:
                target.click()
            expect(target).to_have_attribute("aria-pressed", "true")
            line, = [x for x in chart.page.evaluate(LINES) if arrow in x["title"]]
            last = frame.close.iloc[-1]
            h, l = frame.high.fillna(frame.close), frame.low.fillna(frame.close)
            atr = (np.maximum(h, frame.close.shift()) - np.minimum(l, frame.close.shift())).tail(20).mean()
            delta = line["price"] - last
            assert np.isclose(delta / atr, rung["atr"], rtol=1e-7, atol=1e-9)
            if not bp:
                assert np.isclose(100*delta/last, rung["pct"], rtol=1e-7, atol=1e-9)
            shown, shown_atr = text.replace("−", "-").split(" · ")[-2:]
            assert abs(float(shown.removesuffix(" bp").rstrip("%")) - (delta if bp else rung["pct"])) < .0051
            assert abs(float(shown_atr.removesuffix(" ATR")) - rung["atr"]) < .0051
    fits(chart)
    assert chart.page.evaluate("requests") == ["D"]


def run(browser, fixture, width, output, cache):
    page, errors = prepare(browser, width)
    daily = fixture.candle_window("D", "6M")
    frame = fixture.frames["D"].iloc[-len(daily["bars"]):]
    chart = setup(page, fixture, expanded=True)
    expect(chart.locator(".tc-quote")).to_contain_text("Δ vs " + daily["bars"][-2][0])
    expect(chart.locator(".tc-unit")).to_contain_text("1 session behind")
    for i, n in enumerate((20, 50, 100, 200), 1):
        chart.locator(f'[data-tc-overlay="sma{n}"]').tap()
        expect(chart.locator(f'[data-quote-study="sma{n}"]')).to_contain_text("vs close")
        plotted = page.evaluate("i => chartProbe.chart.panes()[0].getSeries()[i].data().at(-1).value", i)
        assert np.isclose(plotted, frame.close.tail(n).mean())
    verify(chart, frame)
    prior = page.evaluate(LINES)
    assert prior
    chart.locator(".tc-flips summary").tap()
    fits(chart)
    if output:
        output.mkdir(parents=True, exist_ok=True)
        chart.locator(".tc-flips").screenshot(path=output / f"buttons-{width}.png")
        chart.locator(".tc-quote").screenshot(path=output / f"quote-{width}.png")
    page.evaluate("document.documentElement.dataset.theme='dark'")
    assert prior[0]["color"] != page.evaluate(LINES)[0]["color"]
    if output:
        chart.locator(".tc-plot").screenshot(path=output / f"plot-{width}.png")
    page.evaluate("chartProbe.chart.timeScale().setVisibleLogicalRange({from:2,to:40})")
    expect(chart.locator("[data-tc-pan]")).to_be_visible()
    assert not page.evaluate(LINES)
    chart.locator("[data-tc-reset]").tap()
    expect(chart.locator("[data-tc-pan]")).to_be_hidden()
    assert len(page.evaluate(LINES)) == len(prior)
    chart.locator("[data-tc-frame=W]").tap()
    expect(chart.locator("[data-tc-flips]")).to_be_disabled()
    expect(chart.locator(".tc-unit")).to_contain_text("2 sessions behind")
    assert not page.evaluate(LINES)
    chart.locator("[data-tc-frame=D]").tap()
    expect(chart.locator(".tc-flips")).to_be_visible()
    chart.locator("[data-tc-flips]").tap()
    assert not page.evaluate(LINES)
    chart.locator(".tc-study-picker summary").tap()
    chart.locator("[data-tc-study=rsi]").tap()
    expect(chart.locator("[data-quote-study=rsi]")).to_contain_text("vs prior")
    close_sheet(page)
    for problem in ({"build":"other"}, {"frame":"W"}, {"bars":daily["bars"][:-1]}):
        setup(page, fixture, mismatch=problem)
    tail = daily["bars"][-4:]
    chart = setup(page, fixture, dict(daily, unit="bp", bars=tail[:-1], visibleFrom=tail[0][0],
                                    printSessions=[r+[5] for r in tail[:-1]] + [[tail[-1][0]]+[None]*4+[1]]))
    expect(chart.locator(".tc-unit.tc-lag")).to_contain_text(tail[-2][0])
    expect(chart.locator("[data-tc-flips]")).to_be_disabled()
    # Include mixed ranges, roll-throughs, tied MAs and a signed, close-only tape.
    for case in ("mixed", "roll", "tie", "signed", "zero", "expiry", "negative"):
        bp = case in ("signed","zero")
        source = frame.copy()
        if case == "mixed":
            source = source.tail(220).copy()
            source.loc[source.index[-1], ["open", "high", "low"]] = np.nan
        else:
            source["close"] = np.arange(len(frame)) - len(frame) if bp else np.ones(len(frame))
            source[["open","high","low"]] = np.nan
            if case == "tie":
                source.loc[source.index[-2:], "close"] = [1.125, .875]
            elif case == "roll":
                source.loc[source.index[[-20,-2]], "close"] = [.625, 1.125]
            elif case == "zero":
                source["close"] = 0.
                source.loc[source.index[-4:-1], "close"] = [.1, .2, -.3]
            elif case in ("expiry", "negative"):
                source.loc[source.index[-10:], "close"] = 2.
                source["open"] = source.close
                source["high"], source["low"] = source.close+.05, source.close-.05
                if case == "expiry":
                    source.loc[source.index[-21], ["open","high","low"]] = np.nan
                    source.loc[source.index[-1]] = [.8, .85, .75, .8]
                else:
                    source.loc[source.index[-15], "low"] = -.2
        chart = setup(page, fixture, dict(daily, bars=native_rows(source), unit="bp" if bp else "points"))
        verify(chart, source, bp)
        if case == "roll":
            expect(chart.locator(".tc-flips")).to_contain_text("MA20 reverses on an unchanged close")
    if cache and width == 390:
        for asset in ("EURUSD", "US2Y", "SPX", "US2Y10Y", "KOSPI"):
            bp = asset in ("US2Y", "US2Y10Y")
            source = pd.read_csv(cache / f"{asset}.csv", index_col="date", parse_dates=["date"]).tail(len(frame))
            rows = native_rows(source)
            chart = setup(page, fixture, dict(daily, asset=asset, bars=rows, visibleFrom=rows[199][0],
                                             unit="bp" if bp else "points"))
            verify(chart, source, bp, yield_rate=asset == "US2Y")
    assert not errors, errors
    page.context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as folder, sync_playwright() as pw:
        fixture = Fixture(Path(folder))
        browser = pw.chromium.launch()
        for width in (390, 1280):
            run(browser, fixture, width, args.output, args.cache)
            print(f"PASS Chromium {browser.version} at {width}px")
        browser.close()
