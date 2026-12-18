"""Validate the indicator tab's real mobile layout under Chromium.

python tests/technicals/technicals_layout.py --sample sample_out --style site/style.css
"""

import argparse
import json
import shutil
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/technicals-data/"


def fits(page):
    """The chip rail may scroll; the document, controls and data tables must fit."""
    metrics = page.evaluate("""() => ({
        outer: document.documentElement.scrollWidth, width: innerWidth,
        // Wide tables that scroll inside their own wrapper (Market overview) are measured by the wrapper.
        sections: [...document.querySelectorAll('.ti table:not(.ti-ov-wrap table),.ti-ov-wrap,.ti-heading,.ti-nav,.ti-tallies')]
            .map(el => [el.getBoundingClientRect().left, el.getBoundingClientRect().right])
    })""")
    assert metrics["outer"] <= metrics["width"], metrics
    assert all(left >= 0 and right <= metrics["width"] + 1 for left, right in metrics["sections"]), metrics


def check(sample, style, executable):
    catalog = json.loads((sample / "indicators.json").read_text())
    titles = {s["id"]: s["name"] for s in catalog["studies"]}
    css = style.read_text()
    suffix = (ROOT / "site/style.css.append").read_text()
    if not css.endswith(suffix):
        css += "\n" + suffix
    script = (ROOT / "site/technicals.js").read_text()
    panels = []

    def route(request):
        url = request.request.url
        if url == "https://desk.test/":
            request.fulfill(content_type="text/html", body=(
                '<!doctype html><html lang="en"><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width, initial-scale=1"></head>'
                '<body><main><section id="view-scores"><div id="scoresBody"></div></section></main></body></html>'))
        elif url.startswith(BASE):
            file = sample / unquote(urlsplit(url[len(BASE):]).path)
            request.fulfill(content_type="application/json", body=file.read_bytes(),
                            headers={"Access-Control-Allow-Origin": "*"})
        else:
            raise AssertionError("Unexpected request to " + url)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, headless=True)
        for theme in ("light", "dark"):
            context = browser.new_context(viewport={"width": 390, "height": 844},
                                          is_mobile=True, has_touch=True, color_scheme=theme)
            page = context.new_page()
            page.route("**/*", route)
            page.goto("https://desk.test/")
            page.add_style_tag(content=css)
            page.add_script_tag(content=script)
            page.evaluate("theme => document.documentElement.dataset.theme = theme", theme)
            page.evaluate("""window.MacroDeskTechnicals.render(document.querySelector('#scoresBody'), {
                esc: s => {const el=document.createElement('span'); el.textContent=s; return el.innerHTML.replaceAll('"','&quot;');},
                active: () => true})""")
            assert page.locator("html").evaluate("el=>getComputedStyle(el).colorScheme") == theme
            expect(page.locator(".ti-intro h2")).to_have_text("Confluence")
            for side in ("bull", "bear", "fresh"):
                expect(page.locator(f'[data-block="{side}"]')).to_be_visible()
            fits(page)
            for heading in page.locator(".ti-leaders thead th:nth-child(-n+5)").all():
                assert heading.evaluate("""el => {
                    const range=document.createRange(); range.selectNodeContents(el);
                    return range.getClientRects().length === 1;
                }"""), f"Header wraps at iPhone width: {heading.inner_text()}"
            for study in ("rsi", "ichimoku", "outside"):
                if study == "outside":
                    page.locator('[data-frame="W"]').click()
                page.locator(f'[data-study="{study}"]').click()
                expect(page.locator(".ti-intro h2")).to_have_text(titles[study])
                if study == "rsi":
                    page.locator('[data-group="FX G10"]').click()
                for key in ("high", "low", "flags"):
                    page.locator(f'[data-jump="{key}"]').click()
                    expect(page.locator(f'[data-block="{key}"] h3')).to_be_focused()
                fits(page)
                first_row = page.locator('[data-block="high"] tr[data-row]').first
                if first_row.count():
                    assert first_row.evaluate("el => getComputedStyle(el).display") == "grid"
                if study == "rsi":
                    page.locator('[data-group="All"]').click()
            for symbol in ("EURUSD", "SPX", "US10Y"):
                page.locator("[data-picker]").select_option(symbol)
                expect(page.locator("[data-card-title]")).to_contain_text(symbol)
                table = page.locator(".ti-card-table")
                expect(table.locator("tbody tr")).to_have_count(len(titles))
                history = table.locator("summary").first
                history.click()
                assert history.evaluate("el => el.parentElement.open")
                fits(page)
            panels.append({"theme": theme, "views": ["Confluence", "RSI", "Ichimoku", "Outside bar (W)",
                                                     "EURUSD", "SPX", "US10Y"], "width": 390, "height": 844,
                           "document_overflow": False})
            context.close()
        browser.close()
    print(json.dumps({"engine": "Chromium", "result": "PASS", "build_id": catalog["build_id"],
                      "as_of": catalog["as_of"], "panels": panels}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, default=ROOT / "sample_out")
    parser.add_argument("--style", type=Path, default=ROOT / "site/style.css")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    check(args.sample, args.style, args.chromium)
