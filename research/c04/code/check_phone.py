"""Optional offline Chromium QA for the mobile digest and core path explorer.

Run alongside check_event_view.py and check_books.py. The optional host
needs Playwright and Chromium. No build-time or external data dependencies.
"""
from pathlib import Path
import argparse
import shutil

from playwright.sync_api import sync_playwright


WIDTHS=(320,375,430,820)


def inspect(path,browser,screens=None):
    failures=[]
    pg=browser.new_page(viewport={'width':375,'height':830},offline=True)
    pg.route("**/*",lambda r:r.abort())
    pg.on('pageerror',lambda e:failures.append(str(e)))
    pg.set_content(path.read_text())
    atlas=path.name=="atlas.html"
    pg.wait_for_selector('#plot polyline' if atlas else '#box:not([hidden])',timeout=20000)
    def screenshot(label):
        if screens:
            pg.screenshot(path=str(screens/(label+'.png')),full_page=True)
    screenshot(path.stem)
    def size():
        return pg.evaluate("""()=>({
            page:document.documentElement.scrollWidth,
            clipped:[...document.querySelectorAll('button.item, table, #legend, canvas, #swingtext, summary')].filter(
            n=>n.clientWidth>0&&n.scrollWidth>n.clientWidth+2).map(n=>n.tagName+' '+n.textContent.slice(0,24))
        })""")
    if atlas:
        tests=pg.evaluate("""()=>{
           const fail=[],counts={panels:0,lines:0};
           $('swingpanel').open=true;
           for(const v of dataset.views){
             const n=v.matches.length;
             change(v.asset,v.window,v.method,n-1,false);
             const legend=[...document.querySelectorAll('#legend .legend-item')];
             const expect=[day(v.current_start)+' – '+day(v.as_of),...v.matches.map(x=>day(x.start)+' – '+day(x.end))];
             if(legend.length!==expect.length||!legend.every((node,i)=>node.textContent.includes(expect[i])))fail.push(v.asset+' legend');
             if(n){
               if($('swingpanel').hidden||!$('swingtext').textContent.includes(day(v.matches[n-1].end)))fail.push(v.asset+' swing');
               for(const t of [v,v.matches[n-1]])for(const a of t.swings){
                 if(!$('swingtext').textContent.includes(day(a[0])))fail.push(v.asset+' extreme date');
               }
             }else if(!$('swingpanel').hidden)fail.push(v.asset+' stale selection');
             counts.panels++;counts.lines+=n;
           }
           change('SPX','120','vol',0,false);
           return {fail,...counts}
        }""")
        screenshot('swings')
        pg.click('#zoom')
        pg.click('#vols')
        pg.click('#zoom')
        pg.click('#legend button[data-rank="1"]')
        pg.click('#compare summary')
    else:
        tests=pg.evaluate("""()=>{
           let fail=[],panels=0,lines=0;
           for(const [i,p] of pages.entries()){
             $('asset').selectedIndex=i;show();
             if($('group').selectedOptions[0].text!==groups[p.section])fail.push(p.key+' category');
             const legend=[...document.querySelectorAll('#legend button')];
             if(legend.length!==p.lines.length||!p.lines.every((o,k)=>legend[k].textContent.includes(date(o.start)+' – '+date(o.end))&&
               (!k||legend[k].textContent.includes(date(o.through)))))fail.push(p.key+' dates');
             if(p.rowLabels&&$('stats').querySelectorAll('tr').length!==p.lines.length)fail.push(p.key+' forward table');
             if(p.swings){
               $('stats').querySelector('details').open=true;
               if($('stats').querySelectorAll('details tr').length!==2*(p.lines.length+1))fail.push(p.key+' swings');
             }
             if($('vis').height<180||document.body.scrollWidth>376)fail.push(p.key+' width');
             panels++;lines+=p.lines.length-1
           }
           const picks=[...$('datepick').options].slice(1);
           for(const item of picks){
             $('datepick').value=item.value;$('datepick').onchange({target:$('datepick')});
             const [key,i]=item.value.split('/');
             if(focus!==+i||preview.key!==key||!item.textContent.includes(date(preview.lines[+i].end)))fail.push(key+' jump');
           }
           for(const b of document.querySelectorAll('#cases button')){
             b.click();if(preview.section!==b.dataset.jump||focus!==-1)fail.push('category jump')
           }
           return {fail,panels,lines,dates:picks.length}
        }""")
        pg.click('#early summary')
        pg.click('#zoom')
        pg.click('#legend button:nth-child(2)')
        screenshot('brief-detail')
        pg.select_option('#group',label='SPX paths')
        pg.click('#stats details summary')
        screenshot('brief-swing')
    assert not tests['fail'],tests['fail'][:10]
    for width in WIDTHS:
        pg.set_viewport_size({'width':width,'height':830})
        v=size()
        assert v['page']<=width+1 and not v['clipped'],(width,v)
    assert not failures,failures[:5]
    print(path.name,tests,'widths',WIDTHS,flush=True)
    pg.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('books',nargs='+',type=Path)
    p.add_argument('--screens',type=Path)
    args=p.parse_args()
    if args.screens:
        args.screens.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as api:
        browser=api.chromium.launch(executable_path=shutil.which('chromium') or None,headless=True)
        for name in args.books:
            inspect(name,browser,args.screens)
        browser.close()


if __name__=='__main__':
    main()
