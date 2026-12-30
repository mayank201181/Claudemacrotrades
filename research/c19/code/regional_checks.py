"""Cross-provider checks and a vendor-forecast sensitivity input for C19.

No performance statistics. Never feed the Myfxbook forecast into primary news.
All 8 regional names with both Myfxbook and Trading Economics columns are
matched by timestamp. No selection on agreement with an actual or a forecast.
"""
from __future__ import annotations

import csv
import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from regional import ET, KEY, SOURCES, TABLES, _archive, _source, load

with (TABLES / "regional_audit_sources.csv").open(encoding="utf-8") as stream:
    AUX = {r["file"]: r for r in csv.DictReader(stream)}

NAMES = {
    "Kansas Fed Composite Index": ("M", "KC"),
    "Dallas Fed Manufacturing Index": ("M", "DAL"),
    "Richmond Fed Services Revenues Index": ("S", "RIC"),
    "Richmond Fed Services Index": ("S", "RIC"),  # January 2025
    "Dallas Fed Services Revenues Index": ("S", "DAL"),
    "NY Fed Services Activity Index": ("S", "NY"),
    "Richmond Fed Manufacturing Index": ("M", "RIC"),
    "Philadelphia Fed Manufacturing Index": ("M", "PHL"),
    "NY Empire State Manufacturing Index": ("M", "NY"),
}
CONTROLS = {("M", "NY"), ("M", "PHL"), ("M", "RIC")}
IST = "IST_US_trad_eco_cal_2025-01-01_to_2025-08-08.csv"


def _body(name):
    return _source(name, audit=name in AUX)


def _write(frame, name):
    frame.to_csv(TABLES / ("regional_" + name + ".csv"), index=False, float_format="%.9g")


def _csv(filename):
    return csv.DictReader(io.StringIO(_body(filename).decode("utf-8-sig")))


def _key(title):
    for prefix, key in NAMES.items():
        if title.lower().startswith(prefix.lower()):
            return key
    return None


def _trading_economics():
    te = {}

    def add(name, title, stamp, actual, consensus, forecast):
        key = _key(title)
        if not key or forecast == "":
            return
        te[key[0], key[1], stamp] = dict(te_event=title, te_forecast=float(forecast),
                               te_consensus=float(consensus or "nan"),
                               te_actual=float(actual or "nan"), te_source=name)

    # The 2025 history includes placeholder duplicates. Use completed rows.
    for row in _csv(IST):
        if row["ACTUAL"]:
            utc = pd.Timestamp(row["DATETIME"]).tz_convert("UTC")
            add(IST, row["EVENTS"], utc, row["ACTUAL"], row["CONSENSUS"], row["FORECAST"])
    # Latest matching snapshot wins. These dated TE files explicitly separate
    # poll from model. Some are pre-release and include no contemporaneous actual.
    for name in sorted(n for n in AUX if n.endswith("_cal_full.json")):
        for row in json.loads(_body(name)):
            if row["iso"] != "US" or not _key(row["event"]):
                continue
            utc = datetime.strptime(row["date"] + " " + row["time"], "%Y-%m-%d %I:%M %p")
            add(name, row["event"], pd.Timestamp(utc, tz=timezone.utc),
                row["actual"], row["consensus"], row["forecast"])
    for name in sorted(n for n in AUX if n.startswith("TE_")):
        raw = json.loads(_body(name))
        assert raw["timezone"] == "UTC" and raw["source"] == "https://tradingeconomics.com/calendar"
        for row in raw["sheets"]["Recent"]:
            title = row["Event"]
            if row["CountryCode"] != "US" or not _key(title) or not row["Forecast"]:
                continue
            utc = datetime.strptime(row["Date"] + " " + row["Time"], "%Y-%m-%d %I:%M %p")
            utc = pd.Timestamp(utc, tz="UTC")
            # Restrict controls to snapshots with an actual or explicit poll.
            if _key(title) in CONTROLS and not row["Consensus"]:
                continue
            add(name, title, utc, row["Actual"], row["Consensus"], row["Forecast"])
    return te


