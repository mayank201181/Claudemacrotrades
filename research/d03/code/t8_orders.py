"""Taiwan orders, November 2026. Python 3.10+, pandas, numpy, matplotlib.

Run directly to reproduce the fit and chart offline from t8_monthly.csv.
With --fetch --cache PATH, regenerate the derived ledger from public data.
The default ledger preserves the 17 Dec 2026 snapshot if a feed moves on.
Units throughout are y/y percent, with residuals in percentage points.
"""
import argparse
import io
import json
from pathlib import Path
import re
from urllib.parse import quote
from urllib.request import Request, urlopen

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LEDGER = HERE / "t8_monthly.csv"
FIGURE = HERE.parent / "charts" / "t8_orders.png"
LAST, NOW = "2026-10", "2026-11"
GUIDE = (57.6, 62.7)
RAW = "https://raw.githubusercontent.com/"
KCS = RAW + "excelsior00/trade-stat/2e35fc1e0491e8f678c7ea299f5b74bbd1cf8297/"
PRESS = RAW + "agora0/2611/3e7b3df728657b1583b16efd02a2dae73f3bfd9f/_posts/"
# Open publications fetched on 17 Dec 2026. The Taiwan snapshot has MOEA
# data.gov.tw 6845 and Ministry of Finance 8378 in units of USD 100 million.
# The KCS archive dated 17 Dec 06:48 UTC has total exports in USD thousands
# from Jan 2016. Its 'exp' field incorporates revisions. For a cross-check
# only, Korea Customs Service preliminary bulletins use USD million (KOGL 1).
SOURCES = {
    "taiwan.json": RAW + "between-lines-lab/Macro-economics-web/"
                     "a3f09d3b4dfda66bec1cd6760030db427916f496/dist/data/macro.json",
    "korea.json": RAW + "mayank201181/Claudemacrotrades/"
                    "d176e08ebe3046ce65d410314dd74caa004f091f/alt.json",
    "tenday.csv": KCS + "data/tenday.csv",
    "tenday.yaml": KCS + "config/settings.yaml",
    "sox.json": "https://query1.finance.yahoo.com/v8/finance/chart/%5ESOX?"
                "period1=725846400&period2=1797465600&interval=1d",
    "calendar.js": RAW + "ising82/daily-brief/bfc18693330242a420c5e75fa9a47bc6bc78f2f2/"
                      "docs/data/archive/2026-12-17.js",
    "cna.html": PRESS + quote("2026-11-20-CNA-經部估11月外銷訂單累計破兆美元-全年站穩1.1兆美元.html"),
    "yonhap.html": PRESS + quote("2026-11-23-YNA-韩国11月前20天出口同比增101.5-创新高.html"),
}
TW, KR, SOX, ORD = "tw_exports_yoy", "kr_1_20_yoy", "sox_yoy", "tw_orders_yoy"
FLASH = "kr_1_20_preliminary_yoy"
START, SHORT = "2017-01", "2024-08"
INDEX = pd.period_range("2002-01", NOW, freq="M", name="month")


