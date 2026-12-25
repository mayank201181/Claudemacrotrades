"""Descriptive Fed, ECB and NBER context. No instrument prices or payoffs.

Run with --fetch in a new raw folder. Reuse the same snapshot without --fetch
for offline reconstruction. Inputs are effective dates and completed monthly
averages. USREC labels are retrospective, never used for neighbor selection.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
from html import unescape
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

if __package__:
    from .backdrop_index import CALENDAR, cycle_flags, monthly_phase, transitions
else:
    from backdrop_index import CALENDAR, cycle_flags, monthly_phase, transitions

URLS = {
    "fed_older": "https://www.federalreserve.gov/monetarypolicy/openmarket_archive.htm",
    "fed_latest": "https://www.federalreserve.gov/monetarypolicy/openmarket.htm",
    "ecb": "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?format=csvdata",
    "h15_full": "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip",
    "fred_cycle": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=USREC",
}
FRED = "https://fred.stlouisfed.org/data/"
HERE = Path(__file__).resolve().parents[1]


def _digest(body):
    return sha256(body).hexdigest()


def _archive(root, cutoff, fetch):
    root.mkdir(parents=True, exist_ok=True)
    files = root / "files"
    files.mkdir(exist_ok=True)
    ledger = root / "sources.csv"
    if not ledger.exists() and fetch:
        records = []
        for name, url in URLS.items():
            probe = root / "probe" / name
            if probe.exists():
                rec = pd.read_csv(probe.with_suffix(".csv")).iloc[0]
                body = probe.read_bytes()
                if rec.url != url or rec.sha256 != _digest(body):
                    raise ValueError("Probe receipt mismatch " + name)
                stamp, status = rec.retrieved_utc, rec.status
            else:
                try:
                    response = requests.get(url, timeout=70)
                    status, body = response.status_code, response.content
                except requests.RequestException:
                    if name != "fred_cycle":
                        raise
                    status, body = "unavailable", b""
                stamp = datetime.now(timezone.utc).isoformat()
            if str(status) != "200" and name != "fred_cycle":
                raise ValueError(f"{name} response {status}")
            (files / name).write_bytes(body)
            records.append(dict(path="files/" + name, url=url, status=status,
                                sha256=_digest(body), retrieved_utc=stamp,
                                as_of=cutoff.isoformat(), calendar_sha256=_digest(CALENDAR.read_bytes())))
        pd.DataFrame(records).to_csv(ledger, index=False)
    records = pd.read_csv(ledger, dtype=str)
    if dict(zip(records.path, records.url)) != {"files/"+k:v for k,v in URLS.items()}:
        raise ValueError("Unexpected backdrop source list")
    for row in records.itertuples():
        if _digest((root / row.path).read_bytes()) != row.sha256:
            raise ValueError("Source hash mismatch " + row.path)
        if pd.Timestamp(row.as_of) != cutoff or row.calendar_sha256 != _digest(CALENDAR.read_bytes()):
            raise ValueError("Use a new raw directory for a new cutoff or calendar")
    if (root / "index").exists():
        # Optional original FRED text. Only the phase transitions enter Git.
        if transitions(root / "index").to_csv(index=False) != CALENDAR.read_text():
            raise ValueError("Archived FRED calendar mismatch")
    return files, records


def _fed(path, end):
    rows = []
    for name in ("fed_older", "fed_latest"):
        doc = (path / name).read_text(encoding="utf-8-sig")
        for year, table in re.findall(r"<h4>\s*(\d{4})\s*</h4>.*?<tbody>(.*?)</tbody>", doc, re.S):
            for row in re.findall(r"<tr.*?>(.*?)</tr>", table, re.S):
                values = [unescape(re.sub("<[^>]*>", "", v)).strip()
                          for v in re.findall(r"<td.*?>(.*?)</td>", row, re.S)]
                when, increase, decrease, level = values
                stamp = year + " " + re.match(r"\w+ \d+", when)[0]
                date = pd.to_datetime(stamp, format="%Y %B %d")
                if date > end:
                    continue
                rate = float(re.findall(r"\d+(?:\.\d+)?", level)[-1])
                quoted = [int((re.findall(r"\d+", v) or ["0"])[0]) for v in (increase, decrease)]
                rows.append((date, rate, np.sign(quoted[0] - quoted[1])))
    out = pd.DataFrame(rows, columns=["date", "rate", "direction"]).sort_values("date").set_index("date")
    if not out.index.is_unique or not out.direction.isin([-1, 1]).all():
        raise ValueError("Unexpected US change rows")
    if not np.array_equal(np.sign(out.rate.diff().iloc[1:]), out.direction.iloc[1:]):
        raise ValueError("Fed target movement disagrees with published action")
    return out


def _ecb(path, end):
    frame = pd.read_csv(path / "ecb", parse_dates=["TIME_PERIOD"])
    if set(frame.KEY) != {"FM.D.U2.EUR.4F.KR.DFR.LEV"}:
        raise ValueError("Unexpected ECB series")
    rate = frame.set_index("TIME_PERIOD").OBS_VALUE.sort_index().loc[:end]
    if not rate.index.is_unique or rate.isna().any():
        raise ValueError("Invalid deposit-facility target series")
    # The first observed level is a seed. No policy decision at inception is inferred.
    moves = rate[rate.diff().ne(0)].rename("rate").to_frame()
    moves.index.name = "date"
    moves["direction"] = np.sign(moves.rate.diff().fillna(0))
    return moves, rate.index.max()


def _funds(path):
    with ZipFile(path / "h15_full") as z, z.open("H15_data.xml") as stream:
        for _, node in ET.iterparse(stream):
            if not node.tag.endswith("}Series"):
                continue
            if node.get("SERIES_NAME") == "RIFSPFF_N.M":
                obs = [(x.get("TIME_PERIOD"), float(x.get("OBS_VALUE"))) for x in node.findall("{*}Obs")
                       if x.get("OBS_STATUS") == "A"]
                index = pd.DatetimeIndex([d for d, v in obs])
                if not index.is_month_end.all():
                    raise ValueError("H.15 dates no longer month-end")
                return monthly_phase(pd.Series([v for d, v in obs], index=index.to_period("M").to_timestamp()))
            node.clear()
    raise ValueError("Missing H.15 effective funds monthly series")


def _policy_files(path, target, end):
    fed = _fed(path, end)
    ecb, last = _ecb(path, end)
    pd.concat([data[["rate"]].assign(bank=bank) for bank, data in (("Fed",fed),("ECB",ecb))]).reset_index()[
        ["date","bank","rate"]].to_csv(target / "policy.csv", index=False, float_format="%.12g")
    return fed, ecb, last


def _recessions(path, ledger, published, through, end):
    """Use a refreshed FRED USREC vector where available, otherwise the dated cache."""
    row = ledger.set_index("path").loc["files/fred_cycle"]
    if row.status == "200":
        data = pd.read_csv(path / "fred_cycle", na_values=["."])
        values = pd.Series(data["USREC"].to_numpy(), index=pd.to_datetime(data.iloc[:, 0])).dropna()
        if not values.index.equals(pd.date_range(values.index.min(), values.index.max(), freq="MS")):
            raise ValueError("Incomplete USREC download")
        if values.index.max() + pd.offsets.MonthEnd(0) >= through and values.index.min() <= published.index.min():
            fresh = cycle_flags(values)
            return fresh, min(fresh.index.max() + pd.offsets.MonthEnd(0), end), "FRED CSV"
    return published, min(through, end), "Indexed FRED table"


def _campaign(frame, dates, previous):
    effective = frame.direction.reindex(dates, method="ffill")
    last = pd.Series(frame.index, index=frame.index).reindex(dates, method="ffill")
    elapsed = (dates.to_series() - last).dt.days
    result = effective.map({1: "Hiking", -1: "Cutting", 0: "Initial"})
    return result.mask(elapsed >= 180, "Hold").fillna(previous)


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    """Prepare a daily descriptive lookup for the full observed historical interval."""
    raw, target, cutoff = Path(raw), Path(target), pd.Timestamp(cutoff).tz_convert("UTC")
    end = cutoff.tz_localize(None).normalize()
    target.mkdir(exist_ok=True, parents=True)
    path, records = _archive(raw, cutoff, fetch)
    fed, ecb, last_ecb = _policy_files(path, target, end)
    funds = _funds(path)
    calendar = pd.read_csv(CALENDAR, parse_dates=["date", "through"])

    def source(code):
        f = calendar[calendar.series == code].set_index("date").sort_index()
        if f.through.nunique() != 1 or not f.index.is_unique:
            raise ValueError("Invalid transition dates")
        return f.phase, f.through.iloc[0]

    old, old_end = source("M13009USM156NNBR")
    nber, nber_end = source("USREC")
    nber, nber_end, origin = _recessions(path, records, nber, nber_end, end)
    if funds.index.min() > old_end or fed.index.min() > funds.index.max():
        raise ValueError("Gap in Federal Reserve proxies")
    days = pd.date_range(old.index.min(), end, name="date")
    prior = old.reindex(days, method="ffill")
    prior.update(funds.reindex(days, method="ffill"))
    panel = pd.DataFrame(index=days)
    panel["fed"] = _campaign(fed, days, prior)
    panel["ecb"] = _campaign(ecb, days, "Pre-ECB")
    panel.loc[panel.index > last_ecb, "ecb"] = "Unavailable"
    panel["recession"] = nber.reindex(days, method="ffill").where(days <= nber_end, "Unconfirmed")
    if panel.isna().any().any():
        raise ValueError("Missing backdrop label")
    panel.to_csv(target / "backdrop.csv")

    rows = []

    def describe(key, src, status, detail, first, last):
        rows.append(dict(asset=key, source=src, status=status, detail=detail,
                         first=first.date(), last=last.date(), n=int(days.to_series().between(first, last).sum())))

    day = pd.Timedelta(days=1)
    describe("Fed discount proxy", FRED+"M13009USM156NNBR", "proxy",
             "New York Fed discount rate. Prior complete month versus three months earlier.",
             old.index.min(), funds.index.min()-day)
    describe("Fed funds proxy", URLS["h15_full"], "proxy",
             "H.15 RIFSPFF_N.M. Prior complete month versus three months earlier.",
             funds.index.min(), fed.index.min()-day)
    describe("Fed policy", URLS["fed_latest"], "effective",
             f"{len(fed)} effective target changes, point then upper bound. Includes the Board archive.",
             fed.index.min(), end)
    describe("ECB policy", URLS["ecb"], "effective",
             f"Deposit rate. Initial level and {len(ecb)-1} effective changes. Pre-ECB flagged.",
             ecb.index.min(), last_ecb)
    describe("NBER cycle", FRED+"USREC", "retrospective",
             f"{origin}. Unconfirmed after published series. Labels describe dates retrospectively.",
             max(days.min(),nber.index.min()), nber_end)
    pd.DataFrame(rows).to_csv(target / "coverage_backdrop.csv", index=False)
    records.to_csv(target / "sources_backdrop.csv", index=False)


@lru_cache(maxsize=3)
def _lookup(path, stamp):
    return pd.read_csv(path, index_col="date", parse_dates=["date"])


def phases(target: Path, dates: pd.DatetimeIndex) -> pd.DataFrame:
    """Return labels in the input order, preserving repeated dates and timezone labels."""
    path = Path(target) / "backdrop.csv"
    data = _lookup(path, path.stat().st_mtime_ns)
    dates = pd.DatetimeIndex(dates)
    rows = data.reindex(dates.tz_localize(None).normalize(), fill_value="Unavailable")
    rows.index = dates
    return rows


def describe_snapshot(raw, target):
    """Generate the public provenance note from the archived source receipts."""
    counts = pd.read_csv(target / "coverage_backdrop.csv").set_index("asset")
    ledger = pd.read_csv(target / "sources_backdrop.csv").set_index("path")
    daily = pd.read_csv(target / "backdrop.csv", parse_dates=["date"]).set_index("date")
    official = pd.read_csv(target / "policy.csv", parse_dates=["date"])
    if daily.index.has_duplicates or daily.isna().any().any():
        raise ValueError("Invalid daily lookup")
    if not daily.index.equals(pd.date_range(daily.index.min(), daily.index.max())):
        raise ValueError("Incomplete calendar coverage")
    if not phases(target, daily.index[::-1]).equals(daily.iloc[::-1]):
        raise ValueError("Lookup order mismatch")
    names = ["Fed discount proxy", "Fed funds proxy", "Fed policy", "ECB policy"]
    spans = [f'{counts.at[name, "first"]} to {counts.at[name, "last"]}' for name in names]
    published = counts.at["NBER cycle", "last"]
    dates = official.groupby("bank").size()
    post = daily.loc[daily.index > pd.Timestamp(published)]
    if not post.recession.eq("Unconfirmed").all():
        raise ValueError("USREC outside published history")
    reason = pd.read_csv(raw / "probe" / "nber.csv").status.iloc[0]
    codes = ["ny_disc", "usrec", "usrec_end"]
    receipts = "\n".join(f'| {key}.txt | `{_digest((raw/"index"/(key+".txt")).read_bytes())}` |'
                         for key in codes)
    text = f"""# Reading the episode backdrop

