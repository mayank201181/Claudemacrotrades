"""A51(f): public TradingView and StockCharts daily readings, captured or replayed.

Replay: python tests/technicals/a51_public_comparison.py --release sample_out --out checks_public.csv
Capture: add --capture PRIVATE_DIR --asof YYYY-MM-DD --reference OUTPUT.json.
Capture writes only normalized readings and evidence hashes to the reference; all
source bars and original screener replies stay in PRIVATE_DIR. Run capture near
the requested close: the public screener retains only its most recent two lags.
StockCharts EOD summary also rolls. Use the frozen reference for exact dated replay.
Only capture needs websockets, Inkscape and Tesseract. The daily job does not import this file.
"""

import argparse
import asyncio
import csv
import json
import re
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from uuid import uuid4
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from a51_stockcharts import extract as stockcharts_reference

SOURCES = {
    "EURUSD": "OANDA:EURUSD",
    "USDJPY": "OANDA:USDJPY",
    "XAUUSD": "OANDA:XAUUSD",
    "SPX": "SP:SPX",
    "US10Y": "TVC:US10Y",
}
STUDIES = ("rsi", "macd", "bollinger", "sma50200", "ichimoku")
TITLES = (
    "RSI14",
    "MACD histogram sign",
    "Bollinger %B",
    "SMA50 minus SMA200 sign",
    "Close versus plotted cloud",
)
NY = ZoneInfo("America/New_York")
FIELDS = [
    "time",
    "time_close",
    "close",
    "RSI",
    "MACD.macd",
    "MACD.signal",
    "BB.upper",
    "BB.lower",
    "SMA50",
    "SMA200",
    "Ichimoku.Lead1",
    "Ichimoku.Lead2",
]
CONVENTIONS = {
    "EURUSD": "Dukascopy bid vs OANDA dealer quote; both roll 17:00 New York.",
    "USDJPY": "Dukascopy bid vs OANDA dealer quote; both roll 17:00 New York.",
    "XAUUSD": "Investing.com spot gold daily OHLC vs OANDA OTC gold; OANDA rolls at 17:00 New York.",
    "SPX": "Cash S&P 500 regular session, A49 Yahoo ^GSPC vs TradingView SP:SPX.",
    "US10Y": "Investing.com benchmark yield in bp vs StockCharts EOD 10Y US Treasury yield in percent. All five metrics are scale invariant. Quote contributors and close can differ.",
}
SIGN = {"macd", "sma50200", "ichimoku"}


def field(name, lag):
    return name if lag == 0 else f"{name}[{lag}]"


def scanner_url(symbol):
    fields = [field(k, lag) for lag in range(4) for k in FIELDS]
    fields += ["exchange", "description", "timezone", "type", "currency"]
    return "https://scanner.tradingview.com/symbol?" + urlencode(
        {"symbol": symbol, "fields": ",".join(fields)}
    )


def sessions(asset, times):
    stamps = pd.to_datetime(times, unit="s", utc=True)
    if asset in {"EURUSD", "USDJPY", "XAUUSD"}:
        # OANDA labels each bar at its prior NY evening open. Metals may
        # reopen after 17:00. Adding a date, not 24 h, preserves DST.
        return [ts.tz_convert(NY).date() + timedelta(days=1) for ts in stamps]
    return [ts.date() for ts in stamps]


