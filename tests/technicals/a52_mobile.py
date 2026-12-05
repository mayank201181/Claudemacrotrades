"""Exercise the signed-in Technicals page. Write private screenshots only outside the repo."""
import argparse
import json
import math
import os
import re
import statistics
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

HORIZONS = ('1M', '3M', '6M', '1Y', '2Y', '5Y', '10Y', '20Y')
APPROX_DAYS = dict(zip(HORIZONS, (30, 91, 183, 365, 730, 1826, 3652, 7305)))
OVERLAYS = ('sma50', 'sma200', 'bollinger', 'ichimoku')
PROFILE = dict(offline=False, latency=100, downloadThroughput=500_000,
               uploadThroughput=125_000, connectionType='cellular4g')
SHEET = 'dialog.tc-sheet[open]'
READY = '.tc-chart[data-state="ready"]'

# Start at the physical input event. Time the first actual candle-body draw through
# the next animation frame, by which time the preceding frame has been presented.
PAINT_PROBE = """
(() => {
  addEventListener('pointerdown', e => {
    if (!window.a52Paint?.armed || !e.target.closest('[data-chart]')) return;
    window.a52Paint = {start: performance.now()};
  }, true);
  const fill = CanvasRenderingContext2D.prototype.fillRect;
  CanvasRenderingContext2D.prototype.fillRect = function(...args) {
    const result = fill.apply(this, args);
    const probe = window.a52Paint;
    if (!probe?.start || probe.drawing || !this.canvas.closest('.tc-sheet .tc-plot')) return result;
    if (!probe.colors) {
      const style = getComputedStyle(this.canvas);
      probe.colors = ['--pos', '--neg'].map(k => style.getPropertyValue(k).trim().toLowerCase());
    }
    if (probe.colors.includes(String(this.fillStyle).toLowerCase())) {
      probe.drawing = true;
      requestAnimationFrame(() => {probe.ms = performance.now() - probe.start;});
    }
    return result;
  };
})();
"""


def range_dates(chart):
    window = chart.locator('.tc-window')
    expect(window).to_have_text(re.compile(r'\d{4}-\d\d-\d\d – \d{4}-\d\d-\d\d'))
    endpoints = window.inner_text().split(' – ')
    assert len(endpoints) == 2, "Visible date range is missing"
    return [date.fromisoformat(s).toordinal() for s in endpoints]


def ready(chart):
    expect(chart).to_have_attribute('data-state', 'ready', timeout=30_000)
    expect(chart.locator('.tc-window')).not_to_have_text('')


def open_sheet(page, trigger):
    trigger.tap()
    dialog = page.locator(SHEET)
    expect(dialog).to_be_visible()
    chart = dialog.locator('.tc-chart')
    ready(chart)
    return dialog, chart


def close_sheet(page, history=False):
    if history:
        page.evaluate('history.back()')
    else:
        page.locator(SHEET + ' [data-tc-close]').tap()
    expect(page.locator(SHEET)).to_have_count(0)
    page.wait_for_function('!history.state?.macroDeskPriceChart')


def choose(chart, kind, value):
    selector = f'[data-tc-{kind}="{value}"]'
    button = chart.locator(selector)
    button.tap()
    ready(chart)
    expect(button).to_have_attribute('aria-pressed', 'true')


def touch(cdp, event, points):
    cdp.send('Input.dispatchTouchEvent', {
        'type': event, 'touchPoints': [dict(x=x, y=y, id=i + 1, radiusX=5, radiusY=5, force=1)
                                      for i, (x, y) in enumerate(points)],
    })


def last_transfer(page):
    # Same-origin Resource Timing reports the encoded HTTP entity and decoded JSON
    # separately. Transfer size additionally includes response-header overhead.
    return page.evaluate('''() => {
      const entries = performance.getEntriesByType('resource').filter(
        e => new URL(e.name).pathname === '/api/technicals/candles');
      const e = entries.at(-1);
      if (!e || !e.encodedBodySize) throw Error('Missing candle transfer measurement');
      return {encoded_bytes:e.encodedBodySize, decoded_bytes:e.decodedBodySize,
              transfer_bytes:e.transferSize, response_ms:Math.round(e.duration)};
    }''')


