"""Offline 390px Chromium check. Run PYTHONPATH=. python tests/technicals/a53_mobile.py."""

import argparse
import json
import mimetypes
import os
import re
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
from a52_mobile import close_sheet, gestures, open_sheet, ready
from playwright.sync_api import expect, sync_playwright

from technicals.chart_archive import native_rows
from technicals.chart_studies import build_chart_studies
from technicals.data import weekly_bars
from technicals.indicator_publish import completed_asset, write_indicator_files
from technicals.indicators import CATALOG

SITE = Path(__file__).resolve().parents[2] / "site"
ASSET = "SPX"  # Calendar identifier only. All fixture observations are synthetic.

# Expose the library's actual panes, series and markers to the test. Nothing
# plotted by the production renderer is replaced, and no test hook ships to users.
PROBE = """
Object.defineProperty(window, 'LightweightCharts', {configurable:true, set(api) {
  window.chartProbe = {markers:[]};
  Object.defineProperty(window, 'LightweightCharts', {value:{...api,
    createChart(...args) {
      const chart = api.createChart(...args);
      window.chartProbe.chart = chart;
      return chart;
    },
    createSeriesMarkers(series, ...args) {
      const markers = api.createSeriesMarkers(series, ...args);
      window.chartProbe.markers.push({series,markers});
      return markers;
    }
  }});
}});
"""


def synthetic_frames():
    dates = pd.bdate_range("2000-01-03", periods=1500)
    i = np.arange(len(dates))
    close = 100 + 0.01 * i + 3 * np.sin(i / 9) + np.cos(i / 4)
    opens = np.r_[close[0], close[:-1]]
    day = pd.DataFrame(
        {
            "open": opens,
            "high": np.maximum(opens, close) + 0.3,
            "low": np.minimum(opens, close) - 0.4,
            "close": close,
        },
        index=dates,
    )
    # Guarantee fired bars, including a latest-bar flag for the Flagging today entry.
    for j in range(len(day) - 1, 0, -41):
        prior = day.iloc[j - 1]
        day.iloc[j] = [prior.close, prior.high + 1, prior.low - 1, prior.high + 0.5]
    return {"D": day, "W": weekly_bars(day, dates[-1].date().isoformat())}


