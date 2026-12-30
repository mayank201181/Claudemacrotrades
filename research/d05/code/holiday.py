"""December entry → first and tenth January sessions. Run after prices.py.

All years are indexed by December. Descriptive totals include 2000–25 only.
Dec 2026 has a known Dec 1–18 move but no 21 Dec close or January outcome.
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from common import nearest, price, split, states

ASSETS = ["SPX", "NDX", "SOX", "US10Y", "DXY", "USDJPY", "EURUSD", "AUDUSD",
          "USDKRW", "Gold", "Brent"]
OUTCOMES = ["j1", "j10"]
CUT = pd.Timestamp("2026-12-18")
WORK = Path("work/holiday")


def controls(asset, px):
    """The US 2y is the common control. Respect the earlier settlement/noon clocks."""
    early = asset in ("Brent", "Gold", "US10Y")
    if asset == "USDKRW":
        early = px.index < pd.Timestamp("2026-12-01")
    # US10Y gets the same day's Treasury 2y observation but the preceding
    # US day for TFF and DXY. Do not presume a same-minute TFF release.
    z = states(asset, px, kind="yield" if asset == "US10Y" else "price",
               local=early, y2=price("US2Y") if asset == "US10Y" else None)
    z["mean50"] = px.rolling(50).mean()
    z["mean200"] = px.rolling(200).mean()
    z["w_start"] = px.index.to_series().shift(5)
    z["m_start"] = px.index.to_series().shift(21)
    ydates = price("US2Y").index.to_series()
    for n in (5, 21):
        z[f"y{n}_start"] = z.ydate.map(ydates.shift(n))
    return z


def panel(asset):
    p = price(asset)
    if asset == "Gold":
        # Exact OHLCV repeat of 29 Dec. See holiday_checks.gold_checks for
        # the COMEX closure and independent February contract comparison.
        missing = pd.Timestamp("2007-01-02")
        assert p[missing] == p.loc["2006-12-29"]
        p = p.drop(missing)
    assert p.index.max() == CUT
    z = controls(asset, p)
    rate = asset == "US10Y"

    def move(a, b):
        return round(100*(b-a), 8) if rate else 100*(b/a-1)

    rows = []
    for year in range(2000, 2027):
        dec = p.loc[f"{year}-12-01":f"{year}-12-21"]
        a = pd.offsets.BDay().rollforward(pd.Timestamp(year, 12, 1))
        b = pd.offsets.BDay().rollback(pd.Timestamp(year, 12, 18))
        t = dec.index[-1]
        # All Dec 1/18/21 weekday bounds coincide with an observed close.
        # This also checks the independent Brent supplements in prices.py.
        assert a == dec.index[0] and b == dec.loc[:f"{year}-12-18"].index[-1] and a < b <= t
        assert t == (CUT if year == 2026 else pd.offsets.BDay().rollback(pd.Timestamp(year, 12, 21)))
        row = dict(asset=asset, dec_year=year, unit="bp" if rate else "%",
                   status="provisional" if year == 2026 else "observed",
                   mtd_from=a, mtd_to=b,
                   mtd_start_level=p[a], mtd_end_level=p[b],
                   mtd=move(p[a], p[b]), **z.loc[t].to_dict())
        if year < 2026:
            jan = p.loc[f"{year+1}-01-01":f"{year+1}-01-31"]
            assert len(jan) >= 10 and 2 <= jan.index[0].day <= 5
            assert 13 <= jan.index[9].day <= 18
            for j in (1, 10):
                end = jan.index[j-1]
                row[f"j{j}_date"] = end
                row[f"j{j}_level"] = p.at[end]
                row[f"j{j}_sessions"] = p.index.get_loc(end) - p.index.get_loc(t)
                row[f"j{j}"] = move(p[t], p[end])
        rows.append(row)
    df = pd.DataFrame(rows)
    assert df.iloc[-1][OUTCOMES].isna().all() and df.pre.is_unique
    h = df.iloc[:-1]
    assert h[OUTCOMES].notna().all().all() and h.j10_sessions.sub(h.j1_sessions).eq(9).all()
    assert h.j1_date.dt.year.eq(h.dec_year+1).all() and h.j10_date.dt.year.eq(h.dec_year+1).all()
    assert h.j10_date.max() < CUT and h.pre.lt(h.j1_date).all()
    return df


def cells(frame, feature, groups):
    for label, mask in groups.items():
        for outcome in OUTCOMES:
            x = frame.loc[mask, outcome]
            yield dict(outcome=outcome, feature=feature, bucket=label, n=len(x),
                       mean=x.mean(), median=x.median(), up=x.gt(0).sum(),
                       down=x.lt(0).sum(), flat=x.eq(0).sum())


def summaries(h, t):
    """Sign and magnitude of Dec 1–18, C12, joint trend and seven closest windows."""
    # C12 scales stay fixed for the supplemental same-trend subset.
    order = nearest(h, t, OUTCOMES, k=len(h))
    assert len(order) == 26
    matches = []
    selected = {"all pre-states": order.head(7)}
    if t.asset in ("USDKRW", "Gold"):
        key = "ma200" if t.asset == "USDKRW" else "ma50"
        selected[f"same {key}"] = order[order[key].eq(t[key])].head(7)
    for key, group in selected.items():
        assert len(group) == 7 and group.distance.is_monotonic_increasing
        matches.append(group.assign(neighbour_pool=key, rank=range(1, 8)))
    dec = h.mtd
    threshold = dec.abs().median()
    masks = {
        "all": {"all": dec.notna()},
        "dec_1_to_18": {"up": dec > 0, "down": dec < 0, "flat": dec == 0},
        "dec_size": {"down_large": dec < -threshold,
                     "down_small": (dec < 0) & (dec >= -threshold),
                     "flat": dec == 0, "up_small": (dec > 0) & (dec <= threshold),
                     "up_large": dec > threshold},
        "trend_50_200": {f"{a}/{b}": h.ma50.eq(a) & h.ma200.eq(b)
                         for a in (0, 1) for b in (0, 1)},
        "nearest_7": {label: h.index.isin(group.index) for label, group in selected.items()},
    }
    if t.asset in ("USDKRW", "Gold"):
        key = "ma200" if t.asset == "USDKRW" else "ma50"
        masks[f"{key}_and_dec"] = {
            f"{b}/{label}": h[key].eq(b) & mask
            for b in (0, 1) for label, mask in masks["dec_1_to_18"].items()}
    extra = [row for feature, groups in masks.items() for row in cells(h, feature, groups)]
    stats = pd.concat([pd.DataFrame(extra), split(h, OUTCOMES)], ignore_index=True)
    stats.insert(0, "asset", t.asset)
    stats.insert(1, "unit", t.unit)
    stats["dec_abs_median_if_size"] = np.where(stats.feature.eq("dec_size"), threshold, np.nan)
    stats["window"] = "last close before Dec 22 to January close #" + stats.outcome.str[1:]
    assert stats.n.eq(stats.up + stats.down + stats.flat).all()
    assert stats[stats.feature.isin(["all", "dec_size", "dec_1_to_18"])].groupby(
        ["feature", "outcome"]).n.sum().eq(26).all()
    return stats, pd.concat(matches)


def save(df, name):
    df.to_csv(Path("code", f"holiday_{name}.csv"), index=False, float_format="%.12g",
              date_format="%Y-%m-%d")


def build():
    windows = pd.concat([panel(a) for a in ASSETS], ignore_index=True)
    assert len(windows) == 27*len(ASSETS)
    assert not windows.duplicated(["asset", "dec_year"]).any()
    stats, matches = zip(*(summaries(d.iloc[:-1], d.iloc[-1])
                           for _, d in windows.groupby("asset", sort=False)))
    comps = pd.concat(matches)
    keys = ["asset", "neighbour_pool", "rank", "dec_year", "unit", "pre", "distance",
            "blocks", "matched", "possible", "mtd", "w", "m", "zw", "zm", "ma50", "ma200",
            "y5", "y21", "rv", "net", "pctile", "change", "dxy5", "j1_date", "j1", "j10_date", "j10"]
    save(windows, "windows")
    save(comps[keys], "nearest")
    save(pd.concat(stats), "splits")
    return windows, comps


def number(v, decimals=2):
    """Suppress a negative zero when rounding."""
    rounded = round(float(v), decimals)
    if rounded == 0:
        return f"{0:.{decimals}f}"
    return f"{rounded:+.{decimals}f}".replace("-", "−")


def pair(group, count=True):
    digits = 1 if group.unit.iloc[0] == "bp" else 2
    nums = [number(group[key].median(), digits) for key in OUTCOMES]
    return " / ".join(nums) + (f" ({len(group)})" if count else "")


def table(windows):
    lines = [
        "| Asset | 1–18 Dec ’26 | 50/200d | All (26) | Same Dec sign | Same 50d | Same 200d |",
        "|---|---:|:---:|---:|---:|---:|---:|"
    ]
    for name, g in windows.groupby("asset", sort=False):
        t, h = g.iloc[-1], g.iloc[:-1]
        sign = h[h.mtd * t.mtd > 0]
        ma50, ma200 = h[h.ma50.eq(t.ma50)], h[h.ma200.eq(t.ma200)]
        trend = "/".join("A" if t[k] else "B" for k in ["ma50", "ma200"])
        mtd = number(t.mtd, 0 if t.unit == "bp" else 2)
        lines.append(f"| {name} | {mtd} | {trend} | {pair(h, False)} | {pair(sign)} | "
                     f"{pair(ma50)} | {pair(ma200)} |")
    return "\n".join(lines)


def chart(history):
    os.environ.setdefault("MPLCONFIGDIR", str((WORK / "mpl").resolve()))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator, PercentFormatter

    navy, gray, muted = "#16324f", "#52697d", "#b8c8d4"
    fig, axes = plt.subplots(2, 1, figsize=(10.1, 5.9), dpi=175, facecolor="white")
    fig.subplots_adjust(left=.077, right=.985, top=.746, bottom=.165, hspace=.87)
    fig.text(.022, .946, "USDKRW fell early. Gold took longer.", fontsize=17,
             color=navy, weight="bold")
    fig.text(.023, .89, "Returns from the last mark before 22 Dec, by December year. "
             "Colour shows entries below the stated average.", fontsize=10, color=gray)
    setups = [
        ("USDKRW", "ma200", "j1", "USDKRW  ·  first January H.10 mark", "#b34727", -1),
        ("Gold", "ma50", "j10", "Gold  ·  tenth January close", "#007f79", 1),
    ]
    for ax, (asset, trend, outcome, title, color, direction) in zip(axes, setups):
        d = history[history.asset.eq(asset)].sort_values("dec_year")
        assert len(d) == 26 and d[trend].notna().all()
        below, above = d[d[trend].eq(0)], d[d[trend].eq(1)]
        tag = "up" if direction == 1 else "down"

        def annotation(frame):
            v = frame[outcome]
            return f"{(v*direction > 0).sum()}/{len(v)} {tag}   ·   {number(v.median())}% median"

        ax.text(.0, 1.34, title, transform=ax.transAxes, color=navy, fontsize=11.5, weight="bold")
        ax.text(.0, 1.1, f"Below {trend[2:]}d     {annotation(below)}", transform=ax.transAxes,
                color=color, fontsize=9.6, weight="bold")
        ax.text(.55, 1.1, f"Above {trend[2:]}d     {annotation(above)}", transform=ax.transAxes,
                color=gray, fontsize=9.6)
        ax.bar(d.dec_year, d[outcome], color=np.where(d[trend].eq(0), color, muted), width=.74)
        ax.set_xlim(1999.35, 2025.65)
        ax.axhline(0, color=navy, linewidth=.85)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        ax.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
        ax.set_xticks(range(2000, 2026), [f"{y}" if y % 5 == 0 else f"{y%100:02d}"
                                        for y in range(2000, 2026)])
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#dce5eb", linewidth=.7)
        ax.tick_params(axis="both", length=0, labelsize=8.2, colors=gray, pad=4)
    fig.text(.023, .061, "USDKRW uses New York noon. The ECB cross fell in 11 of 14 comparable windows. "
             "Gold uses nearby GC futures.", fontsize=9, color=gray)
    fig.text(.023, .021, "Sources   Federal Reserve H.10, ECB reference rates, Yahoo Finance. "
             "The 2026 entry is pending.", fontsize=8.5, color=gray)
    fig.savefig("charts/holiday.png", facecolor="white")
    plt.close(fig)


def report(windows, comps):
    history = windows[windows.dec_year.lt(2026)]
    today = windows[windows.dec_year.eq(2026)].set_index("asset")
    checks = pd.read_csv("code/holiday_checks.csv")
    ecb = checks[(checks.asset == "USDKRW") & (checks.level < checks.mean200) &
                 (checks.dec_year < 2026)]
    feb = checks[(checks.asset == "Gold") & checks.primary_below_50.eq(True)].dropna(subset=["j10"])
    krw = history[history.asset.eq("USDKRW")]
    k, other = krw[krw.ma200.eq(0)], krw[krw.ma200.eq(1)]
    gainers, losers = k[k.mtd > 0], k[k.mtd < 0]
    near = comps[comps.asset.eq("USDKRW")]
    mixed, strict = near[near.neighbour_pool.eq("all pre-states")], near[near.neighbour_pool.eq("same ma200")]
    gold = history[history.asset.eq("Gold")]
    g, alt = gold[gold.ma50.eq(0)], gold[gold.ma50.eq(1)]
    assert today.at["USDKRW", "ma200"] == today.at["Gold", "ma50"] == 0
    assert len(k) == 13 and len(g) == 11 and k.j1.lt(0).all() and g.j10.gt(0).all()
    assert ecb.j1.lt(0).sum() == 11 and len(ecb) == 14 and feb.j10.gt(0).all()
    assert len(k) == len(gainers)+len(losers)
    assert strict.ma200.eq(0).all()
    assert history.loc[history.ma200.isna(), ["asset", "dec_year"]].values.tolist() == [["Gold", 2000]]
    paths = pd.read_csv("code/holiday_paths.csv")
    kp = paths[(paths.asset == "USDKRW") & (paths.ma200 == 0)]
    gp = paths[(paths.asset == "Gold") & (paths.ma50 == 0)]
    assert len(kp) == len(k) and len(gp) == len(g)
    assert kp.to30_pct.lt(0).sum() == 12 and kp.krw_less_peers_pp.gt(0).sum() == 11
    peers = today.loc["EURUSD"]
    assert peers.net < 0 and peers.pctile < 1 and str(peers.report)[:10] == '2026-12-16'
    mark = f'{today.at["USDKRW", "level"]:,.2f}'
    ma = f'{today.at["USDKRW", "mean200"]:,.2f}'
    section = f"""## 1. Christmas to New Year