def gestures(page, cdp, chart):
    plot = chart.locator('.tc-plot')
    area = plot.bounding_box()
    x = round(area['x'] + area['width'] * .42)
    y = round(area['y'] + area['height'] * .47)
    initial = range_dates(chart)
    touch(cdp, 'touchStart', [(x - 24, y), (x + 24, y)])
    for offset in range(28, 85, 4):
        touch(cdp, 'touchMove', [(x - offset, y), (x + offset, y)])
        page.wait_for_timeout(20)
    touch(cdp, 'touchEnd', [])
    page.wait_for_timeout(180)
    zoomed = range_dates(chart)
    assert zoomed[1] - zoomed[0] < initial[1] - initial[0], 'Two-finger spread did not zoom'
    touch(cdp, 'touchStart', [(x, y)])
    for dx in range(6, 85, 6):
        touch(cdp, 'touchMove', [(x + dx, y)])
        page.wait_for_timeout(25)
    touch(cdp, 'touchEnd', [])
    page.wait_for_timeout(800)
    panned = range_dates(chart)
    assert panned != zoomed, 'One-finger drag did not pan'
    chart.locator('[data-tc-reset]').tap()
    page.wait_for_timeout(180)
    assert range_dates(chart) == initial, 'Reset did not restore the selected horizon'
    current = chart.locator('.tc-quote time').inner_text()
    touch(cdp, 'touchStart', [(x, y)])
    page.wait_for_timeout(700)
    assert chart.locator('.tc-quote time').inner_text() != current, 'Touch crosshair date did not move'
    fields = chart.locator('.tc-quote span b').all_text_contents()
    assert len(fields) == 4 and all(math.isfinite(float(value)) for value in fields)
    touch(cdp, 'touchEnd', [])
    return dict(pinch_before_days=initial[1] - initial[0], pinch_after_days=zoomed[1] - zoomed[0],
                pan_days=panned[0] - zoomed[0], reset=True, crosshair_ohlc=True)


def screenshot(page, output, name):
    page.screenshot(path=output / (name + '.png'), animations='disabled')


