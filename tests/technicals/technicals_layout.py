"""Native mobile layout supplement to technicals_render.cjs.

Requires Playwright, a Chromium executable and the base repo's site/style.css.
Example: python tests/technicals_layout.py --sample sample_out --style site/style.css
"""
import argparse
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DATA = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/technicals-data/"

def check(sample, style, executable):
    css=style.read_text()+"\n"+(ROOT/"site/style.css.append").read_text()
    script=(ROOT/"site/technicals.js").read_text()
    report=[]
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path=executable, headless=True)
        for theme in ("light","dark"):
            context=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,
                                        has_touch=True,color_scheme=theme)
            page=context.new_page()
            def route(req):
                url=req.request.url
                if url=="https://desk.test/":
                    req.fulfill(content_type="text/html",body='<meta name="viewport" content="width=device-width, initial-scale=1"><main></main>')
                elif url.startswith(DATA):
                    file=sample/unquote(urlsplit(url[len(DATA):]).path)
                    req.fulfill(content_type="application/json",body=file.read_bytes(),
                                headers={"Access-Control-Allow-Origin":"*"})
                else:
                    raise AssertionError("Unexpected request to "+url)
            page.route("**/*",route)
            page.goto("https://desk.test/")
            page.add_style_tag(content=css)
            page.add_script_tag(content=script)
            page.evaluate("theme=>document.documentElement.dataset.theme=theme",theme)
            page.evaluate("""window.MacroDeskTechnicals.render(document.querySelector('main'), {
                esc: s => {const e=document.createElement('span');e.textContent=s;return e.innerHTML.replaceAll('"','&quot;');},
                active: () => true})""")
            assert page.locator(".te section").first.locator("h2").inner_text()=="Today"
            assert page.locator("html").evaluate("el=>getComputedStyle(el).colorScheme")==theme
            assert page.locator("body").evaluate("el=>el.scrollWidth<=innerWidth")
            page.locator('button[data-group="Indices"]').click()
            page.locator('button[data-group="All"]').click()
            for symbol in ("EURUSD","SPX","US10Y"):
                page.locator("[data-picker]").select_option(symbol)
                table=page.get_by_role("table",name="Signal catalogue")
                table.wait_for()
                assert page.locator("body").evaluate("el=>el.scrollWidth<=innerWidth")
                assert table.locator("tbody tr").first.evaluate("el=>getComputedStyle(el).display")=="grid"
                page.locator("[data-sort-select]").select_option("hit")
                page.locator("[data-help]").first.click()
                assert page.locator("dialog").evaluate("d=>d.matches(':modal') && d.getBoundingClientRect().right<=innerWidth")
                page.keyboard.press("Escape")
                assert not page.locator("dialog").is_visible()
                report.append(dict(theme=theme,asset=symbol,width=390,height=844,
                                   document_overflow=False,sort="OOS hit",help="native dialog, Escape"))
            context.close()
        browser.close()
    print(json.dumps({"engine":"Chromium","result":"PASS","panels":report},indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample",type=Path,default=ROOT/"sample_out")
    parser.add_argument("--style",type=Path,default=ROOT/"site/style.css")
    parser.add_argument("--chromium")
    args=parser.parse_args()
    check(args.sample,args.style,args.chromium)
