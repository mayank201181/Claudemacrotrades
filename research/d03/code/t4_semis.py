"""SOX first closes 5% above a drawdown low, through New York 16 Dec 2026.

Run python t4_semis.py to reproduce the summary and chart from the dated
episode ledger and the ongoing rebound. Use --fetch [--cache DIRECTORY]
to rebuild both with requests, pandas and matplotlib. Index closes are
unadjusted, rounded to cents. The rebound path is stored relative to the low.
"""
import argparse
import json
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib.pyplot as plt
import pandas as pd
import requests

CODE = Path(__file__).resolve().parent
START, CUT = pd.Timestamp("2000-01-01"), pd.Timestamp("2026-12-16")
SOURCES = {
    "sox": ("https://query1.finance.yahoo.com/v8/finance/chart/"
            "%5ESOX?period1=725846400&period2=1797465600&interval=1d"),
    # ICE BofA US High Yield Index OAS. Two published BAMLH0A0HYM2
    # snapshots, a 31 Dec 2024 vintage and a 16 Dec 2026 update.
    "hy_mid": ("https://raw.githubusercontent.com/GeromicG/geromicg.github.io/"
               "cfcb3592dff011712406d1181ca063d5c7b8e43e/BAMLH0A0HYM2.json"),
    "hy_lat": ("https://raw.githubusercontent.com/achl0902-web/back-testing/"
               "07ad0bf9a6dd8a4d28c68547d9530f20962c1691/qld/data/macro/BAMLH0A0HYM2.csv"),
}


def inputs(cache):
    cache.mkdir(exist_ok=True, parents=True)
    for key, url in SOURCES.items():
        path = cache / key
        if not path.exists():
            headers = {"User-Agent": "Mozilla/5.0"} if key == "sox" else {}
            r = requests.get(url, headers=headers, timeout=45, allow_redirects=False)
            if r.status_code != 200:
                raise RuntimeError(f"{url} returned HTTP {r.status_code}")
            path.write_bytes(r.content)
    raw, = json.loads((cache / "sox").read_bytes())["chart"]["result"]
    assert raw["meta"]["symbol"] == "^SOX" and raw["meta"]["dataGranularity"] == "1d"
    dates = pd.to_datetime(raw["timestamp"], unit="s", utc=True).tz_convert(
        "America/New_York").tz_localize(None).normalize()
    px = pd.Series(raw["indicators"]["quote"][0]["close"], index=dates).loc[:CUT]
    assert px.index.is_unique and px.index.is_monotonic_increasing and px.gt(0).all()
    assert px.index[0] <= START - pd.Timedelta(weeks=52) and px.index[-1] == CUT

    old = pd.read_json(cache / "hy_mid").set_index("date").value
    old = pd.to_numeric(old.replace(".", None)).dropna()
    new = pd.read_csv(cache / "hy_lat", parse_dates=["observation_date"],
                      index_col="observation_date").BAMLH0A0HYM2.dropna()
    overlap = old.index.intersection(new.index)
    assert len(overlap) == 311 and (old.loc[overlap] - new.loc[overlap]).abs().max() < 1e-8
    # Intersect with SOX sessions before computing changes to exclude accrual
    # observations at month-end weekends and exchange holidays. No forward fill.
    hy = new.combine_first(old).reindex(px.index).dropna()
    assert hy.index[-1] == pd.Timestamp("2026-12-15")
    return (px * 100).round().astype(int), (hy * 100).round().astype(int)


