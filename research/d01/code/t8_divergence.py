"""TAIEX less KOSPI. Common weekday closes through Monday 14 December 2026.

Run with t3_korea.py alongside this file. Derived results only are written to
the repository. Inputs stay in the external D01 cache.
"""
import json
import os
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

from t3_korea import krx

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("D01_WORK", "/tmp/d01")) / "t8"
CUT = pd.Timestamp("2026-12-14")
INDEX = ("https://raw.githubusercontent.com/AsiaDecoded/Asia-vitals/"
         "5992b55b936dbd585298b914b66c0e1fdfb739f7/data/asia/eq/asia_eq_daily.csv")
TWSE = "https://www.twse.com.tw/rwd/en/afterTrading/FMTQIK?date={}01&response=json"
# The archive repeats the previous price on these XTAI closures.
# Checked against exchange_calendars 4.13.4. Keep other flat days.
CLOSED = pd.to_datetime([
    "2013-08-21", "2014-07-23", "2015-07-10", "2016-07-08", "2016-09-27",
    "2016-09-28", "2017-05-01", "2019-08-09", "2019-09-30",
])


def fetch(name, url):
    CACHE.mkdir(exist_ok=True, parents=True)
    path = CACHE / name
    if not path.exists():
        response = requests.get(url, timeout=45, allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError(f"Unavailable {url} ({response.status_code})")
        path.write_bytes(response.content)
    return path


def twse(month):
    data = json.loads(fetch(f"tw{month}.json", TWSE.format(month)).read_bytes())
    assert data["stat"] == "OK" and data["date"][:6] == month
    rows = pd.DataFrame(data["data"], columns=data["fields"])
    close = rows.TAIEX.str.replace(",", "", regex=False).astype(float)
    return pd.Series(close.values, index=pd.to_datetime(rows.Date)).loc[:CUT]


def prices():
    raw = pd.read_csv(fetch("vitals_eq.csv", INDEX), parse_dates=["date"])
    assert set(raw.loc[raw.economy.isin(["TW", "KR"]), "ticker"]) == {"cnbc:.TWII", "cnbc:.KS11"}
    tw = raw.loc[raw.economy == "TW"].set_index("date").close.sort_index()
    kr = raw.loc[raw.economy == "KR"].set_index("date").close.sort_index()
    assert tw.index.is_unique and kr.index.is_unique
    assert (tw.loc[CLOSED] == tw.shift().loc[CLOSED]).all()
    tw = tw.drop(CLOSED)
    # TWSE corrects a repeated 19 March 1990 print. November and December
    # 2026 also check the full current window and supply the last two days.
    official = pd.concat([twse(m) for m in ("199003", "202611", "202612")])
    recent = official.loc["2026":]
    assert (tw.reindex(recent.index[:-2]) == recent.iloc[:-2]).all()
    tw = official.combine_first(tw)
    # Use exchange sessions from 2008. The CNBC mirror has four repeated
    # Korean holiday closes and misses one day over this overlap.
    korea = krx().kospi
    overlap = (korea - kr).dropna()
    assert len(overlap) == 4670 and overlap.abs().max() == 0
    kr = pd.concat([kr.loc[:"2007"], korea], verify_integrity=True)
    px = pd.DataFrame({"taiex": tw, "kospi": kr}).dropna().sort_index().loc["1990":CUT]
    px = px.loc[px.index.dayofweek < 5]
    assert px.index.is_unique and px.index[-1] == CUT and px.gt(0).all().all()
    return px


def gap(px):
    """Close-to-close percentage-point difference. No alignment by forward fill."""
    move = 100 * (px / px.shift(20) - 1)
    return move.taiex - move.kospi


def scan(px):
    dates = px.index.to_series()
    data = pd.DataFrame(index=px.index)
    data["start"] = dates.shift(20)
    for asset in px:
        data[asset + "_20d_pct"] = 100 * (px[asset] / px[asset].shift(20) - 1)
    data["gap_pp"] = spread = gap(px)
    # A fixed 10pp threshold, rounded to the scale of the observed 10.38pp
    # deficit, applied symmetrically. The first window has no prior reading.
    data["crossing"] = np.select(
        [(spread <= -10) & (spread.shift() > -10), (spread >= 10) & (spread.shift() < 10)],
        ["lag", "lead"], default="")
    for w in (2, 4):
        future = 100 * (px.shift(-5*w) / px - 1)
        data[f"end_{w}w"] = dates.shift(-5*w)
        for asset in px:
            data[f"{asset}_{w}w_pct"] = future[asset]
        data[f"paired_{w}w_pp"] = future.taiex - future.kospi
    # Illustrate only the changing base. No scenarios enter the event history.
    flat = (px.iloc[-1] / px.iloc[-21:-15] - 1) * 100
    roll = flat.taiex - flat.kospi
    assert roll.index[3] == pd.Timestamp("2026-11-19") and roll.iloc[0] == spread.iloc[-1]
    return data.dropna(subset=["gap_pp"]).rename_axis("date"), roll


def describe(panel):
    print("Latest window", panel.iloc[-1, :4].to_dict())
    for start in ("1990", "2000"):
        sample = panel.loc[start:]
        s = sample.gap_pp
        print("Gap, n at or below, total, percentile", start, s.iloc[-1], s.le(s.iloc[-1]).sum(),
              len(s), s.rank(pct=True).iloc[-1] * 100)
        for name in ("lag", "lead", "all"):
            choose = sample.crossing.eq(name) if name != "all" else s.notna()
            for w in (2, 4):
                cols = [f"taiex_{w}w_pct", f"kospi_{w}w_pct", f"paired_{w}w_pp"]
                f = sample.loc[choose, cols].dropna()
                overlap = (np.diff(sample.index.get_indexer(f.index)) < 5*w).sum()
                print(name, w, "weeks, n, TW ahead, overlapping", len(f), f.iloc[:, 2].gt(0).sum(),
                      overlap, "medians", f.median().round(4).tolist(),
                      "spread quartiles", f.iloc[:, 2].quantile([.25, .75]).round(4).tolist())


def chart(panel, roll):
    ink, teal, red, grey, line = "#142F49", "#007F79", "#C24B3C", "#627587", "#DEE6EB"
    plt.rcParams.update({"text.color": ink, "xtick.color": grey, "ytick.color": grey,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.spines.bottom": False, "axes.spines.left": False,
                         "xtick.major.size": 0, "ytick.major.size": 0})
    fig = plt.figure(figsize=(11.1, 5.05), facecolor="white")
    fig.text(.02, .920, f"TAIEX trailed KOSPI by {abs(roll.iloc[0]):.2f} pp in 20 sessions",
             size=17, weight="bold")
    fig.text(.02, .855, "With both indices flat for three more sessions, the starting date moves "
             f"from 16 to 19 Nov and the deficit falls to {abs(roll.iloc[3]):.2f} pp.", size=10, color=grey)
    fig.text(.02, .761, "Rolling return gap, pp", size=12, weight="bold")
    fig.text(.02, .706, "Dashed line holds both 14 Dec closes fixed.", size=9.5, color=grey)
    fig.text(.525, .761, "After TAIEX first lagged by at least 10 pp", size=12, weight="bold")
    fig.text(.525, .706, "Future TAIEX less KOSPI, pp    ·    Median and middle 50%", size=9.5, color=grey)
    a = fig.add_axes([.065, .192, .404, .45])
    a.axvspan(0, 5.2, fc="#F9F0EC")
    a.set_axisbelow(True)
    a.grid(axis="y", color=line, lw=.8)
    a.axhline(0, color=grey, lw=.8)
    a.set(ylim=(-15.8, 7), xlim=(-20, 5.5), yticks=[-15, -10, -5, 0, 5])
    a.set_xticks([-20, -15, -10, -5, 0, 3, 5], ["16 Nov", "23", "30", "7 Dec", "14", "+3", "+5"])
    a.tick_params(labelsize=9)
    a.plot(np.arange(-20, 1), panel.gap_pp.iloc[-21:], lw=2.2, c=ink)
    a.plot(np.arange(6), roll, c=red, lw=2, ls=(0, (3, 1.5)))
    for i, colour, offset in [(0, ink, (-7, -19)), (3, red, (-6, 34))]:
        a.scatter(i, roll.iloc[i], color=colour, ec="white", lw=.9, s=50, zorder=5)
        a.annotate(f"{roll.iloc[i]:.2f}".replace("-", "−"), (i, roll.iloc[i]),
                   xytext=offset, textcoords="offset points", ha="center",
                   color=colour, size=10, weight="bold")
    b = fig.add_axes([.675, .192, .235, .45])
    b.set(xlim=(-7, 7), ylim=(-.6, 3.6), xticks=[-6, -3, 0, 3, 6])
    b.set_axisbelow(True)
    b.grid(axis="x", color=line, lw=.8)
    b.axvline(0, color=grey, lw=1)
    b.axhline(1.5, color=line, lw=.8)
    lag = panel.loc[panel.crossing.eq("lag")]
    rows = [(3, "1990", 2), (2, "2000", 2), (1, "1990", 4), (0, "2000", 4)]
    for y, start, w in rows:
        s = lag.loc[start:, f"paired_{w}w_pp"].dropna()
        lo, med, hi = s.quantile([.25, .5, .75])
        c = ink if start == "1990" else teal
        b.plot([lo, hi], [y, y], lw=9, color=c, alpha=.26, solid_capstyle="round")
        b.scatter(med, y, marker="D", s=66, color=c, ec="white", zorder=4)
        b.text(-.045, y, f"{w}w   {start}–   n={len(s)}", size=9.3, color=c,
               transform=b.get_yaxis_transform(), va="center", ha="right")
        b.text(1.05, y, f"{med:+.2f}".replace("-", "−"), color=c, weight="bold",
               size=10, transform=b.get_yaxis_transform(), va="center")
    b.set_yticks([])
    b.tick_params(labelsize=9)
    fig.text(.02, .060, "Local price indices   ·   Shared weekdays, Jan 1990–14 Dec 2026   ·   "
             "Windows can overlap   ·   TWSE, KRX, Daum and CNBC via Asia Decoded", color=grey, size=8.7)
    fig.savefig(ROOT / "charts/t8_divergence.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    for folder in ("charts", "tables"):
        (ROOT / folder).mkdir(exist_ok=True)
    quotes = prices()
    data, scenario = scan(quotes)
    print("Local closes", quotes.iloc[[-21, -18, -1]])
    print("Fixed marks, changing base", scenario)
    describe(data)
    data.loc[data.crossing.ne("")].to_csv(ROOT / "tables/t8_divergence.csv", float_format="%.6f")
    chart(data, scenario)