def load_snapshot(cache):
    cache.mkdir(parents=True, exist_ok=True)

    def read(name):
        path = cache / name
        if not path.exists():
            req = Request(SOURCES[name], headers={"User-Agent": "Mozilla/5.0 (D03 public data scan)"})
            with urlopen(req, timeout=40) as data:
                path.write_bytes(data.read())
        return path.read_text(encoding="utf-8").strip()

    # The calendar archive is a JSON assignment, never executable input.
    diary = json.loads(read("calendar.js").removeprefix("window.BRIEF=").removesuffix(";"))
    events = [e for e in diary["events"] if e["title"] == "外銷訂單（11月）" and e["region"] == "TW"]
    assert diary["date"] == "2026-12-17" and len(events) == 1
    assert (events[0]["date"], events[0]["time"]) == ("2026-12-22", "16:00")
    article = read("cna.html")
    guide = re.search(r"11月外銷訂單金額約.*?年增([0-9.]+)%至([0-9.]+)%", article)
    assert "date: 2026-11-20" in article and tuple(map(float, guide.groups())) == GUIDE
    yonhap = read("yonhap.html")
    assert "date: 2026-11-23" in yonhap and "11月前20天出口同比增101.5%" in yonhap

    def levels(rows):
        d, v = zip(*rows, strict=True)
        s = pd.Series(v, index=pd.to_datetime(d).to_period("M"), dtype=float).sort_index()
        assert s.index.equals(pd.period_range(s.index[0], s.index[-1], freq="M")) and s.gt(0).all()
        return s

    tw = json.loads(read("taiwan.json"))
    assert tw["generatedAt"].startswith("2026-12-16T21:53")
    assert all(tw["series"][s]["unit"] == "億美元" for s in ("tw_orders", "tw_exports"))
    orders = levels(tw["series"]["tw_orders"]["points"]).loc[:LAST]
    exports = levels(tw["series"]["tw_exports"]["points"]).loc[:NOW]
    # D20 is the cumulative first 20 days, not the second ten days alone.
    meta = read("tenday.yaml")
    assert 'tenday_start: "201601"' in meta and "TOTAL: itemUsdAmt00" in meta and "천달러" in meta
    raw = pd.read_csv(io.StringIO(read("tenday.csv")), dtype={"yymm": str})
    rows = raw.loc[(raw.cnty == "TOTAL") & (raw.period == "D20")]
    korea = levels(zip(pd.to_datetime(rows.yymm, format="%Y%m"), rows.exp, strict=True))
    assert korea.index.equals(pd.period_range("2016-01", NOW, freq="M"))
    assert round(100 * (korea.iloc[-1] / korea.iloc[-13] - 1), 1) == 101.5

    k = json.loads(read("korea.json"))
    assert k["built_at"].startswith("2026-12-17T02:19")
    flash = next(r for r in k["series"] if r["id"] == "kr_exp20")["hist"]
    assert all(day.endswith("-20") for day in flash["d"])
    first = levels(zip(flash["d"], flash["v"], strict=True)).loc[:NOW]
    overlap = korea.reindex(first.index) / 1000
    assert len(overlap) == 40 and (overlap / first - 1).abs().max() < .02
    print(f"KCS level correlation, Aug 2023–Nov 2026 (40 months) {first.corr(overlap):.6f}")

    y = json.loads(read("sox.json"))["chart"]["result"][0]
    assert y["meta"]["symbol"] == "^SOX"
    dates = pd.to_datetime(y["timestamp"], unit="s", utc=True)
    dates = dates.tz_convert("America/New_York").tz_localize(None).normalize()
    closes = pd.Series(y["indicators"]["quote"][0]["close"], index=dates).dropna()
    closes = closes.sort_index().loc["2001-01-01":"2026-11-30"]
    assert closes.index.is_unique and (closes > 0).all()
    sox = closes.groupby(closes.index.to_period("M")).last()
    end = closes.index.to_series().groupby(closes.index.to_period("M")).last()
    assert end.iloc[-1] == pd.Timestamp("2026-11-30") and end.iloc[-13] == pd.Timestamp("2025-11-28")
    assert (end.index.to_timestamp(how="end").normalize() - end).dt.days.max() <= 4

    # Align by reference month, then compare exactly 12 calendar months apart.
    levels_all = pd.DataFrame({TW: exports, KR: korea, SOX: sox, ORD: orders, FLASH: first})
    growth = 100 * (levels_all / levels_all.shift(12) - 1)
    frame = growth.loc[INDEX].copy()
    frame.index.name = "month"
    frame["sox_start"] = end.shift(12).reindex(INDEX).dt.strftime("%Y-%m-%d")
    frame["sox_end"] = end.reindex(INDEX).dt.strftime("%Y-%m-%d")
    published = pd.Series(dict(tw["series"]["tw_orders_yoy"]["points"]))
    published.index = pd.to_datetime(published.index).to_period("M")
    np.testing.assert_allclose(frame[ORD].loc[:LAST], published.loc[INDEX[0]:LAST], atol=1e-6)
    return frame


