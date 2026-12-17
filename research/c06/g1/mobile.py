"""Headless local layout test. No page navigation. All external requests are blocked."""
import json
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snapshot import get


def render(page, script, files):
    page.set_content('<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><main id="scoresBody"></main>')
    page.add_style_tag(path='site/style.css')
    page.add_script_tag(path='site/' + script + '.js')
    page.evaluate('''async ([tab,db])=>{
      Date.now=()=>Date.parse(db['h4.json'].generated_utc);
      window.fetch=async url=>{
        const data=db[new URL(url).pathname.split('/').at(-1)];
        return {ok:!!data,json:async()=>structuredClone(data)};
      };
      const root=document.querySelector('main');
      const fake={asset_id:"DEMO",asset_class:"fx",status:"OK",state:"UP",last_date:db['labels.json'].run_date,px_dp:2};
      const stored={run:{run_date:fake.last_date,params_version:'TM1',status:'OK',n_assets:1,n_events:1},
        events:[{asset_id:fake.asset_id,event_type:'CHANGE'}],states:[fake],barriers:[{pair:fake.asset_id,side:'up',k:1}]};
      const deps={active:()=>true,esc:x=>String(x??'').replace(/[<>&"]/g,''),store:()=>'',rpc:async()=>stored};
      await window[tab==='trend'?'MacroDeskTrend':'MacroDeskTechnicals'].render(root,deps);
    }''', [script,files])
    if script=='trend':
        page.wait_for_selector('#tlBox table.tl-grid')
        page.wait_for_selector('.dr-stored')
    else:
        page.wait_for_selector('.ti-overview')


def measure(page):
    return page.evaluate('''() => {
      const all=s=>Array.from(document.querySelectorAll(s)), width=x=>Math.round(x.getBoundingClientRect().width);
      const rows=all('#tlBox tbody tr');
      const wrap=s=>Math.max(0,...all(s).map(r=>r.scrollWidth-r.clientWidth));
      return {page_overflow:document.body.scrollWidth-innerWidth,
        tl1_rows:rows.length, tl1_cells:rows[0]?Array.from(rows[0].cells,width):[],
        tl1_longest_row_px:Math.max(0,...rows.map(x=>Math.round(x.getBoundingClientRect().height))),
        tl1_cell_overflow:wrap('#tlBox td'),tl1_wrapper_overflow:wrap('#tlBox .tablewrap'),tm1_wrapper_overflow:wrap('.dr-stored .tablewrap'),
        overview_cell_overflow:wrap('.ti-overview tbody td'),study_chip_overflow:wrap('.ti-rail button'),overview_overflow:wrap('.ti-ov-wrap')};
    }''')


if __name__=='__main__':
    db = {n+'.json':get(b,n+'.json') for b,n in [
        ('trend','ta_summary'),('trend','labels'),('technicals','indicators'),
        ('technicals','ta_comparisons'),('technicals-h4','h4')]}
    results={}
    with sync_playwright() as play:
        browser=play.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--disable-background-networking'])
        for width in (320,360,390,1366):
            for tab in ('technicals','trend'):
                page=browser.new_page(viewport=dict(width=width,height=844),offline=True)
                page.route('**/*',lambda route:route.abort())
                render(page,tab,db)
                results[f'{tab}_{width}']=measure(page)
                page.close()
        browser.close()
    print(json.dumps(results,indent=2))
