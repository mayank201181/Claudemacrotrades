"""December equity expiry. Run without flags for the report from the annual ledger.

Use --fetch to rebuild the ledger from Yahoo Finance index closes retrieved 17 Dec
2026. Supply --cache DIR to reuse the two Yahoo responses outside the checkout.
All dates follow the US session. VIX changes are in index points, SPX in percent.
"""
import argparse
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LEDGER = HERE / "t5_windows.csv"
CHART = HERE.parent / "charts" / "t5_expiry.png"
CUT = pd.Timestamp("2026-12-16")
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/%5E{}?period1=725846400&period2=1797465600&interval=1d"
# F0 is the third Friday of December. Calendar Fridays roll back for holidays.
KEYS = ["Fminus2", "Fminus1", "F0", "Fplus1", "Fplus2"]
WINDOWS = {"before": (0, 1), "expiry": (1, 2), "week1": (2, 3),
           "week2": (3, 4), "both": (2, 4)}


def close_series(symbol, filename, cache):
    import requests
    path = cache / filename if cache else None
    if path and path.exists():
        raw = path.read_bytes()
    else:
        r = requests.get(YAHOO.format(symbol), headers={"User-Agent": "Mozilla/5.0"},
                         timeout=45, allow_redirects=False)
        r.raise_for_status()
        raw = r.content
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    result, = json.loads(raw)["chart"]["result"]
    meta = result["meta"]
    assert meta["symbol"] == "^" + symbol and meta["dataGranularity"] == "1d"
    times = pd.to_datetime(result["timestamp"], unit="s", utc=True)
    dates = times.tz_convert(meta["exchangeTimezoneName"]).tz_localize(None).normalize()
    quotes = result["indicators"]["quote"][0]["close"]
    # Index quotes are disseminated to hundredths. Remove binary float tails first.
    series = pd.Series(quotes, index=dates).round(2).loc["2000-01-01":CUT]
    assert series.index.is_monotonic_increasing and series.index.is_unique
    return series


def build(cache):
    import exchange_calendars as xc
    cal = xc.get_calendar("XNYS", start="2000-01-01", end="2027-01-31")
    days = cal.sessions[cal.sessions <= CUT]
    sx = close_series("GSPC", "spx", cache).reindex(days)
    vx = close_series("VIX", "vix_y", cache).reindex(days)
    # Drop non-equity holidays, but never replace a missing session with an old quote.
    assert sx.gt(0).all() and vx.gt(0).all() and days[-1] == CUT
    ma = sx.rolling(50).mean()
    out = []
    for year in range(2000, CUT.year + 1):
        f = pd.date_range(f"{year}-12-01", periods=3, freq="W-FRI")[-1]
        ends = [cal.date_to_session(f + pd.Timedelta(weeks=h), direction="previous")
                for h in (-2, -1, 0, 1, 2)]
        assert f == ends[2]
        prev = ends[1]
        entry = sx[prev]
        rec = dict(year=year, **dict(zip(KEYS, ends)), spx_Fminus1=entry,
                   spx_sma50_Fminus1=ma[prev], gap_pct=100 * (entry / ma[prev] - 1),
                   below_sma50=entry < ma[prev])
        for window, (i, j) in WINDOWS.items():
            start, end = ends[i], ends[j]
            if end <= CUT:
                rec[window + "_spx_pct"] = 100 * (sx[end] / sx[start] - 1)
                rec[window + "_vix_pts"] = round(vx[end] - vx[start], 2)
        if prev <= CUT < f:
            rec.update(partial_through=CUT, partial_spx_pct=100 * (sx[CUT] / entry - 1),
                       partial_vix_pts=round(vx[CUT] - vx[prev], 2))
        out.append(rec)
    return pd.DataFrame(out)


def signed(v):
    val = Decimal(str(round(float(v), 9))).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    return f"{val:+.2f}".replace("-", "−")


def report(hist, live):
    for label, group in [("All", hist), ("Below", hist[hist.below_sma50]),
                         ("At or above", hist[~hist.below_sma50])]:
        print(label, "n =", len(group), "| medians SPX % / VIX points | SPX up / VIX up")
        for w, (a, b) in WINDOWS.items():
            spx, vix = group[w + "_spx_pct"], group[w + "_vix_pts"]
            print(KEYS[a], "to", KEYS[b], signed(spx.median()), "/", signed(vix.median()),
                  "|", int((spx > 0).sum()), "/", int((vix > 0).sum()))
    print("Deepest prior gap", hist.loc[hist.gap_pct.idxmin(), ["year", "gap_pct"]].to_dict())
    print("Current", live.dropna().to_dict())


