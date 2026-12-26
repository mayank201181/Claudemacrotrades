"""Chromium, A52 gestures, real throttled loopback HTTP. No credentials or external network."""
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit, parse_qs
import argparse
import csv
import gzip
import hashlib
import json
import random
import sys

from playwright.sync_api import sync_playwright, expect

SITE = Path(__file__).resolve().parents[1] / "site"
sys.path.insert(0, str(Path(__file__).parent / "technicals"))
from a52_mobile import gestures, PROFILE, range_dates  # noqa: E402

STUB = """window.supabase={createClient:()=>({auth:{onAuthStateChange(){},
 getSession:async()=>({data:{session:{user:{id:'fixture'},access_token:'fixture'}}})},
 rpc:async()=>({data:{digests:["fable","opus"].map(model=>({model,d:new Date(Date.now()+28800000).toISOString().slice(0,10)}))}})})}"""
PAINT = """(() => {
 addEventListener('pointerdown', e=>{
   if (e.target.closest('[data-open],[data-table]')) window.probe={t:performance.now()};
 }, true);
 new MutationObserver(()=>{
   const p=window.probe;
   if (p && !p.table && document.querySelector('.hist tbody tr')) {
     p.table=-1;
     requestAnimationFrame(()=>requestAnimationFrame(()=>p.table=performance.now()-p.t));
   }
 }).observe(document,{childList:true,subtree:true});
 const orig=CanvasRenderingContext2D.prototype.fillRect;
 CanvasRenderingContext2D.prototype.fillRect=function(...args){
   const ret=orig.apply(this,args), p=window.probe;
   if (p && !p.chart && this.canvas.closest('.history-chart .tc-plot') &&
     ['--pos','--neg'].some(k=>getComputedStyle(this.canvas).getPropertyValue(k).trim().toLowerCase()===String(this.fillStyle).toLowerCase())){
       p.chart=-1;
       requestAnimationFrame(()=>requestAnimationFrame(()=>p.chart=performance.now()-p.t));
   }
   return ret;
 };
})();"""


def encoded(doc):
    return gzip.compress(json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode(), 6, mtime=0)


