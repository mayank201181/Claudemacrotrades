"""CFTC TFF futures-only positioning history on an explicit publication clock.

Retrieve original reports once outside the checkout. Use a sibling archive
of the same-cut desk feed to verify the overlap and all quoted percentiles.
No prices, analog choices, forecasts or backtest statistics are produced.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import gzip
from html import unescape
import io
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit

import pandas as pd
import requests

if __package__:
    from . import desk_state
else:
    import desk_state

KEYS = ("SPX", "NDX", "DXY", "EUR", "JPY")
BASE = "https://publicreporting.cftc.gov/resource/gpe5-46if.csv"
DATE = "report_date_as_yyyy_mm_dd"
CODE = "cftc_contract_market_code"
LONG = "lev_money_positions_long"
SHORT = "lev_money_positions_short"
OI = "open_interest_all"
SCHEDULE = "https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm"
ARCHIVE = "https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm"


class Sources:
    def __init__(self, raw, cutoff, fetch):
        self.cut = pd.Timestamp(cutoff).tz_convert("UTC")
        self.raw = Path(raw)
        self.folder = self.raw / self.cut.strftime("%Y%m%dT%H%M%SZ")
        self.folder.mkdir(parents=True, exist_ok=True)
        self.fetch = fetch

    def get(self, name, url):
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc not in {"publicreporting.cftc.gov", "www.cftc.gov"}:
            raise ValueError("Only public CFTC URLs")
        f = self.folder/(name + ".gz")
        m = self.folder/(name + ".meta")
        if not m.exists():
            if not self.fetch:
                raise FileNotFoundError(m)
            r = requests.get(url, timeout=90, allow_redirects=False)
            body = r.content
            info = dict(url=url, status=r.status_code, retrieved_utc=pd.Timestamp.now(tz="UTC").isoformat(),
                        size=len(body), sha256=sha256(body).hexdigest())
            with f.open("xb") as stream:
                stream.write(gzip.compress(body, mtime=0))
            with m.open("x") as stream:
                stream.write(json.dumps(info, sort_keys=True) + "\n")
        info = json.loads(m.read_text())
        body = gzip.decompress(f.read_bytes())
        if info["url"] != url or info["sha256"] != sha256(body).hexdigest():
            raise ValueError("CFTC archive receipt mismatch")
        if info["status"] != 200:
            raise RuntimeError(f"Public source unavailable {url} HTTP {info['status']}")
        return info, body

    def desk(self):
        s = desk_state.Snapshot(self.raw.parent/"desk", self.cut, self.fetch)
        rev, when = s.commit("cftc-data")
        if pd.Timestamp(when) > self.cut:
            raise ValueError("No pre-cut desk publication. Preserve the original archive for replay.")
        self.head, h = s.document("cftc-data", "cftc.json", rev)
        self.hist, history = s.document("cftc-data", "hist.json", rev)
        self.rows = {r["key"]: r for r in h["rows"] if r["key"] in KEYS}
        self.codes = {self.rows[k]["code"]: k for k in KEYS}
        self.meta = h["meta"]
        self.previous = {k: history[k] for k in KEYS}
        assert max(h["d"][-1] for h in self.previous.values()) <= self.cut.date().isoformat()
        return self

    def reports(self):
        cols = ",".join([DATE, CODE, LONG, SHORT, OI])
        codes = ",".join(repr(c) for c in sorted(self.codes))
        params = {"$select": cols, "$where": f"{CODE} in({codes})", "$order": f"{DATE},{CODE}", "$limit": 50000}
        url = BASE+"?"+urlencode(params)
        self.report, body = self.get("TFF", url)
        data = pd.read_csv(io.BytesIO(body), dtype={CODE: str})
        assert len(data) < params["$limit"] and not data.duplicated([DATE,CODE]).any()
        data["asset"] = data[CODE].map(self.codes)
        data["date"] = pd.to_datetime(data[DATE], format="mixed")
        return data.loc[data["date"] <= self.cut.tz_localize(None)].copy()

# Dates are parsed from these official releases and the archived annexes.
SHUTDOWN_1 = "https://www.cftc.gov/PressRoom/PressReleases/6745-13"
SHUTDOWN_2 = "https://www.cftc.gov/PressRoom/PressReleases/7864-19"
CHANGE = "https://www.cftc.gov/PressRoom/PressReleases/9336-26"
LONG_DATE = r"([A-Z][a-z]+ [0-9]{1,2}, 20[0-9]{2})"
DAY = pd.Timedelta(days=1)


def plain(html):
    html = re.sub(r"<(script|style).*?</\1>", "", html, flags=re.I|re.S)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html))).strip()


def extract_dates(text, pattern):
    match = re.search(pattern, text)
    if not match:
        raise ValueError(f"Review CFTC schedule source for {pattern}")
    return tuple(pd.Timestamp(d) for d in match.groups())


def clocks(source, observed):
    """Weekly era. Model availability when the agency supplies no dated publication record.

    The fixed UTC time follows the desk and is conservative in daylight time.
    The latest data are restated, so historical availability remains approximate.
    """
    from pandas.tseries.holiday import USFederalHolidayCalendar

    def page(key, link):
        return source.get(key, link)[1].decode("utf-8")

    dates = pd.DatetimeIndex(sorted(set(observed)))
    archive = page("announcements",ARCHIVE)
    ann = plain(archive)
    sched = plain(page("schedule", SCHEDULE))
    change = plain(page("change", CHANGE))
    first = plain(page("shutdown1", SHUTDOWN_1))
    second = plain(page("shutdown2", SHUTDOWN_2))
    backfill, = extract_dates(ann, LONG_DATE + r": The CFTC is publishing the historical Traders in Financial Futures")
    # The current release schedule may reflect a new cadence. Do not apply
    # today's convention retrospectively, or silently treat two reports as one week.
    launch = re.search(r"Launch Date for Semiweekly Publication of the COT Report " + LONG_DATE +
                       r".*?inaugural semiweekly COT Report being released ([A-Za-z]+)\. (\d+)", change)
    if not launch:
        raise ValueError("Review CFTC reporting frequency")
    transition = pd.Timestamp(f"{launch[2]} {launch[3]}, {pd.Timestamp(launch[1]).year}")
    if dates.max() >= transition - 2*DAY or source.cut.date() >= transition.date():
        raise ValueError("Semiweekly regime requires new sampling rules. This adapter is for the weekly archive.")
    assert "3:30 p.m. Eastern time" in sched
    relevant = dates[dates >= backfill - 7*DAY]
    holidays = set(USFederalHolidayCalendar().holidays(relevant.min(), dates.max()+14*DAY))
    mourning, = extract_dates(ann, r"To honor the memory of [^,]+, " + LONG_DATE + r" is a National Day of Mourning")
    holidays.add(mourning)
    friday = {d: d + (4-d.weekday())*DAY for d in relevant}
    if any(d.weekday() not in (0,1) for d in relevant):
        raise ValueError("Unexpected report weekday")
    by_week = {v:k for k,v in friday.items()}
    assert len(by_week) == len(relevant)
    release = {}
    for d, f in friday.items():
        # At least three working days after positions and never before the Friday.
        t, n = d, 0
        while n < 3 or t < f or t in holidays or t.weekday() >= 5:
            t += DAY
            if t not in holidays and t.weekday() < 5:
                n += 1
        release[d] = t, "desk_friday" if t == f else "holiday_estimate"

    revised, trade = extract_dates(ann, LONG_DATE + r"\s*: Updated commitments reports for (\d+/\d+/\d+) were published")
    release[trade] = revised, "revised_reports"
    revised, trade = extract_dates(ann, LONG_DATE + r": Due to position reporting errors affecting several contract markets"
                                  r".{1,200}published updated commitment reports for as of date " + LONG_DATE)
    release[trade] = revised, "revised_reports_conservative_all"
    delayed, = extract_dates(ann, r"This week.s Commitments of Traders Report will be released on Monday, " + LONG_DATE)
    release[by_week[delayed-3*DAY]] = delayed, "mourning_notice"

    # The first shutdown plan gives a restart date and expected return to the
    # normal schedule, not every actual date. Suppress intervening vintages.
    restart, old = extract_dates(first, r"first report being published on " + LONG_DATE +
                                 r"\. If not for the shutdown, this report would have been published on " + LONG_DATE)
    normal, = extract_dates(first, r"report schedule by the " + LONG_DATE + r" release date")
    for d, f in friday.items():
        if old <= f <= normal:
            release[d] = (restart if f == old else normal), "shutdown_grouped"

    # The second plan explicitly specifies Tuesday/Friday backlog processing.
    old, restart = extract_dates(second, r"scheduled for release on Friday, " + LONG_DATE +
                                   r".{1,190}publish this report on Friday, " + LONG_DATE)
    assert "Tuesday and another on Friday" in second
    t = restart
    for d, f in friday.items():
        if f < old:
            continue
        if t <= f:
            break
        release[d] = t, "shutdown_plan"
        t += (4 if t.weekday() == 4 else 3)*DAY

    # Archive notices describe actual publication of each delayed weekly report.
    ion = {}
    for para in re.findall(r"<p(?:\s[^>]*)?>.*?</p>", archive, re.S|re.I):
        text = plain(para)
        if "ION" in text and "originally scheduled to be published on" in text:
            actual, old = extract_dates(text, LONG_DATE + r":.*?originally scheduled to be published on " + LONG_DATE)
            ion[by_week[old]] = actual, "agency_catchup"
    if not ion:
        raise ValueError("Missing COT catch-up notices")
    release.update(ion)
    # Most recent table supersedes the preliminary dates in the older table.
    table = next(plain(t) for t in re.findall(r"<table.*?</table>",archive,re.S|re.I)
                 if "COT Report Date Original Publish Date New Publish Date" in plain(t))
    triples = re.findall(r"(\d+/\d+/\d+)\s+(\d+/\d+/\d+)\s+(\d+/\d+/\d+)", table)
    if not triples:
        raise ValueError("Missing COT revised schedule")
    for report, _, revised in triples:
        release[pd.Timestamp(report)] = pd.Timestamp(revised), "agency_revised_schedule"

    # One timestamp per report. Exclude any event made available after the requested cutoff.
    utc_clock = pd.Timestamp(source.meta["expected_release_utc"])
    if utc_clock.utcoffset() != pd.Timedelta(0):
        raise ValueError("Expected UTC desk clock")
    offset = utc_clock - utc_clock.normalize()
    out = []
    for d in dates:
        if d not in release or release[d][0] < backfill:
            day, rule = backfill, "backfilled"
        else:
            day, rule = release[d]
        when = day.tz_localize("UTC") + offset
        out.append((d,when,rule))
    clocks = pd.DataFrame(out, columns=["date","known_utc","release_method"])
    assert clocks.known_utc.is_monotonic_increasing
    assert (clocks.date.dt.tz_localize("UTC") < clocks.known_utc).all()
    return clocks, backfill, transition

def _percentile(values):
    """Desk midrank on net contracts, endpoint included and window extrema at 0/100."""
    return round(100 * ((values < values[-1]).sum() + .5*((values == values[-1]).sum()-1))
                 / (len(values)-1), 1)


def calculate(src):
    reports = src.reports()
    availability, backfill, change = clocks(src,reports.date)
    reports = reports.merge(availability,on="date",validate="many_to_one")
    assert reports[[LONG,SHORT,OI,"asset","known_utc"]].notna().all().all()
    reports = reports.loc[reports.known_utc <= src.cut].copy()
    reports["net"] = reports[LONG] - reports[SHORT]
    n_3y = int(src.meta["windows"]["3y"])
    n_1y = int(src.meta["windows"]["1y"])
    info, tables = [], []
    for k in KEYS:
        a = reports.loc[reports.asset == k].sort_values("date").reset_index(drop=True)
        h = src.previous[k]
        check = a.set_index("date").loc[pd.to_datetime(h["d"])]
        if check.net.tolist() != h["lev"] or check[OI].tolist() != h["oi"]:
            raise ValueError(f"Desk and official holdings or open interest differ for {k}")
        # Publish ranks only after more than a calendar year and >52 observations.
        # Earlier FX data can form the historical comparison distribution after
        # the historical TFF release. Never ascribe them to an earlier information set.
        r = a.net.rolling(n_3y, min_periods=n_1y+1)
        a["pct_3y"] = r.apply(_percentile, raw=True)
        a["n_3y"] = a.index.to_series().add(1).clip(upper=n_3y)
        a["full_3y"] = a.n_3y.eq(n_3y)
        a["date_from"] = a.date.shift(n_3y-1).fillna(a.date.iloc[0])
        eligible = a.date.gt(a.date_from + pd.DateOffset(years=1)) & a.pct_3y.notna()
        emit = a.loc[eligible & a.release_method.ne("backfilled")].copy()
        emit = emit.drop_duplicates("known_utc",keep="last")
        assert emit.known_utc.is_monotonic_increasing and emit.known_utc.is_unique
        # Independent rank calculation on every retained report.
        reference = 100*(r.rank(method="average")-1)/(r.count()-1)
        assert (reference.round(1).loc[emit.index] == emit.pct_3y).all()
        latest = emit.iloc[-1]
        pulse = src.rows[k]["g"]["lev"]
        assert latest.date.strftime("%Y-%m-%d") == src.rows[k]["d"]
        assert latest.net == pulse["net"] and latest.pct_3y == pulse["p3y"]
        assert latest.known_utc == pd.Timestamp(src.meta["expected_release_utc"])
        # Independent calculation from the public desk history alone.
        w = pd.Series(h["lev"][-n_3y:])
        assert round(100*(w.rank(method="average").iloc[-1]-1)/(len(w)-1),1) == latest.pct_3y
        info.append(dict(asset=k, code=src.rows[k]["code"], first_report=a.date.iloc[0].date(),
                         last_report=latest.date.date(), first_known_utc=emit.known_utc.iloc[0],
                         first_full_utc=emit.loc[emit.full_3y,"known_utc"].iloc[0],
                         raw_reports=len(a), usable=len(emit), confirmed=len(check),
                         net=int(latest.net), rank=latest.pct_3y))
        cols = ["asset",CODE,"date","known_utc","net","pct_3y","n_3y","full_3y","release_method","date_from",OI]
        tables.append(emit[cols].rename(columns={CODE:"code","date":"report_date",OI:"oi"}))
    combined = pd.concat(tables,ignore_index=True).sort_values(["known_utc","asset"],ignore_index=True)
    return combined, pd.DataFrame(info), availability, backfill, change


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    """Write the local tape. Join backward on known_utc, never the observation label."""
    src = Sources(raw,cutoff,fetch).desk()
    tape, info, dates, backfill, change = calculate(src)
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    tape.to_csv(target/"tff.csv",index=False,lineterminator="\n")
    info.to_csv(target/"summary.csv",index=False,lineterminator="\n")
    dates.loc[dates.known_utc <= src.cut].to_csv(target/"calendar.csv",index=False,lineterminator="\n")
    receipt = {m.stem:json.loads(m.read_text()) for m in sorted(src.folder.glob("*.meta"))}
    receipt.update(desk_hist=src.hist,desk_table=src.head)
    (target/"receipts.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    (target/"cftc.md").write_text(notes(src,info,dates,backfill,change,receipt))
    return tape

def notes(src, info, dates, backfill, change, receipt):
    n, m = src.meta["windows"]["3y"], src.meta["windows"]["1y"]
    clock = pd.Timestamp(src.meta["expected_release_utc"]).strftime("%H:%M")
    start = dates.loc[dates.release_method.eq("shutdown_grouped"),"date"].min()
    later = dates.loc[dates.release_method.eq("shutdown_plan"),"date"].min()
    rows = [
        "# Historical CFTC positioning",
        "",
        f"All {info.confirmed.sum():,} overlapping leveraged-fund net positions and open-interest observations "
        f"match the [desk history]({src.hist['url']}). The latest ranks and publication clock agree "
        f"with the [public table]({src.head['url']}). An independent rolling rank reproduced all "
        f"{info.usable.sum():,} usable percentiles. Cutoff {src.cut.isoformat()}.",
        "",
        f"| Market | TFF code | First report | First usable UTC day | First full window, UTC day | Available readings | Net on {src.meta['report_date']} | Percentile |",
        "|---|---|---|---|---|---:|---:|---:|",
    ]
    for row in info.itertuples():
        rows.append(f"| {row.asset} | {row.code} | {row.first_report} | {row.first_known_utc.date()} | "
                    f"{row.first_full_utc.date()} | {row.usable:,} | {row.net:+,} | {row.rank:.1f} |")
    rows.extend([
        "", "## What is compared", "",
        f"[CFTC futures only]({src.report['url']}) supplies leveraged-fund long minus short contracts. "
        "The two US indexes use the CFTC consolidated series in E-mini equivalents. "
        "The agency combines fungible contracts and includes micros after its methodology update. "
        "Adding individual market lines would count positions twice. Positive DXY means long the dollar index. "
        "Positive EUR or JPY means long that currency against USD. Futures hedges and basis positions can obscure directional intent.",
        "",
        f"The current observation ranks against at most the last {n} weekly reports, itself included. "
        f"Each window requires more than {m} observations spanning more than one calendar year. The percentile is "
        "100 × (average rank − 1) / (count − 1), rounded to one decimal. "
        "Early partial windows carry their counts and a false `full_3y` flag.",
        "",
        "## When positions were knowable", "",
        f"- Join backward on `known_utc`. The routine clock follows the [desk calculation](../../../cftc_live/build.py) "
        f"at {clock} UTC on Friday, at least three federal business days after the position date. "
        f"This is conservative during daylight time. The [agency schedule]({SCHEDULE}) uses 15:30 Eastern. "
        "A federal holiday can shift the routine estimate.",
        f"- The [special announcements]({ARCHIVE}) date the historical TFF publication to {backfill.date()}. "
        "Backfilled FX observations contribute only to comparison windows available from that release. "
        "The same archive supplies the revised backlog table, individual delayed releases, mourning closures "
        "and selected report corrections.",
        f"- During the [shutdown beginning in {start.year}]({SHUTDOWN_1}), the first catch-up report enters "
        "at the announced restart. The intervening reports enter together on the expected normal release day. "
        f"During the [shutdown beginning in {later.year}]({SHUTDOWN_2}), the model uses the announced Tuesday/Friday plan. "
        "Only the latest report per asset at any one timestamp is retained.",
        "- These are reconstructed publication times. The official archive is revised and does not supply every "
        "original vintage. The data are suitable for dated context, with uncertainty near delays and revisions. "
        "Check report age around long closures.",
        f"- This historical panel ends before the [change to twice-weekly reporting]({CHANGE}) announced for "
        f"{change.date()}. A rolling {n}-report window would no longer span three years. The reader stops at that change.",
        "",
        "## Receipts", "",
        "The [Python reader](../code/history_cftc.py) saves its cutoff-specific archive outside the checkout. "
        "The later download time differs from the report and modeled publication dates.",
        "",
        "| Source | Retrieved UTC | SHA-256 |", "|---|---|---|",
    ])
    for key, r in sorted(receipt.items()):
        rows.append(f"| [{key}]({r['url']}) | {r['retrieved_utc']} | `{r['sha256']}` |")
    return "\n".join(rows)+"\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--target", type=Path, required=True)
    p.add_argument("--cutoff", type=pd.Timestamp, required=True)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--notes", type=Path)
    args = p.parse_args()
    build(args.raw, args.target, args.cutoff, args.fetch)
    if args.notes:
        args.notes.parent.mkdir(parents=True,exist_ok=True)
        args.notes.write_bytes((args.target/"cftc.md").read_bytes())
