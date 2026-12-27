"""Cold-load the real tab in Chromium with public-file fixtures only."""
import pytest

from tests.test_asiaflows_history_browser import ID, WEEK, AS_OF, desk, extra_lines, fixture, sync_playwright


@pytest.fixture(scope="module")
def chromium():
    if not sync_playwright:
        pytest.skip("Browser check requires Playwright and Chromium")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        yield browser
        browser.close()


def example():
    live, rank, history = fixture()
    details = extra_lines(live, rank, history)
    row = dict(id=ID, as_of=AS_OF, known=AS_OF, window=5, sum=-4200, size=3.1, side="sell", floor=2,
               market="USD/KRW", next=5, direction=1, n=34, hits=25, normal=.52, halves=[12, 13],
               median=.18, gain=.54, loss=-.31, worst=-1.24, worst_date="2017-03-02", p=.005)
    record = dict(n=1000, weeks=721, hits=877, normal=.651, usual_hits=878, unscored=2)
    scan = dict(version=1, built_at=live["built_at"], main=[row], thin=[], looks=44, chance=.37,
                record=dict(main=record, thin=record))
    return live, rank, details, scan


def many(scan):
    first = scan["main"][0]
    scan["main"].append(dict(first, next=2, p=.02))
    scan["main"].append(dict(first, window=60, sum=-55000, next=2, p=.03))
    for w, amount in ((1, 75), (5, -4200), (20, 11200), (60, -55000)):
        for market in ("KOSPI", "USD/KRW"):
            for k in (2, 5):
                if market == "USD/KRW" and (w == 5 or (w == 60 and k == 2)):
                    continue
                scan["main"].append(dict(first, market=market, next=k, window=w, sum=amount, p=.04,
                                         side="buy" if amount > 0 else "sell", direction=1 if k == 2 else -1))
    scan["main"].append(dict(first, id=WEEK, market="N225", as_of="2026-12-19", window=4, p=.045))


