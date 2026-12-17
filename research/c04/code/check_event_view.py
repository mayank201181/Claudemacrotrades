"""Optional offline Chromium check of an event_paths.html book. Requires Playwright."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright


CHECK_PROJECTIONS = """() => {
 const failed = [], shifts = [];
 let windows = 0, maxError = 0;
 for (const v of views) {
   const t = (Date.parse(v.current.match)-Date.parse(v.current.anchor))/86400000;
   for (const r of [v.current,...v.past]) {
     const a = coordinates(v,r,true), b = coordinates(v,r,false);
     const [days,values] = model.traces[r.key];
     shifts.push(a.shift);
     if (a.x[r.i]!==t/model.month_days || a.y[r.i]!==0 ||
         b.x[r.i]!==days[r.i]/model.month_days || b.y[r.i]!==values[r.i] ||
         b.y[0]!==0 || b.shift!==0 || (v.immediate && r.i!==0)) failed.push(v.id);
     if (!r.moves) continue;
     for (const [k,h] of [5,10,20,30,60].entries()) {
       maxError = Math.max(maxError,Math.abs(a.y[r.i+h]-r.moves[k]));
     }
     windows++;
   }
 }
 return {pages:views.length, windows, maxError, failed,
         firstShift:Math.min(...shifts), lastShift:Math.max(...shifts)};
}"""


SAMPLES = """() => {
 const find = test => views.find(test)?.id;
 return [...new Set([model.initial,
   find(v=>v.clock==='US tariff increases' && v.asset==='SPX' && !v.immediate),
   find(v=>v.asset==='US10Y' && v.clock==='ECB first cut' && !v.immediate),
   find(v=>v.immediate && v.current.j<60 && v.past.length===5 && v.asset==='SPX')
       || find(v=>v.immediate),
   find(v=>v.asset==='USH_DOW_D'),
   find(v=>v.unit==='bp' && v.past.some(r=>Math.max(...r.moves.map(Math.abs))>=200)),
   find(v=>v.asset==='SPX' && !v.immediate && v.past.some(r=>coordinates(v,r,true).x[0]<0))
 ].filter(Boolean))];
}"""


CHECK_LAYOUT = """() => {
 const q = id => document.getElementById(id);
 const svg = q('plot'), box = svg.getBoundingClientRect();
 const dots = [...svg.querySelectorAll('circle')].map(t=>[t.cx.baseVal.value,t.cy.baseVal.value]);
 const legend = [...q('legend').tBodies[0].rows], dates = [current.current,...current.past];
 const labels = [...svg.querySelectorAll('text')].map(t=>t.getBoundingClientRect());
 const clipped = labels.some(a=>a.left<box.left-1 || a.top<box.top-1 ||
                            a.right>box.right+1 || a.bottom>box.bottom+1);
 const collision = labels.some((a,k)=>labels.slice(k+1).some(b=>
   a.left<b.right && a.right>b.left && a.top<b.bottom && a.bottom>b.top));
 const overflow = [document.documentElement,q('legend').parentElement,q('moves').parentElement]
   .some(el=>el.scrollWidth>el.clientWidth+1);
 const aligned = dots.length===dates.length && dots.every(p=>p[0]===dots[0][0] && p[1]===dots[0][1]);
 const dated = dates.every((r,i)=>[r.anchor,r.start,r.match,r.last].every(d=>legend[i].textContent.includes(d)));
 return {clipped,collision,overflow,aligned,dated};
}"""


def verify(path, browser):
    errors = []
    page = browser.new_page(offline=True, has_touch=True, is_mobile=True,
                            viewport={"width": 375, "height": 844})
    page.route("**/*", lambda route: route.abort())
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_content(path.read_text(encoding="utf-8"))
    page.wait_for_selector("#trace0")
    assert page.get_attribute("#matched", "aria-pressed") == "true"
    result = page.evaluate(CHECK_PROJECTIONS)
    # The two arrays in the payload have separately rounded display precision.
    assert not result["failed"] and result["maxError"] < 1e-4, result
    samples = page.evaluate(SAMPLES)
    assert samples
    widths = (320, 375, 430, 1280)
    for width in widths:
        page.set_viewport_size({"width": width, "height": 844})
        for key in samples:
            page.evaluate("id=>{matched=true;zoomed=false;render(views.find(v=>v.id===id))}", key)
            layout = page.evaluate(CHECK_LAYOUT)
            assert layout["aligned"] and layout["dated"], (key, layout)
            assert not any(layout[k] for k in ("clipped", "collision", "overflow")), (width, key, layout)
            if width != 375:
                continue
            moves = page.inner_text("#moves")
            page.click("#elapsed")
            assert page.inner_text("#moves") == moves
            immediate = page.evaluate("current.immediate")
            assert page.is_disabled("#zoom") == immediate
            if not immediate:
                page.click("#matched")
                page.click("#zoom")
                assert page.inner_text("#zoom") == "Full path"
                assert page.inner_text("#moves") == moves
                assert not page.locator("#trace0 path").count()
                toggle = "#legend tbody tr:nth-child(2) button"
                page.click(toggle)
                page.click("#elapsed")
                assert not page.is_visible("#trace1")
                page.click(toggle)
                assert page.is_visible("#trace1")
    assert not errors, errors
    page.close()
    print(result, len(samples), "layout samples at widths", widths)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    args = parser.parse_args()
    with sync_playwright() as driver:
        chromium = driver.chromium.launch(executable_path=shutil.which("chromium") or None,
                                          headless=True)
        verify(args.html, chromium)
        chromium.close()