def fit(frame, columns, start):
    z = frame.loc[start:LAST, [ORD, *columns]]
    assert z.notna().all().all() and pd.isna(frame.at[NOW, ORD])
    regressors = frame.loc[start:NOW, columns].copy()
    regressors.insert(0, "constant", 1.)
    beta, _, rank, _ = np.linalg.lstsq(regressors.iloc[:-1], z[ORD], rcond=None)
    assert rank == len(beta)
    estimate = regressors @ beta
    residual = z[ORD] - estimate.iloc[:-1]
    print(f"{start} to {LAST} | n={len(z)} | {NOW} {estimate.iloc[-1]:+.2f}% | "
          f"RMSE {np.sqrt((residual**2).mean()):.2f}pp | MAE {residual.abs().mean():.2f}pp")
    print("coefficients", dict(zip(regressors.columns, beta.round(5).tolist())))
    print("correlation with orders", z.corr()[ORD].drop(ORD).round(3).to_dict())
    return estimate


def positions(frame):
    past = frame.loc[START:LAST]
    for label in [TW, KR, SOX]:
        current = frame.at[NOW, label]
        print(f"{label} {(past[label] < current).sum()}/{len(past)} below, "
              f"range {past[label].min():.2f}% to {past[label].max():.2f}%")
    gap = frame[KR] - frame[TW]
    previous = gap.loc[START:LAST]
    print(f"Korea minus Taiwan in {NOW} {gap.iloc[-1]:.2f} pp vs "
          f"prior max {previous.max():.2f} pp in {previous.idxmax()}")
    overlap = frame[[KR, FLASH]].dropna()
    print(f"KCS y/y series correlation {overlap.index[0]}–{overlap.index[-1]} "
          f"(n={len(overlap)}) {overlap[KR].corr(overlap[FLASH]):.6f}")


