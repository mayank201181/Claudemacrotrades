"""Offline layout and control tests for the two-date view in the companion book."""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright


def exercise(file, screenshots=None):
    errors = []
    if screenshots:
        screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=shutil.which("chromium") or None,headless=True)
        pg=browser.new_page(viewport={"width":375,"height":824},offline=True)
        pg.route("**/*",lambda route:route.abort())
        pg.on('pageerror',lambda e:errors.append(str(e)))
        pg.set_content(file.read_text())
        pg.wait_for_selector("#box:not([hidden])")
        pg.click("#picking")
        pg.wait_for_selector("#twopick:not([hidden])")
        if screenshots:
            pg.screenshot(path=str(screenshots/"pair.png"),full_page=True)
        info=pg.evaluate("""()=>{const q=JSON.parse($('pair').textContent);
            return {a:$('one').value,b:$('two').value,choices:$('shared').options.length,
              d:q.active, count:Object.keys(q.dates).length,markets:Object.keys(q.units).length}
            }""")
        print(info,flush=True)
        assert [info['a'],info['b']]==info['d'] and info["choices"]>0 and not errors,errors
        pg.click("#twodata summary")
        for w in (320,375,430,820):
            pg.set_viewport_size({"width":w,"height":820})
            clip=pg.evaluate("""()=>[document.documentElement.scrollWidth,
            [...document.querySelectorAll('#legend button,table,summary,button,#twopick select')]
            .filter(el=>el.clientWidth>0&&el.scrollWidth>el.clientWidth+2).map(el=>el.tagName+' '+el.textContent.slice(0,27))]""")
            assert clip[0]<=w+1 and not clip[1],(w,clip)
        pg.set_viewport_size({"width":375,"height":820})
        pg.click('#twodata summary')
        pg.click('#zoom')
        pg.click('#legend button:nth-child(2)')
        pg.click('#reveal')
        assert pg.evaluate("""()=>preview.lines.every(q=>q.zero===q.y.length-1&&q.x.at(-1)===0&&q.through===q.end)&&
                     $('zoom').disabled&&!$('legend').textContent.includes('through')&&!$('twodata').querySelector('.moves')""")
        if screenshots:
            pg.screenshot(path=str(screenshots/"before.png"),full_page=True)
        pg.click('#reveal')
        results=pg.evaluate("""()=>{
         const db=JSON.parse($('pair').textContent),fails=[],seen=new Set(),shared=new Set(),samples=new Set();
         function check(){
           const d=[$('one').value,$('two').value],asset=$('shared').value;
           if(d[0]===d[1]||!d.every(q=>db.dates[q].groups.includes($('pickset').value)))fails.push(d);
           seen.add(d[0]);seen.add(d[1]);shared.add(asset);samples.add($('pickset').value);
           const past=d.map(a=>db.lines[a][asset]);
           if(!$('two').selectedOptions[0]||!$('one').selectedOptions[0]||$('one').selectedOptions[0].disabled||$('two').selectedOptions[0].disabled)fails.push('disabled '+d);
           if(preview.lines.length!==3||d.some((x,i)=>{
            const [k,j]=past[i],line=pages.find(p=>p.key===k).lines[j],b=preview.lines[i+1];
            return b.x!==line.x||b.y!==line.y||b.start!==line.start||b.end!==line.end||b.through!==line.through||
             !$('legend').textContent.includes(date(b.start)+' – '+date(b.end))||!$('legend').textContent.includes(date(b.through))}))fails.push('mismatch '+d);
           const v=preview.lines[0];
           if(v.zero!==v.y.length-1||v.y.at(-1)!==0||!$('legend').textContent.includes(date(v.start)+' – '+date(v.end)))fails.push('current '+asset);
         }
         for(const opt of $('pickset').options){$('pickset').value=opt.value;$('pickset').onchange();check()}
         $('pickset').value='all';$('pickset').onchange();
         let ds=Object.keys(db.dates);
         $('one').value=ds[0];$('two').value=ds[1];$('two').onchange();
         for(const d of ds){
           if(d===$('two').value)continue;
           $('one').value=d;$('one').onchange();check();
           for(let m of [...$('shared').options].map(o=>o.value))if(!shared.has(m)){
             $('shared').value=m;$('shared').onchange();check()
           }
         }
         return {fail:fails.slice(0,5),days:seen.size,markets:shared.size,groups:samples.size}
        }""")
        assert results["days"]==info["count"] and not results["fail"],results
        assert results["markets"]==info["markets"],results
        print(results,flush=True)
        pg.click('#normal')
        pg.click('#next')
        pg.click('#zoom')
        pg.click('#picking')
        assert pg.locator("#twopick").is_visible()
        assert not errors,errors
        browser.close()


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("file",type=Path)
    cli.add_argument("--screenshots", type=Path)
    a=cli.parse_args()
    exercise(a.file,a.screenshots)