def _myfxbook():
    records = []

    def add(name, title, event_id, stamp, actual, forecast, captured):
        if not _key(title) or forecast == "":
            return
        t, r = _key(title)
        assert title.split(" (")[0] in NAMES
        released = pd.Timestamp(stamp)
        assert released.utcoffset() == pd.Timedelta(0)
        date = released.tz_convert(ET)
        month = pd.Period(date.strftime("%Y-%m"), freq="M")
        if date.day < 4:
            assert (t, r) == ("S", "DAL")
            month -= 1
        assert title.endswith("(" + month.strftime("%b") + ")"), title
        records.append(dict(target=t, region=r, month=str(month), proxy_poll=float(forecast),
                            release_utc=released, event_id=event_id, event_name=title,
                            raw_actual=float(actual or "nan"), archive=name,
                            archive_utc=pd.Timestamp(captured)))

    for row in json.loads(_body("economicEvents.json")):
        x = row["data"]
        if x["source"] == "myfxbook" and x["currency"] == "USD":
            captured = pd.to_datetime(x["lastUpdated"], unit="ms", utc=True)
            add("economicEvents.json", x["event"], x["id"], x["time_utc"],
                x["actual"], x["forecast"], captured)
    for name in sorted(n for n in (SOURCES | AUX) if n.startswith("quark")):
        q = json.loads(_body(name))
        assert q["source_file"] == "myfxbook_21days.json"
        for x in q["events"]:
            if x["country"] == "USD":
                add(name, x["title"], x["id"], x["datetime"], x["actual"],
                    x["consensus"], q["updated_at"])
    all_rows = pd.DataFrame(records).sort_values(KEY + ["archive_utc"])
    assert all_rows.archive_utc.max() <= pd.Timestamp("2026-12-26 03:45Z")
    # For the five thin series separately check pre-release copies whenever
    # available. Later polls can move in the three well-covered control series.
    first = all_rows[all_rows.archive_utc < all_rows.release_utc].drop_duplicates(KEY, keep="last")
    assert first.raw_actual.isna().all()
    last = all_rows.drop_duplicates(KEY, keep="last")
    cols = KEY + ["archive", "archive_utc", "proxy_poll"]
    joined = last.merge(first[cols], on=KEY, how="left", suffixes=("", "_prior"), validate="1:1")
    return joined


def _proxies(panel):
    te = _trading_economics()
    rows = _myfxbook()
    pairs = []
    for x in rows.itertuples(index=False):
        key = x.target, x.region, x.release_utc
        if key in te:
            pairs.append({**x._asdict(), **te[key]})
    audit = pd.DataFrame(pairs)
    audit["matches_forecast"] = audit.proxy_poll.eq(audit.te_forecast)
    audit["matches_consensus"] = audit.proxy_poll.eq(audit.te_consensus).where(audit.te_consensus.notna())
    fields = KEY + ["release_utc", "event_name", "event_id", "raw_actual", "proxy_poll",
                    "te_event", "te_actual", "te_consensus", "te_forecast", "matches_consensus",
                    "matches_forecast", "archive", "archive_utc", "te_source"]
    _write(audit[fields], "poll_audit")
    for available, group in audit.groupby(audit.te_consensus.notna()):
        matched = group.matches_consensus if available else group.matches_forecast
        print("TE consensus present", available, "matches", matched.sum(), "of", len(group),
              "different from forecast", (~group.matches_forecast).sum())
    # Flag blank primary polls for the separate diagnostic. Require
    # the same release instant and, wherever present, the same reported print.
    candidates = rows[[(t, r) not in CONTROLS for t, r in zip(rows.target, rows.region)]].copy()
    seen = candidates.archive_prior.notna()
    assert (candidates.loc[seen, "proxy_poll_prior"] == candidates.loc[seen, "proxy_poll"]).all()
    primary = panel[(panel.vintage == "first") &
                    ((panel.month < "2026-07") | (panel.region == "NY"))]
    primary = primary[KEY + ["release_utc", "headline", "consensus", "source"]]
    name = "us_calendar_tradingview_20261226.csv"
    tv = []
    for x in _csv(name):
        key = NAMES.get(x["title"])
        if not key or key in CONTROLS:
            continue
        p = datetime.strptime(x["period"].replace(".", ""), "%b %Y").strftime("%Y-%m")
        if "2026-07" <= p <= "2026-12":
            tv.append(dict(target=key[0], region=key[1], month=p, release_utc=pd.Timestamp(x["date"]),
                           headline=float(x["actual"] or "nan"), consensus=float(x["forecast"] or "nan"),
                           source=name))
    later = pd.DataFrame(tv).set_index(KEY)
    first = panel[panel.vintage == "first"].set_index(KEY)
    linked = first.index.intersection(later.index)
    later.loc[linked, "consensus"] = first.loc[linked, "consensus"]
    later.loc[linked, "source"] = first.loc[linked, "source"].map(
        lambda s: s if name in s else name + " + " + s)
    current = pd.concat([primary, later.reset_index()])
    merged = candidates.merge(current, on=KEY + ["release_utc"], how="left", validate="1:1")
    assert merged.source.notna().all()
    provided = merged.raw_actual.notna()
    assert (merged.loc[provided, "headline"] == merged.loc[provided, "raw_actual"]).all()
    merged = merged.merge(audit[KEY + ["te_consensus", "te_forecast", "matches_forecast", "te_source"]],
                          on=KEY, how="left", validate="1:1")
    merged["primary_missing"] = merged.consensus.isna()
    # Only missing primary polls may enter the optional proxy sensitivity.
    merged = merged.rename(columns={"consensus": "primary_consensus", "source": "primary_source"})
    cols = KEY + ["proxy_poll", "release_utc", "headline", "primary_consensus", "primary_missing",
                  "primary_source", "event_id", "event_name", "raw_actual", "archive", "archive_utc",
                  "archive_prior", "archive_utc_prior", "proxy_poll_prior", "te_consensus",
                  "te_forecast", "matches_forecast", "te_source"]
    _write(merged[cols], "proxy_polls")
    print(merged.groupby(["target", "region"])[["proxy_poll", "headline", "archive_prior"]].count())


