"""D01 • USDJPY, as observed 15 December 2026 SGT. Run with Python 3.12.

Public sources only. Cache responses outside the repository in $D01_WORK/t1.
Historical tables use Fed H.10 fixes. An independent ECB panel gives the
latest full-day reference without splicing a different fixing into history.
"""
import csv
import json
import os
import re
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("D01_WORK", "/tmp/d01")) / "t1"
CUT = pd.Timestamp("2026-12-14")
H10_CUT = pd.Timestamp("2026-12-11")
MOF = "https://www.mof.go.jp/english/policy/"
FXI = MOF + "international_policy/reference/feio/"
JGB = MOF + "jgbs/reference/interest_rate/"
FED = "https://www.federalreserve.gov/releases/h10/hist/"
UST = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/"
YEARS = ("1990-2023", "2024", "2025", "2026")
URLS = {
    "dat89_ja.htm": FED + "dat89_ja.htm",
    "dat96_ja.htm": FED + "dat96_ja.htm",
    "fx.html": FED + "dat00_ja.htm",
    "h10-index.html": FED,
    "ecbcheck.csv": ("https://data-api.ecb.europa.eu/service/data/EXR/D.USD+JPY.EUR.SP00.A"
                    "?format=csvdata&startPeriod=2000-08-01&endPeriod=2026-12-14"),
    "intr.csv": FXI + "foreign_exchange_intervention_operations.csv",
    "mo-oct.html": FXI + "monthly/20261030e.html",
    "month.html": FXI + "monthly/20261130e.html",
    "qa.html": JGB + "qa.htm",
    "jhist.csv": JGB + "historical/jgbcme_all.csv",
    "jcurrent.csv": JGB + "jgbcme.csv",
    "boj.csv": "https://stats.bis.org/api/v1/data/WS_CBPOL/D.JP?format=csv",
    "QFtoday.json": ("https://raw.githubusercontent.com/QuarkFX/forex-economic-calendar/"
                     "f78160bc8e8d25888dbe542bd02d068f16a1eb7c/output/myfxbook_thisweek.json"),
    "deacot2026.zip": "https://www.cftc.gov/files/dea/history/deacot2026.zip",
    **{f"ty{y}.csv": UST + f"par-yield-curve-rates-{y}.csv" for y in YEARS},
}


def fetch(key):
    path = WORK / key
    if not path.exists():
        WORK.mkdir(exist_ok=True, parents=True)
        response = requests.get(URLS[key], timeout=120, allow_redirects=False)
        response.raise_for_status()
        if response.status_code != 200:
            raise ValueError(f"No file for {key}")
        path.write_bytes(response.content)
    return path


def spot():
    values = {}
    for key in ["dat89_ja.htm", "dat96_ja.htm", "fx.html"]:
        text = re.sub(r"</?ABBR.*?>", "", fetch(key).read_text(), flags=re.I).replace("&nbsp;", " ")
        cells = re.findall(r"<th[^>]*>\s*(\d+-[a-zA-Z]{3}-\d+)\s*</th>\s*<td[^>]*>\s*([\d.]+)\s*</td>", text)
        for day, value in cells:
            dt = pd.Timestamp(datetime.strptime(day, "%d-%b-%y"))
            if dt in values:
                raise ValueError(f"Duplicate H.10 date {dt}")
            values[dt] = float(value)
    fed = pd.Series(values).sort_index().loc["1989-01-01":H10_CUT]
    ecb = pd.read_csv(fetch("ecbcheck.csv"), parse_dates=["TIME_PERIOD"])
    eur = ecb.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE")
    cross = (eur.JPY / eur.USD).dropna().sort_index().loc[:CUT]
    assert fed.index.max() == H10_CUT and cross.index.max() == CUT and len(cross) >= 200
    assert fed.index.to_series().diff().max().days <= 6 and len(fed.loc["1989"]) >= 200
    return fed, cross