async def fetch_chart(symbol, dest):
    import websockets

    session = "cs_" + uuid4().hex[:12]

    def frame(payload):
        return f"~m~{len(payload)}~m~{payload}"

    async with websockets.connect(
        "wss://data.tradingview.com/socket.io/websocket",
        origin="https://www.tradingview.com",
        open_timeout=25,
        close_timeout=2,
    ) as ws:

        async def send(method, params):
            await ws.send(
                frame(json.dumps({"m": method, "p": params}, separators=(",", ":")))
            )

        await send("chart_create_session", [session, ""])
        ident = "=" + json.dumps(
            {"symbol": symbol, "session": "regular", "adjustment": "splits"}
        )
        await send("resolve_symbol", [session, "symbol_1", ident])
        await send("create_series", [session, "s1", "s1", "symbol_1", "1D", 800, ""])
        async with asyncio.timeout(30):
            async for packet in ws:
                for segment in re.split(r"~m~\d+~m~", packet):
                    if segment.startswith("~h~"):
                        await ws.send(frame(segment))
                    if not segment.startswith("{"):
                        continue
                    msg = json.loads(segment)
                    if msg.get("m") == "timescale_update" and msg["p"][1].get(
                        "s1", {}
                    ).get("s"):
                        dest.write_text(json.dumps(msg))
                        return
    raise RuntimeError(f"No cash daily bars for {symbol}")


def read_raw(directory, asset):
    chart_file = directory / (asset + "_tv_bars.json")
    scan_file = directory / (asset + ".json")
    symbol = SOURCES[asset]
    if not chart_file.exists():
        asyncio.run(fetch_chart(symbol, chart_file))
    if not scan_file.exists():
        with urlopen(
            Request(scanner_url(symbol), headers={"User-Agent": "Mozilla/5.0"}),
            timeout=25,
        ) as res:
            scan_file.write_text(
                json.dumps({"data": json.load(res), "http_utc": res.headers["Date"]})
            )
    return chart_file, scan_file


def histogram_sign(values):
    ema = lambda span: values.ewm(span=span, adjust=False).mean()
    macd = ema(12) - ema(26)
    return int(np.sign((macd - macd.ewm(span=9, adjust=False).mean()).iloc[-1]))


def normalized(frame, displacement):
    if len(frame) < 300 or frame.isna().any().any():
        raise ValueError("Incomplete reference history")
    c = frame["close"]
    change = np.diff(c.to_numpy())
    positive = np.maximum(change, 0)
    negative = np.maximum(-change, 0)
    up, down = positive[:14].mean(), negative[:14].mean()
    for g, loss in zip(positive[14:], negative[14:]):
        up, down = (13 * up + g) / 14, (13 * down + loss) / 14
    mid = c.iloc[-20:].mean()
    vol = c.iloc[-20:].std(ddof=0)
    cloud_base = frame.iloc[:-displacement]

    def midpoint(n):
        bars = cloud_base.iloc[-n:]
        return (bars.high.max() + bars.low.min()) / 2

    span_a = (midpoint(9) + midpoint(26)) / 2
    span_b = midpoint(52)
    return {
        "rsi": float(100 * up / (up + down)) if up + down else 0.0,
        "macd": histogram_sign(c),
        "bollinger": float((c.iloc[-1] - mid + 2 * vol) / (4 * vol)),
        "sma50200": int(np.sign(c.iloc[-50:].mean() - c.iloc[-200:].mean())),
        "ichimoku": position(c.iloc[-1], span_a, span_b),
    }, (float(span_a), float(span_b))


def position(close, a, b):
    return int(close > max(a, b)) - int(close < min(a, b))