**Lean short USDKRW if the 21 Dec close stays below its 200-day mean. Trim before the 31 Dec CPI.** At 17:00 NY on 18 Dec it was {mark} vs {ma}. From the last mark before 22 Dec to January’s first, USDKRW fell in {k.j1.lt(0).sum()}/{len(k)} years below that average vs {other.j1.lt(0).sum()}/{len(other)} above. Those {len(k)} declines followed {len(gainers)} December gains and {len(losers)} losses. Switching from Fed noon NY to the ECB cross cuts the hit rate to {ecb.j1.lt(0).sum()}/{len(ecb)}. Neither prices the NDF.

**Medians from the last close before 22 Dec to January close #1 / #10**, December 2000–25, % except US10Y in yield bp. Each split matches one condition separately, with n in parentheses. A/B means above/at or below the moving average at entry. December runs from its first close through the last on or before the 18th. The 2026 trends and nearest matches use 18 Dec provisionally.

{table(windows)}

- **Timing and risk.** From the same entry to the last H.10 mark on or before 30 Dec, USDKRW fell in 12/13 (median {kp.to30_pct.median():+.2f}%). Through January #1 the largest [adverse close](code/holiday_paths.csv) was +{kp.adverse_pct.max():.2f}%. Intraday and offshore losses could be larger. Consider a 30 Dec USDKRW put spread, ATM versus 1% lower. Risk the premium for at most 1% of spot less cost. Pass if 1–20 Dec exports miss the +72.3% pace hurdle. The export filter is a judgment call.
- **Dollar exposure.** KRW beat an equal-weight EUR, JPY and AUD basket in 11/13 from entry to #1 (median +{kp.krw_less_peers_pp.median():.2f} pp, all at NY noon). EUR leveraged funds were short {abs(peers.net):,.0f} contracts on 16 Dec, released 18 Dec, in the bottom 1% of three-year net positions. A euro squeeze could also pull DXY lower.
- **Nearest setups.** The seven nearest include {int(mixed.ma200.sum())} above the 200-day mean. Their #1 / #10 medians are {pair(mixed, False)}%, against {pair(strict, False)}% for the seven closest below it. Only {int(k.ma50.sum())}/{len(k)} also matched Friday above the 50-day. All three (2009, 2010, 2013) fell by 30 Dec.
- **Gold below its 50-day mean** rose in {g.j1.gt(0).sum()}/{len(g)} by #1 and {g.j10.gt(0).sum()}/{len(g)} by #10 vs {alt.j10.gt(0).sum()}/{len(alt)} above it by #10. Of the {len(g)} cases, {int(g.dec_year.between(2011, 2017).sum())} clustered in 2011–17. February futures rose in {feb.j10.gt(0).sum()}/{len(feb)} matched #10 windows. The #10 median was {g.j10.median():+.2f}% vs {gold.j10.median():+.2f}% across all 26 years. The worst adverse close through #10 was −{gp.adverse_pct.max():.2f}%. Prefer a call spread over a barrier if Monday stays below the 50-day mean.

