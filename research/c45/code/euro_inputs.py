"""C45 European input assembly. No target outcomes or forecasts are scored here.

Run from any directory. The archived input ledger is sufficient for normal replay.
To regenerate it from source, supply --fetch to populate the ignored .cache.
A changing official file must be inspected before passing --accept-new-vintage.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import tarfile
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
CACHE, INPUTS, TABLES = ROOT / ".cache" / "europe", ROOT / "inputs", ROOT / "tables"
SOURCES = pd.read_csv(INPUTS / "euro_sources.csv", keep_default_na=False).set_index("id")
START, END = pd.Period("2007-01"), pd.Period("2026-12")
TRADING_END = pd.Timestamp("2026-12-24")
CUTOFF = pd.Timestamp("2026-12-27T00:00:00Z")
DAY = pd.Timedelta(days=1)
FEATURES, CHECKS, LEVELS, INDICES, TARIFFS, PRICES = [], [], [], [], [], []


def source(key):
    return CACHE / SOURCES.loc[key, "file"]


def prepare(fetch, accept_new):
    CACHE.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(exist_ok=True)
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0"})
    session.mount("https://", HTTPAdapter(max_retries=Retry(
        total=3, backoff_factor=0.75, status_forcelist=(429, 500, 502, 503, 504))))
    for key, row in SOURCES.iterrows():
        f = source(key)
        if not f.exists():
            if not fetch:
                raise FileNotFoundError(f"{f}. Fetch inputs first with --fetch")
            f.parent.mkdir(parents=True, exist_ok=True)
            if key == "TV":
                body = subprocess.check_output(
                    ["git", "show", row.git_sha + ":us_surveys/nonus_calendar_tradingview_20261226.csv"],
                    cwd=ROOT)
            else:
                response = session.get(row.url, timeout=100)
                response.raise_for_status()
                body = response.content
            f.write_bytes(body)
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        if digest != row.sha256:
            # Dynamic quote metadata and official releases update after the freeze.
            if row.git_sha or not accept_new:
                raise ValueError(f"{key}: changed source {digest}, check against the archived ledger.")
            print(f"Using updated source {key} with SHA-256 {digest}")


def utc(stamp):
    t = pd.Timestamp(stamp)
    return t.tz_convert("UTC") if t.tz else t.tz_localize("UTC")


def emit(series, period, avail, value, vintage, src):
    if START <= period <= END and np.isfinite(value) and utc(avail) <= CUTOFF:
        FEATURES.append([series, str(period), utc(avail).strftime("%Y-%m-%dT%H:%M:%SZ"),
                         value, None, vintage, src])


def save(name, rows, columns, sort, inputs=False):
    frame = pd.DataFrame(rows, columns=columns.split()).sort_values(sort)
    frame.to_csv((INPUTS if inputs else TABLES) / ("euro_" + name + ".csv"),
                 index=False, float_format="%.10g")
    return frame


def monthly(values, name, unit, source_id, vintage, *, days=24, delay=1, delta=False,
            min_current=10, min_previous=15, weight=None, first_dates=None):
    """Mean through a fixed calendar day against prior full-month mean.

    For pump prices the lag is from each observation Monday. For market data
    use the day after the observation. Drop incomplete months at either end.
    """
    values = values.dropna().sort_index().loc[:TRADING_END]
    assert values.index.is_unique
    weights = pd.Series(1.0, index=values.index) if weight is None else weight.reindex(values.index)
    months = values.index.to_period("M")
    for period, block in values.groupby(months):
        if not START <= period <= END:
            continue
        prev = values.loc[months == period - 1]
        cur = block[block.index.day <= days]
        if len(cur) < min_current or len(prev) < min_previous:
            continue
        if delta and (len(cur) != days or len(prev) != (period-1).days_in_month):
            continue
        ts = max(cur.index) + DAY * delay
        if first_dates is not None:
            # Contemporaneous capture later than the standard buffer wins,
            # rather than assuming that a delayed upload was already observed.
            ts = max(ts, first_dates.reindex(prev.index.union(cur.index)).max())
        now = np.average(cur, weights=weights.loc[cur.index])
        old = np.average(prev, weights=weights.loc[prev.index])
        value = now - old if delta else 100 * (now / old - 1)
        src = source_id(period) if callable(source_id) else source_id
        grade = vintage(period) if callable(vintage) else vintage
        emit(name, period, ts, value, grade, src)
        LEVELS.append([name, str(period), str(cur.index[-1].date()), len(cur), len(prev),
                       unit, now, old, value, "change" if delta else "pct", src])


def snapshot_pump():
    """Dated workbook captures between the last individual issue and the live file."""
    basket = ("DE", "ES", "FR", "IT")
    fuels = ("euro95", "diesel")
    for key in ("WOB25", "WOB10", "WOB11"):
        capture = utc(SOURCES.loc[key, "source_date"]).tz_localize(None)
        p = capture.to_period("M")
        pairs = {}
        if key == "WOB25":
            book = pd.read_excel(source(key), sheet_name="Prices with taxes",
                                 skiprows=[1, 2], nrows=10, index_col=0)
            for country in basket:
                for fuel in fuels:
                    pairs[country, fuel] = book[f"{country}_price_with_tax_{fuel}"]
        else:
            with tarfile.open(source(key)) as archive:
                for member in archive:
                    m = re.search(r"/web/public/data/history/(DE|ES|FR|IT)\.json$", member.name)
                    if not m:
                        continue
                    item = json.load(archive.extractfile(member))
                    assert item["country"] == m[1]
                    for fuel in fuels:
                        pair = item["series"][fuel]
                        pairs[m[1], fuel] = pd.Series(pair["gross"], index=pd.to_datetime(pair["dates"]))
        rates = pd.DataFrame(pairs).div(1000).sort_index()
        weeks = pd.date_range((p-1).start_time, p.start_time+13*DAY, freq="W-MON")
        panel = rates.reindex(weeks)
        assert panel.shape[1] == 8 and panel.notna().all().all()
        stamps = pd.Series(capture, index=weeks)
        for name, data, grade in [("es_pump_first", panel["ES"], "bound"),
                                  ("ea_pump_first", panel, "proxy")]:
            monthly(data.mean(axis=1), name, "EUR/l", key, grade, days=14, delay=10,
                    min_current=1, min_previous=3, first_dates=stamps)


def pump():
    """EC Weekly Oil Bulletin with duty. Country issues and the current workbook stay apart."""
    d = pd.read_csv(source("WOB"), parse_dates=["date"])
    h = pd.read_csv(source("WOB1"), sep=";", parse_dates=["Prices in force on"])
    h = h[h["Product Name"].isin(["Euro-super 95", "Automotive gas oil"])]
    h = h.pivot(index="Prices in force on", columns=["Country EU Code", "Product Name"],
                values="Weekly price with taxes").div(1000)
    log = pd.read_csv(source("WOBLOG"))
    log.index = pd.to_datetime(log["values"], format="%d/%m/%Y")
    h = h.loc[h.index.isin(log.index)]
    late = pd.to_datetime(log.download_date) + DAY
    # Before the mirror started in April 2023, retrieval took place in bulk.
    # The individual issue, not the later retrieval day, supplies that week's record.
    recent = late[late.index >= "2023-04-28"]
    assert (h.index.dayofweek == 0).all()
    pair = ["petrol_with_tax", "diesel_with_tax"]
    for area, name, places in [("ES", "es_pump", ["ES"]), ("EUR", "ea_pump", ["DE", "ES", "FR", "IT"])]:
        x = d.loc[d.country_code == area].set_index("date")[pair].mean(axis=1, skipna=False)
        issue = h.loc[:, h.columns.get_level_values(0).isin(places)].mean(axis=1, skipna=False)
        assert (x.index.dayofweek == 0).all() and issue.notna().sum() > 400
        for data, suffix, kind, src in [(x, "", "revised", "WOB"),
                                         (issue, "_first", "bound" if area == "ES" else "proxy",
                                          "WOB1+WOBLOG")]:
            monthly(data, name + suffix, "EUR/l", src, kind, days=14, delay=10,
                    min_current=1, min_previous=3, first_dates=recent if suffix else None)
        if area == "ES":
            matched = pd.concat([x, issue], axis=1).dropna()
            difference = (matched.iloc[:, 0] - matched.iloc[:, 1]).abs()
            CHECKS.append(["ES weekly pump", "WOB vs individual issues", len(matched),
                           int((difference > .0005 + 1e-10).sum()), "differences > 0.0005 EUR/l",
                           difference.max()])
    snapshot_pump()
    # The contemporaneous Saturday workbook predates the release. Use the
    # identical geographic basket and cut for this live observation only.
    live = pd.read_csv(source("WOBD"), parse_dates=["date"])
    live = live[live.date >= "2026-11-01"]
    for name, places in [("es_pump_first", ["ES"]), ("ea_pump_first", ["DE", "ES", "FR", "IT"])]:
        x = live[live.country_code.isin(places)]
        assert x.groupby("date").size().eq(len(places)).all()
        values = x.groupby("date")[pair].mean().mean(axis=1)
        monthly(values, name, "EUR/l", "WOBD", "bound" if len(places) == 1 else "proxy",
                days=14, delay=10, min_current=1, min_previous=3)
    for t, r in log.iterrows():
        if t in h.index:
            PRICES.append([str(t.date()), r.bulletin, r.url, r.download_date,
                           "bulk" if t < pd.Timestamp("2023-04-28") else "weekly"])


def original_hours(prices):
    """Check each Ember hour against archived pre-2023 OMIE auction files."""
    originals, corrections = {}, {}
    with tarfile.open(source("OM18")) as archive:
        for member in archive:
            match = re.search(r"/data/\d{4}/marginalpdbc_(\d{8})\.([12])$", member.name)
            if not match or match[1] >= "20230101":
                continue
            day = pd.Timestamp(match[1])
            lines = archive.extractfile(member).read().decode().strip().splitlines()
            assert lines[0] == "MARGINALPDBC;" and lines[-1].startswith("*")
            rows = [line.split(";") for line in lines[1:-1]]
            length = ((day + DAY).tz_localize("Europe/Madrid") -
                      day.tz_localize("Europe/Madrid")) / pd.Timedelta(hours=1)
            assert len(rows) == length
            assert all(pd.Timestamp(*map(int, row[:3])) == day for row in rows)
            assert [int(row[3]) for row in rows] == list(range(1, len(rows) + 1))
            series = originals if match[2] == "1" else corrections
            assert day not in series
            series[day] = [float(row[5]) for row in rows]
    # A later copy can coexist with the original. Keep the original when present.
    both = {**corrections, **originals}
    assert sorted(both) == list(pd.date_range("2018-01-01", "2022-12-31"))
    replay = np.concatenate([both[day] for day in sorted(both)])
    observed = prices.tz_convert("Europe/Madrid").sort_index().loc["2018":"2022"]
    difference = np.abs(replay - observed.to_numpy())
    CHECKS.append(["ES hourly spot", "Ember vs 2018–22 OMIE files", len(difference),
                   int((difference > 0).sum()), "different Spanish prices", difference.max()])
    assert difference.max() == 0
    return {day.to_period("M") for day in corrections.keys() - originals.keys()}


def spanish_power():
    """Spain is column 6 in marginalpdbc. Preserve local days, DST and the 15m transition."""
    e = pd.read_csv(source("EM"))
    assert e["ISO3 Code"].eq("ESP").all()
    stamp = pd.to_datetime(e["Datetime (UTC)"], utc=True)
    assert stamp.is_unique
    local = stamp.dt.tz_convert("Europe/Madrid").dt.tz_localize(None).dt.normalize()
    historic = e["Price (EUR/MWhe)"].groupby(local).agg(["count", "mean"])
    # Annual MIBEL files replicate each hourly auction outcome four times.
    # Keep only the Spanish column, identified by the UTC start of the interval.
    pt = pd.concat([pd.read_csv(source(f"MB{year}"), usecols=["preco_es", "data_utc"])
                    for year in range(2010, 2016)], ignore_index=True)
    pt.index = pd.to_datetime(pt.data_utc, utc=True)
    assert pt.index.is_unique and pt.preco_es.notna().all()
    counts = pt.preco_es.groupby(pt.index.floor("h"))
    assert (counts.size() == 4).all() and (counts.nunique() == 1).all()
    hourly = counts.first()
    overlap = (hourly - e.set_index(stamp)["Price (EUR/MWhe)"]).dropna().abs()
    CHECKS.append(["ES hourly spot", "MIBEL vs Ember", len(overlap), int((overlap > .01).sum()),
                   "differences > EUR 0.01/MWh", overlap.max()])
    daily = hourly.groupby(hourly.index.tz_convert("Europe/Madrid").tz_localize(None).normalize())
    historic = pd.concat([daily.agg(["count", "mean"]).loc[:"2015-01-01"],
                          historic.loc["2015-01-02":]])
    # The earliest archive starts at 00 UTC, one local hour into 1 Jan 2010.
    expected = ((historic.index + DAY).tz_localize("Europe/Madrid")
                - historic.index.tz_localize("Europe/Madrid")) / pd.Timedelta(hours=1)
    historic = historic.loc[historic["count"] == expected]
    omie, replacements = [], original_hours(e.set_index(stamp)["Price (EUR/MWhe)"])
    with tarfile.open(source("OM")) as archive:
        for member in archive:
            match = re.search(r"/data/marginalpdbc_(\d{8})\.([12])$", member.name)
            if not match:
                continue
            day = pd.Timestamp(match[1])
            if day > TRADING_END:
                continue
            lines = archive.extractfile(member).read().decode().strip().splitlines()
            assert lines[0] == "MARGINALPDBC;" and lines[-1].startswith("*")
            rows = [s.split(";") for s in lines[1:-1]]
            hours = ((day + DAY).tz_localize("Europe/Madrid") -
                     day.tz_localize("Europe/Madrid")) / pd.Timedelta(hours=1)
            assert len(rows) == hours * (4 if day >= pd.Timestamp("2025-10-01") else 1)
            assert [int(row[3]) for row in rows] == list(range(1, len(rows) + 1))
            if match[2] == "2":
                replacements.add(day.to_period("M"))
            omie.append([day, hours, np.mean([float(row[5]) for row in rows])])
    omie = pd.DataFrame(omie, columns=["date", "count", "mean"]).set_index("date").sort_index()
    assert omie.index.is_unique
    overlap = (historic["mean"] - omie["mean"]).dropna().abs()
    CHECKS.append(["ES daily spot", "Ember vs OMIE Spanish column", len(overlap),
                   int((overlap > .01).sum()), "differences > EUR 0.01/MWh", overlap.max()])
    both = pd.concat([historic.loc[:"2022-12"], omie])
    def vintage(p):
        if p <= pd.Period("2018-01") or p in replacements or p - 1 in replacements:
            return "revised"
        return "bound"
    def provenance(p):
        if p.year < 2015:
            return f"MB{p.year - 1}+MB{p.year}" if p.month <= 2 else f"MB{p.year}"
        if p == pd.Period("2015-01") or p == pd.Period("2015-02"):
            return "MB2014+MB2015+EM"
        if p.year < 2018:
            return "EM"
        if p.year <= 2022:
            return "EM+OM18"
        return "EM+OM18+OM" if str(p) == "2023-01" else "OM"
    monthly(both["mean"], "es_spot", "EUR/MWh", provenance, vintage, delta=True,
            weight=both["count"])


def market_inputs():
    fx = pd.read_csv(source("FX"), parse_dates=["TIME_PERIOD"]).set_index("TIME_PERIOD")
    assert fx["KEY"].eq("EXR.D.CHF.EUR.SP00.A").all()
    monthly(fx["OBS_VALUE"], "ch_fx", "CHF/EUR", "FX", "bound")
    ttf = json.loads(source("TTF").read_text())["chart"]["result"][0]
    assert ttf["meta"]["symbol"] == "TTF=F" and ttf["meta"]["currency"] == "EUR"
    dt = pd.to_datetime(ttf["timestamp"], unit="s", utc=True)
    day = dt.tz_convert("America/New_York").tz_localize(None).normalize()
    quote = pd.Series(ttf["indicators"]["quote"][0]["close"], index=day)
    old = pd.read_csv(source("TFM"), parse_dates=["Date"]).drop_duplicates()
    assert old.ticker.eq("TFMBMc1").all() and old.Date.is_unique
    old = old.set_index("Date").CLOSE
    overlap = pd.concat([old, quote], axis=1).dropna()
    difference = (overlap.iloc[:, 0] - overlap.iloc[:, 1]).abs()
    CHECKS.append(["TTF daily", "TFMBMc1 vs TTF=F", len(overlap), int((difference > .01).sum()),
                   "differences > EUR 0.01/MWh", difference.max()])
    # The two contracts can roll differently. Compute each month and its
    # reference from one feed. The Yahoo series has a partial October 2017.
    monthly(old.loc[:"2017-11"], "ea_gas", "EUR/MWh", "TFM", "proxy")
    monthly(quote.loc["2017-11":], "ea_gas", "EUR/MWh", "TTF", "proxy")


def release_clocks():
    ff = pd.read_csv(source("FF"), header=None, names=[
        "time", "currency", "impact", "event", "actual", "consensus", "previous"])
    tv = pd.read_csv(source("TV"))
    event = next(row for row in json.loads(source("EUSCHED").read_text())["series"]
                 if row["type"] == "eu-hicp-flash")
    assert event["status"] == "TENTATIVE"
    date = next(row["date"] for row in event["entries"] if row["id"] == "eu-hicp-flash-2026-12")
    when = pd.Timestamp(date + " " + event["time"], tz=event["timezone"]).tz_convert("UTC")
    current = tv[tv.country.eq("EU") & tv.period.eq("Dec. 2026") & tv.title.isin(
        ["Inflation Rate YoY Flash", "Core Inflation Rate YoY Flash"])]
    assert len(current) == 2 and pd.to_datetime(current.date, utc=True).eq(when).all()
    CHECKS.append(["EA flash clock", "TV vs tentative ECB calendar transcription",
                   len(current), 0, "different release times in minutes", 0])
    out = {}
    for name, currency, label, tv_label in [
        ("ea", "EUR", "Final CPI y/y", "Inflation Rate YoY Final"),
        ("core", "EUR", "Final Core CPI y/y", "Core Inflation Rate YoY Final"),
        ("ch", "CHF", "CPI m/m", None)]:
        panel = {}
        for r in ff[(ff.currency == currency) & (ff.event == label)].itertuples():
            t = pd.Timestamp(r.time)
            period = t.tz_localize(None).to_period("M") - int(name != "ch" or t.day < 15)
            assert period not in panel
            panel[period] = (t, float(r.actual.rstrip("%")), "FF")
        if tv_label:
            r = tv[(tv.country == "EU") & (tv.title == tv_label) & (tv.period == "Nov. 2026")]
            assert len(r) == 1
            panel[END-1] = (pd.Timestamp(r.iloc[0].date), float(r.iloc[0].actual), "TV")
        out[name] = panel
    return out


def unrounded(clocks):
    """Keep only index reconstructions consistent with the printed final rate at one decimal."""
    old, new = {}, {}
    for key, tag, item in [("ea", "C0", "000000"), ("core", "CX", "XEF000")]:
        for target, label in [(old, tag), (new, "C26")]:
            f = pd.read_csv(source(label), dtype={"ICP_ITEM": str})
            f = f[f.ICP_ITEM == item]
            target[key] = pd.Series(f.OBS_VALUE.values, index=pd.PeriodIndex(f.TIME_PERIOD, freq="M"))
        for prior, (clock, printed, release_id) in clocks[key].items():
            # Do not combine 2015- and 2025-base indices in a single ratio.
            table, ref = (new[key], "C26") if prior.year >= 2026 else (old[key], tag)
            if prior-12 not in table or prior not in table:
                continue
            numerator, denominator = table[prior], table[prior-12]
            frac = (numerator / denominator - 1) * 100 - printed
            source_id = ref + "+" + release_id
            ok = abs(frac) < .05
            INDICES.append([key, str(prior+1), str(prior), clock, printed, numerator, denominator,
                            frac, source_id, "revised", ok])
            if ok:
                emit(key + "_unrounded", prior+1, clock, frac, "revised", source_id)
    # RTD VALID_FROM is an ECB vintage date. A is observed, E is estimated.
    # Use the first A revision and the year-ago index as it stood then.
    rtd = pd.read_csv(source("RTD"))
    rtd = rtd[rtd.ACTION.eq("Replace") & rtd.OBS_STATUS.eq("A")].copy()
    rtd["ref"] = pd.PeriodIndex(rtd.TIME_PERIOD, freq="M")
    rtd["issued"] = pd.to_datetime(rtd.VALID_FROM, utc=True)
    rtd = rtd.sort_values("issued")
    for r in rtd.drop_duplicates("ref").itertuples():
        prior = r.ref
        if prior not in clocks["ea"]:
            continue
        history = rtd[(rtd.ref == prior-12) & (rtd.issued <= r.issued)]
        if history.empty:
            continue
        clock, printed, release_id = clocks["ea"][prior]
        available = max(r.issued, clock)
        denominator = history.iloc[-1].OBS_VALUE
        frac = (r.OBS_VALUE / denominator - 1) * 100 - printed
        ok = abs(frac) < .05
        INDICES.append(["ea", str(prior+1), str(prior), available, printed, r.OBS_VALUE,
                        denominator, frac, "RTD+" + release_id, "first ECB actual", ok])
        if ok:
            emit("ea_unrounded_first", prior+1, available, frac, "first", "RTD+" + release_id)
    snapshot_priors(clocks)


def snapshot_priors(clocks):
    """Supplement missing prior-index vintages only with public pre-flash captures."""
    autumn = pd.read_parquet(source("EST9"))
    autumn = autumn[autumn.geo.eq("EA") & autumn.coicop.eq("TOT_X_NRG_FOOD")]
    autumn = pd.Series(autumn.value.values, index=pd.PeriodIndex(autumn.month, freq="M"))
    latest = pd.read_csv(source("EST11"))
    latest = latest[latest.geo.eq("EA")]
    latest = latest.pivot(index="date", columns="category", values="index_2025")
    latest.index = pd.PeriodIndex(latest.index, freq="M")
    issued = json.loads(source("ESTM").read_text())["vintage"]["prc_hicp_minr"]
    assert utc(issued).date() == clocks["core"][autumn.index.max()][0].date()
    # Keep the ECB series where present, including Sep 2026 headline.
    for key, ref, values in [("core", "EST9", autumn), ("ea", "EST11", latest["All items"]),
                             ("core", "EST11", latest["Core (excluding energy and food)"])]:
        prior = values.last_valid_index()
        clock, printed, release_id = clocks[key][prior]
        captured = utc(SOURCES.loc[ref, "source_date"])
        assert clock <= captured
        numerator, denominator = values[prior], values[prior - 12]
        frac = (numerator / denominator - 1) * 100 - printed
        src = ref + "+" + release_id
        ok = abs(frac) < .05
        INDICES.append([key, str(prior+1), str(prior), captured, printed, numerator, denominator,
                        frac, src, "pre-flash snapshot", ok])
        if ok:
            emit(key + "_unrounded_first", prior+1, captured, frac, "bound", src)


def rents(clocks):
    """Last observed rent increase on the scheduled Swiss survey months only."""
    prior = {}
    for name, y in [("CH99", 2025), ("CH18", 2026)]:
        f = pd.read_csv(source(name))
        f = f[f.EXPENDITURE.eq("CP041") & f.TRANSFORMATION.eq("G1") & f.UNIT_MEASURE.eq("PC")]
        for r in f.itertuples():
            stamp = pd.Period(r.TIME_PERIOD)
            if stamp.year <= y and (name == "CH99" or stamp.year == 2026):
                prior[stamp] = (r.OBS_VALUE, name)
    for p in pd.period_range(START, END, freq="M"):
        if p.month not in (2, 5, 8, 11):
            emit("ch_rent", p, p.start_time, 0.0, "revised", "CH99+CH18")
            continue
        if p-3 not in clocks["ch"] or p-3 not in prior:
            continue
        release = clocks["ch"][p-3][0]
        value, src = prior[p-3]
        # Restrict the revised OECD series to a reference month already
        # printed in the national CPI, with another month of release lag.
        emit("ch_rent", p, release + 31 * DAY, value, "revised", src + "+FF")
    first_rents(clocks["ch"], prior)


def first_rents(clock, prior):
    """Use only the latest rent reset in each release-day FSO file as a first issue."""
    levels = json.loads(source("FSOMETA").read_text())["dimensions"]["item"]["levels"]
    assert levels["100_4100"]["label"]["en"] == "Actual rent paid"
    assert levels["100_4501"]["label"]["en"] == "Electricity"
    observed = {}
    for key in ("FSO5", "FSO8", "FSO11"):
        capture = utc(SOURCES.loc[key, "source_date"])
        f = pd.read_csv(source(key))
        data = f[f["item"].isin(["100_4100", "100_4501"])]
        prices = data.pivot(index="date", columns="item", values="value").sort_index()
        prices.index = pd.PeriodIndex(prices.index, freq="M")
        changes = prices.pct_change(fill_method=None) * 100
        prior_month = prices.index[-1]
        release = clock[prior_month][0]
        assert prior_month.month in (2, 5, 8, 11) and capture.date() == release.date()
        assert capture >= release
        value = changes.loc[prior_month, "100_4100"]
        assert abs(value - prior[prior_month][0]) < 1e-6
        observed[prior_month] = (key, capture, value)
        # Off-cycle zero is known from the schedule. Restrict those zeros to
        # the actual snapshot window, so no pre-archive history enters the test.
        for offset in (1, 2):
            dest = prior_month + offset
            emit("ch_rent_first", dest, max(utc(dest.start_time), capture), 0., "bound", key)
        emit("ch_rent_first", prior_month+3, max(capture, release + 31*DAY), value,
             "first", key + "+FF")
    # This national basket comparison is strictly ex post. Never feed the
    # current month's CPI components into its own forecast.
    tariffs = {p: value for name, p, _, value, *_ in FEATURES if name == "ch_tariff"}
    rows = []
    for p in changes.index[changes.index >= START]:
        key, stamp, observed_rent = observed.get(p, (None, None, None))
        rate, item = prior[p]
        rows.append([str(p), changes.loc[p, "100_4100"], rate, item, observed_rent, key, stamp,
                     changes.loc[p, "100_4501"], tariffs.get(str(p))])
    save("ch_check", rows,
         "period fso11_rent_mom oecd_rent_mom oecd_source first_rent_mom first_source "
         "capture_utc fso11_electricity_mom basel_h4_mom", ["period"])


def tariffs():
    fr = json.loads(source("FR").read_text())["options"]["base"]["grilles"]
    schedule = {}
    for row in fr:
        day = pd.Timestamp(row["date_debut"])
        price = row["puissances"]["6"]["prix_ttc"]["base"]
        estimate = row["ttc_estime"]
        end = pd.Timestamp(row["date_fin"] or "2026-12-31")
        TARIFFS.append(["FR", str(day.date()), row["date_fin"], "Option Base 6 kVA", "EUR/kWh TTC",
                        price, estimate, None, None, "FR", row["sources"][0]["url"]])
        for p in pd.period_range(day, end, freq="M"):
            if p.start_time >= day:
                schedule[p] = (price, estimate)
    for p, (price, estimate) in schedule.items():
        if p-1 not in schedule:
            continue
        previous, prev_estimate = schedule[p-1]
        value = 100 * (price / previous - 1)
        emit("fr_tariff", p, p.start_time + DAY, value,
             "proxy" if estimate or prev_estimate else "bound", "FR")
    basel, medians = {}, {}
    with tarfile.open(source("CH1")) as archive:
        for member in archive:
            match = re.search(r"/source/RohdatenTarife\.(\d{4})\.csv$", member.name)
            if match:
                year = int(match[1])
                frame = pd.read_csv(archive.extractfile(member), sep=";", decimal=",")
                frame = frame.loc[frame.Kategorie == "H4"]
                medians[year] = frame["Total exkl. MWST"].median(), len(frame), "CH1"
                val = frame.loc[frame.ID == 624, "Total exkl. MWST"]
                if not val.empty:
                    basel[year] = round(val.item(), 3), "CH1", ""
    for y in (2021, 2024, 2026, 2027):
        key = f"CH{y}"
        if y == 2026:
            frame = pd.DataFrame(json.loads(source(key).read_text())["response"]["data"]["observations"])
            frame["netzbetreiber_id"] = frame.operator.astype(int)
        else:
            frame = pd.read_csv(source(key))
            frame = frame[frame.kategorie.eq("H4") & frame.produkt.eq("standard")]
        totals = frame.groupby("netzbetreiber_id")["total"].median()
        medians[y] = totals.median(), len(totals), key
    profile = pd.read_csv(source("CH2"))
    overlap = []
    for row in profile.loc[profile.id.str.startswith("retail-iwb-basel-h4-")].itertuples():
        year = int(row.id[-4:])
        if year in basel:
            overlap.append(abs(row.value - basel[year][0]))
        basel[year] = row.value, "CH2", row.source_url
    CHECKS.append(["IWB H4", "ElCom operator 624 direct vs profile", len(overlap),
                   sum(x > 1e-8 for x in overlap), "different at 0.001 Rp/kWh precision", max(overlap)])
    for year, (val, key, url) in sorted(basel.items()):
        med, n, ref = medians.get(year, (None, None, ""))
        TARIFFS.append(["CH", f"{year}-01-01", f"{year}-12-31", "IWB Basel H4", "Rp/kWh ex VAT",
                        val, False, med, n, "+".join(dict.fromkeys(filter(None, [key, ref]))), url])
        if year-1 not in basel or year > END.year:
            continue
        change = (val / basel[year-1][0] - 1) * 100
        for month in range(1, 13):
            p = pd.Period(f"{year}-{month:02d}")
            emit("ch_tariff", p, pd.Timestamp(year, 1, 2), change if month == 1 else 0.,
                 "proxy", key)


def gas_context():
    """CRE's PRVG benchmark is unscored context. Both reports point to the same wire."""
    first, second = source("FRG1").read_text(), source("FRG2").read_text()
    french = re.search(r"([\d,]+)\s+€/MWh TTC au 1er novembre à ([\d,]+)\s+€/MWh TTC au 1er décembre",
                       first)
    english = re.search(r"([\d.]+) euros in November and ([\d.]+) in December", second)
    previous, current = (float(x.replace(",", ".")) for x in french.groups())
    assert (previous, current) == tuple(map(float, english.groups()))
    assert "9 novembre 2026" in first
    wire = re.search(r'https://www.connaissancedesenergies.org/afp/france-[^"]+261109', first)[0]
    assert wire in second
    save("fr_gas", [["PRVG", "2026-11", "2026-12", "2026-11-09", "EUR/MWh TTC", previous,
                     current, 100*(current/previous - 1), "FRG1+FRG2", wire, False]],
         "reference previous current reported_announcement unit previous_price current_price "
         "pct_change source cited_wire scored", ["current"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--accept-new-vintage", action="store_true")
    args = parser.parse_args()
    prepare(args.fetch, args.accept_new_vintage)
    clocks = release_clocks()
    pump()
    spanish_power()
    market_inputs()
    unrounded(clocks)
    tariffs()
    gas_context()
    rents(clocks)
    save("energy", LEVELS,
         "series period last_observation n_current n_previous units current previous value change_type source",
         ["series", "period"])
    save("unrounded", INDICES,
         "series period prior available_utc final_rate numerator denominator fraction_pp source version same_tenth",
         ["series", "period", "version"])
    save("tariffs", TARIFFS,
         "country effective_from effective_to profile unit price estimated cross_operator_median n_operators source reference",
         ["country", "effective_from"])
    save("checks", CHECKS, "series paired_sources matched different criterion largest_difference", ["series"])
    save("oil_issues", PRICES, "monday bulletin url download_date collection", ["monday"])
    frame = save("features", FEATURES, "series period time_utc actual consensus vintage source",
                 ["series", "period"], inputs=True)
    assert not frame.duplicated(["series", "period"]).any()
    print(frame.groupby("series").period.agg(["min", "max", "count"]).to_string())


if __name__ == "__main__":
    main()