def extract(directory, asset, asof):
    chart_file, scan_file = read_raw(directory, asset)
    chart = json.loads(chart_file.read_text())
    scan = json.loads(scan_file.read_text())
    sc = scan["data"]
    bars = [r["v"] for r in chart["p"][1]["s1"]["s"]]
    df = pd.DataFrame(
        [r[1:5] for r in bars],
        columns=["open", "high", "low", "close"],
        index=sessions(asset, [r[0] for r in bars]),
    )
    if not df.index.is_unique or not df.index.is_monotonic_increasing:
        raise ValueError(f"Unordered TradingView sessions: {asset}")
    if asof not in df.index:
        raise ValueError(f"No TradingView session for {asset}: {asof}")
    idx = df.index.get_loc(asof)
    chart_open = bars[idx][0]
    frame = df.loc[:asof]
    ref, cloud26 = normalized(frame, 26)
    chart_display, cloud25 = normalized(frame, 25)
    lag = next((l for l in range(3) if sc.get(field("time", l)) == chart_open), None)
    methods = {
        k: "TradingView public chart daily candles, independent calculation"
        for k in STUDIES
    }
    public_display = chart_display["ichimoku"]
    if lag is not None and sc.get(field("RSI", lag)) is not None:

        def get(k, offset=0):
            return sc.get(field(k, lag + offset))

        close, lo, hi = get("close"), get("BB.lower"), get("BB.upper")
        direct = {
            "rsi": get("RSI"),
            "macd": int(np.sign(get("MACD.macd") - get("MACD.signal"))),
            "bollinger": (close - lo) / (hi - lo),
            "sma50200": int(np.sign(get("SMA50") - get("SMA200"))),
        }
        # Check every directly reported numeric component against candles from
        # this exact TradingView symbol. FX can retain one quote of rounding.
        for k, val in direct.items():
            if not np.isclose(val, ref[k], atol=1e-5, rtol=1e-6):
                raise AssertionError(f"{asset} {k}: chart/scanner {ref[k]} vs {val}")
        ref.update(direct)
        for k in direct:
            methods[k] = "TradingView published screener indicators"
        displayed = (get("Ichimoku.Lead1"), get("Ichimoku.Lead2"))
        if any(v is None for v in displayed) or not np.allclose(
            displayed, cloud25, rtol=1e-7, atol=1e-7
        ):
            raise AssertionError(f"{asset}: check vendor plotted-cloud convention")
        public_display = position(close, *displayed)
        previous = (get("Ichimoku.Lead1", 1), get("Ichimoku.Lead2", 1))
        if all(v is not None for v in previous):
            if not np.allclose(previous, cloud26, rtol=1e-7, atol=1e-7):
                raise AssertionError(
                    f"{asset}: shifted published spans disagree with exact t-26 construction"
                )
            ref["ichimoku"] = position(close, *previous)
            methods["ichimoku"] = (
                "TradingView published spans lagged one more bar, checked against exact t-26 chart calculation"
            )
    symbol = SOURCES[asset]
    snapshot = {
        "session": asof.isoformat(),
        "symbol": symbol,
        "url": "https://www.tradingview.com/chart/?symbol=" + quote(symbol, safe=""),
        "technicals_url": "https://www.tradingview.com/symbols/"
        + symbol.replace(":", "-")
        + "/technicals/",
        "bar_open_utc": datetime.fromtimestamp(chart_open, UTC).isoformat(),
        "chart_retrieved_utc": datetime.fromtimestamp(
            chart["t_ms"] / 1000, UTC
        ).isoformat(),
        "screener_retrieved_utc": parsedate_to_datetime(scan["http_utc"]).isoformat(),
        "scanner_completed_bar_offset": lag,
        "screener_sha256": sha256(scan_file.read_bytes()).hexdigest(),
        "chart_sha256": sha256(chart_file.read_bytes()).hexdigest(),
        "warmup_including_session": len(frame),
        "first_session": frame.index[0].isoformat(),
        "completed_ohlc_sha256": sha256(
            frame.to_csv(float_format="%.12g", lineterminator="\n").encode()
        ).hexdigest(),
        "readings": ref,
        "method": methods,
        "tradingview_displayed_cloud": public_display,
        "convention": CONVENTIONS[asset],
    }
    if asset == "US10Y":
        snapshot["stockcharts"] = stockcharts_reference(directory, asof)
    return snapshot


def display(k, value):
    if k in SIGN:
        if k == "ichimoku":
            return {-1: "below", 0: "inside", 1: "above"}[int(value)]
        return {-1: "negative", 0: "zero", 1: "positive"}[int(value)]
    return f"{value:.8f}"