These labels describe the endpoint of a matched path. They play no part in selecting it. The daily lookup spans {daily.index.min().date()} through {daily.index.max().date()}. Counts in the backdrop coverage rows refer to calendar days.

**Fed and ECB.** After a target increase the label is *Hiking*, after a decrease *Cutting*. It becomes *Hold* once 180 calendar days have elapsed without a further move. A change takes effect on the date in the official rate history. That can be later than the announcement. The clock does not infer meetings, intentions or market pricing.

| Effective coverage | Measure |
|---|---|
| {spans[0]} | [New York Fed discount rate]({FRED}M13009USM156NNBR), a historical proxy |
| {spans[1]} | [Federal Reserve H.15 effective funds rate]({URLS["h15_full"]}), series RIFSPFF_N.M, a market-rate proxy |
| {spans[2]} | [Fed target]({URLS["fed_latest"]}) and [archive]({URLS["fed_older"]}), point then upper bound, {dates.Fed} changes |
| {spans[3]} | [ECB deposit facility]({URLS["ecb"]}), initial level and {dates.ECB-1} changes |

- Proxy labels use the prior completed month's average minus the average three months earlier. At least +25 bp is *Hiking (proxy)*, at most −25 bp is *Cutting (proxy)*, otherwise *Hold (proxy)*. This is a retrospective description of rates. The proxy can move without a central bank decision. It never creates a policy event.
- *Pre-ECB* covers dates before the deposit series starts. *Initial* denotes the opening level before any change. A shift in the deposit corridor can alter the label even when the refinancing rate is unchanged. Earlier Fed target dates also predate systematic public announcements.

