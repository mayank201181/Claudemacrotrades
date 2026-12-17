"""D01 §6. Negative WTI managed-money lows and broader position lows.

Run from the repo root with python research/d01/code/t6_crude.py.
CFTC positioning dates anchor every comparison, including retroactive data.
Spot prices avoid rolls. Raw nearby futures are a separate comparison.
"""
import os
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter
import pandas as pd
import requests

from prices import CUT, daily

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("D01_WORK", "/tmp/d01"))
LAST_REPORT = pd.Timestamp("2026-12-08")
COT = ("https://publicreporting.cftc.gov/resource/72hh-3qpy.csv"
       "?cftc_contract_market_code=067651&%24limit=5000")
EIA = "https://www.eia.gov/dnav/pet/hist_xls/"
HORIZONS = (2, 4, 8)
FLAGS = ["low_52", "low_156", "short_low_52", "short_low_156"]


def source(file, url):
    path = WORK / file
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        response = requests.get(url, timeout=60, allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError(f"{url} returned HTTP {response.status_code}")
        path.write_bytes(response.content)
    return path


def positions():
    data = pd.read_csv(source("cache/WTIp.raw", COT), dtype={"cftc_contract_market_code": str},
                       index_col="report_date_as_yyyy_mm_dd", parse_dates=True)
    df = data.sort_index().loc[:LAST_REPORT]
    assert df.cftc_contract_market_code.eq("067651").all()
    assert df.futonly_or_combined.eq("FutOnly").all()
    assert df.index[0] == pd.Timestamp("2006-06-13") and df.index[-1] == LAST_REPORT
    assert df.index.to_series().diff().dropna().dt.days.between(6, 8).all()
    out = pd.DataFrame({"long": df.m_money_positions_long_all, "short": df.m_money_positions_short_all,
                        "oi": df.open_interest_all})
    assert out.notna().all().all() and out.oi.gt(0).all()
    out["net"] = out.long - out.short
    out["net_pct_oi"] = 100 * out.net / out.oi
    out["short_pct_oi"] = 100 * out.short / out.oi
    return out


def spot(code):
    f = source(f"t6/{code}.xls", f"{EIA}{code}d.xls")
    table = pd.read_excel(f, sheet_name="Data 1", header=2, index_col=0)
    assert list(table.columns) == [dict(RWTC="Cushing, OK WTI", RBRTE="Europe Brent")[code]
                                   + " Spot Price FOB (Dollars per Barrel)"]
    series = table.iloc[:, 0].dropna().sort_index().loc[:LAST_REPORT]
    assert series.index.is_unique and series.index[-1] == LAST_REPORT
    return series


def episodes(net):
    # A net short can start in the middle of a longer string of rolling lows.
    # Decluster each definition independently. Never backdate to the later minimum.
    flags = pd.DataFrame(index=net.index)
    for window in (52, 156):
        low = net == net.rolling(window, min_periods=window).min()
        for prefix, hit in [("low", low), ("short_low", low & net.lt(0))]:
            flags[f"{prefix}_{window}"] = hit & ~hit.shift(fill_value=False)
            print(prefix, window, "reports / starts", hit.sum(), flags[f"{prefix}_{window}"].sum())
    return flags.loc[flags.any(axis=1), FLAGS]


def path_stats(series, start, weeks):
    """Return, best gain over the initial mark, and best ordered low-to-high rise.

    Include the starting price in the range. A series never above it has
    zero maximum gain from the anchor. Never fill a missing entry or include
    a partial horizon. Endpoints can roll back by up to four calendar days.
    """
    end = start + pd.Timedelta(weeks=weeks)
    if end > CUT or end > series.index[-1]:
        return {"status": "pending"}
    if start not in series.index:
        return {"status": "no anchor"}
    window = series.loc[start:end]
    if (end - window.index[-1]).days > 4:
        return {"status": "no endpoint"}
    assert window.gt(0).all() and window.index.is_monotonic_increasing
    ret = (window / window.iloc[0] - 1) * 100
    rally = (window / window.cummin() - 1) * 100
    high = rally.idxmax()
    low = window.loc[:high].idxmin()
    assert start <= low <= high <= end and rally.max() >= ret.max() >= 0
    return {"status": "complete", "end_date": window.index[-1], "marks": len(window),
            "return_pct": ret.iloc[-1], "best_from_start_pct": ret.max(),
            "best_date": ret.idxmax(), "rally_pct": rally.max(), "low_date": low, "high_date": high}


def ledger(pos, flags, series):
    rows = []
    for date, row in flags.iterrows():
        event = {"position_date": date, "net_contracts": pos.net.at[date],
                 "net_pct_oi": pos.net_pct_oi.at[date], **row.to_dict()}
        for (basis, asset), px in series.items():
            for weeks in HORIZONS:
                rows.append({**event, "basis": basis, "asset": asset, "weeks": weeks,
                             **path_stats(px, date, weeks)})
    return pd.DataFrame(rows)


def draw(pos, events, series):
    ink, teal, red, grey = "#142F49", "#007F79", "#C24B3C", "#627587"
    plt.rcParams.update({"text.color": ink, "xtick.color": grey, "ytick.color": grey,
                         "axes.spines.top": False, "axes.spines.bottom": False,
                         "axes.spines.left": False, "axes.spines.right": False,
                         "xtick.major.size": 0, "ytick.major.size": 0})
    fig, axes = plt.subplots(1, 2, figsize=(10.8, 5.7), dpi=165)
    fig.subplots_adjust(left=.075, right=.975, top=.684, bottom=.188, wspace=.215)
    selected = events.loc[(events.asset == "WTI") & events.short_low_52 & (events.weeks == 8)]
    assert len(selected) == 2
    fig.text(.03, .925, "WTI fell over both eight-week windows despite sharp rebounds", size=17, weight="bold")
    fig.text(.03, .866, f"Daily spot moves from the first net short at a 52-report low"
             f"    ·    {len(selected)} completed episodes since June 2006", size=11, color=grey)
    handles = [Line2D([], [], color=teal, lw=2.2, label="Cushing WTI"),
               Line2D([], [], color=ink, lw=1.7, ls="--", label="Europe Brent"),
               Line2D([], [], color=red, lw=1.5, marker="o", markersize=5, label="Largest WTI rally from a low")]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(.023, .836),
               frameon=False, ncol=3, fontsize=10, columnspacing=2.5)
    for ax, row in zip(axes, selected.itertuples(), strict=True):
        date = row.position_date
        ax.set_title(f"{date:%d %b %Y}   ·   {pos.net.at[date]:,} contracts".replace("-", "−"),
                     loc="left", fontsize=11, weight="bold", pad=10, color=ink)
        ax.axhline(0, color=grey, lw=.9)
        ax.grid(axis="y", color="#E2E9ED", lw=.7)
        ax.set_axisbelow(True)
        for asset, color, style in [("Brent", ink, "--"), ("WTI", teal, "-")]:
            px = series["spot", asset].loc[date:row.end_date]
            ret = (px / px.iloc[0] - 1) * 100
            ax.plot((ret.index - date).days / 7, ret, color=color,
                    lw=2.1 if asset == "WTI" else 1.5, ls=style)
        x = [(day - date).days / 7 for day in (row.low_date, row.high_date)]
        y = [ret.at[day] for day in (row.low_date, row.high_date)]
        ax.plot(x, y, marker="o", ms=5.5, color=red, lw=1.7, zorder=4)
        ax.annotate(f"+{row.rally_pct:.1f}%", xy=(x[1], y[1]),
                    xytext=(12 if x[1] > 5 else 14, 44 if x[1] > 5 else 14),
                    textcoords="offset points", color=red, fontsize=10.5, weight="bold",
                    ha="center" if x[1] > 5 else "left", va="center",
                    arrowprops={"arrowstyle": "-", "color": red, "lw": .95},
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": .8})
        ax.set_xlim(-.1, 8.1)
        ax.set_xticks([0, 2, 4, 6, 8], ["Start", "2w", "4w", "6w", "8w"])
        ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
        ax.tick_params(labelsize=9)
        ax.margins(y=.08)
    fig.text(.03, .073, "WTI and Brent spot assessments from EIA. Scales differ. "
             "Rallies use the earlier low as the denominator.", color=grey, size=9)
    fig.text(.03, .031, "CFTC futures only. The 2008 position was reconstructed in 2009. "
             "The 7 Oct 2025 report appeared on 21 Nov.", color=grey, size=9)
    fig.savefig(ROOT / "charts/t6_crude.png", facecolor="white")
    plt.close(fig)


def main():
    for folder in ["charts", "tables"]:
        (ROOT / folder).mkdir(parents=True, exist_ok=True)
    pos = positions()
    series = {("spot", "WTI"): spot("RWTC"), ("spot", "Brent"): spot("RBRTE"),
              ("nearby", "WTI"): daily("CL=F").round(2), ("nearby", "Brent"): daily("BZ=F").round(2)}
    flags = episodes(pos.net)
    events = ledger(pos, flags, series)
    events["marks"] = events.marks.astype("Int64")
    events.to_csv(ROOT / "tables/t6_crude.csv", index=False, float_format="%.6f")
    completed = events[(events.basis == "spot") & (events.position_date < LAST_REPORT)]
    assert completed.status.eq("complete").all()
    print("Total reports", len(pos), "Net negative", pos.net.lt(0).sum())
    print(pos.tail(2).to_string(), "\nWeekly change", pos.diff().iloc[-1].to_dict())
    print("52-report range", pos.tail(52).agg(["min", "max"]).to_string())
    print("156-report low", pos.net.tail(156).min(), pos.net.tail(156).idxmin())
    for key, px in series.items():
        if px.index[-1] == LAST_REPORT:
            print(key, "last observation", px.index[-1], px.iloc[-1])
            continue
        print(key, LAST_REPORT, px.at[LAST_REPORT], px.index[-1], px.iloc[-1],
              "change %", 100 * (px.iloc[-1] / px.at[LAST_REPORT] - 1))
    for flag in FLAGS:
        part = completed[completed[flag]]
        print(flag, part.groupby(["asset", "weeks"])[["return_pct", "best_from_start_pct", "rally_pct"]]
              .agg(["size", "median", "max"]).round(2).to_string())
    print(completed[completed.short_low_52].to_string(index=False))
    draw(pos, completed, series)


if __name__ == "__main__":
    main()
