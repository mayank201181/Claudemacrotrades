"""D01 §4. Run python research/d01/code/t4_cftc.py to rebuild the chart and event list.

The clock starts at the CFTC observation date, usually Tuesday, before publication.
The FX panel uses a single noon New York spot fixing throughout. DXY is separate.
"""
from pathlib import Path
import os
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
from lxml import html
from matplotlib.ticker import PercentFormatter

from prices import daily

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("D01_WORK", "/tmp/d01")) / "t4"
START = pd.Timestamp("2006-01-01")
REPORT = pd.Timestamp("2026-12-08")  # Published 11 Dec
LAST_FIXING = pd.Timestamp("2026-12-11")  # Fed H.10 dated 14 Dec
ARCHIVE = "https://www.cftc.gov/files/dea/history/"
FED = "https://www.federalreserve.gov/releases/h10/hist/"
CODES = {"AUD": "232741", "CAD": "090741", "CHF": "092741", "EUR": "099741",
         "GBP": "096742", "JPY": "097741", "NZD": "112741", "DXY": "098662"}
PAGES = {"AUD": "al", "CAD": "ca", "CHF": "sz", "EUR": "eu",
         "GBP": "uk", "JPY": "ja", "NZD": "nz"}


def cached(name, url):
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / name
    if not p.exists():
        r = requests.get(url, timeout=60, allow_redirects=False)
        if r.status_code != 200:
            raise RuntimeError(f"{url} returned {r.status_code}")
        p.write_bytes(r.content)
    return p


def legacy():
    """CFTC annual Legacy futures-only files. Look for Nordic listings across all rows."""
    fields = ["Market and Exchange Names", "As of Date in Form YYYY-MM-DD",
              "CFTC Contract Market Code", "Open Interest (All)", "Noncommercial Positions-Long (All)",
              "Noncommercial Positions-Short (All)", "Change in Noncommercial-Long (All)",
              "Change in Noncommercial-Short (All)"]
    frames = []
    for year in range(2002, REPORT.year + 1):
        name = f"deacot{year}.zip"
        raw = pd.read_csv(cached(name, ARCHIVE + name), usecols=fields,
                          encoding="latin1", dtype=str)[fields]
        raw.columns = ["name", "date", "code", "oi", "long", "short", "dlong", "dshort"]
        raw["date"] = pd.to_datetime(raw.date)
        raw = raw[raw.date <= REPORT].copy()
        if raw.name.str.contains(r"SWED|NORWE|KRON|\bSEK\b|\bNOK\b", flags=re.I).any():
            raise ValueError("Review Nordic market coverage")
        raw["asset"] = raw.code.str.strip().map({v: k for k, v in CODES.items()})
        frames.append(raw.dropna(subset=["asset"]))
    df = pd.concat(frames, ignore_index=True).sort_values(["asset", "date"])
    if df.duplicated(["asset", "date"]).any() or set(df.asset) != set(CODES):
        raise ValueError("Duplicate or missing series")
    for col in ["oi", "long", "short", "dlong", "dshort"]:
        df[col] = pd.to_numeric(df[col].str.strip().replace(".", np.nan))
    return df


def spot(asset):
    """Convert to USD per foreign currency. H.10 ND days are missing."""
    if asset == "DXY":
        return daily("DX-Y.NYB")
    url = FED + f"dat00_{PAGES[asset]}.htm"
    doc = html.parse(str(cached(f"h10_{asset.lower()}.html", url)))
    rows = [(r[0].text.strip(), r[1].text.strip())
            for r in doc.xpath('//table[@class="pubtables"]/tr')]
    dates, values = zip(*rows)
    s = pd.Series(pd.to_numeric(values, errors="coerce"),
                  index=pd.to_datetime(dates, format="%d-%b-%y")).dropna().loc[:LAST_FIXING]
    if not s.index.is_unique or s.index.max() != LAST_FIXING or not s.gt(0).all():
        raise ValueError(f"Check H.10 dates or levels for {asset}")
    usd_first = asset in {"CAD", "CHF", "JPY"}
    unit = doc.xpath('//span[@class="tableunit"]')[0].text
    if ("per U.S. dollar" in unit) != usd_first:
        raise ValueError(f"Check H.10 quote convention for {asset}")
    return 1 / s if usd_first else s