**US cycle.** [FRED USREC]({FRED}USREC) applies the NBER chronology from the month after each peak through the trough month. All dates within a month have the same label. These are retrospective classifications. The committee often announced them later. The latest published month ends {published}. Later dates are *Unconfirmed*. An expansion label near the end of the series remains subject to redating.

## Data provenance

Direct NBER access returned HTTP {reason} and the FRED CSV service returned HTTP {ledger.at["files/fred_cycle","status"]}. Publicly indexed copies of the two FRED tables above supplied the archived monthly observations. [The parser](code/backdrop_index.py) checks the complete date ranges and produces [phase changes only](code/backdrop_calendar.csv). [The refresh](code/backdrop.py) accepts a newer complete USREC series from FRED when available. Otherwise it retains the published cutoff. The direct Fed and ECB files have SHA-256 receipts in the working archive.

| Indexed FRED text | SHA-256 |
|---|---|
{receipts}
"""
    (HERE / "backdrop_notes.md").write_text(text)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--raw", type=Path, required=True)
    cli.add_argument("--target", type=Path, required=True)
    cli.add_argument("--cutoff", type=pd.Timestamp, required=True)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--notes", action="store_true", help="Write the original archive source note")
    args = cli.parse_args()
    build(args.raw, args.target, args.cutoff, args.fetch)
    if args.notes:
        describe_snapshot(args.raw, args.target)
    print(pd.read_csv(args.target / "coverage_backdrop.csv").to_string(index=False))
