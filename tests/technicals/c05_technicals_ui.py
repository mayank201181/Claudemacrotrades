"""Exercise the Technicals scanner against local derived data in headless Chromium.

Use --baseline --site ORIGINAL_CHECKOUT/site for the pre-change audit. For
integration checks point --sample at replay data with ta_comparisons.json.
No live requests or private charts.
"""
import argparse
import datetime as dt
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/technicals-data/"
START = "https://desk.test/"
HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body><main><section id="view-scores"><div id="scoresBody"></div></section></main></body></html>"""
BOOT = """() => window.MacroDeskTechnicals.render(document.querySelector('#scoresBody'), {
    esc: s => { const el = document.createElement('span'); el.textContent = s;
        return el.innerHTML.replaceAll('"', '&quot;'); }, active: () => true})"""


def load(browser, args, width, theme, mode="normal", roll=None):
    context = browser.new_context(viewport=dict(width=width, height=844), is_mobile=width < 650,
                                  has_touch=width < 650, color_scheme=theme, timezone_id="Asia/Singapore")
    page = context.new_page()
    page.set_default_timeout(5000)
    index = json.loads((args.sample / "indicators.json").read_bytes())
    if roll:
        previous = (roll.date() - dt.timedelta(days=1)).isoformat()
        fx = next(a for a in index["assets"] if a["id"] == "EURUSD")
        fx.update(status="fresh", daily=previous, last_bar_date=previous,
                  sessions_behind=int(mode == "floor"), bar_note="Provisional fixture <em>bar</em>")
        index["snapshot_utc"] = roll.astimezone(dt.timezone.utc).isoformat()
    requests, errors = [], []
    page.on("pageerror", lambda err: errors.append(str(err)))

    def route(call):
        url = call.request.url
        if url == START:
            return call.fulfill(content_type="text/html", body=HTML)
        assert url.startswith(BASE), url
        key = urlsplit(url[len(BASE):]).path
        requests.append(key)
        path = args.sample / key
        if not path.is_file() or key == "ta_comparisons.json" and mode == "missing":
            return call.fulfill(status=404, body="", headers={"Access-Control-Allow-Origin": "*"})
        payload = json.dumps(index).encode() if key == "indicators.json" else path.read_bytes()
        if key == "ta_comparisons.json":
            value = json.loads(payload)
            if roll:
                value["as_of"] = index["snapshot_utc"]
                for row in value["rows"].values():
                    row["as_of"] = value["as_of"]
                value["rows"]["EURUSD"].update(status="fresh", last_bar_date=previous,
                                               sessions_behind=fx["sessions_behind"])
            elif requests.count(key) == 1:
                if mode == "mismatch":
                    value["build_id"] = "another-build"
                elif mode == "wrong-row":
                    value["rows"]["EURUSD"]["last_bar_date"] = None
                elif mode == "range":
                    value["rows"]["EURUSD"]["D"]["ranks"]["rsi"][0] = 101
                elif mode == "thin":
                    for r in value["rows"].values():
                        if item := r["D"]:
                            item["extension20"] = [None, 251]
                            if "rsi" in item["ranks"]:
                                item["ranks"]["rsi"] = [None, 251]
            payload = json.dumps(value).encode()
        return call.fulfill(content_type="application/json", body=payload,
                            headers={"Access-Control-Allow-Origin": "*"})

    page.route("**/*", route)
    page.goto(START)
    page.clock.set_fixed_time(roll - dt.timedelta(seconds=1) if roll else
                              dt.datetime.fromisoformat(index["snapshot_utc"]))
    page.evaluate("t => document.documentElement.dataset.theme = t", theme)
    page.add_style_tag(path=args.site / "style.css")
    if args.style:
        page.add_style_tag(path=args.style)
    for script in ("lag.js", "technicals.js"):
        page.add_script_tag(path=args.site / script)
    page.evaluate(BOOT)
    expect(page.locator(".ti-intro h2")).to_have_text("Confluence")
    return page, requests, errors, index


def measure(page, args, stage):
    page.evaluate("() => scrollTo(0, 0)")
    if args.screens:
        args.screens.mkdir(exist_ok=True, parents=True)
        page.screenshot(path=args.screens / (stage + ".png"))
    return page.evaluate("""() => {
      const arr = selector => [...document.querySelectorAll(selector)];
      const pos = selector => document.querySelector(selector)?.getBoundingClientRect().top;
      const buttons = arr('.ti-rail button');
      const overflow = el => el.scrollWidth > el.clientWidth + 1;
      const labels = buttons.filter(b => {
        const r = new Range(); r.selectNodeContents(b);
        const t = r.getBoundingClientRect(), box = b.getBoundingClientRect();
        return t.left < box.left || t.right > box.right;
      });
      return {
        width:innerWidth, scroll_width:document.documentElement.scrollWidth,
        clipped_chips:labels.map(el=>el.textContent),
        overflowing_chips:buttons.filter(overflow).map(el=>el.textContent),
        clipped_symbols:[...new Set(arr('.ti-open').filter(overflow).map(el=>el.textContent))],
        horizontal_overflow:arr('.ti table,.ti-block,.ti-nav,.ti-picker,.ti-tallies')
          .filter(e=>e.getBoundingClientRect().right>innerWidth+1 || e.getBoundingClientRect().left < -1).length,
        min_study_font:Math.min(...buttons.map(el=>parseFloat(getComputedStyle(el).fontSize))),
        first_row_y:Math.round(pos('.ti-block tr[data-row]')??-1),
        coverage_y:Math.round(pos('.ti-coverage summary')??-1),
        picker_stale:arr('[data-picker] option').filter(el=>/stale|behind|unavailable/i.test(el.textContent)).length,
        study_rows:arr('.ti-ranks tr[data-row]').length,
        continuous_comparisons:arr('[data-own-rank]').length,
        lag_labels:arr('.ti-stamp .ti-lag').length,
        stale_leaders:arr('.ti-block tr[data-row] .ti-lag').length
      };
    }""")


def sorted_rows(page, index, rows, frame, order, study=None):
    page.locator("[data-sort]").select_option(order)
    table = page.locator('[data-block="sorted"]')
    expect(table).to_be_visible()
    more = page.locator('[data-more="sorted"]')
    if more.count():
        more.click()
        expect(more).to_have_attribute("aria-expanded", "true")
    result = table.locator("tr[data-row]").evaluate_all("""els => els.map(e => ({
        id:e.dataset.row, ext:e.querySelector('[data-ext-rank]')?.dataset.extRank,
        rank:e.querySelector('[data-own-rank]')?.dataset.ownRank,
        clock:e.querySelector('time').textContent,
        new:e.cells[2].textContent, net:e.cells[3].firstChild.textContent
    }))""")
    expected = {}
    status = "status" if frame == "D" else "weeklyStatus"
    for a in index["assets"]:
        symbol = a["id"]
        if symbol in {"USDHKD", "USDTRY"} or a[status] != "fresh" or a.get("retained"):
            continue
        if frame == "D" and a["sessions_behind"]:
            continue
        vote, item = index["confluence"][frame][symbol], rows[symbol][frame]
        if not vote["available"] or not item:
            continue
        if study:
            data = study["rows"][symbol][frame]
            if order != "new" and None in data[:2]:
                continue
            score = len(data[2])
        else:
            score = len(item["new"])
        if order != "new":
            score = item["extension20"][0]
        if score is not None and (order != "new" or score):
            expected[symbol] = (score, a, item, vote)
    ids = sorted(expected, key=lambda k: ((1 if order == "low" else -1) * expected[k][0], k))
    assert [e["id"] for e in result] == ids, (frame, order, ids, result)
    for row in result:
        _, a, item, vote = expected[row["id"]]
        assert row["clock"] == (a["daily"] if frame == "D" else a["weeklySession"] or a["weekly"])
        if not study or order != "new":
            assert number(row.get("ext")) == item["extension20"][0]
        if study:
            assert number(row.get("rank")) == item["ranks"].get(study["study"], [None])[0]
        else:
            assert row["new"] == f"{len(item['new'])}/{vote['available']}"
            assert int(row["net"]) == item["net"]
    return len(result)


def number(value):
    return None if value is None else float(value)


def verify_card(page, index, row):
    table = page.locator(".ti-card-table")
    values = table.locator("tbody tr").evaluate_all("""rows =>
        rows.map(tr => [...tr.querySelectorAll('td')].map(td => {
          const pct = td.querySelector('[data-own-rank]');
          return pct ? [Number(pct.dataset.ownRank), Number(pct.textContent.split('n=')[1])] : null;
        }))""")
    expected = []
    for s in index["studies"]:
        ranks = [(row[f] or {}).get("ranks", {}).get(s["id"]) for f in ("D", "W")]
        expected.append([rank if rank and rank[0] is not None else None for rank in ranks])
    assert values == expected
    assert not re.search(r"\b(buy|sell)\b", table.text_content(), re.I)
    for k, f in enumerate(("D", "W")):
        tally = page.locator(".ti-tally").nth(k)
        if item := row[f]:
            ext = tally.locator("[data-ext-rank]")
            value = number(ext.get_attribute("data-ext-rank")) if ext.count() else None
            assert value == item["extension20"][0]
            if item["net"] is not None:
                def sign(x):
                    return "—" if x is None else ("+" if x > 0 else "") + str(x)
                unit = f.lower()
                text = f"Δ1{unit} {sign(item['change_1'])} Δ5{unit} {sign(item['change_5'])}"
                expect(tally.locator(".ti-delta")).to_have_text(text)


def exercise(browser, args, width, theme):
    page, requests, errors, index = load(browser, args, width, theme)
    key = f"{theme}-{width}-"
    reports = {"board": measure(page, args, key+"board")}
    counts = {}
    if not args.baseline:
        rows = json.loads((args.sample / "ta_comparisons.json").read_bytes())["rows"]
        study = json.loads((args.sample / "indicator-studies/rsi.json").read_bytes())
        expect(page.locator("[data-sort]")).to_be_visible()
        for frame in ("D", "W"):
            page.locator(f'[data-frame="{frame}"]').click()
            for order in ("high", "low", "new"):
                view = frame+"-"+order
                counts[view] = sorted_rows(page, index, rows, frame, order)
                reports[view] = measure(page, args, key+view)
        page.locator('[data-frame="D"]').click()
        page.locator("[data-sort]").select_option("")
    page.locator('[data-study="rsi"]').click()
    expect(page.locator(".ti-intro h2")).to_contain_text("RSI")
    reports["rsi"] = measure(page, args, key+"rsi")
    if not args.baseline:
        for order in ("high", "low", "new"):
            name = "rsi-"+order
            counts[name] = sorted_rows(page, index, rows, "D", order, study)
            reports[name] = measure(page, args, key+name)
        page.locator('[data-study="td"]').click()
        expect(page.locator(".ti-intro h2")).to_contain_text("DeMark")
        assert not re.search(r"\b(buy|sell)\b", page.locator(".ti").text_content(), re.I)
        assert not page.locator("[data-own-rank]").count()
    for s in ("EURUSD", "US2Y10Y", "MYR5YKLIBOR3M", "SPX"):
        page.locator("[data-picker]").select_option(s)
        expect(page.locator("[data-card-title]")).to_contain_text(s)
        reports[s] = measure(page, args, key+s)
        if not args.baseline:
            verify_card(page, index, rows[s])
    if not args.baseline:
        page.locator("[data-back]").click()
        expect(page.locator("[data-sort]")).to_have_value("new")
        assert requests.count("ta_comparisons.json") == 1
        for entry in reports.values():
            assert not (entry["clipped_chips"] or entry["horizontal_overflow"] or
                        entry["overflowing_chips"] or entry["clipped_symbols"]), entry
            assert entry["width"] == entry["scroll_width"] and not entry["stale_leaders"]
            assert entry["min_study_font"] >= 12
        assert 0 < reports["board"]["coverage_y"] < 844 and reports["board"]["picker_stale"]
        assert reports["rsi"]["continuous_comparisons"] > 0
    assert not errors, errors
    page.context.close()
    return dict(width=width, theme=theme, build_id=index["build_id"], requests=requests,
                panels=reports, verified_sort_rows=counts)


def fault_paths(browser, args):
    page, _, errors, _ = load(browser, args, 390, "dark", "thin")
    page.locator("[data-sort]").select_option("low")
    expect(page.locator(".ti-empty")).to_contain_text("enough history")
    page.locator("[data-sort]").select_option("")
    page.locator('[data-study="rsi"]').click()
    expect(page.locator('[data-block="high"] .ti-prior').first).to_contain_text("251/252")
    assert not errors
    page.context.close()
    for mode in ("missing", "mismatch", "wrong-row", "range"):
        page, _, errors, _ = load(browser, args, 390, "dark", mode)
        expect(page.locator(".ti-comparison-issue")).to_be_visible()
        expect(page.locator("[data-sort]")).to_have_count(0)
        page.locator('[data-study="rsi"]').click()
        expect(page.locator(".ti-intro h2")).to_contain_text("RSI")
        expect(page.locator("[data-own-rank]")).to_have_count(0)
        if mode != "missing":
            page.locator("[data-refresh-comparisons]").click()
            expect(page.locator("[data-sort]")).to_be_visible()
            expect(page.locator("[data-own-rank]").first).to_be_attached()
        assert not errors
        page.context.close()

    # Two NY offsets, before and after the roll, with Singapore already on the next date.
    run = dt.datetime.fromisoformat(json.loads((args.sample / "indicators.json").read_bytes())["snapshot_utc"])
    for offset in (0, 6):
        roll = run.replace(month=1 + (run.month - 1 + offset) % 12, day=10, hour=17,
                           minute=0, second=0, microsecond=0, tzinfo=ZoneInfo("America/New_York"))
        roll += dt.timedelta(days=(1 - roll.weekday()) % 7)
        for mode in ("roll", "floor"):
            page, _, errors, _ = load(browser, args, 390, "light", mode, roll)
            expect(page.locator("[data-sort]")).to_be_visible()
            picker = page.locator('[data-picker] option[value="EURUSD"]')
            assert ("stale" in picker.text_content()) == (mode == "floor")
            page.clock.set_fixed_time(roll)
            page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
            expect(picker).to_contain_text("stale")
            page.locator("[data-picker]").select_option("EURUSD")
            expect(page.locator(".ti-tally").first).to_contain_text("stale by 1 trading day")
            expect(page.locator(".ti-warning").first).to_contain_text("Provisional fixture <em>bar</em>")
            assert not page.locator(".ti-warning em").count() and not errors
            page.context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--site", type=Path, default=ROOT / "site")
    parser.add_argument("--screens", type=Path)
    parser.add_argument("--style", type=Path)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        results = [exercise(browser, args, w, theme) for w, theme in ((390, "light"), (1366, "dark"))]
        if not args.baseline:
            fault_paths(browser, args)
        browser.close()
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