def measure(asset, reports):
    s = spot(asset)
    d = reports.set_index("date").sort_index().copy()
    if d.index[-1] != REPORT:
        raise ValueError(f"Incomplete series for {asset}")
    d["prior_date"] = d.index.to_series().shift()
    weekly = (d.index - d.prior_date).dt.days.between(6, 8)
    d["net"] = d.long - d.short
    d["net_oi_pct"] = 100 * d.net / d.oi
    d["flow"] = d.net.diff().where(weekly)
    if not ((d.dlong - d.dshort)[weekly] == d.flow[weekly]).all():
        raise ValueError(f"Change fields do not reconcile for {asset}")
    # Prior reports only, with pre-2006 observations to initialize the reference range.
    ref = d.flow.shift().rolling(156, min_periods=52)
    d["p90"] = ref.quantile(0.90)
    d["ref_n"] = ref.count()
    marks = s.reindex(d.index)
    d["week_pct"] = 100 * marks.pct_change(fill_method=None).where(weekly)
    d["flag"] = (d.flow >= d.p90) & (d.flow > 0) & (d.week_pct < 0)
    for n, label in [(3, "d3"), (7, "w1"), (21, "w3")]:
        # No interpolation or use of a truncated observation for an unfinished horizon.
        target = d.index + pd.Timedelta(days=n)
        hit = s.index.to_series().reindex(target, method="bfill", tolerance=pd.Timedelta(days=3))
        d[label + "_date"] = hit.values
        d[label + "_pct"] = 100 * (s.reindex(hit).values / marks - 1)
    return d.loc[START:].reset_index()


def tff_aud():
    """Separate CFTC financial-futures classifications, never added to Legacy."""
    name = "fut_fin_txt_2026.zip"
    raw = pd.read_csv(cached(name, ARCHIVE + name), encoding="latin1",
                      dtype={"CFTC_Contract_Market_Code": str})
    a = raw[raw.CFTC_Contract_Market_Code.str.strip().eq(CODES["AUD"])].copy()
    a.index = pd.to_datetime(a["Report_Date_as_YYYY-MM-DD"])
    a = a.loc[[REPORT - pd.Timedelta(days=7), REPORT]]
    for g in ["Asset_Mgr", "Lev_Money"]:
        net = a[g + "_Positions_Long_All"] - a[g + "_Positions_Short_All"]
        print(g, "prior, current, change", *net, net.diff().iloc[-1])


def stats(frame):
    return [(s.size, s.median(), s.mean(), s.gt(0).sum())
            for s in (frame[col].dropna() for col in ["w1_pct", "w3_pct"])]


