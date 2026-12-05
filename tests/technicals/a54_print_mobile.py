"""Render artificial DTCC distributions in the real 390px chart, without remote data."""

import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

SITE = Path(__file__).resolve().parents[2] / "site"
SETUP = """theme => {
  document.documentElement.dataset.theme = theme;
  const api = window.LightweightCharts;
  window.LightweightCharts = {...api, createChart(...args) {
    const chart = api.createChart(...args); window.testChart = chart;
    return chart;
  }};
  const dates = ['2001-03-05','2001-03-06','2001-03-07','2001-03-08','2001-03-09'];
  const daily = dates.map((d,i) => i === 2 ? [d,null,null,null,null,1] : [d,10+i,8+i,4+i,2+i,5+i]);
  const weekly = [[dates[4],10,12,4,6,28]];
  const build = 'b'.repeat(20);
  MacroDeskCharts.open({id:'TEST',group:'Rates',name:'Test distribution'}, {build,
    load: async q => {
      const sessions = q.frame === 'D' ? daily : weekly;
      const good = sessions.filter(row => row[4] !== null);
      if (q.study) return {asset:'TEST', build, frame:q.frame,horizon:'ALL',study:q.study,
        dates:good.map(x=>x[0]),reading:good.map((x,i)=>48+i),lines:{},events:{}};
      return {asset:'TEST', name:'Test', unit:'bp', frame:q.frame, build, horizon:'ALL',
        status:'fresh', available:{D:['ALL'],W:['ALL']}, visibleFrom:sessions[0][0],
        bars:good.map(row=>[row[0],null,null,null,row[4]]), printSessions:sessions};
    }
  });
}"""


def run(chromium):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chromium)
        for theme in ("light", "dark"):
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
            page = ctx.new_page()
            failures = []
            page.on("pageerror", lambda err: failures.append(str(err)))
            page.set_content('<meta name="viewport" content="width=device-width, initial-scale=1"><main></main>')
            page.add_style_tag(path=SITE / "style.css")
            page.add_script_tag(path=SITE / "vendor/lightweight-charts-5.3.0/lightweight-charts.standalone.production.js")
            for script in ("technical-chart-studies.js", "technical-charts.js"):
                page.add_script_tag(path=SITE / script)
            page.evaluate(SETUP, theme)
            chart = page.locator(".tc-sheet .tc-chart")
            expect(chart).to_have_attribute("data-state", "ready")
            expect(chart.locator(".tc-unit")).to_contain_text("DTCC 5Y print median, not a dealer close")
            fields = chart.locator(".tc-quote b")
            assert fields.all_text_contents() == ["14.00", "12.00", "8.00", "6.00", "9"]
            # Both outside ticks are visible within the automatically scaled pane.
            geom = page.evaluate("""() => {
              const pane = testChart.panes()[0], range = pane.getHTMLElement().getBoundingClientRect();
              const s = pane.getSeries()[0];
              return {type:s.seriesType(), height:range.height, y:[2,14].map(p=>s.priceToCoordinate(p)),
                      xy:[range.left+testChart.timeScale().timeToCoordinate('2001-03-07'),range.top+.36*range.height]};
            }""")
            assert geom["type"] == "Custom" and all(0 <= y <= geom["height"] for y in geom["y"])
            page.mouse.move(*geom["xy"])
            expect(chart.locator(".tc-quote time")).to_have_text("2001-03-07")
            assert fields.all_text_contents() == ["—", "—", "—", "—", "1"]
            chart.locator(".tc-study-picker summary").tap()
            chart.locator('[data-tc-study="rsi"]').tap()
            expect(chart).to_have_attribute("data-studies-ready", "true")
            points = page.evaluate("testChart.panes()[1].getSeries()[0].data()")
            assert [p["time"] for p in points] == ["2001-03-05", "2001-03-06", "2001-03-08", "2001-03-09"]
            assert [p["time"] for p in points if p.get("color") == "transparent"] == ["2001-03-06"]
            chart.locator('[data-tc-frame="W"]').tap()
            expect(chart.locator(".tc-unit")).to_contain_text("Weekly range of daily P10–P90")
            assert fields.all_text_contents() == ["10.00", "12.00", "4.00", "6.00", "28"]
            assert chart.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
            assert not failures, failures
            ctx.close()
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--chromium")
    run(parser.parse_args().chromium)
    print("PASS: daily + weekly percentile ranges, both outside ticks, gap count and study pane at 390px in both themes")
