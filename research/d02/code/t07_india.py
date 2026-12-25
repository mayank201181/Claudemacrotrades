"""USDINR fast falls since 2010 and concurrent / subsequent RBI reserves.

Use Fed H.10 sessions. For each endpoint select the Friday on or before it,
then read the stock from the following week's RBI release. These are
retrospective comparisons, including corrections in the pinned archive.
"""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import re
from urllib.error import HTTPError
from urllib.parse import quote

import numpy as np
import pandas as pd

from common import END, INK, NAVY, RED, TEAL, fetch, plt, save
from matplotlib.ticker import PercentFormatter

H10 = "https://www.federalreserve.gov/releases/h10/hist/dat00_in.htm"
YAHOO = ("https://query1.finance.yahoo.com/v8/finance/chart/INR%3DX?"
         "period1=1794787200&period2=1797379200&interval=5m")
REPO = "imsovikde/rbi-regulatory-archive-1991-2026"
REV = "097d234b11ace8704f9ee755d4a322b90648a943"
RBI = f"https://raw.githubusercontent.com/{REPO}/{REV}/data/Press-Releases/"
LAST_STOCK = pd.Timestamp("2026-12-04")
WEEKS = [5, 20, 40]


def latest_fx():
    """Last completed five-minute bar by each cutoff, skipping overnight prints."""
    # Four endpoint observations retained for when the intraday feed rolls off.
    # INR=X, 16 Dec 2026 00:27 UTC. Bar labels are New York start times.
    # Response SHA256 7d36057c64fbbf3975c41e0b58c213fec7780f93446b8119c6a7b31e34129ff0
    marks = {"2026-12-14 11:00": 92.15, "2026-12-15 10:20": 91.98,
             "2026-11-17 15:50": 93.47, "2026-12-15 16:30": 91.98}
    try:
        data = json.loads(fetch(YAHOO))["chart"]["result"][0]
    except HTTPError as error:
        if error.code != 422:  # Unavailable historic 5m range.
            raise
        print("Intraday window expired. Using the four dated bar observations above.")
    else:
        t = pd.to_datetime(data["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
        fx = pd.Series(data["indicators"]["quote"][0]["close"], t).dropna().round(4)
        for key, value in marks.items():
            if fx.loc[pd.Timestamp(key, tz="America/New_York")] != value:
                raise ValueError(f"Changed five-minute quote at {key}")
        cut = fx.between_time("00:00", "16:55")
        cut = cut.groupby(cut.index.date).tail(1)
        if list(cut.index[[-21, -1]].strftime("%F")) != ["2026-11-17", "2026-12-15"]:
            raise ValueError("Recheck the all-FX-session calendar")
    noon_14, noon_15, nov_17, dec_15 = marks.values()
    print(f"15 Dec last pre-17:00 quote {dec_15:.2f}, 20 FX sessions {dec_15/nov_17-1:+.3%}")
    return pd.Series([noon_14, noon_15], pd.to_datetime(["2026-12-14", "2026-12-15"]))


def spot():
    # H.10 noon NY, released 14 Dec for the week through Friday 11 Dec.
    table = pd.read_html(BytesIO(fetch(H10)), attrs={"class": "pubtables"})[0]
    dates = pd.to_datetime(table.Date, format="%d-%b-%y")
    raw = pd.Series(pd.to_numeric(table.Rate, errors="coerce").values, dates).dropna()
    official = raw.loc["2009":"2026-12-11"]
    s = pd.concat([official, latest_fx()]).rename("USDINR")
    if (not s.index.is_unique or not s.index.is_monotonic_increasing or
            s.index[-3] != pd.Timestamp("2026-12-11") or s.index[-1] != END):
        raise ValueError("Check H.10 / Yahoo handoff")
    return s


def tree(sha):
    data = json.loads(fetch(f"https://api.github.com/repos/{REPO}/git/trees/{sha}"))
    if data["truncated"]:
        raise ValueError("Incomplete public archive index")
    return {r["path"]: r["sha"] for r in data["tree"]}


def parse_wss(day, path):
    """RBI Bulletin Weekly Statistical Supplement, table 2, USD millions."""
    text = fetch(RBI + quote(path)).decode("utf-8-sig").replace("*", "")
    heading, body = text.split("Total Reserves", 1)
    header = heading[-510:]
    # Confirm the stock date in the release itself, even on holiday weeks.
    if (not re.search(rf"{day:%b}[a-z.]*\s*0?{day.day}(?!\d)", header, re.I)
            or str(day.year) not in header or "US$" not in header):
        raise ValueError(f"Recheck the stock date and units for {path}")
    # The archived 3 Feb 2012 bulletin runs two columns together.
    body = body.replace("14,690.0293,930.1", "14,690.0 293,930.1")
    # Some early IMF rows put the footnote before the two numbers.
    body = re.sub(r"(Reserve position in the IMF)\s*\+\s*:\s*Excludes[^\n|]+(?=\|)",
                  r"\1", body, flags=re.I)

    def usd_millions(row):
        return float(re.findall(r"\d[\d,]*(?:\.\d+)?", row[:100])[1].replace(",", ""))

    labels = ["Foreign Currency Assets", r"\bGold\b", r"\bSDRs\b", "Reserve Position in the IMF"]
    values = [usd_millions(body)]
    for label in labels:
        values.append(usd_millions(re.split(label, body, maxsplit=1, flags=re.I)[1]))
    if abs(values[0] - sum(values[1:])) > 2.01:  # Allow for reported rounding.
        raise ValueError(f"RBI components do not reconcile on {day:%F}")
    return np.array(values) / 1000


def stocks(fridays):
    """Retrieve only the required releases from the dated, public RBI archive."""
    needed = pd.DatetimeIndex(fridays.stack().unique()).sort_values()
    needed = needed[needed <= LAST_STOCK]
    years = tree(tree(tree(REV)["data"])["Press-Releases"])
    files = {}
    for year in (needed + pd.Timedelta(days=7)).year.unique():
        for name in tree(years[str(year)]):
            if "Bulletin Weekly Statistical Supplement" in name:
                day = pd.Timestamp(name[:10]) - pd.Timedelta(days=7)
                if day in files:
                    raise ValueError(f"Duplicate weekly report on {day}")
                files[day] = f"{year}/{name}"
    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(lambda d: parse_wss(d, files[d]), needed))
    return pd.DataFrame(rows, index=needed, columns=["total", "FCA", "gold", "SDR", "IMF"])


def scan(s):
    # An event is any drop >=1.5% over 20 valid observations. Label the first
    # after 40 clear sessions, using pre-2010 history to avoid a false start.
    change = s.pct_change(20) * 100
    events = s.index[(change <= -1.5) & (s.index.year >= 2010)]
    h = pd.DataFrame({"spot": s, "past": change,
                      "first": change.shift().rolling(40).min() > -1.5}).loc[events]
    ends = {k: s.index.to_series().shift(-k).reindex(events) for k in [-20, 0, *WEEKS]}
    fridays = pd.DataFrame(ends).apply(lambda x: x.dt.to_period("W-THU").dt.start_time)
    r = stocks(fridays)
    print(f"{len(r)} dated RBI tables reconciled. Latest stocks in USD bn\n{r.tail()}")
    for k in WEEKS:
        all_returns = ((s.shift(-k) / s - 1) * 100).loc["2010":]
        print(f"Unconditional, {k} sessions: n={all_returns.count()}, "
              f"{all_returns.median():+.3f}%, up {(all_returns > 0).sum()}")
        h[f"fx{k}"] = all_returns
    for key in ["total", "FCA", "gold"]:
        # Exact Friday stocks. An unpublished observation remains missing.
        levels = fridays.apply(lambda x: x.map(r[key]))
        h[f"{key}_past"] = levels[0] - levels[-20]
        for k in WEEKS:
            h[f"{key}{k}"] = levels[k] - levels[0]
        if key == "total":
            h["total20_pct"] = h["total20"] / levels[0] * 100
    return h, fridays


def chart(s, first):
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11.5, 4.3), layout="constrained")
    paths = pd.DataFrame({d: (s.loc[d:].iloc[:41].reset_index(drop=True) / s[d] - 1) * 100
                          for d in first.index})
    prior, run = paths.iloc[:, :-1], paths.iloc[:, -1].dropna()
    low, mid, high = prior.quantile([.25, .50, .75], axis=1).to_numpy()
    ax.set_title("USDINR after a ≥1.5% fall in 20 days")
    ax.axhline(0, lw=.9, color=INK)
    ax.fill_between(prior.index, low, high, color=TEAL, alpha=.14, label="Middle 50%")
    ax.plot(prior.index, mid, color=TEAL, label=f"Prior median (n={prior.shape[1]})")
    ax.plot(run.index, run, color=RED, linewidth=2.3, label=f"From {first.index[-1]:%d %b %Y}")
    ax.scatter(run.index[-1], run.iloc[-1], color=RED, s=28)
    ax.annotate(f"{run.iloc[-1]:+.2f}%", (run.index[-1], run.iloc[-1]),
                xytext=(6, 0), textcoords="offset points", va="center", color=RED, weight="bold")
    ax.set(xlim=(0, 40), xticks=range(0, 41, 5), xlabel="Sessions from first drop  ·  2010–2026")
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    ax.legend(loc="lower left", fontsize=9)
    bx.set_title("Four-week change in RBI reserves")
    series = ["total20", "FCA20", "gold20"]
    bx.grid(False)
    bx.grid(axis="x")
    bx.axvline(0, color=NAVY, linewidth=.9)
    curr, past = first[series].iloc[-1], first[series].iloc[:-1]
    y = np.arange(3)
    bx.hlines(y, past.quantile(.25), past.quantile(.75), color="#BDDCD8", lw=11, label="Middle 50%")
    bx.scatter(past.median(), y, s=55, c=TEAL, zorder=3, label="Prior median")
    bx.scatter(curr, y, s=55, c=RED, zorder=3, label="Latest")
    for i, (value, median) in enumerate(zip(curr, past.median())):
        bx.annotate(f"{value:+.1f}", (value, i), xytext=(0, 11), textcoords="offset points",
                    ha="center", fontsize=10, color=RED, weight="bold")
        bx.annotate(f"{median:+.1f}", (median, i), xytext=(0, 11), textcoords="offset points",
                    ha="center", fontsize=10, color=TEAL, weight="bold",
                    bbox=dict(facecolor="white", edgecolor="none", pad=1))
    bx.set(yticks=y, yticklabels=["Total", "FX assets", "Gold"], ylim=(2.85, -.6),
           xlim=(-20.5, 10), xlabel="USD bn  ·  Latest episode, 30 Oct to 27 Nov 2026")
    bx.legend(loc="lower center", fontsize=9, ncol=3, columnspacing=1, handletextpad=.4)
    save(fig, "07_india.png")


def main():
    s = spot()
    h, fridays = scan(s)
    print("Latest 5 fixing move, %", 100 * (s.iloc[-1] / s.iloc[-6] - 1), "from", s.iloc[-6])
    first = h[h["first"]]
    print(f"20-fixing comparison from {s.index[-21]:%F} ({s.iloc[-21]}) to {END:%F}")
    for name, z in [("All", h), ("First", first), ("Earlier first", first.iloc[:-1])]:
        a = z.drop(columns="first")
        print(f"{name}, n={len(z)}")
        print(pd.DataFrame({"n": a.count(), "median": a.median(), "up": (a > 0).sum()}).round(4))
    print("Latest first date, matching reserve Fridays and four-week ranks")
    print(first.tail(1).T)
    print(fridays.loc[first.index[-1]])
    print(first[["total20", "total20_pct", "fx20"]].rank().tail(1))
    print(h.loc[first.index[-1]:, ["spot", "past", "fx20", "total_past", "total20"]].round(4))
    print("From latest start (%)", 100 * (s.iloc[-1] / first.spot.iloc[-1] - 1))
    chart(s, first)


if __name__ == "__main__":
    main()