def yields():
    us = []
    for year in YEARS:
        data = pd.read_csv(fetch(f"ty{year}.csv"))
        data.columns = data.columns.str.lower()
        data.index = pd.to_datetime(data.date, format="%m/%d/%Y")
        us.append(data["2 yr"].dropna())
    ust = pd.concat(us, verify_integrity=True).sort_index().loc[:CUT]
    jp = {}
    for file in ["jhist.csv", "jcurrent.csv"]:
        lines = fetch(file).read_text(encoding="cp932").splitlines()[1:]
        for row in csv.DictReader(lines):
            if re.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}", row["Date"]) and row["2Y"] not in ("", "-"):
                jp[pd.Timestamp(row["Date"])] = float(row["2Y"])
    jgb = pd.Series(jp).sort_index().loc[:CUT]
    assert ust.index.max() == CUT and jgb.index.max() == CUT
    return ust, jgb


def operations():
    """The MoF file spans quarters and leaves repeated years/months blank."""
    out = []
    for row in list(csv.reader(fetch("intr.csv").read_text(encoding="cp932").splitlines()))[15:]:
        if not row[8] or not row[5].strip().isdigit():
            continue
        if row[3]:
            year = row[3]
        if row[4]:
            month = row[4]
        date = pd.Timestamp(datetime.strptime(f"{year}-{month}-{row[5]}", "%Y-%b-%d"))
        if "Japanese yen" in row[8]:
            side = "buy" if "yen (bought)" in row[8] else "sell"
            out.append((date, side))
    ops = pd.DataFrame(out, columns=["date", "JPY"]).set_index("date").loc[:"2026-09-30"]
    assert ops.index.is_monotonic_increasing and len(ops) == 383
    for key in ["mo-oct.html", "month.html"]:
        assert re.search(r"&yen;\s*0\s*</p>", fetch(key).read_text())
    return ops


def hikes():
    """BIS rate steps are effective dates. Its BoJ release URLs give announcement dates."""
    data = pd.read_csv(fetch("boj.csv"), parse_dates=["TIME_PERIOD"],
                       usecols=["TIME_PERIOD", "OBS_VALUE", "SUPP_INFO_BREAKS"])
    data = data.set_index("TIME_PERIOD").sort_index().loc[:"2026-12-10"]
    refs = re.findall(r"/(?:mpr|k)(\d{6})", data.SUPP_INFO_BREAKS.iloc[-1])
    dates = [pd.Timestamp(datetime.strptime(s, "%y%m%d")) for s in refs]
    rate = data.OBS_VALUE
    # BIS has no numeric rate in the ZIRP gap. Aug 2000 resumes at 0.25%.
    moves = rate[(rate.diff() > 0) | (rate.index == "2000-08-11")].loc["2000":]
    result = []
    for eff, value in moves.items():
        [day] = [d for d in dates if 0 <= (eff - d).days <= 7]
        result.append((day, eff, value))
    return pd.DataFrame(result, columns=["day", "effective", "rate"]).set_index("day")


def context():
    cot = pd.read_csv(fetch("deacot2026.zip"), encoding="latin1", dtype=str,
                      usecols=["As of Date in Form YYYY-MM-DD", "CFTC Contract Market Code",
                               "Noncommercial Positions-Long (All)", "Noncommercial Positions-Short (All)"])
    cot.columns = ["date", "code", "long", "short"]
    jpy = cot.loc[cot.code.str.strip() == "097741"].set_index("date").sort_index().loc["2026-11-24":"2026-12-08"]
    net = jpy.long.astype(int) - jpy.short.astype(int)
    calendar = json.loads(fetch("QFtoday.json").read_text())
    [event] = [e for e in calendar["events"] if e["title"] == "BoJ Interest Rate Decision"]
    assert not event["actual"] and event["date"] > calendar["updated_at"][:10]
    return net, event, calendar["updated_at"]


def state(px, us, jp):
    df = pd.DataFrame({"px": px, "ma": px.rolling(200).mean()})
    df["stretch"] = 100 * (px / df.ma - 1)
    df["speed"] = 100 * px.pct_change(20, fill_method=None)
    df["rv"] = np.log(px).diff().rolling(20).std() * np.sqrt(252) * 100
    for name, series in [("ust", us), ("jgb", jp)]:
        df[name] = series.reindex(px.index, method="ffill", tolerance=pd.Timedelta(days=5))
    df["spread"] = 100 * (df.ust - df.jgb)
    for w in [1, 4, 8]:
        df[f"w{w}"] = 100 * (px.shift(-w*5) / px - 1)
    return df