FF_NAMES = {
    "NY Empire State Manufacturing Index": "Empire State Manufacturing Index",
    "Philadelphia Fed Manufacturing Index": "Philly Fed Manufacturing Index",
    "Richmond Manufacturing Index": "Richmond Manufacturing Index",
    "Chicago PMI": "Chicago PMI", "ISM Manufacturing PMI": "ISM Manufacturing PMI",
    "ISM Non-Manufacturing PMI": "ISM Services PMI", "ISM Manufacturing Prices": "ISM Manufacturing Prices",
}


def _ff():
    # These events release once per calendar month. Compare by release month
    # rather than exact dates to expose one-day errors. Drop empty schedules.
    raw = pd.read_csv(io.BytesIO(_body("ff.csv")), header=None, dtype=str,
                      names=["release_utc", "ccy", "impact", "title", "actual", "poll", "previous"])
    ff = raw[(raw.ccy == "USD") & raw.title.isin(FF_NAMES.values()) & raw.actual.notna()].copy()
    ff["release_utc"] = pd.to_datetime(ff.release_utc, utc=True)
    ff["release_month"] = ff.release_utc.dt.strftime("%Y-%m")
    for column in ("actual", "poll"):
        ff[column] = pd.to_numeric(ff[column])
    secondary = []
    for year in range(2008, 2027):
        filename = f"yiyousiow000814_{year}_calendar.csv"
        for r in _csv(filename):
            title = r["Event"].partition("(")[0].strip()
            if r["Cur."] != "USD" or title not in FF_NAMES or not r["Actual"]:
                continue
            if r["Time"] == "17:00" and r["Date"].endswith("-01"):
                continue
            dt = pd.Timestamp(r["Date"] + " " + r["Time"], tz="Asia/Singapore").tz_convert("UTC")
            secondary.append(dict(title=FF_NAMES[title], release_month=dt.strftime("%Y-%m"),
                                  xau_utc=dt, xau_actual=float(r["Actual"]),
                                  xau_poll=float(r["Forecast"] or "nan"), source=filename))
    keys = ["title", "release_month"]
    xau = pd.DataFrame(secondary)
    # Both 14:30 and 14:45 UTC have a November 2025 Chicago reading.
    # Keep both and count the duplicate explicitly in the summary.
    assert xau.loc[xau.duplicated(keys), keys].values.tolist() == [["Chicago PMI", "2025-11"]]
    pairs = ff.merge(xau, on=keys, validate="1:m")
    pairs["ff_minutes_minus_xau"] = (pairs.release_utc - pairs.xau_utc).dt.total_seconds() / 60
    pairs["actual_diff"] = (pairs.actual - pairs.xau_actual).abs() > .0501
    pairs["both_polls"] = pairs.poll.notna() & pairs.xau_poll.notna()
    pairs["poll_diff"] = (pairs.poll - pairs.xau_poll).abs() > 1.e-6
    pairs["same_minute"] = pairs.ff_minutes_minus_xau.eq(0)
    pairs["clock_ge_10m"] = pairs.ff_minutes_minus_xau.abs() >= 10
    flags = pairs[pairs.actual_diff | ~pairs.same_minute]
    fields = ["title", "release_utc", "xau_utc", "actual", "xau_actual", "actual_diff",
              "poll", "xau_poll", "ff_minutes_minus_xau", "source"]
    _write(flags.sort_values("release_utc")[fields], "ff_checks")
    summary = pairs.groupby("title", as_index=False).agg(
        start=("release_utc", "min"), end=("release_utc", "max"), n=("title", "size"),
        distinct_months=("release_month", "nunique"),
        actual_diff=("actual_diff", "sum"), same_minute=("same_minute", "sum"),
        clock_ge_10m=("clock_ge_10m", "sum"), both_polls=("both_polls", "sum"),
        poll_diff=("poll_diff", "sum"))
    _write(summary, "ff_summary")
    return ff


