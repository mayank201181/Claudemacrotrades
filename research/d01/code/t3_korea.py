"""D01 Korea. Event dates use KRX cash trading sessions, not calendar days.

Run with Python, requests, pandas, NumPy and matplotlib. Source mirrors are
pinned to public commits available before the 15 Dec 2026 Singapore scan.
The ECB series uses the common reference fixing on the same date as KRX.
"""
import json
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd
import requests

CUT = pd.Timestamp("2026-12-14")
OUT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("D01_WORK", "/tmp/d01")) / "t3"
BASE = "https://raw.githubusercontent.com/"
KRX = BASE + "prefire-resource/kospi-index/04d8ec3505464ca73a7caf571fa9011b4835f97f/data/"
DAUM = BASE + "Jaey27/kr-flow-dashboard/5511392e0fc11390cfca75249ee36a5ee9a90f5c/data/"
KCS = BASE + "excelsior00/trade-stat/ee02b0ab3ce8db2641a7de1822b1ddf3d74204b4/data/tenday.csv"
COUNTS = KCS.replace("data/tenday.csv", "docs/data/metrics.json")
FLASH = BASE + "Jim-Lohse/investment-lab/4915377fb65f116ada0923462e65411f63426540/data/korea/tradedata_flash.csv"
MOTIE = BASE + "rsm0kk/bok-monitor/c36f02036f0abb906d0140cd9a1f49794041c330/data/motie-export.json"
WIRE = (BASE + "bruce851117/mh-archive-pipeline/ff6b098987f02cd7b1dff563f94c26a9bf4c5e20/"
        "data/archive/2026/")
ECB = ("https://data-api.ecb.europa.eu/service/data/EXR/D.KRW+USD.EUR.SP00.A"
       "?startPeriod=2008-01-01&endPeriod=2026-12-14&format=csvdata")


def source(url):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / ("ECBkrw.csv" if url == ECB else url.rsplit("/", 1)[1])
    if not path.exists():
        r = requests.get(url, timeout=60, allow_redirects=False)
        r.raise_for_status()
        if r.status_code != 200:
            raise ValueError(f"Cannot retrieve {url}")
        path.write_bytes(r.content)
    return path


def krx():
    """Splice one new day of Daum/KRX data only after checking the overlap."""
    def historic(file):
        return pd.read_csv(source(KRX + file), parse_dates=["date"], index_col="date")

    def latest(file):
        ledger = json.loads(source(DAUM + "ledger/" + file).read_bytes())
        data = pd.DataFrame.from_dict(ledger["rows"], orient="index")
        data.index = pd.to_datetime(data.index)
        assert not set(ledger["prov"]).intersection(ledger["rows"])
        return data

    flows, prices = historic("krx_investor.csv"), historic("kospi_index.csv")
    assert flows.index.equals(prices.index) and (flows.sum(axis=1) == 0).all()
    a, b = latest("daum_investor_kospi.json"), latest("daum_index.json")
    assert a.index.equals(b.index)
    # Daum reports in 100m KRW, foreign to two decimals and turnover to units.
    old = pd.DataFrame({"kospi": prices.close, "net": flows.foreign, "value": prices.value})
    new = pd.DataFrame({"kospi": b.kospi, "net": a.foreign * 1e8, "value": b.kospi_val * 1e8})
    diff = (old - new).dropna().abs()
    assert len(diff) == 535 and diff.net.max() <= 500_000 and diff.kospi.max() == 0
    assert diff.value.max() < 100_000_000  # One displayed turnover unit.
    frame = old.combine_first(new).loc[:CUT]
    assert frame.index.is_unique and frame.index.is_monotonic_increasing
    assert len(frame) == 4673 and frame.index[-1] == CUT and frame.notna().all().all()
    assert frame.net.iloc[0] > 0 and frame.value.min() > 0
    holidays = json.loads(source(DAUM + "holidays_kr.json").read_bytes())["holidays"]
    expected = pd.bdate_range("2025-01-01", CUT).difference(pd.to_datetime(holidays))
    assert frame.loc["2025":].index.equals(expected)
    return frame