def episodes(hist):
    high = hist.stretch >= 8
    starts = hist.loc[high & ~high.shift(1, fill_value=False)].loc["1990":]
    ends = hist.loc[high & ~high.shift(-1, fill_value=False)].loc["1990":]
    assert len(starts) == len(ends) and starts.notna().all().all()
    assert sum(len(hist.loc[s:e]) for s, e in zip(starts.index, ends.index)) == high.loc["1990":].sum()
    return starts, ends


def intervention(ops, start, end):
    if start < pd.Timestamp("1991-04-01") or end > pd.Timestamp("2026-11-26"):
        return "Unknown"
    dates = ops.loc[start:end, "JPY"]
    return ", ".join(f"{side} {dt:%Y-%m-%d}" for dt, side in dates.items()) or "None"


def post_hike(hist, decisions, ust, ecb):
    paths, details = [], []
    for day, row in decisions.iterrows():
        p = hist.px.loc[day:].iloc[:21]
        start, end = p.index[0], p.index[-1]
        assert start == day and len(p) == 21
        ret = 100 * (p / p.iloc[0] - 1)
        paths.append(ret.to_numpy())
        details.append((row.effective, row.rate, end, p.iloc[0], p.iloc[-1],
                        100 * (ust[end] - ust[start]), hist.spread[end] - hist.spread[start],
                        100 * (ecb[end] / ecb[start] - 1)))
    base = pd.DataFrame(details, columns=["effective", "rate", "end", "spot", "final", "us", "gap", "ecb"],
                        index=decisions.index)
    return base.join(pd.DataFrame(paths, index=decisions.index))


def pre_purchase(hist, ops):
    buy = ops.loc[ops.JPY == "buy"].loc["2022":]
    start = buy.index.to_series().diff().gt(pd.Timedelta(14, "D"))
    start.iloc[0] = True
    dates = buy.index[start]
    before = hist.iloc[hist.index.searchsorted(dates) - 1].copy()
    before["fix"] = before.index
    before.index = dates
    return before