class Fixture:
    def __init__(self, output):
        self.output = output
        self.frames = synthetic_frames()
        end = self.frames["D"].index[-1].date().isoformat()
        meta = {
            "id": ASSET,
            "name": "Synthetic chart",
            "group": "Indices",
            "daily": end,
            "weekly": end,
            "status": "fresh",
            "weeklyStatus": "fresh",
            "barType": "ohlc",
        }
        asset, cells = completed_asset(meta, self.frames)
        self.build = write_indicator_files(
            output, {"as_of": end, "snapshot_utc": end + "T22:00:00Z",
                     "assets": [dict(meta, expected=end)]}, [asset], {ASSET: cells}
        )
        self.bars = {tf: native_rows(frame) for tf, frame in self.frames.items()}
        self.histories = {
            key: build_chart_studies(frame, key) for key, frame in self.frames.items()
        }
        self.fail_next = None
        self.study_windows = {}

    def candle_window(self, tf, horizon):
        bars = self.bars[tf]
        months = {"1M": 1, "6M": 6}[horizon]
        start = (pd.Timestamp(bars[-1][0]) - pd.DateOffset(months=months)).date().isoformat()
        i = next(i for i, b in enumerate(bars) if b[0] >= start)
        return {
            "asset": ASSET,
            "frame": tf,
            "horizon": horizon,
            "build": self.build,
            "unit": "points",
            "barType": "ohlc",
            "status": "fresh",
            "available": {f: ["1M", "6M"] for f in self.bars},
            "visibleFrom": bars[i][0],
            "bars": bars[max(0, i - 199) :],
        }

    def study_window(self, tf, horizon, sid):
        key = (tf, horizon, sid)
        if key not in self.study_windows:
            self.study_windows[key] = self.make_study_window(tf, horizon, sid)
        return self.study_windows[key]

    def make_study_window(self, tf, horizon, sid):
        tape = self.histories[tf][sid]
        window = self.candle_window(tf, horizon)
        dates = [row[0] for row in self.bars[tf]]
        i = dates.index(window["visibleFrom"])
        return {
            "asset": ASSET,
            "frame": tf,
            "horizon": horizon,
            "build": self.build,
            "study": sid,
            "dates": dates[i:],
            "reading": tape["reading"][i:],
            "lines": {k: v[i:] for k, v in tape["lines"].items()},
            "events": {
                k: [j - i for j in indices if j >= i] for k, indices in tape["events"].items()
            },
        }

    def route(self, route):
        request = route.request
        url = urlsplit(request.url)
        if url.hostname == "raw.githubusercontent.com":
            path = self.output / url.path.split("/technicals-data/", 1)[1]
            if path.name == "ta_comparisons.json" and not path.exists():
                # This fixture builds the indicator cube alone. Exercise the optional file fallback.
                return route.fulfill(status=404, body="")
            return route.fulfill(path=path, content_type="application/json")
        assert url.hostname == "desk.test", f"Unexpected external request: {url.hostname}"
        if url.path == "/":
            # Load the same scripts, in the same order, as the real Technicals tab.
            scripts = re.findall(r'<script src="([^"]+)"', (SITE / "index.html").read_text())
            scripts = "".join(
                f'<script src="/{s}"></script>'
                for s in scripts
                if "chart" in s or s == "technicals.js"
            )
            return route.fulfill(
                content_type="text/html",
                body=(
                    '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                    '<link rel="stylesheet" href="/style.css"><main></main>'
                    + scripts
                    + '<script>MacroDeskTechnicals.render(document.querySelector("main"),'
                    "{active:()=>true,esc:s=>s})</script>"
                ),
            )
        if url.path == "/api/technicals/candles":
            q = request.post_data_json
            assert q["build"] == self.build and q["asset"] == ASSET and request.method == "POST"
            if self.fail_next and q.get("study") == self.fail_next:
                self.fail_next = None
                return route.fulfill(status=409, json={"error": "No matching study history"})
            value = (
                self.study_window(q["frame"], q["horizon"], q["study"])
                if q.get("study")
                else self.candle_window(q["frame"], q["horizon"])
            )
            return route.fulfill(json=value)
        path = SITE / url.path.lstrip("/")
        if path.is_file():
            return route.fulfill(path=path, content_type=mimetypes.guess_type(path)[0])
        return route.fulfill(status=404)


def study_ready(chart, pane=""):
    ready(chart)
    expect(chart).to_have_attribute("data-studies-ready", "true")
    expect(chart).to_have_attribute("data-tc-pane", pane)


def selected(chart):
    return chart.locator("button[data-tc-study][aria-pressed=true]").evaluate_all(
        "(buttons) => buttons.map(x => x.dataset.tcStudy).sort()"
    )


def plot_state(page):
    return page.evaluate("""() => {
      const panes = chartProbe.chart.panes();
      const series = panes.flatMap(p => p.getSeries());
      return {
        panes: panes.map(p=>p.getSeries().map(s=>({
          type:s.seriesType(), last:s.data().at(-1)?.value,
          levels:s.priceLines().map(line=>line.options().price),
        }))),
        markers: chartProbe.markers.filter(m=>series.includes(m.series)).flatMap(m=>m.markers.markers()),
      };
    }""")


def choose_study(chart, sid, enable):
    details = chart.locator(".tc-study-picker")
    if not details.evaluate("e=>e.open"):
        details.locator("summary").tap()
    button = details.locator(f'[data-tc-study="{sid}"]')
    button.tap()
    expect(button).to_have_attribute("aria-pressed", str(enable).lower())
    if details.evaluate("e=>e.open"):
        details.locator("summary").tap()
    expect(chart).to_have_attribute("data-studies-ready", "true")


def capture(chart, output, theme, name):
    if output:
        output.mkdir(parents=True, exist_ok=True)
        chart.page.screenshot(path=output / f"{theme}-{name}.png")
    assert chart.evaluate("c=>c.scrollWidth <= c.clientWidth + 1"), (
        "390px chart overflows horizontally"
    )


def open_rank(page, sid, selector='[data-block="high"] [data-chart]'):
    page.locator(f'[data-study="{sid}"]').tap()
    expect(page.locator(f'[data-study="{sid}"]')).to_have_attribute("aria-pressed", "true")
    _, chart = open_sheet(page, page.locator(selector).first)
    return chart