def draw(hist, live):
    weak = hist.loc[hist.below_sma50]
    n = len(weak)
    first = int((weak.week1_spx_pct > 0).sum())
    both = int((weak.both_spx_pct > 0).sum())
    navy, teal, amber, muted = "#142D48", "#007971", "#BC640F", "#456077"
    fig = plt.figure(figsize=(13.6, 7.25), dpi=120, facecolor="white")
    fig.text(.042, .925, f"December expiry  |  SPX up in {first} of {n} at one week, {both} of {n} at two weeks",
             fontsize=20, color=navy, weight="bold")
    fig.text(.043, .863, f"SPX started expiry week below its 50-session mean in {n} of {len(hist)} Decembers, 2000–25. "
             "Each row shows one of those years.", fontsize=12.2, color=muted)
    fig.text(.043, .788, "From the expiry close", fontsize=12, color=navy, weight="bold")
    fig.text(.255, .788, "◆   To first Friday after", fontsize=12, color=amber, weight="bold")
    fig.text(.50, .788, "●   To second Friday after", fontsize=12, color=teal, weight="bold")
    bottom, height = .218, .46
    ax_left = fig.add_axes([.038, bottom, .245, height])
    ax_left.set(xlim=(0, 1), ylim=(n - .5, -.5))
    ax_left.axis("off")
    for pos, title in [(.1, "Year"), (.44, "Gap to 50d"), (.815, "Expiry wk")]:
        ax_left.text(pos, 1.045, title, transform=ax_left.transAxes, ha="center", va="bottom",
                     fontsize=11.5, color=navy, weight="bold")
    for i, r in enumerate(weak.itertuples()):
        if i % 2 == 0:
            ax_left.axhspan(i - .5, i + .5, color="#F1F5F8")
        for pos, label in [(.1, str(r.year)), (.44, signed(r.gap_pct) + "%"),
                           (.815, signed(r.expiry_spx_pct) + "%")]:
            ax_left.text(pos, i, label, ha="center", va="center", color=navy,
                         fontsize=12.1, weight="bold" if pos == .1 else "normal")
    for left, title, field, lim, ticks in [
        (.305, "SPX return, %", "spx_pct", (-6, 6), [-6, -3, 0, 3, 6]),
        (.654, "VIX change, points", "vix_pts", (-10, 6.2), [-9, -6, -3, 0, 3, 6])
    ]:
        ax = fig.add_axes([left, bottom, .305, height])
        ax.set(xlim=lim, ylim=(n - .5, -.5), xticks=ticks, yticks=[])
        ax.text(.5, 1.045, title, transform=ax.transAxes, ha="center", va="bottom",
                fontsize=12, color=navy, weight="bold")
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, labelsize=11, colors=muted, pad=6)
        for i in range(0, n, 2):
            ax.axhspan(i - .5, i + .5, color="#F1F5F8", zorder=0)
        ax.grid(axis="x", color="#DCE6ED", lw=.8)
        ax.axvline(0, color="#778FA2", lw=1.3)
        week1 = weak["week1_" + field]
        week2 = weak["both_" + field]
        ax.hlines(range(n), week1, week2, color="#9AAEC1", lw=2.5)
        for x, marker, c, size in [(week1, "D", amber, 77), (week2, "o", teal, 113)]:
            ax.scatter(x, range(n), marker=marker, s=size, color=c, edgecolor="white", lw=1.1, zorder=4)
    fig.text(.043, .108, f"On 11 Dec 2026, SPX was {abs(live.gap_pct):.2f}% below its 50-day mean. "
             f"The deepest prior gap was {abs(hist.gap_pct.min()):.2f}% in {hist.loc[hist.gap_pct.idxmin(), 'year']}.",
             fontsize=12.5, color=navy, weight="bold")
    fig.text(.043, .062, "Gap at the prior Friday close. Expiry week runs from that close to December’s third Friday. "
             "Holidays roll to the prior US session.", fontsize=10.6, color=muted)
    fig.text(.043, .024, "Yahoo Finance  ·  S&P 500 price index and spot VIX  ·  NY close through 16 Dec 2026.",
             fontsize=10.6, color=muted)
    CHART.parent.mkdir(exist_ok=True)
    fig.savefig(CHART)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Rebuild the annual ledger")
    parser.add_argument("--cache", type=Path, help="Cache directory for --fetch")
    args = parser.parse_args()
    if args.fetch:
        build(args.cache).to_csv(LEDGER, index=False, float_format="%.8f")
    ledger = pd.read_csv(LEDGER)
    assert ledger.year.tolist() == list(range(2000, CUT.year + 1))
    full = ledger[ledger.year < CUT.year]
    partial = ledger.iloc[-1]
    assert full.filter(regex="^(before|expiry|week1|week2|both)_").notna().all().all()
    assert partial.filter(regex="^(expiry|week1|week2|both)_").isna().all()
    np.testing.assert_allclose((1 + full.week1_spx_pct / 100) * (1 + full.week2_spx_pct / 100),
                               1 + full.both_spx_pct / 100, atol=2e-10, rtol=0)
    np.testing.assert_allclose(full.week1_vix_pts + full.week2_vix_pts, full.both_vix_pts, atol=1e-10)
    report(full, partial)
    draw(full, partial)