def draw(events):
    ink, teal, red, gray, line = "#142F49", "#007F79", "#C24B3C", "#627587", "#E2E9ED"
    plt.rcParams.update({"text.color": ink, "xtick.color": gray, "ytick.color": ink,
                         "axes.spines.top": False, "axes.spines.bottom": False,
                         "axes.spines.left": False, "axes.spines.right": False,
                         "xtick.major.size": 0, "ytick.major.size": 0})
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.8, 5.6), dpi=165)
    fig.subplots_adjust(left=.145, right=.975, bottom=.185, top=.69, wspace=.31)
    aud = events[events.asset == "AUD"].sort_values("date")
    last = aud.iloc[-1]
    fig.text(.03, .93, f"AUD stayed net short by {abs(last.net):,} contracts ({abs(last.net_oi_pct):.1f}% of OI)", fontsize=17, weight="bold")
    fig.text(.03, .873, f"1–8 Dec 2026     Δ net {last.flow:+,.0f}     •     "
             f"Δ gross longs {last.dlong:+,.0f}     •     Δ gross shorts {last.dshort:+,.0f}     •     "
             f"AUD/USD {last.week_pct:+.2f}%", color=gray, fontsize=11)
    fig.text(.03, .79, "Median moves after the net increase", weight="bold", fontsize=12)
    fig.text(.03, .739, "USD per currency    ·    n by horizon", color=gray, fontsize=9)
    a.axvline(0, color=gray, lw=1)
    a.set_xlim(-.85, .85)
    a.set_xticks([-.8, -.4, 0, .4, .8])
    a.xaxis.set_major_formatter(PercentFormatter(100, decimals=1))
    a.grid(axis="x", color=line, lw=.7)
    a.set_axisbelow(True)
    groups = [("All", events)] + [(key, events[events.asset == key]) for key in PAGES]
    labels = []
    for i, (key, frame) in enumerate(groups):
        (n1, m1, *_), (n3, m3, *_) = stats(frame)
        labels.append(f"{key}   {n1}/{n3}")
        a.plot([m1, m3], [i, i], color="#B4C5CE", lw=1.7, zorder=2)
        a.scatter(m1, i, s=49, color=teal, label="1w" if not i else None, zorder=3)
        a.scatter(m3, i, s=43, marker="D", color=ink, label="3w" if not i else None, zorder=3)
    a.set_ylim(len(labels)-.48, -.52)
    a.set_yticks(range(len(labels)), labels, fontsize=9.5)
    a.axhspan(.51, 1.49, facecolor="#E8F5F3", zorder=-1)
    a.get_yticklabels()[1].set_weight("bold")
    a.legend(loc="lower right", bbox_to_anchor=(1.02, 1.065), ncol=2, frameon=False,
             fontsize=9, borderpad=0, handletextpad=.2, columnspacing=.8)

    similar = aud[(aud.dlong < 0) & aud.w3_pct.notna()]
    fig.text(.575, .79, "When AUD gross longs also fell", weight="bold", fontsize=12)
    fig.text(.575, .739, f"Each dot is one of {len(similar)} prior cases. Bars mark medians.",
             color=gray, fontsize=9)
    b.axhline(0, color=gray, lw=1)
    b.set_axisbelow(True)
    b.grid(axis="y", color=line, lw=.7)
    b.set_ylim(-2.8, 4.05)
    b.set_xlim(-.55, 2.45)
    b.set_yticks([-2, -1, 0, 1, 2, 3, 4])
    b.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    for i, col in enumerate(["d3_pct", "w1_pct", "w3_pct"]):
        x = i + np.linspace(-.19, .19, len(similar))
        values = similar[col].dropna()
        b.scatter(x, values, s=34, color=teal, edgecolor="white", lw=.7, zorder=3)
        b.hlines(values.median(), i-.26, i+.26, color=ink, lw=2.5, zorder=4)
    b.set_xticks([0, 1, 2], ["+3 days", "+1 week", "+3 weeks"])
    b.scatter(0, last.d3_pct, color=red, marker="D", s=60, zorder=5)
    b.annotate(f"11 Dec\n{last.d3_pct:+.2f}%", xy=(0, last.d3_pct), xytext=(.45, -2.1),
               arrowprops={"arrowstyle": "-", "color": red, "lw": 1.2}, ha="center",
               color=red, weight="bold", fontsize=9, bbox={"facecolor": "white", "edgecolor": "none", "pad": .2})
    fig.text(.03, .073, "CFTC Legacy non-commercial futures and Fed H.10 noon New York   |   "
             "Jan 2006–8 Dec 2026   |   Returns start on the position date, before release.",
             color=gray, fontsize=8.8)
    fig.text(.03, .032, "Seven CME currencies. Weekly net change at or above its prior 90th "
             "percentile with falling spot. Windows can overlap.", color=gray, fontsize=8.8)
    fig.savefig(ROOT / "charts/t4_cftc.png", facecolor="white")
    plt.close(fig)


def main():
    for folder in ["charts", "tables"]:
        (ROOT / folder).mkdir(exist_ok=True)
    panel = pd.concat([measure(c, r) for c, r in legacy().groupby("asset")], ignore_index=True)
    events = panel[panel.flag].copy()
    columns = ["asset", "prior_date", "date", "net", "flow", "dlong", "dshort", "ref_n",
               "p90", "week_pct", "d3_date", "d3_pct", "w1_date", "w1_pct", "w3_date", "w3_pct",
               "net_oi_pct"]
    for col in ["flow", "dlong", "dshort", "ref_n"]:
        events[col] = events[col].astype(int)
    events[columns].sort_values(["date", "asset"]).to_csv(
        ROOT / "tables/t4_cftc.csv", index=False, float_format="%.6f")
    fx = panel[panel.asset != "DXY"].dropna(subset=["flow", "p90", "week_pct"])
    flagged = fx[fx.flag]
    aud = panel[panel.asset == "AUD"]
    print("AUD weekly changes, largest", aud.flow.count(), aud.flow.max())
    for col in ["net", "net_oi_pct", "oi"]:
        print("AUD", col, "latest, observations, percentile", aud[col].iloc[-1],
              aud[col].count(), 100 * aud[col].rank(pct=True).iloc[-1])
    print("Eligible pairs, events, event dates", len(fx), len(flagged), flagged.date.nunique())
    print(panel[panel.date == REPORT][columns[:12]].to_string(index=False))
    print("1w / 3w: n, median %, mean %, higher")
    for name, group in [("FX", flagged), ("Fewer longs", flagged[flagged.dlong < 0]),
                        ("AUD fewer longs", flagged[(flagged.dlong < 0) & (flagged.asset == "AUD")]),
                        ("Other AUD down", fx[(fx.asset == "AUD") & ~fx.flag & (fx.week_pct < 0)]),
                        *events.groupby("asset")]:
        print(name, stats(group))
    tff_aud()
    draw(flagged)


if __name__ == "__main__":
    main()