def check_theme(page, cdp, args, theme):
    board = page.locator('[data-block="bull"] [data-chart]').first
    dialog, chart = open_sheet(page, board)
    box = dialog.bounding_box()
    assert abs(box['x']) < 2 and abs(box['y']) < 2
    assert abs(box['width'] - 390) < 2 and abs(box['height'] - 844) < 2
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    expect(chart.locator('[data-tc-horizon="6M"]')).to_have_attribute('aria-pressed', 'true')
    expect(chart.locator('[data-tc-frame="D"]')).to_have_attribute('aria-pressed', 'true')
    screenshot(page, args.output, theme + '-confluence')
    close_sheet(page, history=True)

    page.locator('[data-study="rsi"]').tap()
    dialog, chart = open_sheet(page, page.locator('[data-block="high"] [data-chart]').first)
    screenshot(page, args.output, theme + '-rsi')
    close_sheet(page)
    flags = page.locator('[data-block="flags"] [data-chart]')
    flag_count = flags.count()
    if flag_count:
        open_sheet(page, flags.first)
        close_sheet(page)
    page.locator('[data-picker]').select_option(args.asset)
    card = page.locator('[data-asset-chart]')
    ready(card.locator('.tc-inline'))
    layout = card.locator('.tc-plot').evaluate('''plot => {
      const cells = [...plot.querySelectorAll('table td')];
      const box = plot.getBoundingClientRect();
      const canvas = [...plot.querySelectorAll('canvas')].map(c => c.getBoundingClientRect())
                       .filter(b => b.width && b.height);
      return {
        cellCount:cells.length,
        maxCellPadding:Math.max(...cells.flatMap(cell => {
          const s = getComputedStyle(cell);
          return [s.paddingTop,s.paddingRight,s.paddingBottom,s.paddingLeft].map(parseFloat);
        })),
        rightOverflow:Math.max(...canvas.map(b => b.right - box.right)),
      };
    }''')
    assert layout['cellCount'] > 0 and layout['maxCellPadding'] == 0, 'Indicator CSS padded a vendor chart cell'
    assert layout['rightOverflow'] <= 1, 'Inline chart price-scale canvas is clipped'
    assert card.evaluate("c => c.nextElementSibling.classList.contains('ti-tallies')")
    page.locator('[data-card-title]').evaluate("e => e.scrollIntoView({block:'start'})")
    screenshot(page, args.output, theme + '-card')
    dialog, chart = open_sheet(page, page.locator(f'.ti-intro [data-chart="{args.asset}"]'))
    sizes = []
    for frame in ('D', 'W'):
        choose(chart, 'frame', frame)
        for horizon in HORIZONS:
            choose(chart, 'horizon', horizon)
            first, last = range_dates(chart)
            assert abs(last - first - APPROX_DAYS[horizon]) <= 15, f'{frame}/{horizon} clipping'
            sizes.append(dict(asset=args.asset, frame=frame, horizon=horizon,
                              visible_days=last - first, **last_transfer(page)))
    choose(chart, 'frame', 'D')
    choose(chart, 'horizon', '6M')
    probe = gestures(page, cdp, chart)
    for overlay in OVERLAYS:
        b = chart.locator(f'[data-tc-overlay="{overlay}"]')
        expect(b).to_have_attribute('aria-pressed', 'false')
        previous = chart.locator('.tc-plot').screenshot()
        b.tap()
        expect(b).to_have_attribute('aria-pressed', 'true')
        page.wait_for_timeout(80)
        assert chart.locator('.tc-plot').screenshot() != previous, overlay + ' did not change plotted pixels'
    screenshot(page, args.output, theme + '-overlays')
    for overlay in OVERLAYS:
        b = chart.locator(f'[data-tc-overlay="{overlay}"]')
        b.tap()
        expect(b).to_have_attribute('aria-pressed', 'false')
    close_sheet(page)
    return dict(theme=theme, entry_points=['confluence', 'RSI', 'card'], flag_rows=flag_count, inline_canvas_layout=layout,
                frames=2, horizons_per_frame=len(HORIZONS), overlays=len(OVERLAYS), wire=sizes, **probe)


def new_page(browser, args, theme='light', profile=False, desktop=False):
    viewport = {'width': 1100, 'height': 760} if desktop else {'width': 390, 'height': 844}
    context = browser.new_context(viewport=viewport, device_scale_factor=1 if desktop else 2,
                                  locale='en-US', is_mobile=not desktop, has_touch=not desktop, color_scheme=theme,
                                  storage_state=args.storage_state)
    context.add_init_script(f"try {{localStorage.setItem('theme2', '{theme}')}} catch {{}}")
    context.add_init_script(PAINT_PROBE)
    page = context.new_page()
    cdp = context.new_cdp_session(page)
    if profile:
        cdp.send('Network.enable')
        cdp.send('Network.emulateNetworkConditions', PROFILE)
        cdp.send('Emulation.setCPUThrottlingRate', {'rate': 4})
    return context, page, cdp


def navigate(page, args):
    page.goto(args.url, wait_until='domcontentloaded', timeout=60_000)
    page.locator('[data-block="bull"] [data-chart]').first.wait_for(timeout=60_000)


