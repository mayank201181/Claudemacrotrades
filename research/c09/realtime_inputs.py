"""Rebuild US macro inputs privately. No event tests or market levels in Git.

With C08 extracted at WORK/research/c08, run
    python research/c09/realtime_inputs.py --work WORK [--offline]
Raw inputs live in WORK/usmacro, outputs in WORK/inputs. Direct FRED and ALFRED
returned HTTP 503 in Cloud. The public text reader returned the same URLs as
stamped CSV. To import such captures, pass --text FILE (repeatable) with sections
beginning "URL: https://..." on their own lines. No API keys or logins.
The receipt binds CSV after stripping text-reader wrappers and normalizing LF.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
C08 = "8846f188b0bd13b90871bacee41f002330182bb3"
CUT = pd.Timestamp("2026-12-16")
AL = "https://alfred.stlouisfed.org/"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
REGIONAL = ("GACDFSA066MSFRBPHI", "NOCDFSA066MSFRBPHI", "GACDISA066MSFRBNY",
            "NOCDISA066MSFRBNY", "BACTSAMFRBDAL", "VNWOSAMFRBDAL")
COLS = ["series", "date", "available", "value", "eligible"]
RECEIPT = ROOT / "realtime_sources.csv"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dates_in(text):
    return sorted(set(re.findall(r"(?m)^\d{4}-\d\d-\d\d$", text.replace("\r", ""))))


def graph_csv(text, column):
    """Reject a redirected series, an unstamped vintage or truncated text."""
    body = text.replace("\r", "").lstrip("\ufeff")
    m = re.search(r"(?m)^observation_date," + re.escape(column) +
                  r"\n(?:\d{4}-\d\d-\d\d,[-.\d]*\n?)+", body)
    if not m or "[Showing characters" in body:
        raise ValueError(f"Incomplete response for {column}")
    return (m[0].strip() + "\n").encode()


class Sources:
    """Replays require every frozen file. A changed upstream series must be investigated."""

    def __init__(self, work, offline, captures, record):
        self.c08 = work / "research" / "c08"
        self.raw = work / "usmacro"
        self.raw.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.rows = {}
        self.pins = {} if record else {
            row["file"]: row for row in csv.DictReader(RECEIPT.read_text().splitlines())
        }
        self.captures = {}
        for path in captures:
            for block in re.split(r"(?m)^URL: ", path.read_text())[1:]:
                url, _, text = block.partition("\n")
                self.captures[url.strip()] = text

    def add(self, name, url, fmt, data):
        row = {"file": name, "url": url, "format": fmt, "sha256": digest(data)}
        if self.pins and self.pins.get(name) != row:
            raise ValueError(f"Changed source {name}. Recover the pinned capture before replay.")
        self.rows[name] = row

    def c08_file(self, name):
        url = f"https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/{C08}/research/c08/{name}"
        self.add("c08/" + name, url, "bytes", (self.c08 / name).read_bytes())

    def get(self, name, url, column=None):
        path = self.raw / name
        if not path.exists():
            if url in self.captures:
                data = self.captures[url].encode()
            elif self.offline:
                raise FileNotFoundError(path)
            else:
                response = requests.get(url, timeout=90)
                response.raise_for_status()
                data = response.content
            if column:
                data = graph_csv(data.decode(), column)
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
        data, fmt = path.read_bytes(), "bytes"
        if column:
            data, fmt = graph_csv(data.decode(), column), "CSV LF"
            if path.read_bytes().replace(b"\r", b"") != data:
                raise ValueError(f"Unexpected text around {name}")
        elif name == "al_dates":
            data = ("\n".join(d for d in dates_in(data.decode()) if d <= str(CUT.date())) + "\n").encode()
            fmt = "release dates through cut LF"
        elif name == "g17dates":
            data = ("\n".join(board_dates(path).strftime("%Y-%m-%d")) + "\n").encode()
            fmt = "Board dates through cut LF"
        elif name in ("g20251203", "g20251223"):
            marker = "in September after" if name.endswith("03") else "both October and November"
            if marker not in data.decode():
                raise ValueError("G.17 catch-up coverage changed")
            data, fmt = marker.encode(), "G.17 catch-up phrase"
        self.add(name, url, fmt, data)
        return path


def board_dates(path):
    found = re.findall(r"\d{1,2}-[A-Za-z]+-\d{4}", path.read_text())
    ix = pd.DatetimeIndex(pd.to_datetime(found, format="%d-%B-%Y", errors="coerce"))
    return ix.dropna().unique().sort_values().intersection(pd.date_range("1900-01-01", CUT))


def alfred(src):
    """Only references beyond the prior high-water mark, both IP legs in that issue."""
    days = dates_in(src.get("al_dates", AL + "release/downloaddates?ff=txt&rid=13").read_text())
    board = board_dates(src.raw / "g17dates")
    high, rows, used, revisions = None, [], set(), 0
    for day in (d for d in days if d <= str(CUT.date())):
        stamp = pd.Timestamp(day)
        start = (stamp.to_period("M") - 16).start_time.date()
        url = AL + f"graph/alfredgraph.csv?id=INDPRO&vintage_date={day}&cosd={start}"
        path = src.get(f"vintages/{day}.csv", url, "INDPRO_" + day.replace("-", ""))
        obs = {}
        for date, value in list(csv.reader(path.read_text().splitlines()))[1:]:
            if value in ("", "."):
                continue
            ref = pd.Period(date, "M")
            if ref in obs or ref >= stamp.to_period("M") or float(value) <= 0:
                raise ValueError(f"Bad reference in {day}")
            obs[ref] = float(value)
        end = max(obs)
        if high is not None and end <= high:
            revisions += 1
            continue
        issue = stamp
        if stamp >= board.min():
            issue = board[board.get_indexer([stamp], method="nearest")[0]]
            if abs((stamp - issue).days) > 6 or issue in used:
                raise ValueError(f"Ambiguous release week {day}")
            used.add(issue)
        first = high + 1 if high is not None else end
        for ref in pd.period_range(first, end, freq="M"):
            # A delayed two-month publication can legitimately share one date.
            yoy = 100 * (obs[ref] / obs[ref - 12] - 1)
            rows.append(("IP_ALFRED", ref.end_time.normalize(), max(stamp, issue), yoy, 1))
        high = end
    if set(board) != used or revisions != 28 or len(rows) != 1200:
        raise ValueError("Incomplete first-release history")
    return pd.DataFrame(rows, columns=COLS)


def c08_inputs(src):
    """Rebuild C08 values on its unchanged reference, eligibility and availability ledger."""
    for name in ("macro_dates.csv.gz", "macro_sources.csv", "macro_documents.csv",
                 "macro_data.py", "macro_fetch.py"):
        src.c08_file(name)
    sources = pd.read_csv(src.c08 / "macro_sources.csv").set_index("file")
    for name in ("g17dates", "govrevdata", "g20251203", "g20251223", "oecdkh",
                 "pmi-historical.json", "pmi-curated.json", "pmi-wayback.json",
                 "pmi-subindices-wayback.json"):
        path = src.get(name, sources.at[name, "source"])
        if not name.startswith(("g17dates", "g2025")) and digest(path.read_bytes()) != sources.at[name, "sha256"]:
            raise ValueError(f"Original C08 bytes required for {name}")
    ledger = pd.read_csv(src.c08 / "macro_dates.csv.gz", parse_dates=["date", "available"])
    ledger = ledger[ledger.series.isin(["IP_USA", "PMI_USA"])].copy()
    # Use the original C08 code for 12 chained first growth estimates.
    sys.path.insert(0, str(src.c08))
    import macro_data
    macro_data.CACHE = src.raw
    first = macro_data.fed_ip().set_index("date")
    ip = ledger[ledger.series.eq("IP_USA")].copy()
    assert first.available.equals(ip.loc[ip.eligible.eq(1)].set_index("date").available)
    older = pd.read_csv(src.raw / "oecdkh").query("REF_AREA == 'USA'")
    older.index = pd.PeriodIndex(older.TIME_PERIOD, freq="M")
    yoy = 100 * (older.OBS_VALUE / older.OBS_VALUE.reindex(older.index - 12).to_numpy() - 1)
    ip["value"] = ip.date.map(first.value).where(ip.eligible.eq(1), ip.date.dt.to_period("M").map(yoy))

    def pmi(key):
        source = json.loads((src.raw / f"pmi-{key}.json").read_text())
        frame = pd.DataFrame(source["observations"])
        frame.index = pd.to_datetime(frame.date) + pd.offsets.MonthEnd(0)
        return frame.sort_index()

    archive, hand, old = pmi("wayback"), pmi("curated"), pmi("historical")
    same = archive.index.intersection(hand.index)
    assert archive.value[same].equals(hand.value[same])
    values = old.value.combine_first(archive.value.combine_first(hand.value))
    # ISM and PR Newswire are off the network list. C08's archived source titles
    # carry seven original prints, including the last one absent from Bellwether.
    docs = pd.read_csv(src.c08 / "macro_documents.csv")
    for doc in docs[docs.file.str.fullmatch(r"us\d{6}\.md")].itertuples():
        ref = pd.Period(doc.file[2:8], freq="M").end_time.normalize()
        match = re.search(r"pmi-at-(\d{2})-?(\d)-[a-z]", doc.source)
        if not match or doc.source not in set(ledger.loc[ledger.date.eq(ref), "source"]):
            raise ValueError(f"Unverified ISM title for {ref.date()}")
        value = float(match[1] + "." + match[2])
        if ref in values and values.at[ref] != value:
            raise ValueError("Conflicting first-print evidence")
        values.at[ref] = value
    headline = ledger[ledger.series.eq("PMI_USA")].copy()
    headline["value"] = headline.date.map(values)
    components = pmi("subindices-wayback")
    assert components.composite.equals(archive.value)
    captures = pd.to_datetime(components.sourceUrl.str.extract(r"/web/(\d{8})", expand=False), format="%Y%m%d")
    available = pd.concat([captures + pd.Timedelta(days=1),
                           pd.Series(components.index + pd.Timedelta(days=8), index=components.index)], axis=1).max(axis=1)
    terms = [ip[COLS], headline[COLS]]
    for field, name in (("newOrders", "ORDERS_USA"), ("production", "PRODUCTION_USA"),
                        ("employment", "EMPLOYMENT_USA"), ("supplierDeliveries", "SUPPLIERS_USA"),
                        ("inventories", "INVENTORIES_USA")):
        terms.append(pd.DataFrame(dict(series=name, date=components.index, available=available,
                                       value=components[field], eligible=1)))
    return pd.concat(terms, ignore_index=True)


def fred(src):
    surveys, broad = [], []
    for symbol in REGIONAL:
        url = FRED + symbol + "&coed=2026-12-16"
        path = src.get(symbol + ".csv", url, symbol)
        rows = pd.read_csv(path, parse_dates=["observation_date"], na_values=".").dropna()
        end = rows.observation_date + pd.offsets.MonthEnd(0)
        surveys.append(pd.DataFrame(dict(series=symbol, date=end, available=end + pd.Timedelta(days=7),
                                         value=rows[symbol], eligible=0)))
    for y in range(2006, 2027, 5):
        end = min(str(CUT.date()), f"{y + 4}-12-31")
        url = FRED + f"DTWEXBGS&cosd={y}-01-01&coed={end}"
        path = src.get(f"DTWEXBGS_{y}.csv", url, "DTWEXBGS")
        broad.append(pd.read_csv(path, parse_dates=["observation_date"], na_values=".").dropna())
    df = pd.concat(broad).rename(columns={"observation_date": "date"})
    assert len(df) == 5250 and df.date.is_unique and df.date.is_monotonic_increasing
    assert df.date.le(CUT).all() and df.DTWEXBGS.gt(0).all()
    return pd.concat(surveys, ignore_index=True), df


def auxiliaries(src, base):
    """Separate descriptive survey histories. No calendar proxy enters the strict series.

    ISM and the Richmond Fed are off-list. The FF file is C02's pinned calendar.
    The second source is the Investing release archive pinned in C03, UTC+8.
    Their archived 'actual' fields can have later corrections. Preserve every
    C08 subindex observation and its conservative capture clock where available.
    """
    raw = "https://raw.githubusercontent.com/"
    ff = src.get("gb_events.csv", raw + "amedrycki/ForexFactoryScraper/"
                 "708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv")
    historical = src.get("lbdata.csv", raw + "NarekOhanyan/papers/"
                         "b44eabf103c65e9c3364523fb1a72e6ac6a6c5c6/Bernanke_et_al_2005/data/in/lbdata.csv")
    old = pd.read_csv(historical)
    old.index = pd.to_datetime(old.sasdate, format="%YM%m").dt.to_period("M")
    assert old.index.equals(pd.period_range("1959-01", "2001-08", freq="M"))

    def reference(series):
        df = base.loc[base.series.eq(series)].copy()
        return df.set_index(df.date.dt.to_period("M"))

    # Validate the month convention of the replication file against the C08
    # manufacturing history before taking its orders, employment and prices.
    headline = reference("PMI_USA")
    assert old.NAPM.eq(headline.value.reindex(old.index)).all()
    rich = "Richmond Manufacturing Index"
    pmi, prices = "ISM Manufacturing PMI", "ISM Manufacturing Prices"
    orders, jobs = "ISM Manufacturing New Orders Index", "ISM Manufacturing Employment"
    tapes = {rich: {}, pmi: {}, prices: {}}
    with ff.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.reader(file):
            if len(row) < 5 or row[1] != "USD" or row[3] not in tapes or not row[4]:
                continue
            day = pd.Timestamp(row[0]).tz_convert("America/New_York").tz_localize(None).normalize()
            ref = day.to_period("M") - int(row[3] != rich)
            assert ref not in tapes[row[3]] and day <= CUT
            tapes[row[3]][ref] = day, float(row[4])
    assert [len(tapes[key]) for key in (rich, pmi, prices)] == [239, 240, 240]
    assert all(tapes[pmi][ref][1] == r.value and tapes[pmi][ref][0] <= r.available
               for ref, r in headline.loc[headline.eligible.eq(1)].iterrows())

    second = {key: {} for key in (rich, pmi, prices, orders, jobs)}
    archive = raw + "yiyousiow000814/XAUUSD-Calendar-Agent/ae0ec72cdc79430b0e806a719496c33c7fded4a3/"
    for year in range(2007, 2027):
        file = src.get(f"calendar-{year}.csv", archive + f"data/Economic_Calendar/{year}/{year}_calendar.csv")
        with file.open(encoding="utf-8-sig", newline="") as handle:
            for line in csv.DictReader(handle):
                if line["Cur."] != "USD" or not line["Actual"]:
                    continue
                title = re.fullmatch(r"(.*?)(?:\s+\(([A-Z][a-z]{2})\))?", line["Event"].strip())
                if not title or title[1] not in second:
                    continue
                key = title[1]
                stamp = pd.Timestamp(line["Date"] + " " + line["Time"], tz="Asia/Singapore")
                local = stamp.tz_convert("America/New_York").tz_localize(None)
                placeholder = local.hour < 9
                if placeholder:
                    # A monthly backfill has a fixed date and dummy time. Its
                    # month tag is usable, its purported timestamp is not.
                    if key not in (jobs, orders):
                        continue
                    assert local.day == 1 and line["Time"] == "17:00" and title[2]
                ref = local.to_period("M") - int(key != rich)
                assert not title[2] or title[2] == ref.strftime("%b")
                assert ref not in second[key] and local.normalize() <= CUT
                if key in (orders, jobs) and not placeholder:
                    assert local.normalize() == tapes[pmi][ref][0]
                second[key][ref] = (None if placeholder else local.normalize(), float(line["Actual"]))
    mismatches = set()
    for key, total in ((rich, 220), (pmi, 171), (prices, 170)):
        assert len(second[key]) == total
        for ref, (day, value) in second[key].items():
            assert day == tapes[key][ref][0]
            if value != tapes[key][ref][1]:
                mismatches.add((key, str(ref)))
    assert mismatches == {(rich, "2008-06"), (rich, "2022-06")}

    rows = []

    def add(name, ref, value, date):
        rows.append((name, ref.end_time.normalize(), date, value, 0))

    ids = {rich: "RICHMOND_USA", prices: "ISM_PRICES_USA", pmi: "PMI_FF_USA",
           orders: "ORDERS_HISTORY_USA", jobs: "EMPLOYMENT_HISTORY_USA"}
    for key, column in ((orders, "NAPMNOI"), (jobs, "NAPMEI"), (prices, "NAPMPRI")):
        assert old[column].between(0, 100).all()
        for ref, value in old[column].items():
            add(ids[key], ref, value, (ref + 2).start_time)
    for key, history in tapes.items():
        for ref, (day, value) in history.items():
            if (key, str(ref)) in mismatches:
                continue
            if key == rich:
                day = ref.end_time.normalize() + pd.Timedelta(days=7)
            add(ids[key], ref, value, day)
    for key, direct in ((orders, "ORDERS_USA"), (jobs, "EMPLOYMENT_USA")):
        known = reference(direct)
        overlap = known.index.intersection(second[key])
        assert len(overlap) == 80
        assert all(known.at[ref, "value"] == second[key][ref][1] for ref in overlap)
        for ref, (day, value) in second[key].items():
            if ref in known.index:
                continue
            available = ((ref + 2).start_time if day is None
                         else max(day, ref.end_time.normalize() + pd.Timedelta(days=8)))
            add(ids[key], ref, value, available)
        for ref, item in known.iterrows():
            add(ids[key], ref, item.value, item.available)
    extra = pd.DataFrame(rows, columns=COLS).sort_values(["series", "date"])
    extra["available"] = extra.groupby("series").available.cummax()
    assert not extra.duplicated(["series", "date"]).any()
    assert extra.date.le(extra.available).all() and extra.available.le(CUT).all()
    assert np.isfinite(extra.value).all()
    return extra


def run():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work", type=Path, required=True)
    cli.add_argument("--offline", action="store_true")
    cli.add_argument("--text", action="append", type=Path, default=[])
    cli.add_argument("--record", action="store_true", help="Write the initial public hash receipt")
    args = cli.parse_args()
    work = args.work.resolve()
    if work.is_relative_to(ROOT.parents[1]):
        raise ValueError("Private work directory must be outside Git")
    src = Sources(work, args.offline, args.text, args.record)
    base = c08_inputs(src)
    ip = alfred(src)
    regional, broad = fred(src)
    extra = auxiliaries(src, base)
    monthly = pd.concat([base, ip, regional], ignore_index=True)[COLS]
    monthly = monthly[monthly.available <= CUT].sort_values(["series", "date"])
    assert not monthly.duplicated(["series", "date"]).any() and not monthly.isna().any().any()
    assert monthly.date.dt.is_month_end.all() and monthly.date.le(monthly.available).all()
    assert np.isfinite(monthly.value).all()
    data = {"usmacro.csv": monthly.to_csv(index=False, float_format="%.12g").encode(),
            "usmacro_extra.csv": extra.to_csv(index=False, float_format="%.12g").encode(),
            "broad.csv": broad.to_csv(index=False).encode()}
    for name, payload in data.items():
        src.add("inputs/" + name, "", "derived CSV LF", payload)
    if args.record:
        pd.DataFrame(src.rows.values()).sort_values("file").to_csv(RECEIPT, index=False)
    elif src.pins.keys() != src.rows.keys():
        raise ValueError("Source list changed")
    (work / "inputs").mkdir(exist_ok=True)
    for name, payload in data.items():
        target = work / "inputs" / name
        if not target.exists() or target.read_bytes() != payload:
            target.write_bytes(payload)
    print(monthly.groupby("series").agg(n=("date", "size"), first=("date", "min"),
                                         last=("date", "max"), dated=("eligible", "sum")))
    print(extra.groupby("series").agg(n=("date", "size"), first=("date", "min"), last=("date", "max")))
    print("Broad daily", len(broad), broad.date.min().date(), broad.date.max().date())


if __name__ == "__main__":
    run()
