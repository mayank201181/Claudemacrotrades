"""Exercise the remaining offline C04 viewers from a read-only release directory."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from datetime import date
from collections import Counter
import argparse
import base64
import gzip
import json
import re
import shutil

BOOKS = ("phase1/divergence_paths.html", "phase5/tenor_context.html", "phase5/companions_index.html")
WIDTHS = (320, 375, 430, 768)


def payload(path):
    body = re.search(r'<script type="application/json" id="[^"]+">(.*?)</script>', path.read_text(), re.S)[1]
    if body.startswith("gzip:"):
        body = gzip.decompress(base64.b64decode(body[5:]))
    return json.loads(body)


def verify_overlay_dates(root):
    tenor, companions = [payload(root / p) for p in BOOKS[1:]]
    folder = root / "phase5"
    counts = Counter()
    for f in sorted({m["file"] for m in tenor["markets"].values()}):
        markets = payload(folder / f)["markets"]
        for name, market in tenor["markets"].items():
            if market["file"] != f:
                continue
            source = markets[name]
            leg = source["legs"][0]
            assert market["date"] == leg["d"][leg["j"][-1]]
            for m, key in enumerate(("vol", "shape", "dtw")):
                method = market["methods"][key]
                for i, idx in enumerate(method["ranks"]):
                    width = i + tenor["first"]
                    assert market["starts"][i] == leg["d"][leg["j"][-1]-width]
                    selection = source["menu"][m][i]
                    matches = [leg["d"][leg["j"][x]] for x in selection]
                    assert matches == [method["dates"][k] for k in idx], (name, width, key)
                    assert len(matches) == len(set(matches)) == 5
                    assert all(k in idx for k in method["mediandates"][i])
                    counts["tenor_links"] += 1
    origins = {p["key"]: p["lines"][1:] for p in payload(folder/"scenarios.html")["pages"]}
    local = {p["key"]: p["lines"] for p in payload(folder/"companions.html")["pages"]}
    for i, row in enumerate(companions["dates"]):
        for group in row["groups"]:
            path, key = row["origins"][group].split("#")
            assert path == "scenarios.html"
            assert row["date"] in {x["end"] for x in origins[key]}
            counts["scenario_links"] += 1
        for name, packets in companions["packets"].items():
            packet = packets[i]
            if packet["f"]:
                path, key = packet["f"].split("#")
                assert path == "companions.html"
                assert local[key][0]["end"] == companions["current"][name]
                path = local[key][packet["i"]]
                assert packet["d"] == path["end"]
                counts["companion_links"] += 1
            for j, val in enumerate(packet["v"]):
                assert (val is not None) == (packet["status"][j] == "ok")
                if val is None:
                    continue
                assert packet["f"]
                start, end = packet["d"], packet["last"][j]
                assert start < end <= path["through"]
                for reference, observed in [(row["date"], start), (row["cutoffs"][j], end)]:
                    assert 0 <= (date.fromisoformat(reference) - date.fromisoformat(observed)).days <= 3
                counts["companion_date_pairs"] += 1
    print("Linked dates", dict(counts), flush=True)


def layout(page, name, width):
    issue = page.evaluate("""()=>{
        let nodes=[...document.querySelectorAll("select, input, button, article, section, table, svg, canvas")];
        return {
          width: document.documentElement.scrollWidth - innerWidth,
          outside: nodes.filter(n=>!n.closest('.tab') && n.offsetWidth &&
              (n.getBoundingClientRect().right>innerWidth+1||n.getBoundingClientRect().left< -1))
              .map(n=>n.id||n.tagName)
        }
    }""")
    assert issue["width"] <= 1 and not issue["outside"], (name, width, issue)


def divergence(page, width):
    for clock in page.locator("#clock option").evaluate_all("a=>a.map(x=>x.value)"):
        page.select_option("#clock", clock)
        expect(page.locator("#date")).to_have_value(re.compile("^"+re.escape(clock)+"-"))
        page.check("#only")
        totals = page.evaluate("firstClock(clock.value).length")
        expect(page.locator("#date option")).to_have_count(totals)
        assert page.evaluate("options.every(t=>t.kind==='trigger')")
        date_ids = page.locator("#date option").evaluate_all("a=>a.map(x=>x.value)")
        page.click("#prev")
        expect(page.locator("#date")).to_have_value(date_ids[1])
        page.click("#next")
        expect(page.locator("#date")).to_have_value(date_ids[0])
        page.uncheck("#only")
        expect(page.locator("#date option")).to_have_count(page.evaluate("firstClock(clock.value).length"))
        page.select_option("#date", index=0)
        expect(page.locator("#title")).to_contain_text(page.evaluate("options[0].date"))
        page.click("#window")
        assert page.get_attribute("#window", "aria-pressed") == "true"
        page.click("#level")
        assert page.get_attribute("#level", "aria-pressed") == "true"
        page.locator(".panel a").nth(1).click()
        expect(page.locator(".panel.focus")).to_have_count(1)
        assert page.evaluate("selectedLeg===active.traces[1].asset")
        page.locator(".panel.focus summary").click()
        assert page.locator(".panel.focus details[open] tbody tr").count() > 0
        panel = page.locator(".panel.focus svg").first
        panel.tap(position={"x": panel.bounding_box()["width"]*.45, "y": 55})
        layout(page, "divergence", width)
    result = page.evaluate("""()=>{
      const info={traces:0,figures:0,issues:[],clipped:[],collisions:[],overflow:[]};
      // SVG boxes include extra line spacing. Measure visible glyphs.
      const ctx=document.createElement('canvas').getContext('2d'), cache=new Map();
      function ink(t){
        const text=t.textContent,anchor=t.getAttribute('text-anchor'), key=anchor+text;
        if(!cache.has(key)){
          const s=getComputedStyle(t);
          ctx.font=s.fontSize+' '+s.fontFamily;
          ctx.textAlign=anchor==='middle'?'center':anchor==='end'?'right':'left';
          const m=ctx.measureText(text);
          cache.set(key,[m.actualBoundingBoxLeft,m.actualBoundingBoxRight,m.actualBoundingBoxAscent,m.actualBoundingBoxDescent]);
        }
        const [a,b,c,d]=cache.get(key),x=+t.getAttribute('x'),y=+t.getAttribute('y');
        return {text, b:{left:x-a,right:x+b,top:y-c,bottom:y+d}};
      }
      function dateAudit(p,q,n){
        const a=n.querySelector('.legend .history').innerText,b=n.querySelector('.legend .today').innerText;
        const c=n.querySelector('.legend .after')?.innerText||'';
        if(!a.includes(p.match)||!a.includes(field===3?p.start:p.context_start)||
           !b.includes(q.match)||!b.includes(field===3?q.start:q.context_start)||
           (field===3&&p.forward&&!c.includes(p.end)))info.issues.push([active.id,p.asset,"legend"]);
        const expected=[...sampleRows(q),...sampleRows(p)];
        const table=[...n.querySelectorAll('tbody tr')];
        if(expected.length!==table.length || table.some((e,i)=>e.cells[1].textContent!==expected[i][2] ||
            +e.cells[2].textContent!==expected[i][0] || +e.cells[3].textContent!==expected[i][1] ||
            +e.cells[3].textContent!==(Date.parse(expected[i][2])-Date.parse(i<sampleRows(q).length?q.match:p.match))/86400000))
            info.issues.push([active.id,p.asset,"table"]);
        if(field===3){
          const dots=n.querySelector('svg').querySelectorAll(':scope >circle');
          if(dots.length<2||dots[0].cx.baseVal.value!==dots[dots.length-1].cx.baseVal.value ||
              dots[0].cy.baseVal.value!==dots[dots.length-1].cy.baseVal.value)
              info.issues.push([active.id,p.asset,"match"]);
        }
      }
      for(const v of views){
        active=v;
        for(const m of [3,4]){
          setBasis(m);
          if(document.documentElement.scrollWidth>innerWidth+1)info.overflow.push([v.id,m]);
          [...plot.querySelectorAll('.panel')].forEach((n,i)=>{
            info.traces++;
            const p=v.traces[i],q=current[v.clock].traces[i];
            if(innerWidth===320)dateAudit(p,q,n);
            for (let svg of n.querySelectorAll('svg')){
              info.figures++;
              const box={left:0,top:0,right:svg.viewBox.baseVal.width,bottom:svg.viewBox.baseVal.height};
              const labels=[...svg.querySelectorAll('text')].map(ink);
              for(let k=0;k<labels.length;k++){
                let a=labels[k].b;
                if(a.left<box.left-1 || a.right>box.right+1 || a.top<box.top-1 || a.bottom>box.bottom+1)
                   info.clipped.push([v.id,m,p.asset,labels[k].text]);
                for(let l=k+1;l<labels.length;l++){
                  let b=labels[l].b;
                  if(a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top)
                     info.collisions.push([v.id,m,p.asset,labels[k].text,labels[l].text]);
                }
              }
            }
          });
        }
      }
      field=3;route();
      return info;
    }""")
    print("Divergence", width, {k:(len(v),v[:2]) if isinstance(v,list) else v for k,v in result.items()},flush=True)
    for key in ("issues","clipped","collisions","overflow"):
        assert not result[key], (key,result[key][:3])


def tenor(page, width):
    bounds = page.evaluate("[db.first,db.last,db.center]")
    page.select_option("#sym", "BASKET")
    page.select_option("#meth", "dtw")
    page.select_option("#horizon", index=0)
    page.fill("#number", str(bounds[0]))
    page.press("#number", "Enter")
    assert page.is_disabled("#less")
    page.click("#more")
    assert int(page.input_value("#slider")) == bounds[0]+1
    page.click("#less")
    page.press("#slider", "End")
    assert page.is_disabled("#more")
    for tag in ["#full", "#local"]:
        box = page.locator(tag).bounding_box()
        page.tap(tag,position={"x":box["width"]/2,"y":box["height"]/2})
    assert abs(int(page.input_value("#number"))-bounds[2]) <= 1
    page.click("#listtitle")
    expect(page.locator("#all a")).to_have_count(bounds[1]-bounds[0]+1)
    page.select_option("#sym", "SOX")
    assert page.locator("#all a").last.get_attribute("href").endswith(f"#SOX/{bounds[1]}/dtw/0")
    layout(page,"tenor",width)
    page.click("#listtitle")
    result = page.evaluate("""()=>{
       let summary={samples:0,dates:[],overflows:[],links:[],marks:[]};
       for(let [a,d] of Object.entries(db.markets)){
         by("sym").value=a;
         for(let m in d.methods)for(let j=0;j<db.horizons.length;j++){
           by("meth").value=m;by("horizon").value=db.horizons[j];
           let q=d.methods[m];
           let longest=q.moves.reduce((best,x,i)=>fmt(x[j]).length>fmt(q.moves[best][j]).length?i:best,0);
           for(let n of new Set([first,db.center,last,first+longest])){
             update(n);let i=n-first,key=[a,m,n,j];summary.samples++;
             if(!by("span").textContent.includes(d.starts[i])||!by("span").textContent.includes(d.date)||
                !by("explain").textContent.includes(q.dates[q.mediandates[i][j]]))summary.dates.push(key);
             if(by("focuslink").getAttribute("href")!==d.file+"#"+[a,n,m,0].join('/'))summary.links.push(key);
             if(document.querySelector("td.here")?.textContent!==fmt(q.moves[i][j]) ||
                !by("focuslink").textContent.includes(fmt(q.moves[i][j])))summary.marks.push(key);
             if(document.documentElement.scrollWidth>innerWidth+1 ||
                 [...document.querySelectorAll("table")].some(t=>t.getBoundingClientRect().right>innerWidth+1))
                  summary.overflows.push(key);
           }
         }
       }
       return summary;
    }""")
    print("Tenor", width, {k:(len(v), v[:2]) if isinstance(v,list) else v for k,v in result.items()},flush=True)
    assert not any(result[k] for k in ("dates","links","marks","overflows")), result
    layout(page,"tenor",width)


def companions(page,width):
    page.select_option("#set","DROP")
    page.select_option("#case","Worse")
    page.select_option("#asset","US2Y10Y")
    page.select_option("#h",index=1)
    assert page.locator("#totals button").nth(1).get_attribute("aria-pressed") == "true"
    assert "bp" in page.inner_text("#units") or "basis points" in page.inner_text("#units")
    page.click("summary")
    assert page.locator("details[open]").count() == 1
    page.click("summary")
    page.locator("#totals button").first.click()
    assert page.input_value("#h") == "1"
    page.check("#missing")
    layout(page,"companions",width)
    page.uncheck("#missing")
    result=page.evaluate("""()=>{
      let summary={samples:0,rows:0,dates:[],totals:[],links:[],overflow:[]};
      for(let [key,n] of Object.entries(data.sums)){
       const [group,scenario,asset]=key.split("/");
       if(innerWidth!==320&&!(["SPX","US2Y10Y","HYG_LQD","USDJPY","VIX","GOLD_FUT"].includes(asset)))continue;
       $("set").value=group;$("case").value=scenario;$("asset").value=asset;
       const selection=data.dates.map((d,i)=>[d,data.packets[asset][i]]).filter(([d,p])=>d.groups.includes(group)&&d.scenario===scenario);
       for(let j=0;j<data.keys.length;j++){
        if(innerWidth!==320 && j!==0 && j!==5)continue;
        $("h").value=data.keys[j];
        const valid=selection.filter(([d,p])=>p.v[j]!==null);
        for(let missing of [false,true]){
          $("missing").checked=missing;show();summary.samples++;
          const rows=[...$("rows").rows],expected=missing?selection:valid;
          if(!$("now").textContent.includes(data.current[asset])||n[j][0]!==valid.length||rows.length!==expected.length||
              !$("count").textContent.includes(valid.length+" of "+selection.length)||
              $("totals").querySelector('[aria-pressed="true"] em').textContent!==n[j][1])summary.totals.push([key,j]);
          for(let i=0;i<expected.length;i++){
            summary.rows++;
            let [d,p]=expected[i],cells=rows[i].cells,spx=cells[0],local=cells[1],move=cells[2];
            if(spx.querySelector("a").textContent!==d.date || spx.querySelector("small").textContent!==d.cutoffs[j] ||
               local.firstChild.textContent!==(p.d||'—') || local.querySelector("small").textContent!==(p.last[j]||'—'))
               summary.dates.push([key,j,i]);
            if(spx.querySelector('a').getAttribute("href")!==d.origins[group] ||
               (p.f && move.querySelector('a')?.getAttribute("href")!==p.f))summary.links.push([key,j,i]);
          }
          if(document.documentElement.scrollWidth>innerWidth+1)summary.overflow.push([key,j,missing]);
        }
       }
      }
      $("missing").checked=false;show();return summary;
    }""")
    print("Companions",width,{k:(len(v),v[:2]) if isinstance(v,list) else v for k,v in result.items()},flush=True)
    assert not any(result[k] for k in ("dates","totals","links","overflow")), result
    layout(page,"companions",width)


def run(root, images=None, only=None):
    if images:
        images.mkdir(parents=True,exist_ok=True)
    if not only:
        verify_overlay_dates(root)
    with sync_playwright() as driver:
        browser=driver.chromium.launch(executable_path=shutil.which("chromium") or None,headless=True)
        ctx=browser.new_context(offline=True,has_touch=True,is_mobile=True,viewport={"width":320,"height":840})
        ctx.route("**/*",lambda route:route.abort())
        for filename,check in zip(BOOKS,(divergence,tenor,companions)):
            if only and check.__name__ not in only:
                continue
            document=(root/filename).read_text()
            for width in WIDTHS:
                errors=[]
                page=ctx.new_page()
                page.set_default_timeout(7500)
                page.on("pageerror",lambda err: errors.append(str(err)))
                page.on("request",lambda req: errors.append(req.url))
                page.set_viewport_size({"width":width,"height":840})
                page.set_content(document)
                layout(page,filename,width)
                # Native dropdown arrows vary. Report potential short labels for inspection.
                warnings=page.evaluate("""()=>{
                const ctx=document.createElement("canvas").getContext('2d'),overflow=[];
                for(let s of document.querySelectorAll('select')){
                    let k=getComputedStyle(s);
                    ctx.font=[k.fontWeight,k.fontSize,k.fontFamily].join(' ');
                    let avail=s.clientWidth-parseFloat(k.paddingLeft)-parseFloat(k.paddingRight)-18;
                    for(let opt of s.options){
                        let width=ctx.measureText(opt.text).width;
                        if(width>avail)overflow.push([s.id,opt.text,width.toFixed(),avail])
                    }
                }
                return overflow.slice(0,4)
            }""")
                if warnings:
                    print("Possible select truncation", filename, width, warnings, flush=True)
                if images:
                    page.screenshot(path=images/(Path(filename).stem+"-"+str(width)+".png"))
                check(page,width)
                assert not errors,errors
                page.close()
        browser.close()


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root",type=Path)
    cli.add_argument("--images",type=Path)
    cli.add_argument("--only",nargs="+",choices=["divergence","tenor","companions"])
    run(**vars(cli.parse_args()))