def chart(now, pre, starts, post):
    ink, teal, red, grey = "#142F49", "#007F79", "#C24B3C", "#627587"
    plt.rcParams.update({"font.size": 10, "text.color": ink, "axes.labelcolor": grey,
                         "xtick.color": grey, "ytick.color": ink, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.spines.left": False,
                         "axes.spines.bottom": False, "xtick.major.size": 0, "ytick.major.size": 0})
    fig = plt.figure(figsize=(11.4, 5.3), facecolor="white")
    fig.text(.025, .94, "USDJPY   /   Yen buying in 2026 began near a 4% stretch", fontsize=16,
             fontweight="bold")
    fig.text(.025, .878, "Distance above 200-day mean", fontsize=11.5, fontweight="bold")
    fig.text(.025, .83, "ECB fix before each MoF yen-buying burst since 2022", color=grey, fontsize=9)
    fig.text(.462, .878, f"USDJPY after the last {len(post)} BoJ hikes", fontsize=11.5, fontweight="bold")
    fig.text(.462, .83, "Cumulative move from decision-day fixing, compared with US 2y change", color=grey, fontsize=9)
    ax = fig.add_axes([.120, .202, .294, .558])
    labels = [d.strftime("%d %b %y") for d in pre.index] + ["14 Dec 26", "Run median"]
    x = [*pre.stretch, now.stretch, starts.stretch.median()]
    y = [*range(len(pre)), len(pre)+.25, len(pre)+1.6]
    cols = [grey] * len(pre) + [teal, ink]
    ax.set(xlim=(0, 19.4), ylim=(y[-1]+.58, -.66), yticks=y, yticklabels=labels, xticks=range(0, 17, 4))
    ax.set_xticklabels([f"{t}%" for t in range(0, 17, 4)])
    ax.axvspan(8, 19.4, color="#F1F5F8")
    ax.axvline(8, ls=(0, (3, 3)), lw=1, color=ink, alpha=.2)
    ax.axhline(y[-1]-.66, color="#BCC9D5", lw=.85)
    ax.hlines(y, 0, x, color=cols, alpha=.7, linewidth=2.6)
    ax.scatter(x, y, c=cols, s=52, zorder=3)
    for tick, val, row, c in zip(ax.get_yticklabels(), x, y, cols):
        ax.text(val+.58, row, f"{val:.1f}%", color=c, va="center", fontsize=9.2, fontweight="bold")
        tick.set_color(c)
        if c != grey:
            tick.set_fontweight("bold")
    ax.tick_params(axis="x", pad=8)
    ax.tick_params(axis="y", pad=8, labelsize=9)
    heat = fig.add_axes([.557, .202, .264, .558])
    cmap = LinearSegmentedColormap.from_list("yen", [red, "#F4C5BD", "#F4F6F8", "#87CDC6", teal])
    heat.imshow(post.loc[:, 1:20].values, aspect="auto", vmin=-4, vmax=4, interpolation="none", cmap=cmap)
    heat.set_yticks(np.arange(len(post)), post.index.strftime("%d %b %y"), fontsize=9)
    heat.set_xticks([0, 4, 9, 14, 19], ["D1", "5", "10", "15", "20"])
    heat.tick_params(axis="x", pad=8)
    heat.tick_params(axis="y", pad=6)
    for y0 in np.arange(.5, len(post), 1):
        heat.axhline(y0, lw=1.4, color="white")
    for x0 in [4.5, 9.5, 14.5]:
        heat.axvline(x0, color="white", lw=.7)
    for x0, text in [(1.18, "D20 FX"), (1.49, "US 2y")]:
        heat.text(x0, 1.033, text, transform=heat.transAxes, ha="center", fontsize=9, fontweight="bold")
    for i, (_, r) in enumerate(post.iterrows()):
        for xpos, value, label in [(1.18, r[20], f"{r[20]:+.2f}%"), (1.49, r.us, f"{r.us:+.0f}bp")]:
            heat.text(xpos, i, label, color=teal if value > 0 else red, transform=heat.get_yaxis_transform(),
                      ha="center", va="center", fontsize=9.5, fontweight="bold")
    fig.text(.025, .097, f"Run median uses {len(starts)} Fed H.10 crossings since 1990.", color=grey, fontsize=8.8)
    fig.text(.463, .096, "USDJPY", color=grey, fontsize=8.8)
    legend = fig.add_axes([.548, .094, .152, .018])
    legend.imshow(np.linspace(-4, 4, 100)[None, :], aspect="auto", cmap=cmap)
    legend.axis("off")
    fig.text(.546, .096, "−4%", ha="right", fontsize=8.2, color=red)
    fig.text(.702, .096, "+4%", fontsize=8.2, color=teal)
    fig.text(.742, .096, f"Signs matched · H.10 {(post[20] * post.us > 0).sum()}/{len(post)}, ECB {(post.ecb * post.us > 0).sum()}/{len(post)}", color=grey, fontsize=8.8)
    fig.text(.025, .039, "Fed H.10 noon NY for history  •  ECB references for 14 Dec and pre-purchase levels  •  Japan MoF  •  BIS  •  US Treasury", color=grey, fontsize=8.5)
    out = ROOT / "charts"
    out.mkdir(exist_ok=True)
    fig.savefig(out / "t1_yen.png", dpi=165)
    plt.close(fig)