def fixture():
    # --registry optionally exercises the entire public metadata universe.
    first, last = date(1976, 12, 11), date(2026, 12, 11)
    days = [str(d) for n in range((last-first).days+1) if (d := first + timedelta(days=n)).weekday() < 5]
    demos = {"USDJPY": "Japanese yen", "XAUUSD": "Gold", "DE10Y": "Bund 10Y", "KOSPI": "KOSPI"}
    if args.registry:
        sys.path.insert(0, str(SITE.parent))
        from history.catalog import universe
        from history.engine import blank
        rows = [blank(x) for x in universe()]
    else:
        rows = [dict(id=k, name=v, aliases=v, asset_class="FX", unit="price", region="Test",
                     calendar="FX", symbol=k, roll_note="", licence="Fixture") for k,v in demos.items()]
    blobs = {}
    for i, m in enumerate(rows):
        rng = random.Random(20261213+i)
        close, c, o, h, l = 100, [], [], [], []
        k = m["id"]
        split = len(days)//3 if k == "USDJPY" else 0
        for day in days:
            start = close
            close = round(start + rng.uniform(-.71, .71), 5)
            c.append(close)
            if len(c) <= split:
                o.append(None)
                h.append(None)
                l.append(None)
            else:
                o.append(start)
                h.append(round(max(start,close)+rng.uniform(.01,.4), 5))
                l.append(round(min(start,close)-rng.uniform(.01,.4), 5))
        data = dict(id=k, d=days, o=o, h=h, l=l, c=c, rolls=[])
        raw = encoded(data)
        if k in demos:
            blobs[k] = raw
        demo_url = "https://example.org/fixture/" + k + "/"
        m.update(source_url=demo_url + "primary", source_note="Select the daily fixture",
                 second="Synthetic check", second_source_url=demo_url + "second", second_source_note="Find the comparison",
                 prefix_url=demo_url + "prefix" if split else "", prefix_note="Choose the early sample" if split else "",
                 primary_first=days[split], prefix_last=days[split - 1] if split else "",
                 first=days[0], last=days[-1], rows=len(c), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                 bar_type="ohlc", source="Synthetic fixture", prefix="Generated prefix" if split else "",
                 splice=days[split] if split else "", expected=days[-1], next=[str(last+timedelta(days=x))+"T22:00:00Z" for x in range(3,18)], stale=int(k=="KOSPI"),
                 checked="Synthetic check", status="ok")
    index = dict(version=1, asof=days[-1], series=rows, run="20261213-1", generated="2026-12-13T00:00:00Z",
                 stale_count=1, failed_count=0, total_bytes=sum(m["bytes"] for m in rows))
    root = args.output
    root.mkdir(parents=True, exist_ok=True)
    sizes = sorted(s["bytes"] for s in rows)
    info = dict(series=len(rows), bars=len(days), median=sizes[len(rows)//2], maximum=max(sizes),
                total=index["total_bytes"], index=len(encoded(index)), sample=len(blobs["USDJPY"]))
    print(info, flush=True)
    return blobs, encoded(index), info


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlsplit(self.path)
        typ = "application/json"
        if u.path == "/api/history/read":
            if self.headers.get("Authorization") != "Bearer fixture":
                return self.send_error(401)
            ident = parse_qs(u.query).get("id", [None])[0]
            raw = blobs[ident] if ident else index
        else:
            f = (SITE / (u.path.lstrip("/") or "index.html")).resolve()
            if SITE not in f.parents or not f.is_file():
                return self.send_error(404)
            body = f.read_bytes()
            if f.name == "index.html":
                body = body.replace(b'<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/dist/umd/supabase.min.js"></script>',
                                    ("<script>"+STUB+"</script>").encode())
            typ = {".html":"text/html", ".css":"text/css", ".js":"text/javascript", ".svg":"image/svg+xml"}[f.suffix]
            raw = gzip.compress(body)
        self.send_response(200)
        self.send_header("Content-Type", typ+"; charset=utf-8")
        self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def exercise(browser, theme, desktop=False):
    context = browser.new_context(viewport=dict(width=1280,height=820) if desktop else dict(width=390,height=844),
                                  is_mobile=not desktop, has_touch=not desktop, accept_downloads=True)
    context.add_init_script("localStorage.setItem('theme2','"+theme+"')")
    context.add_init_script(PAINT)
    page = context.new_page()
    # Keep the generated edition and its publication clock on the same weekend.
    page.add_init_script("Date.now = () => Date.parse('2026-12-13T00:10:00Z')")
    page.set_default_timeout(12000)
    calls, errors = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: calls.append(r.url[len(url):]) if r.url.startswith(url) else None)
    cdp = context.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.send("Network.setBlockedURLs", {"urls":["https://*"]})
    cdp.send("Network.emulateNetworkConditions", PROFILE)
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4 if not desktop else 1})
    page.goto(url + ("/?view=history" if desktop else "/"))
    if not desktop:
        page.locator("#mainTabs [data-group=analytics]").tap()
    hist = page.locator("#analyticsTabs [data-tab=history]")
    hist.wait_for()
    boot = calls.copy()
    if not desktop:
        assert not any("history" in x.lower() for x in boot)
        hist.tap()
    search = page.locator(".hist input[type=search]")
    search.wait_for()
    search.fill("yen")
    ready = calls.copy()
    assert [x for x in ready if x.startswith("/api/history")] == ["/api/history/read"]
    def shot(name):
        page.screenshot(path=args.output/(theme+"-"+name+".png"), animations="disabled")
    if not desktop:
        shot("search")
        search.fill("gold")
        page.locator('[data-table="XAUUSD"]').tap()
        page.wait_for_function("window.probe?.table>0")
        cold_table = page.evaluate("Math.round(probe.table)")
        y = page.locator(".hist tbody tr").first.bounding_box()["y"]
        print("First table row", y, "displayed in", cold_table, "ms", flush=True)
        assert y < 844
        assert cold_table < 2000
        search.fill("yen")
    op = page.locator('[data-open="USDJPY"]')
    op.click() if desktop else op.tap()
    sheet = page.locator("dialog.history-chart[open]")
    chart = sheet.locator(".tc-chart")
    expect(chart).to_have_attribute("data-state", "ready")
    page.wait_for_function("window.probe?.table>0 && window.probe?.chart>0")
    measure = page.evaluate("({table:Math.round(probe.table),chart:Math.round(probe.chart)})")
    if not desktop:
        measure["table_with_chart"] = measure["table"]
        measure["table"] = cold_table
    print(theme, desktop, measure, flush=True)
    if desktop:
        bounds = range_dates(chart)
        area = chart.locator(".tc-plot").bounding_box()
        x, y = area["x"]+area["width"]*.4, area["y"]+area["height"]*.4
        page.mouse.move(x,y)
        page.mouse.wheel(0,-420)
        page.wait_for_timeout(250)
        zoomed = range_dates(chart)
        assert bounds != zoomed
        page.mouse.down()
        page.mouse.move(x+150, y, steps=12)
        page.mouse.up()
        page.wait_for_timeout(350)
        assert range_dates(chart) != zoomed
        sheet.locator("[data-close]").click()
        context.close()
        return {"desktop_wheel_drag":True}
    assert measure["table"] < 2000 and measure["chart"] < 2000
    assert sheet.bounding_box()["width"] == 390
    for tenor in ["1M","3M","6M","1Y","2Y","5Y","10Y","20Y","Max"]:
        button = sheet.locator('[data-tenor="'+tenor+'"]')
        button.tap()
        expect(button).to_have_attribute("aria-pressed", "true")
        if tenor == "Max":
            page.wait_for_timeout(220)
            shot("max")
    sheet.locator('[data-tenor="6M"]').tap()
    sheet.locator("[data-log]").tap()
    expect(sheet.locator("[data-log]")).to_have_attribute("aria-pressed", "true")
    page.wait_for_timeout(200)
    shot("candles")
    movement = gestures(page, cdp, chart)
    page.evaluate("history.back()")
    expect(sheet).to_have_count(0)
    expect(page.locator('.hist [data-range="1Y"]')).to_have_attribute("aria-pressed","true")
    assert page.locator(".hist tbody tr").count()==50
    for role in ("primary", "prefix", "second"):
        link = page.locator(f'.hist-caption [data-source="{role}"]')
        expect(link).to_have_attribute("href","https://example.org/fixture/USDJPY/"+role)
        expect(link).to_have_attribute("target","_blank")
        expect(link).to_have_attribute("rel","noopener noreferrer")
    expect(page.locator(".hist-caption .hist-period")).to_have_count(2)
    shot("table")
    with page.expect_download() as event:
        page.locator(".hist [data-csv]").tap()
    with event.value.path().open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        metadata = {row[0]:row[1] for row in (next(rows) for _ in range(12))}
        assert metadata["Primary URL"] == "https://example.org/fixture/USDJPY/primary"
        assert metadata["Earlier URL"] == "https://example.org/fixture/USDJPY/prefix"
        assert metadata["Check URL"] == "https://example.org/fixture/USDJPY/second"
        assert next(rows)[0] == "Date"
    page.evaluate("scrollBy(0,400)")
    shot("bars")
    page.evaluate("scrollTo(0,0)")
    page.locator('.hist [data-range="Max"]').tap()
    assert page.locator("[data-from]").input_value().startswith("1976")
    for attr, val in [("from","2026-09-10"), ("to","2026-10-01")]:
        page.locator(f"[data-{attr}]").fill(val)
        page.locator(f"[data-{attr}]").dispatch_event("change")
    assert page.locator(".hist tbody tr").count()==16
    page.locator('.hist [data-range="1Y"]').tap()
    for text, key in [("yen","USDJPY"), ("bund","DE10Y"), ("gold","XAUUSD"), ("kospi","KOSPI")]:
        search.fill(text)
        row = page.locator('.hist-list [data-add="'+key+'"]')
        row.wait_for()
        if key!="KOSPI":
            row.tap()
    page.evaluate("scrollTo(0,0)")
    shot("basket")
    with page.expect_download() as event:
        page.locator(".hist [data-workbook]").tap()
    import openpyxl
    with event.value.path().open("rb") as fd:
        wb = openpyxl.load_workbook(fd, read_only=True)
        assert set(wb.sheetnames) == {"Closes","USDJPY","DE10Y","XAUUSD"}
        for ws in wb:
            headers = {row[0]:row[1:] for row in ws.iter_rows(max_row=13, values_only=True)}
            keys = [v.split()[0] for v in headers["Date"] if v] if ws.title == "Closes" else [ws.title]
            for i,key in enumerate(keys):
                assert headers["Primary URL"][i] == f"https://example.org/fixture/{key}/primary"
                assert headers["Check URL"][i] == f"https://example.org/fixture/{key}/second"
                if key == "USDJPY":
                    assert headers["Earlier URL"][i] == "https://example.org/fixture/USDJPY/prefix"
        wb.close()
    assert sum("id=USDJPY&" in x for x in calls)==1
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    context.close()
    return dict(theme=theme, startup=boot, index_phase=ready[len(boot):], selected=calls[len(ready):],
                timing_ms=measure, movement=movement, queries=4, tenors=9, workbook=3, source_links=3, csv=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--registry", action="store_true")
    args = parser.parse_args()
    if any((p/".git").exists() for p in [args.output.resolve(), *args.output.resolve().parents]):
        raise SystemExit("Write screenshots outside Git")
    blobs, index, info = fixture()
    server = ThreadingHTTPServer(("127.0.0.1",0), Handler)
    url = "http://127.0.0.1:" + str(server.server_port)
    Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        runs = [exercise(browser, theme) for theme in ["light","dark"]]
        runs.append(exercise(browser, "light", True))
        browser.close()
    server.shutdown()
    (args.output / "network.json").write_text(json.dumps(dict(profile=PROFILE, cpu_mobile=4,
        synthetic_50y=info, runs=runs), indent=2))