def streaks():
    p = krx()
    rates = pd.read_csv(source(ECB), parse_dates=["TIME_PERIOD"])
    fx = rates.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE")
    p["usdkrw"] = fx.KRW / fx.USD
    assert pd.notna(p.usdkrw.loc[CUT])
    # Anchor on day seven even if selling continues. Run length is descriptive only.
    groups = p.net.ge(0).cumsum()
    count = p.net.lt(0).groupby(groups).cumsum()
    dates = p.index.to_series()
    e = pd.DataFrame(index=p.index)
    e["start"] = dates.shift(6)
    e["last_sale_through_cut"] = dates.groupby(groups).transform("max")
    e["sessions_through_cut"] = count.groupby(groups).transform("max")
    e["ongoing"] = e.last_sale_through_cut.eq(CUT)
    e["net_7d_trillion_krw"] = p.net.rolling(7).sum() / 1e12
    e["net_pct_turnover"] = p.net.rolling(7).sum() / p.value.rolling(7).sum() * 100
    for asset in ("kospi", "usdkrw"):
        e[asset + "_run_pct"] = p[asset].pct_change(7, fill_method=None) * 100
    for weeks, horizon in [(2, 10), (4, 20)]:
        e[f"date_{weeks}w"] = dates.shift(-horizon)
        for asset in ("kospi", "usdkrw"):
            # Exact-date matches. Never carry an ECB fixing across a holiday.
            e[f"{asset}_{weeks}w_pct"] = (p[asset].shift(-horizon) / p[asset] - 1) * 100
    anchors = e.loc[count.eq(7)].rename_axis("day_seven")
    assert anchors.index[-1] == CUT and anchors.ongoing.sum() == 1
    print("KRX and ECB at cutoff", p.iloc[-1].to_dict())
    print("Seventh days", len(anchors), "made day eight", anchors.sessions_through_cut.gt(7).sum())
    print("Latest run", anchors.iloc[-1].to_dict())
    for key in [c for c in e if c.endswith("w_pct")]:
        sample = anchors[key].dropna()
        print(key, "n, up, mean, median, min, max", len(sample), sample.gt(0).sum(), sample.mean(),
              sample.median(), sample.min(), sample.max(), "all dates n, median", e[key].count(), e[key].median())
        print("2026", sample.loc["2026":].agg(["count", "min", "max"]).to_dict())
    return anchors


def calendar_map(totals):
    """Keep the D20 growth rate per working day constant, then reweight.

    The pinned mirror counts weekdays, Saturday halves and holiday zeros.
    Only the open December window needs an assumed calendar. Christmas
    is the sole December holiday in the Korean calendar (holidays 0.110).
    """
    raw = json.loads(source(COUNTS).read_bytes())["tenday"]["TOTAL"]
    days = pd.DataFrame(index=totals.index, columns=["D20", "M"], dtype=float)
    for col in days:
        history = pd.DataFrame(raw[col])
        history.index = pd.to_datetime(history.ym, format="%Y%m")
        assert history.index.equals(totals.index[:-1])
        assert (history.v == totals.loc[history.index, col]).all()
        days[col] = history.wd
    for year in (2025, 2026):
        dec = pd.Timestamp(year, 12, 1)
        for col, stop in (("D20", 20), ("M", 31)):
            count = sum(0 if d.day == 25 or d.dayofweek == 6 else .5 if d.dayofweek == 5 else 1
                        for d in pd.date_range(dec, periods=stop))
            if year == 2025:
                assert days.at[dec, col] == count
            else:
                days.at[dec, col] = count
    ratio = days / days.shift(12)
    scale = ratio.M / ratio.D20
    pace = 100 * (totals.D20 / totals.D20.shift(12) * scale - 1)
    print("December working days and ratio", days.loc[["2025-12", "2026-12"]], scale.iloc[-1])
    return days.rename(columns={"D20": "workdays_20", "M": "workdays_month"}).assign(
        calendar_factor=scale, constant_daily_growth_full_yoy_pct=pace)