def write_table(hist, now, ops, starts, ends, post, pre, pre_ecb):
    net, event, stamp = context()
    n = len(starts)
    paths = []
    for day, row in post.iterrows():
        marks = hist.px.loc[day:row.end]
        assert len(marks) == 21
        for i, (dt, level) in enumerate(marks.items()):
            paths.append((day, i, dt, level, row[i]))
    columns = ["decision", "fixes_after_decision", "h10_date", "usdjpy", "change_from_decision_pct"]
    (ROOT / "tables").mkdir(exist_ok=True)
    pd.DataFrame(paths, columns=columns).to_csv(
        ROOT / "tables/t1_boj_paths.csv", index=False, date_format="%Y-%m-%d", float_format="%.5f")
    lines = [
        "# USDJPY | All runs and BoJ decisions",
        "",
        "[Back to the daily scan](../stands_out.md)",
        "",
        "## Snapshot",
        "",
        "| Fixing or sample | Spot | SMA200 | Above mean | Last 20 | RV20 | US 2y | JP 2y | Gap bp |",
        "|:--|--:|--:|--:|--:|--:|--:|--:|--:|",
    ]
    for label, row in [("14 Dec 2026 ECB", now), ("11 Dec 2026 H.10", hist.iloc[-1]),
                       (f"Median at {n} crossings", starts.median())]:
        lines.append(f"| {label} | {row.px:.2f} | {row.ma:.2f} | {row.stretch:+.2f}% | {row.speed:+.2f}% | "
                     f"{row.rv:.2f}% | {row.ust:.3f}% | {row.jgb:.3f}% | {row.spread:+.2f} |")
    lines.extend([
        "",
        "The 14 December ECB EURJPY/EURUSD reference cross at 14:15 CET uses its own fixing history for the moving average, run and volatility. "
        "H.10 uses New York noon throughout. Its 11 December observation is stale by 3 days. Calendar and observation times differ. "
        "All yields are same-date observations or the last available one, so US and Tokyo marks are asynchronous. "
        "The 14 December JGB close was released on 15 December at 09:30 Tokyo.",
        "",
        f"Myfxbook via QuarkFX, captured {stamp}, lists {event['date']} consensus {event['consensus']} versus "
        f"{event['previous']} previously. This is a calendar forecast. CME yen non-commercial net contracts "
        "(legacy futures only) were " + ", ".join(f"{int(v):+,} on {d}" for d, v in net.items()) + ".",
        "",
        f"## All {len(post)} BoJ hikes since 2000",
        "",
        "Decision dates come from BoJ statement identifiers in the BIS metadata. D0 is the first New York noon fixing "
        "on the announcement date, after the announcement. D1 to D20 show cumulative USDJPY changes from D0. "
        "The BIS rate is the effective target or midpoint. August 2000 resumes the numeric target after a gap. "
        "March 2024 uses the 0–0.10% midpoint. The two yield changes cover the same calendar endpoints, "
        "with US Treasury marks later in the day than FX. These are joint moves observed after the fact. "
        "ECB uses identical endpoints and changes the sign in July 2006. "
        "[All 20 daily marks after each decision](t1_boj_paths.csv).",
        "",
        "| Decision | Effective | New | D0 | D1 | D5 | D10 | D15 | D20 | D20 spot | D20 date | Δ US 2y bp | Δ US−JP bp | ECB D20 |",
        "|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|:--|--:|--:|--:|",
    ])
    for day, r in post.iterrows():
        path = " | ".join(f"{r[j]:+.2f}%" for j in (1, 5, 10, 15, 20))
        lines.append(f"| {day.date()} | {r.effective.date()} | {r.rate:.2f}% | {r.spot:.2f} | {path} | "
                     f"{r.final:.2f} | {r.end.date()} | {r.us:+.0f} | {r.gap:+.1f} | {r.ecb:+.2f}% |")
    lines.extend([
        "",
        f"## All {n} runs at least 8% above the 200-fixing mean",
        "",
        "Each uninterrupted run contributes its first qualifying observation. Length counts published H.10 fixes, including the first. "
        "SMA200 includes the day itself. Speed is the trailing 20-fixing return. RV20 is the sample standard deviation of 20 log changes "
        "annualised by √252. Forward spot and returns use 5, 20 and 40 later fixes. Peak distance is descriptive only. "
        "Japan 2y carries the prior local print on 2 Jan 1998 and 31 Dec 2012.",
        "",
        "MoF columns refer to yen purchases or sales against any currency, by reported date, inclusive of entry. "
        "One column covers the full run and the other the first 40 subsequent fixings, so neither is a subset of the other. "
        "Unknown precedes MoF coverage in April 1991. The same operation can appear in overlapping windows.",
        "",
        "| First | Last | Days | Spot | Above mean | Peak | Speed | RV20 | Gap bp | MoF in run | MoF to D40 | 1w | 4w | 8w |",
        "|:--|:--|--:|--:|--:|--:|--:|--:|--:|:--|:--|--:|--:|--:|",
    ])
    for (day, r), end in zip(starts.iterrows(), ends.index):
        run = hist.loc[day:end]
        i = hist.index.get_loc(day)
        ops_run = intervention(ops, day, end)
        ops_fwd = intervention(ops, day, hist.index[i+40])
        future = " | ".join(f"{hist.px.iloc[i+5*w]:.2f} ({r[f'w{w}']:+.2f}%)" for w in [1, 4, 8])
        lines.append(f"| {day.date()} | {end.date()} | {len(run)} | {r.px:.2f} | {r.stretch:.2f}% | "
                     f"{run.stretch.max():.2f}% | {r.speed:+.2f}% | {r.rv:.2f}% | {r.spread:.1f} | "
                     f"{ops_run} | {ops_fwd} | {future} |")
    lines.extend([
        "",
        "## MoF yen purchases since 2022",
        "",
        "A burst begins with a yen purchase after more than 14 calendar days without one. Each prior "
        "fixing precedes the reported date. Actual execution levels are unknown. MoF daily dates end in September "
        "2026. The two subsequent monthly notices show zero through 26 November. Later dates remain unknown.",
        "",
        "| First purchase | H.10 date | Spot | Above mean | Speed | RV20 | Gap bp | ECB date | ECB ratio | ECB above mean | ECB speed |",
        "|:--|:--|--:|--:|--:|--:|--:|:--|--:|--:|--:|",
    ])
    for day, row in pre.iterrows():
        eur = pre_ecb.loc[day]
        lines.append(f"| {day.date()} | {row.fix.date()} | {row.px:.2f} | {row.stretch:+.2f}% | "
                     f"{row.speed:+.2f}% | {row.rv:.2f}% | {row.spread:+.1f} | {eur.fix.date()} | {eur.px:.2f} | "
                     f"{eur.stretch:+.2f}% | {eur.speed:+.2f}% |")
    lines.extend(["", "## Public sources fetched 15 December 2026 SGT", ""])
    names = {
        "dat89_ja.htm": "Fed H.10 through 1989, warm-up",
        "dat96_ja.htm": "Fed H.10 for 1990–99",
        "fx.html": "Fed H.10 since 2000, released 14 Dec",
        "h10-index.html": "Fed noon buying rate convention",
        "ecbcheck.csv": "ECB reference rates to 14 Dec",
        "intr.csv": "MoF quarterly intervention dates to Sep 2026",
        "mo-oct.html": "MoF 30 Oct notice",
        "month.html": "MoF 30 Nov notice",
        "qa.html": "MoF JGB close and next-day release time",
        "jhist.csv": "MoF historical JGB curve",
        "jcurrent.csv": "MoF current JGB curve",
        "boj.csv": "BIS D.JP through 10 Dec, Bank of Japan source and decision references",
        "QFtoday.json": "Myfxbook calendar, public 14 Dec QuarkFX snapshot",
        "deacot2026.zip": "CFTC Legacy futures-only 2026, code 097741, positions through 8 Dec",
        **{f"ty{y}.csv": f"US Treasury par yields {y}" for y in YEARS},
    }
    lines.extend(f"- [{name}]({URLS[k]})" for k, name in names.items())
    out = ROOT / "tables"
    out.mkdir(exist_ok=True)
    (out / "t1_yen.md").write_text("\n".join(lines) + "\n")


def main():
    h10, ecb = spot()
    us, jp = yields()
    hist, eur = state(h10, us, jp), state(ecb, us, jp)
    now = eur.iloc[-1]
    ops = operations()
    starts, ends = episodes(hist)
    post = post_hike(hist, hikes(), us, ecb)
    pre, pre_ecb = pre_purchase(hist, ops), pre_purchase(eur, ops)
    write_table(hist, now, ops, starts, ends, post, pre, pre_ecb)
    chart(now, pre_ecb, starts, post)
    print("Current", now.dropna().round(4).to_dict())
    print("Starts", len(starts), "within 20 sessions of prior", (np.diff(hist.index.get_indexer(starts.index)) <= 20).sum())
    print("Entry medians", starts.median().round(4).to_dict())
    print("Up", starts[["w1", "w4", "w8"]].gt(0).sum().to_dict())
    print("Post-hike median", post[20].median(), "signs match", (post[20] * post.us > 0).sum(), "of", len(post))


if __name__ == "__main__":
    main()