![USDKRW and gold by entry trend and December year](charts/holiday.png)

Count observed sessions on each series. USDKRW uses H.10 historically and Yahoo at 17:00 NY in Dec 2026. Gold and Brent are nearby futures with roll exposure. Gold lacks a 200-day mean in 2000. US 2y controls apply to every asset.

[Dates, levels and pre-states](code/holiday_windows.csv) · [All splits](code/holiday_splits.csv) · [Seven nearest per asset](code/holiday_nearest.csv) · [Cross-checks](code/holiday_checks.csv) · [Additional sources](code/holiday_sources.csv)
"""
    digest = {
        "topic": "Christmas to New Year",
        "headline": (f"Below its 200-day mean, USDKRW fell {k.j1.lt(0).sum()}/{len(k)} times "
                     f"from the last pre-22 Dec H.10 mark to the first January print "
                     f"(median {number(k.j1.median())}%)."),
        "n": len(k),
        "caveat": (f"New York noon proxy. ECB cross fell {ecb.j1.lt(0).sum()}/{len(ecb)} times. "
                   "Recheck the entry trend on 21 Dec."),
        "assets": ["USDKRW"],
        "as_of": "2026-12-18",
    }
    wanted = ("- **Holiday window.** Historical 17:00 NY USDKRW NDF marks and fixed-contract "
              "gold and Brent settlements. Supplementary GLD from Yahoo returned HTTP 429, "
              "Dukascopy XAUUSD 503, and GitHub OANDA KRW and gold archive candidates 404.\n")
    (WORK / "section.md").write_text(section)
    (WORK / "digest.json").write_text(json.dumps(digest, indent=2, ensure_ascii=False)+"\n")
    (WORK / "wanted.md").write_text(wanted)
    chart(history)


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True, parents=True)
    from paths import build as build_paths
    tables = build()
    build_paths()
    report(*tables)
