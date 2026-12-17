"""Optional offline Chromium QA for the SPX end-year viewer."""
from pathlib import Path
import argparse
import shutil
from playwright.sync_api import sync_playwright


def check(file, folder=None):
    errors=[]
    if folder:
        folder.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as plugin:
        br=plugin.chromium.launch(executable_path=shutil.which('chromium') or None,headless=True)
        page=br.new_page(viewport={'width':375,'height':824},offline=True)
        page.route('**/*',lambda r:r.abort())
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_content(file.read_text())
        page.wait_for_selector('#box:not([hidden])')
        if folder:
            page.screenshot(path=folder/'years.png',full_page=True)
        results=page.evaluate("""()=>{
          let bad=[],n=0;
          for(let i=0;i<db.windows.length;i++)for(let k=0;k<3;k++){
             const [total,rows]=db.windows[i][k],lead=rows.find(r=>r[1]===1),y=yearOf(lead);
             if(rows.reduce((s,r)=>s+r[2],0)!==total)bad.push([i,k]);
             for(const r of rows){
               const active=selectPaths(i+5,k,String(yearOf(r)));
               if(!active.items.includes(r)||active.noMatch||
                  active.items.some(q=>q!==r&&q[1]!==1)||
                  (active.items.length>1&&Math.abs(db.leg.j[r[0]]-db.leg.j[lead[0]])<60))bad.push([i,k,r[0]]);
               n++
             }
          }
          return {bad:bad.slice(0,5),n}
        }""")
        assert not results["bad"],results
        print("Selection and spacing",results,flush=True)
        for w in (320,375,430,820):
            page.set_viewport_size({'width':w,'height':826})
            results=page.evaluate("""()=>{
               let bad=[],count=0;
               const ys=['examples',...db.examples,db.years.at(-1),db.years[0]];
               for(const y of ys)for(const k of db.methods)for(const n of [5,20,120,db.turn,250,756]){
                 if(!n)continue;
                 $('year').value=y;$('width').value=n;$('method').value=k;show();
                 $('stats').querySelector('details').open=true;
                 const legend=[...document.querySelectorAll('#legend button')];
                 if(!preview.lines.every((q,i)=>legend[i].textContent.includes(date(q.start)+' – '+date(q.end))&&
                   (!i||legend[i].textContent.includes(date(q.through)))&&q.y.length===n+1+(i?60:0)&&q.y[n]===0)||
                   document.documentElement.scrollWidth>innerWidth+1||
                   [...document.querySelectorAll('button.item,table,canvas')].some(q=>q.clientWidth+2<q.scrollWidth))bad.push([y,k,n]);
                 count++
               }
               return {bad:bad.slice(0,8),count}
            }""")
            assert not results["bad"],(w,results)
            print(w,results,flush=True)
        page.click('#legend button:nth-child(2)')
        page.click('#zoom')
        page.click('#stats details button')
        page.click('#quick button:first-child')
        assert not errors,errors
        br.close()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    p.add_argument("--folder",type=Path)
    a=p.parse_args()
    check(a.file,a.folder)