def check_desktop(browser, args):
    context, page, _ = new_page(browser, args, desktop=True)
    navigate(page, args)
    page.locator('[data-picker]').select_option(args.asset)
    ready(page.locator('.tc-inline'))
    page.locator(f'.ti-intro [data-chart="{args.asset}"]').click()
    chart = page.locator(SHEET + ' .tc-chart')
    ready(chart)
    base = range_dates(chart)
    area = chart.locator('.tc-plot').bounding_box()
    x, y = area['x'] + area['width'] * .4, area['y'] + area['height'] * .4
    page.mouse.move(x, y)
    for _ in range(4):
        page.mouse.wheel(0, -120)
        page.wait_for_timeout(80)
    zoom = range_dates(chart)
    assert zoom[1] - zoom[0] < base[1] - base[0]
    page.mouse.down()
    page.mouse.move(x + 120, y, steps=12)
    page.mouse.up()
    page.wait_for_timeout(180)
    pan = range_dates(chart)
    assert pan != zoom
    chart.locator('[data-tc-reset]').click()
    page.wait_for_timeout(120)
    assert range_dates(chart) == base
    context.close()
    return dict(wheel_before_days=base[1] - base[0], wheel_after_days=zoom[1] - zoom[0],
                drag_days=pan[0] - zoom[0], reset=True)


def measure(page, args):
    trigger = page.locator('[data-block="bull"] [data-chart]').first
    trigger.scroll_into_view_if_needed()
    page.evaluate("window.a52Paint = {armed:true}")
    result = {}
    with page.expect_response(lambda r: urlsplit(r.url).path == '/api/technicals/candles') as request:
        trigger.tap()
    response = request.value
    assert response.ok, f"Chart HTTP {response.status}"
    page.wait_for_function('Number.isFinite(window.a52Paint?.ms)', timeout=30_000)
    result.update(asset=trigger.get_attribute('data-chart'), http=response.status,
                  tap_to_paint_ms=round(page.evaluate('window.a52Paint.ms')),
                  content_encoding=response.header_value('content-encoding'), **last_transfer(page))
    return result


def run(args):
    if args.output.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError('Private screenshots must be stored outside the repository')
    args.output.mkdir(parents=True, exist_ok=True)
    result = {'label': args.label, 'viewport': '390x844', 'dpr': 2}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        result['chromium'] = browser.version
        if args.mode in ('ui', 'all'):
            result['ui'] = []
            for theme in ('light', 'dark'):
                ctx, page, cdp = new_page(browser, args, theme)
                errors = []
                page.on('pageerror', lambda exc: errors.append(type(exc).__name__))
                navigate(page, args)
                result['ui'].append(check_theme(page, cdp, args, theme))
                assert not errors, f"Uncaught page errors: {errors}"
                ctx.close()
                print('Completed', theme, flush=True)
            result['desktop'] = check_desktop(browser, args)
        if args.mode in ('timing', 'all'):
            ctx, page, _ = new_page(browser, args, profile=True)
            navigate(page, args)
            # Warm the server separately. Every subsequent sample reloads the application,
            # leaving no in-memory series and forcing a real authenticated candle request.
            result['initial'] = measure(page, args)
            result['warm'] = []
            for _ in range(args.repetitions):
                navigate(page, args)
                result['warm'].append(measure(page, args))
            elapsed = [x['tap_to_paint_ms'] for x in result['warm']]
            result['warm_median_ms'] = statistics.median(elapsed)
            result['warm_max_ms'] = max(elapsed)
            result['throttle'] = dict(latency_ms=100, download_mbps=4, upload_mbps=1, cpu=4)
            ctx.close()
        browser.close()
    (args.output.parent / (args.label + '.json')).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url', required=True)
    p.add_argument('--storage-state')
    p.add_argument('--chromium', default=os.getenv('CHROMIUM'))
    p.add_argument('--output', required=True, type=Path, help='Private screenshots directory')
    p.add_argument('--asset', default='SPX', help='An asset covering all eight horizons')
    p.add_argument('--mode', choices=['ui', 'timing', 'all'], default='all')
    p.add_argument('--label', default='mobile')
    p.add_argument('--repetitions', type=int, default=5)
    run(p.parse_args())
