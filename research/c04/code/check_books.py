"""Optional headless layout checks of the local overlays using Playwright Chromium."""
from pathlib import Path
import argparse
import tempfile
import shutil

from playwright.sync_api import sync_playwright


def verify(f,br,pictures=None):
    errors=[]
    page=br.new_page(viewport={'width':390,'height':840},offline=True)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content(f.read_text())
    page.wait_for_selector('#box:not([hidden])',timeout=15000)
    if pictures:
        page.screenshot(path=str(pictures/(f.stem+'.png')),full_page=True)
    n=page.locator('#asset option').count()
    assert n>0
    books=page.evaluate("Boolean(markets)")
    for w in [320,390,580,930]:
        page.set_viewport_size(dict(width=w,height=830))
        sizes=page.evaluate("""()=>({w:document.documentElement.scrollWidth,
            clipped:[...document.querySelectorAll('button.item,#vis,table')].filter(
               el=>el.clientWidth+2<el.scrollWidth).map(el=>el.textContent)})""")
        assert sizes['w']<=w+1 and not sizes['clipped'],(f,w,sizes)
    page.set_viewport_size(dict(width=375,height=835))
    # Sample every instrument at its maximum and minimum supported lengths.
    result=page.evaluate("""()=>{let failed=[],total=0;
      function check(){
        const q=preview.lines;
        const native=preview.levels||preview.precision!==undefined;
        const snapshot=preview.snapshot===true;
        if(q.length<2||q.length>6||q[0].through!==q[0].end||
           q.some(x=>x.start>=x.end||!x.y.length||!Number.isFinite(x.y[x.zero])||
           x.x[x.zero]!==0||(!native&&!snapshot&&x.y[x.zero]!==0))||q.slice(1).some(
           x=>snapshot ? x.through!==x.end : x.through<=x.end)||document.body.scrollWidth>376||
           [...document.querySelectorAll('#legend button')].some(
           x=>!x.textContent.includes('–')||x.scrollWidth>x.clientWidth+1))failed.push(preview.key);
        total++
      }
      let picker=$('asset');
      for(let i=0;i<picker.options.length;i++){
        picker.selectedIndex=i;
        if(markets){
          initMenu();
          for(let k=0;k<3;k++) {
            $('method').selectedIndex=k;
            const menu=markets[picker.value].menu[k];
            const last=menu.findLastIndex(s=>s[0]>=0);
            for(let t of [0,Math.min(115,last),last]){
              if(t<0||menu[t][0]===-1)continue;
              $('width').value=t+5;
              show();check();
            }
          }
        }else{show();check()}
      }
      return {total,failed}}""")
    assert not result['failed'],(f,result['failed'][:12])
    page.select_option('#asset', index=0)
    page.click('#zoom')
    page.click('#legend button:nth-child(2)')
    page.click('#next')
    page.click('#prev')
    assert not errors,errors
    page.close()
    return f.name,n,result['total']


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('files',nargs='+',type=Path)
    cli.add_argument('--pictures',type=Path)
    a=cli.parse_args()
    if a.pictures:
        a.pictures.mkdir(exist_ok=True,parents=True)
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=shutil.which('chromium') or None,headless=True)
        for path in a.files:
            print(*verify(path,b,a.pictures),flush=True)
        b.close()