def check_theme(browser, fixture, theme, output):
    ctx = browser.new_context(
        viewport={"width": 390, "height": 844},
        device_scale_factor=2,
        has_touch=True,
        is_mobile=True,
        color_scheme=theme,
    )
    ctx.add_init_script(PROBE)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/*", fixture.route)
    page.goto("http://desk.test/")
    page.evaluate("t=>document.documentElement.dataset.theme=t", theme)
    assert page.evaluate("[innerWidth,innerHeight]") == [390, 844]
    _, chart = open_sheet(page, page.locator(".ti-leaders [data-chart]").first)
    study_ready(chart)
    assert not selected(chart) and len(plot_state(page)["panes"]) == 1
    close_sheet(page)

    chart = open_rank(page, "sma535")
    study_ready(chart)
    assert selected(chart) == ["sma535"]
    overlay = fixture.study_window("D", "6M", "sma535")
    plotted = plot_state(page)
    assert sorted(s["last"] for s in plotted["panes"][0] if s["type"] == "Line") == sorted(
        line[-1] for line in overlay["lines"].values()
    )
    expected = {overlay["dates"][i] for ix in overlay["events"].values() for i in ix}
    assert expected and {m["time"] for m in plotted["markers"]} == expected
    capture(chart, output, theme, "overlay")
    close_sheet(page)

    chart = open_rank(page, "outside", '[data-block="flags"] [data-chart]')
    study_ready(chart)
    assert selected(chart) == ["outside"]
    tape = fixture.study_window("D", "6M", "outside")
    expected = {tape["dates"][i] for ix in tape["events"].values() for i in ix}
    assert expected and {m["time"] for m in plot_state(page)["markers"]} == expected
    capture(chart, output, theme, "markers")
    close_sheet(page)

    fixture.fail_next = "bollinger"
    chart = open_rank(page, "bollinger")
    retry = chart.locator("[data-tc-study-retry]")
    expect(retry).to_be_visible()
    heading = chart.locator('[data-quote-study="bollinger"] strong')
    expect(heading).to_contain_text("—")
    prior = plot_state(page)
    assert sorted(s["type"] for s in prior["panes"][0]) == ["Candlestick", "Line", "Line", "Line"]
    bands = fixture.study_window("D", "6M", "bollinger")
    levels = sorted(line[-1] for line in bands["lines"].values())
    np.testing.assert_allclose(
        sorted(s["last"] for s in prior["panes"][0] if s["type"] == "Line"),
        levels,
        atol=1e-6,
        rtol=0,
    )
    retry.tap()
    study_ready(chart)
    expect(heading).to_contain_text(str(bands["reading"][-1]))
    assert len(plot_state(page)["panes"][0]) == 4
    close_sheet(page)

    page.locator('[data-frame="W"]').tap()
    chart = open_rank(page, "rsi")
    study_ready(chart, "rsi")
    expect(chart.locator('[data-tc-frame="W"]')).to_have_attribute("aria-pressed", "true")
    assert selected(chart) == ["rsi"]
    chart.locator('[data-tc-frame="D"]').tap()
    study_ready(chart, "rsi")
    lower = plot_state(page)["panes"][1]
    assert len(lower) == 1 and sorted(lower[0]["levels"]) == [30, 70]
    rsi = fixture.study_window("D", "6M", "rsi")
    assert lower[0]["last"] == rsi["reading"][-1]
    capture(chart, output, theme, "oscillator")
    chart.locator(".tc-plot").scroll_into_view_if_needed()
    changes = gestures(page, ctx.new_cdp_session(page), chart)
    # Both panes share one time scale. A vertical move across their boundary
    # at a fixed x must keep the same native bar and its cursor reading.
    boxes = page.evaluate("""() => chartProbe.chart.panes().map(p=>{
      const r=p.getHTMLElement().getBoundingClientRect();
      return {x:r.left+.32*r.width,y:r.top+.5*r.height};
    })""")
    stamps = []
    for p in boxes:
        page.mouse.move(p["x"], p["y"])
        page.wait_for_timeout(80)
        stamp = chart.locator(".tc-quote time").inner_text()
        stamps.append(stamp)
        reading = rsi["reading"][rsi["dates"].index(stamp)]
        text = chart.locator(".tc-study-quote").inner_text()
        values = [float(x) for x in re.findall(r"[-+]?\d+\.?\d*", text)]
        assert any(abs(v - reading) <= 1e-6 for v in values), (stamp, reading, text)
    assert stamps[0] == stamps[1] and stamps[0] != rsi["dates"][-1]
    choose_study(chart, "macd", True)
    study_ready(chart, "macd")
    assert selected(chart) == ["macd"]
    macd = fixture.study_window("D", "6M", "macd")
    state = plot_state(page)
    assert sorted(s["type"] for s in state["panes"][1]) == ["Histogram", "Line", "Line"]
    assert sorted(s["last"] for s in state["panes"][1]) == sorted(
        a[-1] for a in macd["lines"].values()
    )
    assert {m["time"] for m in state["markers"]} == {
        macd["dates"][i] for ix in macd["events"].values() for i in ix
    }
    choose_study(chart, "sma535", True)
    choose_study(chart, "outside", True)
    study_ready(chart, "macd")
    assert selected(chart) == ["macd", "outside", "sma535"]
    chart.locator('[data-tc-horizon="1M"]').tap()
    study_ready(chart, "macd")
    assert [len(p) for p in plot_state(page)["panes"]] == [3, 3]
    expect(chart.locator("[data-quote-study]")).to_have_count(3)
    choose_study(chart, "macd", False)
    study_ready(chart)
    assert len(plot_state(page)["panes"]) == 1
    close_sheet(page, history=True)

    page.locator("[data-picker]").select_option(ASSET)
    inline = page.locator(".tc-inline")
    study_ready(inline)
    assert not selected(inline)
    _, expanded = open_sheet(page, page.locator(".ti-intro [data-chart]"))
    study_ready(expanded)
    assert not selected(expanded)
    all_ids = {study["id"] for study in CATALOG}
    assert (
        set(
            expanded.locator("[data-tc-study]").evaluate_all(
                "(buttons) => buttons.map(b=>b.dataset.tcStudy)"
            )
        )
        == all_ids
    )
    # Exercise each remaining module through normal controls. Compare its live
    # vendored series to the A51 inputs that were served for this window.
    oscillators = {"rsi", "macd", "stochastic", "adx", "cci", "willr", "momentum12"}
    for sid in sorted(all_ids - {"rsi", "macd", "sma535", "outside"}):
        choose_study(expanded, sid, True)
        native_pane = sid in oscillators
        study_ready(expanded, sid if native_pane else "")
        result = fixture.study_window("D", "6M", sid)
        state = plot_state(page)
        assert len(state["panes"]) == (2 if native_pane else 1), sid
        series = [s for s in state["panes"][int(native_pane)] if s["type"] != "Candlestick"]
        expected_values = [line[-1] for line in result["lines"].values()]
        if native_pane:
            expected_values.append(result["reading"][-1])
        assert sorted(s["last"] for s in series) == sorted(expected_values), sid
        if sid in {"contraction", "reversal", "td", "sma50200", "ema2050", "stretch200"}:
            expected_dates = {
                result["dates"][i] for offsets in result["events"].values() for i in offsets
            }
            assert {m["time"] for m in state["markers"]} == expected_dates, sid
        expect(expanded.locator(f'[data-quote-study="{sid}"]')).to_be_visible()
        choose_study(expanded, sid, False)
        assert not selected(expanded), sid
    close_sheet(page)
    ctx.close()
    assert not errors, errors
    return {"theme": theme, "touch": changes, "crosshair": stamps[0]}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--screenshots", type=Path)
    p.add_argument("--chromium", default=os.getenv("CHROMIUM") or shutil.which("chromium"))
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as root, sync_playwright() as pw:
        f = Fixture(Path(root))
        browser = pw.chromium.launch(executable_path=args.chromium)
        print(
            json.dumps(
                {
                    "chromium": browser.version,
                    "results": [
                        check_theme(browser, f, theme, args.screenshots)
                        for theme in ["light", "dark"]
                    ],
                },
                indent=2,
            )
        )
        browser.close()
