"""Holiday FX excursions. Run from research/d06 after sources.py and markets.py."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

from common import (BRICK, CODE, END, GREY, NAVY, TEAL, WORK, chart, finish, fmt,
                    price, publish, record, states, table)
from markets import NY, early_fx, ohlc
from sources import verify


PAIRS = ("EURUSD", "USDJPY", "AUDUSD", "USDCAD", "USDSGD")
ROOT = WORK / "t07"
BIS = "https://www.bis.org/publications/financial-markets-remain-vulnerable-year-end-stress"
EXACT = (2009, 2010, 2015, 2020, 2021)
YEARS = range(2005, 2026)
H17 = pd.Timedelta(hours=17)
BARRIER = 0.012
WINGS = {-1: "Lower", 0: "Inside", 1: "Upper"}
PERIODS = {
    "21–24 Dec": "21 Dec to 24 Dec, three observed sessions with both calendar dates quoted",
    "3 sessions": "Last observed close before 22 Dec to three observed sessions later, through 27 Dec at latest",
    "By 24 Dec": "Last observed close before 22 Dec to the last close on or before 24 Dec, one to three sessions",
}


def fetch(row):
    path = ROOT / row.file
    assert path.name == row.file and row.url.startswith("https://")
    host = urlsplit(row.url).hostname
    assert host == "raw.githubusercontent.com" or (row.url == BIS and path.name == "bis_20190305.html")
    if not path.exists():
        response = requests.get(row.url, timeout=90, allow_redirects=False,
                                headers={"User-Agent": "D06-public-research/1.0"})
        if response.status_code != 200:
            raise ValueError(f"{path.name} HTTP {response.status_code}")
        path.write_bytes(response.content)
    payload = path.read_bytes()
    if row.url == BIS:
        # The article is stable but the site's navigation can change.
        assert b"05 March 2019" in payload and b"year-end inventory balances" in payload
        assert b"relatively low liquidity that results, in part, from infrequent point-in-time" in payload
        if sha256(payload).hexdigest() != row.sha256:
            print("BIS site payload changed. Dated article passages verified.")
    else:
        assert sha256(payload).hexdigest() == row.sha256, path.name


def sources():
    ROOT.mkdir(parents=True, exist_ok=True)
    refs = pd.read_csv(CODE / "t07_sources.csv")
    assert refs.file.is_unique and len(refs) == len(PAIRS) * len(YEARS) + 2
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, refs.itertuples(index=False)))


def sessions(pair, px):
    bars = ohlc(pair)
    # Keep the same sessions as the C12/D05 price series. No 25 Dec or 1 Jan placeholders.
    bars = bars.loc[bars.index.isin(px.index)].copy()
    assert bars.loc["2005":"2025"].index.equals(px.loc["2005":"2025"].index)
    assert np.allclose(bars.loc["2005":"2025"].close, px.loc["2005":"2025"], atol=1e-10, rtol=0)
    assert (bars.low <= bars[["open", "close"]].min(axis=1)).all()
    assert (bars.high >= bars[["open", "close"]].max(axis=1)).all()
    hi = pd.concat([bars.high, bars.close.shift()], axis=1).max(axis=1)
    lo = pd.concat([bars.low, bars.close.shift()], axis=1).min(axis=1)
    bars["atr"] = (hi - lo).rolling(20).mean()
    bars["updates20"] = bars.volume.rolling(20).median()
    return bars


def minutes(pair, year, bars):
    """Match by NY session, excluding intervening unquoted holidays."""
    x = pd.read_parquet(ROOT / f"{pair}_{year}.parquet")
    x.index = pd.to_datetime(x.time, unit="s", utc=True).dt.tz_convert(NY).dt.tz_localize(None)
    assert x.index.is_unique and x.index.is_monotonic_increasing
    x["session"] = (x.index + pd.Timedelta(hours=7)).normalize()
    x = x[x.session.isin(bars.index)]
    check = x.groupby("session").agg({"high": "max", "low": "min", "close": "last", "volume": "sum"})
    assert check.index.equals(bars.index)
    assert np.array_equal(check.to_numpy(), bars[check.columns].to_numpy())
    return x


def excursion(asset, state, bars, ticks):
    """One start followed by observed sessions. Entry bar highs and lows are excluded."""
    entry = bars.iloc[0]
    end = bars.index[-1]
    pre = bars.index[0]
    path = bars.iloc[1:]
    px = entry.close
    hi, lo = path.high.max(), path.low.min()
    up = hi >= px * (1 + BARRIER)
    dn = lo <= px * (1 - BARRIER)
    assert not (up and dn)  # Verify that no sample path touches both wings.
    wing = int(up) - int(dn)
    peak = max(hi - px, px - lo)
    path_m1 = ticks[ticks.session.isin(path.index)]
    hit = path_m1[(path_m1.high >= px * (1 + BARRIER)) | (path_m1.low <= px * (1 - BARRIER))]
    assert bool(len(hit)) == bool(wing) and pre == state.pre and entry.atr > 0
    entry_bar = ticks.loc[ticks.session.eq(pre)].index[-1]
    exit_bar = path_m1.index[-1]

    def lag(day, t):
        return int((day + H17 - t).total_seconds() // 60)

    assert pre <= entry_bar < pre + H17 <= path_m1.index[0] <= exit_bar < end + H17
    assert pre < path.index[0] <= end <= END
    return {
        **state.to_dict(), "asset": asset, "year": pre.year, "event": path.index[0], "end": end,
        "context": f"to {end:%d %b} · {WINGS[wing]}", "sessions": len(path),
        "atr20_start": entry.atr_start, "atr20_pct": entry.atr / px * 100,
        "high_pct": (hi / px - 1) * 100, "low_pct": (lo / px - 1) * 100,
        "peak_pct": peak / px * 100, "peak_atr": peak / entry.atr, "wing": wing,
        "end_pct": (path.close.iloc[-1] / px - 1) * 100,
        "entry_m1_NY": entry_bar.strftime("%Y-%m-%d %H:%M"), "exit_m1_NY": exit_bar.strftime("%Y-%m-%d %H:%M"),
        "entry_lag_min": lag(pre, entry_bar), "exit_lag_min": lag(end, exit_bar),
        "quoted_minutes": len(path_m1), "touch_minutes": len(hit),
        "first_touch_NY": "" if hit.empty else hit.index[0].strftime("%Y-%m-%d %H:%M"),
        "end_volume_ratio": path.volume.iloc[-1] / entry.updates20,
    }


def build():
    data, targets = [], {}
    for pair in PAIRS:
        px = price(pair)
        panel = states(pair, px=px)
        targets[pair] = panel.loc[END]
        bars = sessions(pair, px)
        bars["atr_start"] = bars.index.to_series().shift(19)
        for y in YEARS:
            d21, d24 = pd.Timestamp(y, 12, 21), pd.Timestamp(y, 12, 24)
            loc = bars.index.searchsorted(d21, side="right") - 1
            path = bars.iloc[loc:loc + 4]
            tape = minutes(pair, y, path)
            st = panel.loc[path.index[0]]
            assert path.index[0].day >= 19 and path.index[-1].day <= 27
            assert len(path) == 4 and path.index[0] <= d21 < path.index[1]
            row = excursion(pair, st, path, tape)
            data.append({**row, "period": "3 sessions"})
            if row["pre"] == d21 and row["end"] == d24:
                data.append({**row, "period": "21–24 Dec"})
            calendar = path.loc[:d24]
            assert calendar.index[-1] == bars.loc[:d24].index[-1]
            data.append({**excursion(pair, st, calendar, tape), "period": "By 24 Dec"})
    d = pd.DataFrame(data)
    for period, rule in PERIODS.items():
        for pair in PAIRS:
            g = d[(d.period == period) & (d.asset == pair)]
            assert tuple(g.year) == (EXACT if period == "21–24 Dec" else tuple(YEARS))
            record("07", pair, g, targets[pair], ["peak_pct", "peak_atr", "end_pct", "wing"],
                   f"{rule}. 17:00 NY, 2005–25. Peak in % and entry ATR20, terminal %, ±1.2% wing "
                   "(+1 upper, −1 lower, 0 neither). US 2y. [Clocks](t07_audit.md).",
                   label=f"{pair} · {period}")
    return d, targets


def second_tape(exact):
    """Independent archive clocks. A close over the wing suffices to corroborate a touch."""
    checks = []
    for name in ("AUDUSD", "USDCAD"):
        fxcm = early_fx.mt4(name, {2009, 2010, 2015})
        for r in exact.loc[exact.asset.eq(name) & (exact.year <= 2015)].itertuples():
            st, end = r.pre + H17, r.end + H17
            entry = fxcm[fxcm.index < st].iloc[-1]
            path = fxcm[(fxcm.index >= st) & (fxcm.index < end)]
            changes = (path / entry - 1) * 100
            extreme = changes.loc[changes.abs().idxmax()]
            checks.append((r.year, name, "FXCM M1", path.index[-1].strftime("%H:%M"), r.wing, extreme))
    other = pd.read_csv(ROOT / "AUDUSD_2021_Yuan.csv", parse_dates=["time"]).set_index("time")
    other.index = other.index.tz_convert(NY).tz_localize(None)
    # 16:00 NY is the opening stamp of the hour ending at 17:00.
    x = other.close.loc["2021-12-21 16:00":"2021-12-24 16:00"]
    assert x.index.equals(pd.date_range("2021-12-21 16:00", periods=73, freq="h"))
    moves = (x.iloc[1:] / x.iloc[0] - 1) * 100
    wing = exact.loc[exact.asset.eq("AUDUSD") & exact.year.eq(2021), "wing"].item()
    checks.append((2021, "AUDUSD", "Yuan H1", "16:00", wing, moves.loc[moves.abs().idxmax()]))
    assert len(checks) == 7 and sum(abs(c[4]) for c in checks) == 3
    assert all(int(v >= 1.2) - int(v <= -1.2) == w for *_, w, v in checks)
    return sorted(checks)


def subsamples(d):
    x = d[d.period.eq("21–24 Dec")]
    yield "21–24 Dec", x
    yield "Final 15 min", x[(x.entry_lag_min <= 15) & (x.exit_lag_min <= 15)]
    yield "Mon–Thu", x[x.pre.dt.dayofweek.eq(0)]
    yield "By 24 Dec", d[d.period.eq("By 24 Dec")]
    yield "3 sessions", d[d.period.eq("3 sessions")]


def summarize(d):
    rows = []
    for period, x in subsamples(d):
        for name in PAIRS:
            g = x[x.asset.eq(name)]
            row = dict(period=period, asset=name, n=len(g), lower=int(g.wing.eq(-1).sum()),
                       upper=int(g.wing.eq(1).sum()), either=int(g.wing.abs().sum()),
                       terminal=int(g.end_pct.abs().ge(1.2).sum()), median_vol_ratio=g.end_volume_ratio.median())
            assert row["either"] == row["lower"] + row["upper"]
            for key in ("peak_pct", "peak_atr"):
                for q in (0, 25, 50, 75, 90, 100):
                    row[f"{key}_p{q}"] = g[key].quantile(q / 100)
            rows.append(row)
    result = pd.DataFrame(rows)
    result.to_csv(CODE / "t07_distribution.csv", index=False, float_format="%.10g")
    return result.set_index(["period", "asset"])


def plot(exact):
    fig, ax = chart("All three 1.2% touches finished back inside",
                    "21 Dec to 24 Dec, 17:00 New York  ·  Three sessions, 2005–25  ·  Five matching years per pair",
                    height=7.15)
    fig.subplots_adjust(left=.205, right=.88, top=.83, bottom=.15)
    ax.grid(False)
    ax.spines["bottom"].set_visible(False)
    ax.set_yticks([])
    ax.set_xlim(-1.8, 1.8)
    ax.set_ylim(28.9, -1.0)
    for v in (-1.2, 1.2):
        ax.axvspan(min(v, v * 1.5), max(v, v * 1.5), color="#f8f1e8", zorder=0)
        ax.axvline(v, color="#aa7b49", lw=1, ls=(0, (3, 2)), zorder=1)
    ax.axvline(0, color="#97a9ba", lw=.85, zorder=1)
    for v in (-.6, .6):
        ax.axvline(v, color="#e8edf1", lw=.6, zorder=0)
    ax.set_xticks([-1.8, -1.2, -.6, 0., .6, 1.2, 1.8],
                  ["−1.8%", "−1.2%", "−0.6%", "Entry", "+0.6%", "+1.2%", "+1.8%"])
    for x, label in [(-2.68, "Pair"), (-2.18, "Year"), (-1.8, "Line = low to high     ●  Last close"),
                     (1.89, "Peak / ATR")]:
        ax.text(x, -1.93, label, color=GREY, fontsize=8.6, weight="bold", va="center")
    for i, name in enumerate(PAIRS):
        sub = exact.loc[exact.asset.eq(name)].sort_values("year")
        ax.text(-2.68, 6 * i + 2, name, fontsize=10.3, color=NAVY, va="center", weight="bold")
        if i:
            ax.axhline(6 * i - 1, color="#dce3e8", lw=.75, zorder=0)
        for j, rec in enumerate(sub.itertuples()):
            y = 6 * i + j
            shade = TEAL if rec.wing > 0 else BRICK if rec.wing < 0 else "#b8c9d5"
            ax.text(-2.18, y, str(rec.year), va="center", color=GREY, fontsize=8.2)
            ax.plot([rec.low_pct, rec.high_pct], [y, y], color=shade, lw=3.2,
                    solid_capstyle="round", zorder=2)
            ax.scatter([rec.end_pct], [y], s=27, color=NAVY, lw=.6, edgecolor="white", zorder=3)
            ax.text(2.08, y, f"{rec.peak_atr:.2f}×", color=GREY, fontsize=8.4, ha="center", va="center")
            if rec.wing:
                tip = rec.high_pct if rec.wing > 0 else rec.low_pct
                ax.text(tip + .055 * rec.wing, y, fmt(tip) + "%", color=shade, weight="bold",
                        ha="left" if rec.wing > 0 else "right", va="center", fontsize=8.2)
    finish(fig, "07", "OANDA daily and minute quotes. Peak is the larger absolute excursion from entry. "
           "ATR uses the 20 sessions through entry. On 24 Dec 2015 quotes ended at 13:59 NY, after the AUDUSD touch.")


def quantiles(row, metric, points=(25, 50, 75)):
    return " / ".join(fmt(row[f"{metric}_p{q}"], 2, False) for q in points)


def write_audit(d, targets, stats, checks):
    exact = d[d.period.eq("21–24 Dec")]
    full = d[d.period.eq("3 sessions")]
    by24 = d[d.period.eq("By 24 Dec")]
    fixed_counts = by24.loc[by24.asset.eq(PAIRS[0])].sessions.value_counts().sort_index().tolist()
    assert fixed_counts == [6, 7, 8]
    assert full.groupby("year").pre.nunique().eq(1).all() and full.groupby("year").end.nunique().eq(1).all()
    y = exact[exact.wing.ne(0)]
    assert len(y) == 3 and y.end_pct.abs().lt(1.2).all() and exact.end_pct.abs().lt(1.2).all()
    assert y.touch_minutes.min() >= 37 and full.loc[full.year.eq(2008)].wing.abs().sum() == 5
    assert full.wing.abs().sum() == 15
    assert exact[exact.year.eq(2015)].exit_m1_NY.str.endswith("13:59").all()

    out = [
        "# Holiday FX ranges · Calendar, barrier and quote audit",
        "[Scan](../stands_out.md) · [All distributions](t07_distribution.csv) · "
        "[Event ledger](t07_events.csv) · [State splits and nearest dates](t07_states.md) · "
        "[Minute and story sources](t07_sources.csv) · [Daily and FXCM sources](market_sources.csv)",
        "## Three intraday touches, all inside at the close",
        "Three of 25 pair-years crossed a wing during the three sessions. None closed outside on 24 Dec. "
        "The sample contains only **five distinct years** with both 21 and 24 Dec quoted and three intervening "
        "sessions, from 2005 through 2025. The five pairs share the same macro days. "
        "All times below are New York, with 17:00 the cutoff on each date. "
        "First touch is the opening timestamp of the first one-minute bar crossing the threshold. "
        "The count includes every qualifying minute and any repeat visits.",
        table(["Pair", "Wing from 21 Dec close", "First touch NY", "Touch minutes", "Peak %", "Peak / ATR20",
               "24 Dec close %"],
              [[r.asset, WINGS[r.wing], r.first_touch_NY, r.touch_minutes, fmt(r.peak_pct * r.wing),
                fmt(r.peak_atr, 2, False), fmt(r.end_pct)] for r in y.sort_values("year").itertuples()]),
        "In 2026, Monday 21 Dec 17:00 to Thursday 24 Dec 17:00 is "
        "Tuesday 22 Dec 06:00 to Friday 25 Dec 06:00 in Singapore. The historical marks do not "
        "measure a London fix, a 10:00 NY expiry, executable bid/ask or compliance with barrier observation terms.",
        "## How much do the calendar choices change the result?",
        "Cells show **upper / lower touches (n)**. The threshold is +1.2% or −1.2% from each observed "
        "start. None touched both. The samples overlap. Do not add the counts.",
        table(["17:00 NY rule", *PAIRS], [
            [key] + [f"{stats.at[(key, a), 'upper']} / {stats.at[(key, a), 'lower']} "
                     f"({stats.at[(key, a), 'n']})" for a in PAIRS] for key, _ in subsamples(d)]),
        "- **21–24 Dec** requires all three post-entry sessions on 22, 23 and 24 Dec. The last quote by 17:00 "
        "counts, including a short Christmas Eve.\n"
        "- **Final 15 min** requires a one-minute bar starting at 16:45 or later on both endpoints. "
        "This excludes 2015 for every pair. The AUDUSD touch that year preceded the last quoted minute at 13:59. "
        "USDSGD’s 21 Dec 2009 entry bar started at 16:45.\n"
        "- **Mon–Thu** keeps the same weekdays as 2026 in 2009, 2015 and 2020. The other exact years, "
        "2010 and 2021, ran Tuesday to Friday.\n"
        "- **By 24 Dec** starts at the last close before 22 Dec and ends at the last close on or before "
        "24 Dec. It spans one, two and three sessions in six, seven and eight years respectively.\n"
        "- **3 sessions** takes the same start, then exactly three observed sessions. It can include a "
        "weekend gap and finish on 26 or 27 Dec. Five of the 15 pair-year hits came in 2008.",
        "### Distribution over three observed sessions in every year",
        "Last close before 22 Dec to the third subsequent observed close, 2005–25. All times 17:00 NY. "
        "Each column gives the 25th / 50th / 75th percentile and maximum across 21 years.",
        table(["Pair", "Peak %", "Peak / ATR20"], [[a, *(quantiles(stats.loc[("3 sessions", a)], metric,
               (25, 50, 75, 100)) for metric in ("peak_pct", "peak_atr"))] for a in PAIRS]),
        "### Exact observation windows",
        "Each cell gives **peak % / ATR units**. The wings apply to intraday highs and lows on or after "
        "the opening of 22 Dec’s session, through the last quote by 17:00 on 24 Dec. The denominator is fixed "
        "at the 21 Dec NY close.",
        table(["Year", *PAIRS], [[yr] + [
            f"{r.peak_pct:.2f} / {r.peak_atr:.2f}" for r in exact[exact.year.eq(yr)].itertuples()]
            for yr in EXACT]),
        "### Entry and end dates in the wider samples",
        "The five pairs share the dates. The last column gives the pairs that touched in the full three sessions, "
        "including any move after Christmas Eve.",
        table(["Start NY", "By 24 Dec", "Sessions", "Third close", "1.2% touches to third close"], [
            [g.pre.iloc[0].date(), by24.loc[by24.year.eq(yr), "end"].iloc[0].date(),
             by24.loc[by24.year.eq(yr), "sessions"].iloc[0], g.end.iloc[0].date(),
             ", ".join(f"{r.asset} {WINGS[r.wing].lower()}" for r in g.itertuples() if r.wing) or "—"]
            for yr, g in full.groupby("year")]),
        "## Which pre-entry conditions matter to the comparison?",
        "The table uses the last close before 22 Dec to three sessions later, 2005–25. Each split gives "
        "**either-wing hits / n**. Realised volatility is the trailing 20-session annualised log volatility "
        "divided by its prior 252-estimate median. The 18 Dec 2026 NY reference is provisional.",
        table(["Pair", "18 Dec RV ratio", "Above 1×", "At or below 1×", "Median 24 Dec activity, exact 5"], [
            [name, f"{targets[name].rv:.2f}×", *[
                f"{g.wing.abs().sum()}/{len(g)}" for g in
                [full[(full.asset == name) & (full.rv > 1)], full[(full.asset == name) & (full.rv <= 1)]]],
             f"{stats.at[('21–24 Dec', name), 'median_vol_ratio']:.0%}"] for name in PAIRS]),
        "Activity is the 24 Dec OANDA volume field divided by its 20-session median through the 21 Dec entry. "
        "The field proxies broker quote activity. A shortened trading day can reduce it mechanically. "
        "Neither turnover nor executable depth is observed. "
        f"[Aramonte and Eren, BIS Quarterly Review, 5 Mar 2019]({BIS}) link year-end illiquidity to dealer "
        "inventory management and reporting dates. This is a possible mechanism across all five pairs. "
        "It does not predict the sign of any move.",
        "## Quote checks",
        "The [OANDA daily files](market_sources.csv) label each bar at 17:00 NY on its opening date. "
        "The next NY calendar date is its close. One-minute observations are assigned to their corresponding "
        "session. The high, low, last price and volume exactly reconcile on all 420 entry and subsequent "
        "pair-session bars in the three-session samples. This checks aggregation within the same broker archive. "
        "Every minute timestamp is the start of the quoted minute, so 16:59 is the minute ending at 17:00. "
        "Reported lags count minutes from the bar start to the cutoff. No missing minutes are interpolated.",
        "Secondary checks cover all three hits and four non-hits, using only bar **closes** from each "
        "secondary archive’s own 21 Dec mark through 24 Dec 17:00 NY. All three hits also crossed on these "
        "coarser observations. An early last quote limits confirmation of a non-hit. These targeted "
        "checks cannot establish a separate hit frequency.",
        table(["Year", "Pair", "Other archive", "Last 24 Dec bar start NY", "OANDA wing", "Other signed peak %"],
              [[yr, pair, src, last, WINGS[wing], fmt(extreme, 3)]
               for yr, pair, src, last, wing, extreme in checks]),
        "The C12 FXCM QHS4 reader uses UTC one-minute bars. The public Yuan AUDUSD hourly CSV uses UTC "
        "opening timestamps and does not identify its contributing venue. Each control is confined to "
        "the three calendar sessions. The broker could quote a different side, use different spreads or "
        "stop early. No independent quote series is assumed for the other observations.",
        "## Formulas and interpretation",
        "- Let S be the entry close and H/L the highest high and lowest low in the subsequent sessions. "
        "Peak is 100 × max(H − S, S − L) / S in percent, or max(H − S, S − L) / ATR20 in range units. "
        "An entry-session spike before the close cannot count. The upper and lower tests are H ≥ 1.012 S "
        "and L ≤ 0.988 S. No rounding precedes the comparisons.\n"
        "- ATR20 is the simple average of true ranges for the 20 sessions up to and including entry. "
        "True range is max(high, previous close) − min(low, previous close). Quantiles use linear interpolation. "
        "The 2005–25 calendar excludes the 25 Dec and 1 Jan placeholder bars consistently with the shared "
        "price history. Post-holiday gaps can still cross a threshold.\n"
        "- The [C12 tables](t07_states.md) show three windows per pair, retaining each observation once "
        "per window. In [split data](t07_splits.csv), filter on outcome **wing** for upper hits (up), "
        "lower hits (down) and neither (flat). +1 and −1 are direction codes. Use the counts for "
        "hit frequencies. The 2y control uses US Treasury marks. A direct leveraged-funds SGD series is absent.",
    ]
    (CODE / "t07_audit.md").write_text("\n\n".join(out) + "\n")


def main():
    verify()
    sources()
    d, targets = build()
    stats = summarize(d)
    exact = d[d.period.eq("21–24 Dec")]
    checks = second_tape(exact)
    write_audit(d, targets, stats, checks)
    plot(exact)
    rows = []
    for a in PAIRS:
        h = stats.loc[("21–24 Dec", a)]
        rows.append([a, quantiles(h, "peak_pct"), quantiles(h, "peak_atr"), f"{h.peak_pct_p100:.2f}",
                     f"{int(h.upper)} / {int(h.lower)}", f"{int(h.either)}/5",
                     f"{stats.at[('3 sessions', a), 'either']}/21"])
    activity = stats.loc["21–24 Dec", "median_vol_ratio"]
    aud = targets["AUDUSD"]
    broad = d[d.period.eq("3 sessions") & d.asset.eq("AUDUSD")]
    assert broad.loc[broad.rv.gt(1), "wing"].sum() == 4 and broad.rv.gt(1).sum() == 8
    assert broad.wing.sum() == 5 and broad.wing.min() == 0
    short = exact[exact.asset.eq("AUDUSD")]
    assert short.rv.gt(1).sum() == 2 and short.wing.eq(1).equals(short.rv.gt(1))
    assert aud.report == pd.Timestamp("2026-12-16") and aud.released == END
    body = [
        "**All three 1.2% touches finished back inside.** Only five years in 2005–25 have three sessions "
        "between the 21 and 24 Dec 17:00 NY cuts. AUDUSD hit +1.2% twice, USDCAD hit −1.2% once. "
        "The last OANDA minute started at 13:59 NY on 24 Dec 2015, after the "
        "AUDUSD hit. Requiring both marks in the final 15 minutes leaves one AUDUSD hit in four.",
        "Peak is the larger absolute excursion from the 21 Dec close through 24 Dec, including intraday "
        "highs and lows. Quartiles are P25 / median / P75. ATR20 uses the 20 sessions through entry. "
        "All columns use those five years except the last, which takes the final close before 22 Dec "
        "to three sessions later in every year (n=21, through 27 Dec at latest).",
        table(["Pair", "Peak %", "Peak / ATR20", "Max %", "Upper / lower", "Either", "Either · wider"], rows),
        f"On 18 Dec 2026 AUDUSD 20-day RV stood at {aud.rv:.2f}× its prior 252-session median. "
        "When above 1× at entry, AUDUSD touched +1.2% in 2/2 years versus 0/3 otherwise. "
        "The wider window gave 4/8 versus 1/13. Neither sample had a lower hit. "
        f"Leveraged funds were net long {aud.net / 1000:.1f}k AUD contracts on 16 Dec "
        "(released 18 Dec). Monday sets the actual entry.",
        f"**Mechanism across all five pairs.** [BIS, 5 Mar 2019]({BIS}) links thinner year-end liquidity "
        f"to dealer balance-sheet constraints. On 24 Dec median broker activity was {activity.min():.0%}–{activity.max():.0%} of the "
        "20-session median through entry (five years per pair). "
        "[All 21 years, clock checks and alternative windows](code/t07_audit.md)",
    ]
    publish("07", "Holiday FX ranges · Touch versus close", "\n\n".join(body),
            "From 21 Dec 17:00 NY to 24 Dec 17:00 NY over three sessions, AUDUSD hit +1.2% in 2/5 years "
            "and USDCAD hit −1.2% in 1/5. All three finished inside. EURUSD, USDJPY and USDSGD had no hits.",
            len(EXACT), "Five calendar matches in 2005–25, including an early close in 2015. "
            "Broker quote highs and lows cannot establish executable barrier events.",
            list(PAIRS), wanted=["FX · Independent bid/ask coverage through 17:00 NY on Christmas Eve, "
                                 "especially 2015, and actual barrier observation terms."])


if __name__ == "__main__":
    main()