def compare(reference, release, out):
    idx = json.loads((release / "indicators.json").read_text())
    meta = {row["id"]: row for row in idx["assets"]}
    records = []
    for asset in SOURCES:
        ext = reference[asset]
        observed = meta[asset]["daily"]
        if observed != ext["session"]:
            raise ValueError(f"{asset}: mixed sessions {observed}, {ext['session']}")
        card = json.loads((release / "indicator-assets" / f"{asset}.json").read_text())
        if card["build_id"] != idx["build_id"]:
            raise ValueError(f"{asset}: incomplete release")
        for k, title in zip(STUDIES, TITLES):
            value = card["rows"][k]["D"][0]
            if value is None:
                raise ValueError(f"{asset} {k}: no published comparison")
            internal = int(np.sign(value)) if k in SIGN else value
            sc = ext.get("stockcharts")
            public = sc["readings"][k] if sc else ext["readings"][k]
            method = sc["method"][k] if sc else ext["method"][k]
            source = sc["source"] if sc else ext["symbol"]
            url = sc["url"][k] if sc else ext["url"]
            technical_page = sc["summary"] if sc else ext["technicals_url"]
            retrieved = sc["retrieved"][k] if sc else ext["screener_retrieved_utc"]
            if not sc and "independent calculation" in method:
                retrieved = ext["chart_retrieved_utc"]
            cloud_note = (
                " StockCharts displayed span endpoints extend 26 native bars. Compared with today's plotted cloud."
                if sc
                else " Desk uses t-26; TradingView display includes bar one (t-25)."
            )
            records.append(
                {
                    "asset": asset,
                    "session_date": observed,
                    "study": title,
                    "a51": display(k, internal),
                    "external_same_convention": display(k, public),
                    "a51_minus_external": ""
                    if k in SIGN
                    else f"{internal - public:.8f}",
                    "direction_agrees": ("yes" if internal == public else "no")
                    if k in SIGN
                    else "",
                    "vendor_default_cloud": display(
                        "ichimoku",
                        sc["readings"][k] if sc else ext["tradingview_displayed_cloud"],
                    )
                    if k == "ichimoku"
                    else "",
                    "source": source,
                    "method": method,
                    "technical_page": technical_page,
                    "dated_chart": url,
                    "source_bar_open_utc": "" if sc else ext["bar_open_utc"],
                    "source_eod_label": sc["last_bar"] + " New York" if sc else "",
                    "retrieved_utc": retrieved,
                    "extra_tradingview_cash_yield_reconstruction": display(
                        k, ext["readings"][k]
                    )
                    if sc
                    else "",
                    "convention": ext["convention"]
                    + (cloud_note if k == "ichimoku" else ""),
                }
            )
    with out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reference",
        type=Path,
        default=Path(__file__).with_name("a51_public_reference.json"),
    )
    parser.add_argument(
        "--capture",
        type=Path,
        help="private directory for unredistributed vendor responses",
    )
    parser.add_argument(
        "--asof",
        type=date.fromisoformat,
        help="completed session date in all five markets",
    )
    parser.add_argument("--release", type=Path)
    parser.add_argument("--out", type=Path, default=Path("a51_public_comparison.csv"))
    args = parser.parse_args()
    if args.capture:
        if not args.asof:
            parser.error("--capture requires --asof")
        args.capture.mkdir(parents=True, exist_ok=True)
        refs = {a: extract(args.capture, a, args.asof) for a in SOURCES}
        args.reference.write_text(json.dumps(refs, indent=2, allow_nan=False) + "\n")
    if args.release:
        comparisons = compare(
            json.loads(args.reference.read_text()), args.release, args.out
        )
        print(
            f"{len(comparisons)} date-matched pairs, {sum(x['direction_agrees'] == 'yes' for x in comparisons)} of 15 directions agree"
        )
    elif not args.capture:
        parser.error("supply --release and/or --capture")