def scan(px, hy):
    high = px.rolling("364D", closed="right").max().astype(int)
    rows = []
    state = "watch"
    for i in range(px.index.searchsorted(START), len(px)):
        day, value = px.index[i], px.iat[i]
        drawdown = 100 * value <= 80 * high.iat[i]
        if state == "watch":
            if drawdown:
                arm = low = i
                state = "rebound"
        elif state == "rebound":
            if value < px.iat[low]:
                low = i
            if 100 * value < 105 * px.iat[low]:
                continue
            signal = i
            credit = hy.iloc[:hy.index.searchsorted(day)].tail(6)
            assert len(credit) == 6 and (day - credit.index[-1]).days <= 5
            lower = px.index[low] - pd.Timedelta(weeks=52)
            peak = px.loc[(px.index > lower) & (px.index <= px.index[low])].idxmax()
            assert px.at[peak] == high.iat[low] and 100 * px.iat[low] <= 80 * px.at[peak]
            rows.append(dict(peak_date=peak, peak=px.at[peak] / 100, armed=px.index[arm],
                             low_date=px.index[low], low=px.iat[low] / 100,
                             signal=day, signal_close=value / 100,
                             oas_from=credit.index[0], oas_to=credit.index[-1],
                             oas_change_bp=credit.iat[-1] - credit.iat[0]))
            state = "open"
        elif state == "open":
            if value < px.iat[low]:
                rows[-1]["outcome"] = "lower_low"
                arm = low = i
                state = "rebound" if drawdown else "watch"
            elif 100 * value >= 110 * px.iat[signal]:
                rows[-1]["outcome"] = "plus_10pct"
                state = "reset" if drawdown else "watch"
            else:
                continue
            rows[-1].update(end_or_cut=day, end_close=value / 100, sessions=i - signal)
        elif state == "reset":
            # After success, require a fresh 20% drawdown or an undercut of
            # the previous low while the same drawdown is still in progress.
            if not drawdown:
                state = "watch"
            elif value < px.iat[low]:
                arm = low = i
                state = "rebound"
    if state == "open":
        rows[-1].update(outcome="open", end_or_cut=day, end_close=value / 100,
                        sessions=i - signal)
    return pd.DataFrame(rows)


def summary(events):
    closed = events.loc[events.outcome != "open"]
    current, = events.loc[events.outcome == "open"].itertuples(index=False)
    groups = []
    for label, group in [("All", closed), ("Wider", closed[closed.oas_change_bp > 0]),
                         ("Flat or tighter", closed[closed.oas_change_bp <= 0])]:
        for elapsed in (0, current.sessions):
            subset = group.loc[group.sessions > elapsed]
            down = subset.loc[subset.outcome == "lower_low"]
            up = subset.loc[subset.outcome == "plus_10pct"]
            groups.append(dict(hy=label, through=elapsed, n=len(subset),
                               lower=len(down), higher=len(up),
                               median_sessions=subset.sessions.median(),
                               median_to_low=down.sessions.median(),
                               median_to_rise=up.sessions.median()))
    return current, pd.DataFrame(groups)


def upper(close):
    """Smallest cent-quoted close at least 10% above the signal."""
    return float((Decimal(str(close)) * Decimal("1.10")).quantize(Decimal(".01"), rounding=ROUND_CEILING))