def _supplementary():
    archive, _ = _archive()
    checks = []
    # Independent collection of the same Investing calendar. Verify the entire
    # available window and explicitly retain null forecasts on either side.
    for region, filename in (("RIC", "investing_Richmond_Services_Index.csv"),
                             ("DAL", "investing_Dallas_Fed_Services_Revenues.csv")):
        for x in _csv(filename):
            t = pd.Timestamp(datetime.strptime(x["datetime"], "%m/%d/%Y %H:%M"), tz="UTC")
            [r] = archive[(archive.region == region) & (archive.target == "S") &
                          (archive.release_utc == t)].itertuples()
            assert r.headline == float(x["Actual"])
            assert (np.isnan(r.consensus) and not x["Forecast"]) or r.consensus == float(x["Forecast"])
            checks.append(dict(region=region, month=r.month, release_utc=t, actual=r.headline,
                               xau_forecast=r.consensus, investing_forecast=x["Forecast"],
                               event=x["Event"], investing_source=filename))
    assert len(checks) == 32
    _write(pd.DataFrame(checks), "investing_checks")
    wire = _body("june_13LSR.txt").decode("utf-8")
    assert "Richmond Fed services revenue index -1 in June" in wire
    assert "US Richmond Fed manufacturing shipments index for June 3" in wire
    assert "prior reading revised from -1 to 0" in _body("july_revision.txt").decode("utf-8")
    # Dated snapshots of the same wire reports linked in the primary ledger.
    for day, expected in [("2026-11-24", "-1.5 (est -17"), ("2026-12-22", "-12.7 (EST -8.9")]:
        name = day + "-posts.md"
        earlier = _body("same_day_" + name).decode("utf-8")
        [line] = [line for line in earlier.splitlines()
                  if "PHILADELPHIA FED NON-MANUFACTURING" in line.upper() and expected in line]
        assert line in _body(name).decode("utf-8")
        assert AUX["same_day_" + name]["commit_utc"].startswith(day + "T14:00")



def _day_checks(ff):
    """Independent issue-day validation. Do not demand exact minute from ALFRED."""
    cells = pd.read_csv(TABLES / "regional_alfred.csv")
    cells = cells[(cells.target == "M") | (cells.region == "DAL")].copy()
    archive, _ = _archive()
    sources = [archive[archive.region == "DAL"]]
    for region, title in [("PHL", "Philly Fed Manufacturing Index"),
                          ("NY", "Empire State Manufacturing Index")]:
        block = ff[ff.title == title][["release_month", "release_utc", "actual"]].copy()
        block.columns = ["month", "release_utc", "headline"]
        block["region"], block["target"], block["source"] = region, "M", "ff.csv"
        sources.append(block)
    check = cells.merge(pd.concat(sources), on=KEY, validate="1:1", suffixes=("_alfred", "_other"))
    check["us_day"] = check.release_utc.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    check["same_us_day"] = check.us_day.eq(check.vintage_day)
    check["same_print"] = (check.headline_alfred - check.headline_other).abs() <= .0501
    summary = check.groupby(["target", "region"], as_index=False).agg(
        start=("month", "min"), end=("month", "max"), n=("month", "size"),
        same_day=("same_us_day", "sum"), same_print=("same_print", "sum"))
    _write(summary, "vintage_checks")
    assert check.same_print.all()
    assert list(check.loc[~check.same_us_day, KEY].itertuples(index=False, name=None)) == [
        ("M", "NY", "2019-10")]


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(_body, AUX))
    _proxies(load())
    _supplementary()
    _day_checks(_ff())