def exports():
    totals = pd.read_csv(source(KCS)).query("cnty == 'TOTAL'")
    x = totals.pivot(index="yymm", columns="period", values="exp")
    x.index = pd.to_datetime(x.index, format="%Y%m")
    assert x.index.equals(pd.date_range("2016-01-01", "2026-12-01", freq="MS"))
    assert x.iloc[:-1].notna().all().all() and x.iloc[-1][["D20", "M"]].isna().all()
    assert ((x.D10 < x.D20) & (x.D20 < x.M)).iloc[:-1].all()
    # These are revised USD totals. Do not recast their YoY rates as release surprises.
    growth = x.pct_change(12, fill_method=None).iloc[12:] * 100
    growth.columns = ["days_1_10_yoy_pct", "days_1_20_yoy_pct", "full_yoy_pct"]
    growth["full_minus_20d_pp"] = growth.full_yoy_pct - growth.days_1_20_yoy_pct
    growth = growth.join(calendar_map(x))
    growth["full_minus_calendar_map_pp"] = growth.full_yoy_pct - growth.constant_daily_growth_full_yoy_pct
    flash = pd.read_csv(source(FLASH)).query("metric == 'Export'")
    early = flash.pivot(index="yyyymm", columns="period_type", values="yoy_pct")
    early.index = pd.to_datetime(early.index, format="%Y-%m")
    assert round(growth.days_1_10_yoy_pct.iloc[-1], 1) == early.D10.iloc[-1]
    # Check recent full-month first reports against the dated ministry table mirror.
    for record in json.loads(source(MOTIE).read_bytes())["months"]:
        assert pd.Timestamp(record["released"]) <= CUT
        assert early.at[pd.Timestamp(record["month"]), "FULL"] == record["export"]["yoy"]
    early.columns = ["flash_10d_yoy_pct", "flash_20d_yoy_pct", "flash_full_yoy_pct"]
    # The dated news archive also preserves the July Customs flash and the
    # preliminary release on 1 August, before the KCS mirror begins.
    for day, field, pattern in [
        ("07/2026-07-21", "flash_20d_yoy_pct", r"S[.] Korea exports surge ([0-9.]+)% year on year in July 1-20"),
        ("08/2026-08-01", "flash_full_yoy_pct", r"S[.] Korean Exports Prelim Actual ([0-9.]+)%"),
    ]:
        releases = json.loads(source(WIRE + day + ".json").read_bytes())
        values = {float(m[1]) for row in releases if row["published_at"][:10] == day[-10:]
                  and (m := re.search(pattern, row["headline"]))}
        if len(values) != 1:
            raise ValueError(f"Ambiguous Korea flash on {day}")
        early.loc[pd.Timestamp("2026-07-01"), field] = values.pop()
    growth = growth.join(early).rename_axis("month")
    growth["flash_full_minus_20d_pp"] = growth.flash_full_yoy_pct - growth.flash_20d_yoy_pct
    complete = growth.dropna(subset=["full_minus_20d_pp"])
    for frame in (complete, complete.loc["2026":]):
        gap = frame.full_minus_20d_pp
        print("D20 n, same sign, median difference, median absolute difference, correlation",
              len(frame), (frame.days_1_20_yoy_pct * frame.full_yoy_pct > 0).sum(),
              gap.median(), gap.abs().median(), frame.days_1_20_yoy_pct.corr(frame.full_yoy_pct))
        print("D10 median absolute difference", (frame.full_yoy_pct - frame.days_1_10_yoy_pct).abs().median())
        print("Calendar-only map, absolute gap in pp", frame.full_minus_calendar_map_pp.abs().median())
    print("First reports", early.sort_index().tail(6).to_string())
    initial = growth.flash_full_minus_20d_pp.dropna()
    assert len(initial) == 5
    print("Matched first releases, median absolute gap in pp", initial.abs().median())
    # Descriptive map, with medians taken separately, never subtracted.
    for label, subset in [
        ("D20 negative", complete.days_1_20_yoy_pct < 0),
        ("D20 0% to under 20%", complete.days_1_20_yoy_pct.between(0, 20, inclusive="left")),
        ("D20 20% or more", complete.days_1_20_yoy_pct >= 20),
    ]:
        sample = complete.loc[subset]
        print(label, len(sample), "D20, full month, full minus D20, absolute gap",
              sample.days_1_20_yoy_pct.median(), sample.full_yoy_pct.median(),
              sample.full_minus_20d_pp.median(), sample.full_minus_20d_pp.abs().median())
    return growth