def fits(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    selector = ".asf-scan, .asf-scan :is(button, summary, article, strong, small), .asf-scan-mark, .asf-grid"
    assert page.locator(selector).evaluate_all("""els => els.filter(e => e.clientWidth &&
        e.scrollWidth > e.clientWidth+1).map(e => e.innerText.slice(0,70))""") == []
    assert "NaN" not in page.locator("#scoresBody").inner_text()


@pytest.mark.parametrize("width", [390, 1280])
@pytest.mark.parametrize("dark", [False, True])
@pytest.mark.parametrize("case", ["off", "none", "one", "many", "thin", "stale", "missing"])
def test_scanner(chromium, width, dark, case):
    live, rank, details, data = example()
    if case == "none":
        data["main"] = []
    if case == "thin":
        data["thin"] = [dict(data["main"].pop(), n=12, hits=9, floor=1, halves=[4, 5])]
    if case == "many":
        many(data)
    if case == "stale":
        data["main"][0]["sum"] += .01
    page, requests, errors = desk(chromium, width, dark, False, live, rank, details,
                                  preview=case != "off", scan=None if case == "missing" else data)
    try:
        box = page.locator(".asf-scan")
        marks = page.locator(".asf-scan-mark")
        cell = page.locator(f'tr[data-id="{ID}"] [data-window="5"]')
        if case in ("off", "missing", "stale"):
            page.wait_for_load_state("networkidle")
            assert not box.count() and not marks.count()
            assert any(p.endswith("flows_scan.json") for p in requests) == (case != "off")
            if case == "off":
                assert not any("asiaflows-scan" in p for p in requests)
            assert cell.is_visible() and not errors
            fits(page)
            return
        box.wait_for()
        assert box.evaluate("e => !!(e.compareDocumentPosition(document.querySelector('.asf-grid')) & 4)")
        assert "Background, not a signal" in box.inner_text()
        assert not any(x in box.text_content() for x in ("87.7%", "877", "65.1%", "track record"))
        assert not any("flows_history/" in p for p in requests)
        assert page.locator("html").get_attribute("data-theme") == ("dark" if dark else "light")
        fits(page)
        cards = box.locator(".asf-scan-open")
        if case in ("none", "thin"):
            assert "No main" in box.inner_text() and not box.locator(".asf-scan-open:visible").count()
            assert box.locator(".asf-scan-thin > summary").evaluate(
                "e => e.clientHeight < 2*parseFloat(getComputedStyle(e).lineHeight)")
            box.locator(".asf-scan-thin > summary").click()
            assert "Chance alone" in box.inner_text() and "0.4" in box.inner_text()
            if case == "none":
                assert not cards.count() and not marks.count()
                return
            assert "9 of 12" in box.inner_text() and "1x usual" in box.inner_text()
        if case == "many":
            assert box.locator(".asf-scan-group:visible").count() == 8
            assert "Also" in box.inner_text()
            assert "60 days" in box.locator(".asf-scan-also summary").first.inner_text()
            assert "71 of" not in box.inner_text()
            box.get_by_role("button", name="Show more").click()
            assert box.locator(".asf-scan-group:visible").count() == 9
            assert "Nikkei 225" in box.inner_text()
            assert "4 weeks" in box.inner_text()
            box.locator(".asf-scan-also summary").first.click()
            assert "next 2 days" in box.locator(".asf-scan-group").first.inner_text()
            assert marks.count() == len(data["main"])
            fits(page)
        if case == "one":
            assert cards.count() == marks.count() == 1
            text = box.inner_text()
            assert "Foreigners sold USD 4.20bn of KOSPI shares" in text
            assert "Over the next 5 days USD/KRW rose in 25 of 34 separate cases, 74%. Normally 52%." in text
            for part in ("2x usual", "Median", "+0.18%", "+0.54%", "-0.31%", "-1.24%", "2 Mar 2017",
                         "Older half 12 of 17", "Recent half 13 of 17"):
                assert part in text
            assert "FX positive" not in text
        fits(page)
        card = cards.first
        card.click()
        sheet = page.locator(".asf-sheet")
        sheet.locator(".asf-bands").wait_for()
        for role, choice in [("Window", "5d"), ("Market", "KRW"), ("Period", "Next 5d")]:
            assert sheet.locator(f'[aria-label="{role}"] [aria-pressed="true"]').inner_text() == choice
        assert "first close after" in sheet.inner_text()
        page.go_back()
        sheet.wait_for(state="detached")
        assert card.evaluate("e => e === document.activeElement")
        if case == "many":
            # A mark can bring back a hidden secondary row after both folds close.
            box.locator(".asf-scan-also summary").first.click()
            mark = page.locator(f'tr[data-id="{ID}"] [data-window="60"]').locator("..").get_by_role(
                "button", name="USD/KRW rose over 2 days", exact=False)
        else:
            if case == "thin":
                box.locator(".asf-scan-thin > summary").click()
            mark = cell.locator("..").locator(".asf-scan-mark")
        mark.click()
        assert page.evaluate("document.activeElement.matches('.asf-scan-open')")
        if case == "many":
            assert "next 2 days" in page.evaluate("document.activeElement.innerText")
        else:
            assert card.is_visible()
        assert not page.locator(".asf-sheet").count()
        assert not any("/api/" in p for p in requests)
        assert not errors
    finally:
        page.close()


def test_edition_refresh_and_row_by_row_validation(chromium):
    live, rank, details, data = example()
    first = data["main"][0]
    data["main"] += [dict(first, window=1, sum=75, side="buy", as_of="2026-12-23"),
                     dict(first, market="USD/JPY"), dict(first, next=2, known="2027-01-01"),
                     dict(first, next=2, n=30, hits=24, halves=[9, 15], normal=.6),
                     dict(first, market="KOSPI", sum=-4200.01)]
    page, requests, errors = desk(chromium, 390, False, True, live, rank, details, preview=True, scan=data)
    try:
        card = page.locator(".asf-scan-open")
        card.first.wait_for()
        assert card.count() == 1
        card.click()
        page.get_by_text("The chart needs the desk login", exact=False).first.wait_for()
        page.go_back()
        page.locator(".asf-sheet").wait_for(state="detached")
        assert not any("/api/" in p for p in requests) and not errors
        data["built_at"] = "2026-12-27T01:11:00Z"
        page.locator("#afRefresh").click()
        page.locator(".asf-cell").first.wait_for()
        page.wait_for_load_state("networkidle")
        assert not card.count() and not page.locator(".asf-scan-mark").count()
        assert not errors
    finally:
        page.close()


def test_compact_encoding_and_expiry_on_resume(chromium):
    live, rank, details, data = example()
    row = data["main"][0]
    data.update(rowFields=list(row), main=[list(row.values())])
    page, _, errors = desk(chromium, 390, True, False, live, rank, details, preview=True, scan=data)
    try:
        page.locator(".asf-scan-open").wait_for()
        page.evaluate("Date.now = () => Date.parse('2026-12-27T14:00:00Z'); window.dispatchEvent(new Event('pageshow'))")
        assert not page.locator(".asf-scan, .asf-scan-mark").count()
        assert not errors
    finally:
        page.close()


def test_mark_reveals_ninth_group_and_opens_its_weekly_window(chromium):
    live, rank, details, data = example()
    many(data)
    data["main"][-1]["next"] = 2
    page, _, errors = desk(chromium, 390, True, False, live, rank, details, preview=True, scan=data)
    try:
        card = page.locator(f'[data-scan-key="{WEEK}/4/N225/2"]')
        card.wait_for(state="attached")
        assert not card.is_visible()
        page.locator(f'tr[data-id="{WEEK}"] .asf-scan-mark').click()
        assert card.is_visible() and card.evaluate("e => e === document.activeElement")
        assert "Released 24 Dec 2026" in card.inner_text()
        assert not page.locator(".asf-scan .mv-scan-more").count()
        card.click()
        sheet = page.locator(".asf-sheet")
        sheet.locator(".asf-bands").wait_for()
        for role, text in [("Window", "4w"), ("Market", "Nikkei 225"), ("Period", "Next 2d")]:
            assert sheet.locator(f'[aria-label="{role}"] [aria-pressed=true]').inner_text() == text
        page.go_back()
        sheet.wait_for(state="detached")
        assert card.evaluate("e => e === document.activeElement")
        fits(page)
        assert not errors
    finally:
        page.close()


def test_expired_publisher_and_yield_units(chromium):
    live, rank, details, data = example()
    key = "jp_nonres_bonds"
    live["series"].append(dict(live["series"][-1], id=key, name="Japanese bonds",
                               next_print_at="2026-12-27T02:01:00Z"))
    data["thin"] = [dict(data["main"][0], id=key, market="JP10Y", as_of="2026-12-19",
                         direction=-1, window=4, n=11, hits=8, halves=[4, 4], floor=1, loss=None, worst=0)]
    page, _, errors = desk(chromium, 390, False, False, live, rank, details, preview=True, scan=data)
    try:
        mark = page.locator(f'tr[data-id="{key}"] .asf-scan-mark')
        mark.click()
        card = page.locator(".asf-scan-thin .asf-scan-open")
        assert "Japan 10Y yield fell" in card.inner_text()
        assert "+0.2 bp" in card.inner_text() and "A fall counts as a gain" in card.inner_text()
        fits(page)
        page.evaluate("Date.now = () => Date.parse('2026-12-27T02:01:00Z'); window.dispatchEvent(new Event('pageshow'))")
        assert not mark.count() and not card.count()
        assert page.locator(".asf-scan-mark").count() == page.locator(".asf-scan-open").count() == 1
        assert not errors
    finally:
        page.close()
