"""Brent around shipping attack and seizure reports through 16 Dec 2026.

Run python t3_brent.py for an offline summary and chart from t3_brent.csv.
Use --fetch to rebuild the ledger, or --cache DIRECTORY to reuse inputs and
download only missing files. Requires pandas and matplotlib. The event and
vessel classifications refer to frozen public records in t3_dates.py.
"""
import argparse
import json
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

import matplotlib.pyplot as plt
import pandas as pd

from t3_dates import UK_URL, cited_reports, direct_contact, uk_reports

CODE = Path(__file__).resolve().parent
AS_OF = pd.Timestamp("2026-12-16")
HORIZONS = (0, 1, 5, 20)
YF = "https://query1.finance.yahoo.com/v8/finance/chart/"
URLS = {
    "incidents.csv": UK_URL,
    "BZ=F.json": YF + "BZ%3DF?period1=1544832000&period2=1797465600&interval=1d",
    "BZG27.NYM.json": YF + "BZG27.NYM?period1=1796083200&period2=1797465600&interval=1d",
    "BZH27.NYM.json": YF + "BZH27.NYM?period1=1796083200&period2=1797465600&interval=1d",
}


def inputs(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for name, url in URLS.items():
        if not (cache / name).exists():
            req = Request(url, headers={"User-Agent": "Mozilla/5.0 (research agent, public data)"})
            with urlopen(req, timeout=60) as response:
                body = response.read()
            (cache / name).write_bytes(body)
    reports = [*cited_reports(), *uk_reports((cache / "incidents.csv").read_bytes())]
    assert len({r.log_number for r in reports if r.log_number}) == sum(bool(r.log_number) for r in reports)
    prices = {}
    for symbol in ("BZ=F", "BZG27.NYM", "BZH27.NYM"):
        raw, = json.loads((cache / (symbol + ".json")).read_bytes())["chart"]["result"]
        assert raw["meta"]["symbol"] == symbol and raw["meta"]["dataGranularity"] == "1d"
        idx = pd.to_datetime(raw["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
        # Integer cents give an unambiguous definition of fully reversed.
        close = pd.Series(raw["indicators"]["quote"][0]["close"],
                          index=idx.tz_localize(None).normalize()).loc[:AS_OF].dropna()
        prices[symbol] = close.mul(100).round().astype("int64")
        assert close.index.is_unique and close.index.is_monotonic_increasing
        assert close.index[-1] == AS_OF and close.min() > 0
    near = pd.DataFrame(prices).loc["2026-12-14":AS_OF]
    assert len(near) == 3 and near.notna().all().all()
    assert near["BZ=F"].eq(near["BZG27.NYM"]).all()
    return reports, prices["BZ=F"], near


def align(anchor, dates):
    # For reported UTC stamps, 14:30 NY is a uniform proxy cut. The series
    # itself supplies the session calendar. Early closes can be misclassified.
    # Date-only records use the documented incident day where the wire
    # provides it, otherwise the published day. Details in t3_dates.py.
    if len(anchor) == 10:
        return dates.searchsorted(pd.Timestamp(anchor))
    ny = pd.Timestamp(anchor).tz_convert("America/New_York").tz_localize(None)
    return (dates + pd.Timedelta(hours=14, minutes=30)).searchsorted(ny)


def ledger(reports, px):
    rows = []
    for report in reports:
        j = align(report.anchor, px.index)
        assert 0 < j < len(px)
        base = px.iat[j - 1]
        row = dict(report._asdict(), hit_or_seizure=int(direct_contact(report)),
                   prior_date=px.index[j-1], prior_usd=base / 100,
                   positive_d0=int(px.iat[j] > base))
        for h in HORIZONS:
            if j + h >= len(px):
                continue
            row[f"d{h}_date"] = px.index[j + h]
            row[f"d{h}_usd"] = px.iat[j + h] / 100
            row[f"d{h}_pct"] = round(100 * (px.iat[j+h] / base - 1), 6)
            # Require the entire horizon even when a reversal is already observed.
            if h >= 5 and row["positive_d0"]:
                row[f"reversed_by_{h}"] = int(px.iloc[j+1:j+h+1].min() <= base)
                row[f"reversed_at_{h}"] = int(px.iat[j+h] <= base)
        rows.append(row)
    out = pd.DataFrame(rows).sort_values(["d0_date", "anchor", "log_number"]).reset_index(drop=True)
    out.insert(0, "session_weight", (~out.d0_date.duplicated()).astype(int))
    direct = out.hit_or_seizure.eq(1)
    # A later alert can establish a hit even if the first on that session
    # was a near miss. Deduplicate the subset separately.
    out.insert(1, "hit_session_weight", 0)
    out.loc[direct, "hit_session_weight"] = (~out.loc[direct, "d0_date"].duplicated()).astype(int)
    for h in (5, 20):
        for test in ("by", "at"):
            col = f"reversed_{test}_{h}"
            out[col] = out[col].astype("Int64")
            assert out[col].notna().equals((out.positive_d0 == 1) & out[f"d{h}_pct"].notna())
        assert (out[f"reversed_by_{h}"] >= out[f"reversed_at_{h}"]).all()
    assert (out.reversed_by_20 >= out.reversed_by_5).all()
    return out


def summary(events):
    direct = events.loc[events.hit_session_weight == 1]
    events = events.loc[events.session_weight == 1]
    for cohort in (events, events.loc[events.d0_date.dt.year < 2026],
                   events.loc[events.d0_date.dt.year == 2026], direct):
        print(cohort.d0_date.min().date(), "to", cohort.d0_date.max().date(),
              "n", len(cohort), "positive", cohort.positive_d0.sum())
        print("Median % (n)", "   ".join(f"d{h} {cohort[f'd{h}_pct'].median():+.2f}"
                                        f" ({cohort[f'd{h}_pct'].count()})" for h in HORIZONS))
        for h in (5, 20):
            for kind in ("by", "at"):
                hits = cohort[f"reversed_{kind}_{h}"]
                print(f"{kind} +{h}  {hits.sum()}/{hits.count()}  {hits.mean():.1%}")


def chart(events, prompt):
    navy, teal, amber, muted = "#142D48", "#007971", "#B75D09", "#456077"
    fig = plt.figure(figsize=(13.6, 7.25), dpi=120, facecolor="white")
    feb = prompt.d0_usd.to_numpy()
    spread = prompt.feb_less_mar_usd.to_numpy()
    fig.text(.045, .925, "Brent  |  The LNG strike came on a down day", fontsize=21,
             color=navy, weight="bold")
    fig.text(.045, .86, "The next close was above the 14 Dec mark. Another tanker was reported "
             "sunk near Djibouti before that close.", fontsize=12.3, color=muted)
    fig.text(.045, .76, "February 2027 Brent   ·   USD/bbl", color=navy, fontsize=14, weight="bold")
    fig.text(.54, .76, "How often did a day-0 gain fully reverse?", color=navy,
             fontsize=14, weight="bold")
    left = fig.add_axes([.045, .305, .425, .40])
    left.set(xlim=(-.27, 2.27), ylim=(82.45, 87.05), yticks=[])
    left.spines[:].set_visible(False)
    left.axhline(feb[0], lw=1.3, color=muted, linestyle=(0, (4, 4)))
    left.plot([0, 1, 2], feb, lw=2.8, color=navy)
    left.set_xticks([0, 1, 2], ["14 Dec\nPrior close", "15 Dec\nLNG strike", "16 Dec\nDay +1"])
    left.tick_params(length=0, labelsize=11.3, colors=muted, pad=4)
    for i, c in enumerate((navy, amber, teal)):
        left.scatter(i, feb[i], s=120, c=c, edgecolor="white", linewidth=1.4, zorder=3)
        label = f"${feb[i]:.2f}" + (f"  ({feb[i]/feb[0]-1:+.2%})" if i else "")
        left.text(i, feb[i] + (-.5 if i == 1 else .28), label, fontsize=12.4,
                  color=c, weight="bold", ha="center")
    fig.text(.045, .182, "Feb less Mar    " + "    →    ".join(f"${p:.2f}" for p in spread),
             color=navy, weight="bold", fontsize=12.1)
    fig.text(.54, .695, "■  Any close by horizon", fontsize=11.6, color=teal, weight="bold")
    fig.text(.756, .695, "■  At horizon", fontsize=11.6, color=navy, weight="bold")
    right = fig.add_axes([.54, .257, .42, .398])
    right.set(xlim=(0, 1), ylim=(-.7, 3.9))
    right.set_axis_off()
    for h, top in ((5, 3.2), (20, .8)):
        for i, (timing, color) in enumerate((("by", teal), ("at", navy))):
            values = events[f"reversed_{timing}_{h}"].dropna()
            pct = values.mean()
            y = top - i * .83
            right.barh(y, .61, left=.13, height=.69, color="#EDF3F7")
            right.barh(y, .61 * pct, left=.13, height=.69, color=color)
            right.text(.76, y, f"{pct:.0%}   {values.sum()}/{len(values)}",
                       fontsize=12.4, ha="left", va="center", weight="bold", color=color)
        right.text(.0, top-.41, f"+{h}", fontsize=13.1, color=navy, weight="bold", va="center")
    fig.text(.54, .182, "Full giveback = close at or below the pre-event close.",
             fontsize=11.6, color=navy, weight="bold")
    fig.text(.045, .101, "Day 0 is the first 14:30 NY cutoff at or after a timed alert or strike, or the first "
             "session on/after a cited date. Count closes +1 to +5 or +20.",
             fontsize=10.45, color=muted)
    fig.text(.045, .049, f"UKMTO and agency records  ·  Yahoo Finance BZ=F daily close proxy  ·  "
             f"{len(events)} distinct sessions, 2019 to 16 Dec 2026  ·  Only complete horizons enter each rate.",
             fontsize=10.3, color=muted)
    dest = CODE.parent / "charts" / "t3_brent.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(dest)
    plt.close(fig)


def refresh(cache, path):
    reports, px, nearby = inputs(cache)
    rows = ledger(reports, px)
    # Only the three derived Feb-Mar spreads are saved, once each, on the
    # session rows for 14-16 Dec 2026. inputs() checks front against February.
    spreads = (nearby["BZG27.NYM"] - nearby["BZH27.NYM"]) / 100
    rows["feb_less_mar_usd"] = rows.d0_date.map(spreads).where(rows.session_weight.eq(1))
    assert rows.feb_less_mar_usd.notna().sum() == 3
    rows.to_csv(path, index=False, date_format="%Y-%m-%d")


def replay(path):
    dates = ["prior_date"] + [f"d{h}_date" for h in HORIZONS]
    flags = {f"reversed_{kind}_{h}": "Int64" for kind in ("by", "at") for h in (5, 20)}
    rows = pd.read_csv(path, parse_dates=dates, dtype=flags)
    events = rows.loc[rows.session_weight == 1]
    assert events.d0_date.is_unique and events.d0_date.is_monotonic_increasing
    assert events.d0_date.max() == AS_OF and rows.d0_date.nunique() == len(events)
    assert rows.hit_session_weight.sum() == rows.loc[rows.hit_or_seizure == 1, "d0_date"].nunique()
    prompt = events.loc[events.feb_less_mar_usd.notna()].set_index("d0_date")
    assert prompt.index.equals(pd.date_range("2026-12-14", AS_OF))
    lng = rows.loc[rows.log_number.eq("245-26")].squeeze()
    assert [lng.prior_usd, lng.d0_usd, lng.d1_usd] == prompt.d0_usd.tolist()
    assert lng.d0_date == AS_OF - pd.Timedelta(days=1)
    summary(rows)
    overlap = (events.d0_date.shift(-1) <= events.d5_date).sum()
    print("Another day 0 in +1 through +5", overlap, "/", events.d5_date.count())
    print("Date-only anchors", rows.anchor.str.len().eq(10).sum())
    print("Brent February closes and Feb-Mar spreads ($/bbl)")
    print(prompt[["d0_usd", "feb_less_mar_usd"]].to_string())
    print("Report counts", len(rows), rows.log_number.notna().sum(), "from UKMTO archive")
    print(rows.loc[rows.log_number.isin(["244-26", "245-26", "250-26"]),
                   ["anchor", "log_number", "d0_date", "d0_pct", "d1_pct"]].to_string(index=False))
    chart(events, prompt)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Regenerate with fresh public data")
    mode.add_argument("--cache", type=Path, help="Regenerate using a cache outside the repository")
    args = p.parse_args()
    path = CODE / "t3_brent.csv"
    if args.fetch:
        with tempfile.TemporaryDirectory() as folder:
            refresh(Path(folder), path)
    elif args.cache:
        refresh(args.cache, path)
    replay(path)