def chart(anchors, growth):
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    ink, teal, coral, muted = "#142F49", "#007F79", "#C24B3C", "#627587"
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": ink,
                         "axes.labelcolor": muted, "xtick.color": muted, "ytick.color": muted,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.spines.left": False, "axes.spines.bottom": False})
    fig = plt.figure(figsize=(11, 5.35), facecolor="white")
    now = anchors.iloc[-1]
    fig.text(.015, .943, f"Korea   |   Seven days of selling, USDKRW {now.usdkrw_run_pct:+.2f}%", weight="bold", size=16)
    fig.text(.015, .887, f"Foreign investors sold KRW {-now.net_7d_trillion_krw:.2f}tn net through 14 Dec 2026. Red marks denote 2026 in both panels.",
             color=muted, size=10)
    fig.text(.015, .800, "Returns after day seven", weight="bold", size=12)
    fig.text(.556, .800, "Exports by day 20 vs full month", weight="bold", size=12)
    fig.text(.015, .751, "One dot per run. Diamonds mark medians. Five sessions per week.", color=muted, size=9)
    fig.text(.556, .751, "USD, year on year. Diagonal shows an unchanged pace.", color=muted, size=9)
    for asset, bottom, limit, ticks in [("kospi", .484, (-31, 22), [-30, -20, -10, 0, 10, 20]),
                                        ("usdkrw", .186, (-11, 11), [-10, -5, 0, 5, 10])]:
        ax = fig.add_axes([.151, bottom, .343, .211])
        ax.set_xlim(limit)
        ax.set_ylim(-.54, 1.54)
        ax.set_xticks(ticks)
        ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
        ax.tick_params(length=0, labelsize=9)
        ax.grid(axis="x", color="#e1e8ec", lw=.7)
        ax.axvline(0, c="#93a4af", lw=.8)
        labels = []
        for y, w in [(1, 2), (0, 4)]:
            s = anchors[f"{asset}_{w}w_pct"].dropna()
            labels.append(f"{asset.upper()} {w}w   ({len(s)})")
            # Vertical separation only, deterministic so each rerun is identical.
            offset = ((np.arange(len(s)) * .618034) % 1 - .5) * .62
            for mask, col in [(s.index.year < 2026, teal), (s.index.year == 2026, coral)]:
                ax.scatter(s[mask], (y + offset)[mask], s=18 if col == teal else 30,
                           c=col, alpha=.56 if col == teal else .94, lw=0, zorder=3)
            ax.scatter(s.median(), y, marker="D", c=ink, s=55, ec="white", lw=1, zorder=4)
        ax.set_yticks([1, 0], labels, color=ink)
    ax = fig.add_axes([.610, .201, .36, .50])
    sampled = growth.dropna(subset=["full_yoy_pct"])
    bounds = [-35, 115]
    ax.plot(bounds, bounds, lw=1.1, c=muted, ls="--", zorder=0)
    ax.axhline(0, color="#ccd9df", lw=.85, zorder=0)
    ax.axvline(0, color="#ccd9df", lw=.85, zorder=0)
    for use, col in [(sampled.index.year < 2026, teal), (sampled.index.year == 2026, coral)]:
        sub = sampled.loc[use]
        ax.scatter(sub.days_1_20_yoy_pct, sub.full_yoy_pct, s=23 if col == teal else 32,
                   color=col, alpha=.54 if col == teal else .92, lw=0)
    ax.set(xlim=bounds, ylim=bounds, xlabel="Days 1–20", ylabel="Full month")
    for axis in [ax.xaxis, ax.yaxis]:
        axis.set_ticks([-25, 0, 25, 50, 75, 100])
        axis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.tick_params(length=0, labelsize=9)
    ax.text(.04, .94, f"{len(sampled)} months", transform=ax.transAxes, color=ink, weight="bold", va="top", backgroundcolor="white")
    ax.text(.04, .84, f"Raw gap¹   {sampled.full_minus_20d_pp.abs().median():.1f} pp",
            transform=ax.transAxes, color=ink, va="top", size=9, backgroundcolor="white")
    ax.text(.04, .76, f"Calendar-adjusted¹   {sampled.full_minus_calendar_map_pp.abs().median():.1f} pp",
            transform=ax.transAxes, color=ink, va="top", size=9, backgroundcolor="white")
    fig.text(.556, .088, "¹ Median absolute gaps. Adjustment holds daily y/y growth flat.",
             size=8.5, color=muted)
    fig.text(.015, .035, "KRX via pykrx and Daum, ECB fixings • Jan 2008–Dec 2026   |   Korea Customs, revised USD totals • Jan 2017–Nov 2026",
             size=8.8, color=muted)
    fig.savefig(OUT / "charts/t3_korea.png", dpi=170, bbox_inches="tight", pad_inches=.15)
    plt.close(fig)


if __name__ == "__main__":
    for directory in ("charts", "tables"):
        (OUT / directory).mkdir(exist_ok=True)
    runs, trade = streaks(), exports()
    runs.to_csv(OUT / "tables/t3_streaks.csv", float_format="%.4f", date_format="%Y-%m-%d")
    trade.to_csv(OUT / "tables/t3_exports.csv", float_format="%.4f", date_format="%Y-%m")
    chart(runs, trade)
