"""Offline check of the pre-C05 chart's comparisons and freshness.

From repository root, with Playwright and the Technicals dependencies installed.
Uses synthetic fixtures and vendored chart library only.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import sys
import json

sys.path[:0] = [str(Path.cwd()), str(Path('tests/technicals').resolve())]
from a53_mobile import Fixture, SITE, PROBE
from playwright.sync_api import sync_playwright, expect

SCRIPT = """([data, study, build, lag]) => {
  window.MacroDeskLag = d => d < lag ? 1 : 0;
  window.release?.();
  window.release = MacroDeskCharts.mount(document.querySelector("main"),
    {id:data.asset,group:"Indices",daily:data.bars.at(-1)[0], sessions_behind: 1},
    {build, load: async q => q.study ? study : data});
}"""

def audit(browser, fixture):
    page = browser.new_page(viewport={'width':390,'height':844},has_touch=True, is_mobile=True)
    errors = []
    page.on('pageerror',lambda x:errors.append(str(x)))
    page.set_content('<meta name="viewport" content="width=device-width, initial-scale=1"><main></main>')
    page.add_style_tag(path=SITE/'style.css')
    page.add_script_tag(content=PROBE)
    page.add_script_tag(path=SITE/'vendor/lightweight-charts-5.3.0/lightweight-charts.standalone.production.js')
    for f in ('technical-chart-studies.js','technical-charts.js'):
        page.add_script_tag(path=SITE/f)
    feed = fixture.candle_window('D','6M')
    study = fixture.study_window('D','6M','rsi')
    cutoff = feed['bars'][-1][0]
    page.evaluate(SCRIPT,[feed,study,fixture.build,cutoff])
    chart = page.locator('.tc-chart')
    expect(chart).to_have_attribute('data-state','ready')
    chart.locator('[data-tc-overlay="sma50"]').tap()
    chart.locator('.tc-study-picker summary').tap()
    chart.locator('[data-tc-study="rsi"]').tap()
    expect(chart.locator('[data-quote-study="rsi"]')).to_be_visible()
    response = dict(quote=chart.locator('.tc-quote').inner_text(),
                    readings=chart.locator('.tc-study-quote').inner_text(),
                    width_ok=chart.evaluate('el => el.scrollWidth <= el.clientWidth+1'),
                    metadata=chart.locator('.tc-unit').inner_text())
    # End with a DTCC gap. Only sessions with a median belong to the native tape.
    sample = feed['bars'][-4:]
    gap = {**feed, 'bars':[[r[0], None, None, None,r[4]] for r in sample[:-1]],
           'printSessions':[r+[5] for r in sample[:-1]]+[[cutoff,None,None,None,None,1]],
           'visibleFrom':sample[0][0], 'unit':'bp','status':'stale'}
    page.evaluate(SCRIPT,[gap,study,fixture.build,cutoff])
    expect(chart).to_have_attribute('data-state','ready')
    response['gap'] = dict(last_bar=sample[-2][0],last_gap=cutoff,
                           metadata=chart.locator('.tc-unit').inner_text(),
                           stale_highlight=chart.locator('.tc-unit.tc-lag').count(),
                           quote=chart.locator('.tc-quote').inner_text())
    page.evaluate(SCRIPT,[feed,study,'c'*20,cutoff])
    expect(chart).not_to_have_attribute('data-state','loading')
    response['wrong_build'] = chart.get_attribute('data-state')
    page.evaluate(SCRIPT,[{**feed,'frame':'W'},study,fixture.build,cutoff])
    expect(chart).not_to_have_attribute('data-state','loading')
    response['wrong_frame'] = chart.get_attribute('data-state')
    page.close()
    assert not errors, errors
    # The synthetic candle values stay out of the saved receipt as well.
    response["candle_comparison"] = "vs" in response.pop("quote")
    values = response.pop("readings")
    response["study_comparison"] = "vs prior" in values
    response["ma_comparison"] = "vs close" in values
    response["gap"]["comparison"] = "vs" in response["gap"].pop("quote")
    return response

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase',choices=('before','after'))
    args = parser.parse_args()
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        fixture = Fixture(Path(tmp))
        browser = pw.chromium.launch()
        output = audit(browser,fixture)
        browser.close()
    print(json.dumps(output, indent=2))
    Path(__file__).with_name(args.phase+'-audit.json').write_text(json.dumps(output, indent=2)+'\n')