def draw(frame, estimates):
    navy, teal, amber, gray = "#142F4B", "#087B78", "#B45613", "#52677B"
    mesh = "#DDE6EC"
    figure = plt.figure(figsize=(12.6, 6.65), dpi=135, facecolor="white")
    figure.text(.052, .914, "Taiwan orders   /   The longer history points below guidance",
                fontsize=20, fontweight="bold", color=navy)
    figure.text(.052, .850, "November 2026   •   nominal USD orders, % y/y   •   release 22 Dec at 16:00 SGT",
                fontsize=11.5, color=gray)
    a = figure.add_axes([.071, .219, .512, .498])
    b = figure.add_axes([.639, .219, .314, .498])
    for ax in (a, b):
        ax.set_axisbelow(True)
        ax.tick_params(axis="both", length=0, colors=gray, labelsize=9.5, pad=6)
        for side in ax.spines:
            ax.spines[side].set_visible(False)
    a.grid(axis="y", color=mesh, linewidth=.75)
    a.axhline(0, color="#ACBECF", linewidth=1)
    primary, short, two = estimates
    full = primary.loc[SHORT:]
    obs = frame[ORD].reindex(full.index)
    t = np.arange(len(full))
    a.plot(t, obs, lw=2.5, color=navy, label="MOEA actual", zorder=4)
    a.plot(t[:-1], full.iloc[:-1], lw=2, color=teal, linestyle=(0, (4, 2)), label="118-month fit")
    a.plot(t[-2:], full.iloc[-2:], lw=2, color=teal, linestyle=":")
    a.scatter(t[-1], full.iloc[-1], s=80, c=teal, edgecolors="white", zorder=5)
    a.scatter(t[-2], obs.iloc[-2], s=55, c=navy, edgecolors="white", zorder=5)
    a.set_xlim(-.3, t[-1] + 2.5)
    a.set_ylim(-5, 91)
    a.set_yticks([0, 20, 40, 60, 80])
    a.set_xticks(t[::5], full.index[::5].strftime("%b %y"))
    a.annotate(f"{obs.iloc[-2]:.1f}", (t[-2], obs.iloc[-2]), (-37, 6),
               textcoords="offset points", color=navy, weight="bold", fontsize=10.5)
    a.annotate(f"{full.iloc[-1]:.1f}", (t[-1], full.iloc[-1]), (4, -12),
               textcoords="offset points", color=teal, weight="bold", fontsize=10.5)
    a.legend(loc="lower left", bbox_to_anchor=(-.015, 1.02), ncol=2, frameon=False,
             fontsize=10.5, borderaxespad=0, labelcolor=navy)

    b.set_xlim(29, 84)
    b.set_ylim(-.65, 3.95)
    b.set_xticks([30, 40, 50, 60, 70, 80])
    b.set_yticks([])
    b.text(0, 1.058, "November estimates and ministry range", transform=b.transAxes,
           fontsize=10.5, color=navy, fontweight="bold")
    for y, name, value, color in [
        (3.0, "All three inputs  ·  27 months", short.iloc[-1], gray),
        (2.0, "MOEA guide  ·  20 Nov", None, amber),
        (1.0, "All three inputs  ·  118 months", full.iloc[-1], teal),
        (0.0, "Without Korea  ·  118 months", two.iloc[-1], gray)
    ]:
        b.text(29.5, y+.33, name, fontsize=9.8, color=navy)
        b.hlines(y, 30, 80, color=mesh, lw=1.35)
        if value is None:
            b.plot(GUIDE, [y, y], color=color, lw=6.5, solid_capstyle="round")
            val = GUIDE[-1]
            label = f"{GUIDE[0]:.1f}–{GUIDE[1]:.1f}"
        else:
            b.scatter(value, y, s=70, c=color, zorder=4)
            val, label = value, f"{value:.1f}"
        b.text(val + 1.8, y, label, va="center", fontsize=10, fontweight="bold", color=color)
    figure.text(.052, .107, "Fits through Oct 2026 start in Jan 2017 (118 months) or Aug 2024 (27 months). Both use revised exports. November is pending.",
                color=gray, fontsize=9.3)
    figure.text(.052, .059, "Sources    Taiwan MOEA and MoF, Korea Customs (days 1–20), Yahoo Finance (SOX month-end), CNA and DGBAS calendar archives.",
                color=gray, fontsize=9.1)
    figure.savefig(FIGURE, facecolor="white")
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        if args.cache is None:
            parser.error("Use --cache PATH outside the repo with --fetch")
        data = load_snapshot(args.cache).round(8)
    else:
        data = pd.read_csv(LEDGER, index_col="month")
        data.index = pd.PeriodIndex(data.index, freq="M")
    assert data.index.equals(INDEX) and data[KR].first_valid_index() == pd.Period(START, "M")
    assert data[FLASH].first_valid_index() == pd.Period(SHORT, "M")
    assert data.loc[NOW, [TW, KR, SOX]].notna().all()
    print("November inputs (% y/y)", data.loc[NOW, [TW, KR, SOX]].to_dict())
    print("October orders (% y/y)", data.at[LAST, ORD])
    positions(data)
    estimates = [fit(data, [TW, KR, SOX], START), fit(data, [TW, KR, SOX], SHORT),
                 fit(data, [TW, SOX], START)]
    print("KCS preliminary USD totals, matched short sample")
    fit(data, [TW, FLASH, SOX], SHORT)
    print("Exports plus SOX, entire two-variable history")
    fit(data, [TW, SOX], "2002-01")
    if args.fetch:
        data.to_csv(LEDGER, float_format="%.8f")
    draw(data, estimates)


if __name__ == "__main__":
    main()