def chart(px, cur, groups):
    navy, teal, amber, muted = "#142D48", "#007971", "#B75D09", "#456077"
    fig = plt.figure(figsize=(13.6, 7.25), dpi=120, facecolor="white")
    fig.text(.045, .925, f"SOX  |  The November bounce is still open after {cur.sessions} sessions",
             fontsize=21, color=navy, weight="bold")
    fig.text(.045, .865, "First close ≥5% above a low after a ≥20% drawdown from the 52-week closing high. "
             "Follow to the first closing threshold.", fontsize=12.3, color=muted)
    fig.text(.045, .767, "SOX closes  ·  20 Nov to 16 Dec 2026", color=navy, fontsize=14, weight="bold")
    fig.text(.54, .767, "Which threshold came first?", color=navy, fontsize=14, weight="bold")
    left = fig.add_axes([.045, .245, .435, .46])
    path = px.loc[cur.low_date:] / 100
    t = list(range(len(path)))
    left.set(xlim=(-.35, len(path) - .55), ylim=(8100, 10950), yticks=[])
    left.set_xticks([0, 6, 12, 17], [path.index[i].strftime("%-d %b") for i in (0, 6, 12, 17)])
    left.tick_params(length=0, labelsize=11.3, colors=muted, pad=8)
    left.spines[:].set_visible(False)
    left.spines["bottom"].set_visible(True)
    left.spines["bottom"].set_color("#D4E2EC")
    for level, label, color in [(cur.low, "20 Nov low", amber),
                                 (upper(cur.signal_close), "Signal +10%", teal)]:
        left.axhline(level, color=color, lw=1.4, linestyle=(0, (5, 3)))
        left.text(.985, level + 70, f"{label}   {level:,.2f}", transform=left.get_yaxis_transform(),
                  fontsize=11.3, color=color, ha="right", weight="bold")
    left.plot(t, path, color=navy, lw=2.5, marker="o", ms=3.5)
    for i, color in [(0, amber), (1, navy), (len(path) - 1, navy)]:
        left.scatter(i, path.iat[i], s=90, c=color, edgecolor="white", lw=1.3, zorder=3)
    left.text(0, cur.signal_close + 120, f"23 Nov signal\n{cur.signal_close:,.2f}",
              fontsize=11.5, color=navy, weight="bold")
    left.text(t[-1], path.iat[-1] + 110, f"16 Dec\n{path.iat[-1]:,.2f}",
              fontsize=11.5, color=navy, ha="right", weight="bold")
    fig.text(.54, .699, "■  Below the low", fontsize=11.6, color=amber, weight="bold")
    fig.text(.745, .699, "■  ≥10% above signal", fontsize=11.6, color=teal, weight="bold")
    right = fig.add_axes([.54, .221, .415, .45])
    right.set(xlim=(0, 1), ylim=(-.52, 4.65))
    right.set_axis_off()
    for i, row in enumerate(groups[groups.hy != "All"].itertuples(index=False)):
        y = [3.4, 2.55, 1.0, .15][i]
        if not row.through:
            right.text(0, y + .57, f"HY OAS {row.hy.lower()} at signal", fontsize=12.3,
                       color=navy, weight="bold")
        caption = f"Open +{row.through}  ({row.n})" if row.through else f"All  ({row.n})"
        right.text(0, y, caption, va="center", fontsize=11.5, color=muted)
        start = .295
        for n, color in [(row.lower, amber), (row.higher, teal)]:
            width = .705 * n / row.n
            right.barh(y, width=width, left=start, height=.64, color=color)
            right.text(start + width / 2, y, str(n), color="white", fontsize=12.5,
                       weight="bold", ha="center", va="center")
            start += width
    fig.text(.045, .112, f"Counts from 2000 to 16 Dec 2026 NY. Open +{cur.sessions} means neither "
             f"threshold had been reached by the {cur.sessions}th close after the signal.",
             fontsize=11.6, color=navy)
    fig.text(.045, .053, "Nasdaq via Yahoo Finance  ·  ICE BofA US HY OAS via published FRED archives  ·  "
             "Five observed session changes ending before the signal.", fontsize=10.6, color=muted)
    dest = CODE.parent / "charts" / "t4_semis.png"
    dest.parent.mkdir(exist_ok=True)
    fig.savefig(dest)
    plt.close(fig)


def main(cache):
    observations = CODE / "t4_episodes.csv"
    path = CODE / "t4_open_rebound.csv"
    if cache:
        px, hy = inputs(cache)
        events = scan(px, hy)
    else:
        events = pd.read_csv(observations, parse_dates=[
            "peak_date", "armed", "low_date", "signal", "oas_from", "oas_to", "end_or_cut"])
    current, groups = summary(events)
    assert current.end_or_cut == CUT
    if cache:
        events.to_csv(observations, index=False, float_format="%.2f")
        returns = (px.loc[current.low_date:] / current.low - 100).rename("pct_from_low")
        returns.to_csv(path, index_label="date", float_format="%.8f")
        print("OAS bp", hy.tail(6), sep="\n")
    else:
        returns = pd.read_csv(path, index_col="date", parse_dates=["date"]).pct_from_low
        px = ((100 + returns) * current.low).round().astype(int)
    assert px[current.low_date] == round(current.low * 100)
    assert px[current.signal] == round(current.signal_close * 100)
    assert px[CUT] == round(current.end_close * 100)
    assert len(px.loc[current.signal:CUT]) == 1 + current.sessions
    print(groups.to_string(index=False))
    print(current)
    print("Last SOX sessions", px.tail(2) / 100, sep="\n")
    print("Drawdown, rebound, from signal, to low, to upper threshold (%)")
    print([round(100 * q, 3) for q in (
        current.end_close / current.peak - 1, current.end_close / current.low - 1,
        current.end_close / current.signal_close - 1, current.low / current.end_close - 1,
        upper(current.signal_close) / current.end_close - 1)])
    chart(px, current, groups)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Rebuild from public sources")
    parser.add_argument("--cache", type=Path, help="Optional source cache outside the repository")
    args = parser.parse_args()
    if args.fetch and not args.cache:
        with TemporaryDirectory() as temp:
            main(Path(temp))
    else:
        main(args.cache)
