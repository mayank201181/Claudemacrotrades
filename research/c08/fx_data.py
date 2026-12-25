"""Rebuild the C08 FX calendar from public hourly spot data and the DXY cash index.

Run from the project root, with the C01 and analogs-data revisions fetched.
--fetch captures, --replay revalidates the local C01 archive and rebuilds the calendar.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CACHE = HERE / ".cache"
ROOT = CACHE / "fx"
REFS = json.loads((HERE / "revisions.json").read_text())
C01 = REFS["astra/c01-regime-signals"]
C04 = REFS["analogs-data"]
SEED = 20261217
NOW = pd.Timestamp("2026-12-16T23:59:59Z")
ASOF = NOW.tz_localize(None).normalize()
NY = "America/New_York"
PAIR = dict(zip(
    "DXY EURUSD USDJPY GBPUSD AUDUSD NZDUSD USDCAD USDCHF USDKRW USDTWD USDCNH USDINR USDSGD USDIDR USDTHB EURJPY AUDJPY EURGBP".split(),
    "USA EMU JPN GBR AUS NZL CAN CHE KOR TWN CHN IND SGP IDN THA EMU AUS EMU".split(), strict=True))
THIN = "USDKRW USDTWD USDINR USDIDR USDTHB USDCNY".split()
CONTEXT = dict(USDMYR="MYS", USDPHP="PHL", USDBRL="BRA", USDCLP="CHL", USDVND="VNM")
OTHER = ROOT / "contexts"
SPOT = THIN + [s for s in PAIR if s not in THIN and s != "DXY"]


def git_bytes(ref, file):
    return subprocess.check_output(["git", "show", ref + ":" + file], cwd=REPO)


def c01():
    """Use C01's own reader, guard, constructor and independent raw-hour audit."""
    for module in ("fx_fetch", "fx", "fx_check"):
        name = f"research/c01/{module}.py"
        path = ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        body = git_bytes(C01, name)
        if not path.exists() or path.read_bytes() != body:
            path.write_bytes(body)
    sys.path[:0] = [str(ROOT), str(REPO)]
    from research.c01 import fx, fx_fetch, fx_check
    assert Path(fx.__file__).resolve() == ROOT / "research/c01/fx.py"
    fx_fetch.NOW = fx.NOW = NOW
    fx.LEDGER = REPO / "technicals/coverage.csv"
    fx_check.SEED = SEED
    return fx, fx_fetch, fx_check


def index_source(offline):
    """DXY is a cash INDEX on its own clock, never a daily spot candle."""
    from analogs import markets
    store = markets._Archive(ROOT, offline)
    day = pd.Timestamp(markets.expected("DXY", NOW))
    return markets._one(store, "DXY", day, NOW)[0]


def more_capture(host):
    _, fetch, _ = c01()
    fetch.backfill(OTHER, host, list(CONTEXT))


def capture():
    _, fetch, _ = c01()
    with ThreadPoolExecutor(2) as pool:
        pending = [pool.submit(fetch.backfill, ROOT, host, SPOT) for host in ("chart", "yahoo")]
        for job in pending:
            job.result()
    try:
        print("DXY", len(index_source(False)), flush=True)
    except (ValueError, OSError, RuntimeError, TypeError, KeyError, IndexError) as exc:
        print("DXY unavailable", type(exc).__name__, flush=True)
    for host in ("yahoo", "chart"):
        more_capture(host)


def published(symbol):
    """Check C04 bytes, then invert analogs.publish.dates and analogs.packed.

    The restricted log codec needs no numba dependency from analogs.paths.
    Rebased values are used only for returns and relative moves.
    """
    from base64 import b64decode

    meta = json.loads(git_bytes(C04, "index.json"))
    item = next((x for x in meta["universe"] if x["symbol"] == symbol), None)
    if not item or not item.get("packed"):
        return pd.Series(name=symbol, index=pd.DatetimeIndex([], name="date"), dtype=float)
    raw = git_bytes(C04, f"assets/{symbol}.json")
    assert hashlib.sha256(raw).hexdigest() == item["rev"]
    assert ("17:00 New York" in item["source"] and item["clock"] == "FX"
            if symbol != "DXY" else "exchange index" in item["source"])
    doc = json.loads(raw)
    assert doc["id"] == "assets/" + symbol and doc["cutoff"] == meta["cutoff"]
    data = doc["data"]
    cal, hist = data["dates"], data["history"]
    assert data["legs"] == [symbol] and data["units"] == ["%"]
    assert hist["codec"] == "log" and hist["step"] == 1e-8 and "negative" not in hist
    days = np.frombuffer(b64decode(cal["gaps"], validate=True), dtype="u1")
    gaps = np.column_stack((days >> 4, days & 15)).ravel()[:cal["count"] - 1].astype(int)
    assert (gaps == 15).sum() == len(cal["breaks"])
    gaps[gaps == 15] = cal["breaks"]
    assert (gaps > 0).all()
    dates = np.datetime64(cal["start"], "D") + np.r_[0, gaps.cumsum()]
    codes = np.frombuffer(b64decode(hist["data"], validate=True), dtype="<i4")
    assert len(codes) == item["n"] == len(dates) and codes[-1] == 0
    assert str(dates[0]) == item["first"] and str(dates[-1]) == item["last"]
    return pd.Series(np.exp(codes * hist["step"]), index=pd.DatetimeIndex(dates, name="date").as_unit("ns"),
                     name=symbol).loc[:ASOF]


def read_yahoo(fx, symbol, root=ROOT):
    """Keep only the attested, correctly quoted currency's completed hourly prints."""
    import gzip
    paths = list((root / "raw/yahoo_hour" / symbol).glob("*.json.gz"))
    if not paths:
        return fx.empty()
    for path in paths:
        doc = json.loads(gzip.decompress(path.read_bytes()))["chart"]["result"][0]
        meta = doc["meta"]
        assert meta["instrumentType"] == "CURRENCY" and meta["dataGranularity"] in ("1h", "60m")
        assert fx.f.yahoo_matches(symbol, meta)
        assert meta["currency"] == symbol[3:] and symbol[:3]+"/"+symbol[3:] in (
            meta.get("longName"), meta.get("shortName"))
        assert pd.Timestamp(json.loads(path.with_suffix(".meta").read_text())["retrieved_utc"]) >= NOW
    return fx.hourly_yahoo(root, symbol)


def observed_last_hour(h, strict):
    """A separate close panel. Do not build synthetic OHLC on incomplete days."""
    # Actual NY 16:00 start. The outer data deadline applies to the whole hour.
    h = h[~h.index.duplicated(keep="last")].sort_index()
    h = h[(h.index + pd.Timedelta(hours=1) <= NOW) & (h.index == h.index.floor("h"))]
    ok = (np.isfinite(h).all(axis=1) & h.low.gt(0)
          & h[["open", "close"]].max(axis=1).le(h.high)
          & h[["open", "close"]].min(axis=1).ge(h.low))
    h = h[ok].copy()
    local = h.index.tz_convert(NY).tz_localize(None)
    session = (local + pd.Timedelta(hours=7)).normalize()
    prior = h.close.groupby(session).shift()
    # A flat bar equal to the last observed close need not be a new quote.
    active = h.high.gt(h.low) | (prior.notna() & h.close.ne(prior))
    mask = (local.hour == 16) & (local.weekday < 5)
    finals = h[mask].set_axis(session[mask])
    fresh = active[mask].set_axis(session[mask])
    assert finals.index.is_unique
    # Do not readmit rolls excluded by A49's day-level checks.
    complete = h.groupby(session).size().eq(24).reindex(finals.index)
    candidate = finals.close[fresh & ~complete]
    candidate = candidate[~candidate.index.isin(strict.index)]
    merged = pd.concat([strict.close, candidate]).sort_index()
    mid = merged.shift().rolling(61, min_periods=5).median()
    reject = merged.gt(mid * 2) | merged.lt(mid / 2)
    runs = merged.ne(merged.shift()).cumsum()
    reject |= merged.groupby(runs).cumcount().ge(2)
    extra = candidate[~reject.reindex(candidate.index)]
    assert not extra.index.intersection(strict.index).size
    return extra, int((~fresh & ~complete).sum())


def build_inputs():
    """Reconstruct all C01 dailies first. Every extra observed close stays identifiable."""
    fx, _, audit = c01()
    fx.run(ROOT, "replay", pairs=SPOT)
    audit.audit(ROOT, ROOT, selected=SPOT)
    coverage = pd.read_csv(ROOT / "coverage.csv", keep_default_na=False).set_index("asset")
    provenance = pd.read_csv(ROOT / "sources.csv")
    checked = pd.read_csv(ROOT / "fx_audit.csv").set_index("asset")
    full, added, desc, urls = {}, {}, {}, {}
    for s in SPOT:
        b = pd.read_csv(ROOT / f"bars/{s}.csv", index_col=0, float_precision="round_trip")
        b.index = pd.DatetimeIndex(b.index, name="date")
        b = b.astype(float)
        info = coverage.loc[s]
        y = read_yahoo(fx, s)
        use_y = info.source.startswith("Yahoo") or (not len(b) and not y.empty)
        assert use_y or info.source.startswith("Dukascopy")
        # Same pair, cut and bar builder as C01. Like C04, preserve a
        # disjoint complete older epoch, never an overlapping vendor splice.
        strict, extra, flat_skips, prefix = b, pd.Series(dtype=float, index=b.index[:0]), 0, 0
        if s in THIN and use_y:
            extra, flat_skips = observed_last_hour(y, b)
            native = fx.hourly_duka(ROOT, s, [])
            if len(native) and "rejected" not in info.reason:
                older = fx.daily(s, native, ASOF, [])
                recent = b.index.union(extra.index)
                if len(older) and len(recent) and (recent.min() - older.index.max()).days > 14:
                    earlier, unused = observed_last_hour(native, older)
                    if len(earlier) and (recent.min()-earlier.index.max()).days > 14:
                        extra = pd.concat([earlier, extra])
                        flat_skips += unused
                    prefix = len(older)
                    strict = pd.concat([older, b])
        full[s], added[s] = strict, extra
        extra_checked = validate_closes(audit, ROOT, s, extra)
        assert strict.index.intersection(extra.index).empty
        chosen = "yahoo_hour" if use_y else "duka"
        receipts = provenance[provenance.path.str.startswith("raw/" + chosen + "/" + s + "/")]
        urls[s] = receipts.url.iloc[-1]
        desc[s] = dict(venue=("Dukascopy BID then " if prefix else "") +
                       ("Yahoo 60m" if use_y else "Dukascopy BID"),
                       c01_n=info.rows, prefix_n=prefix, flat_skips=flat_skips,
                       extra_checked=extra_checked,
                       quarantine_n=info.quarantine, raw_checked=checked.loc[s,"audited_bars"])
    from analogs import markets
    try:
        index = index_source(True)
        x, *_ = markets._chart(markets._Archive(ROOT, True), "DXY", NOW)
        hi, lo = x.high.reindex(index.index), x.low.reindex(index.index)
        valid = (hi >= index) & (lo <= index) & (hi > lo)
        full["DXY"] = pd.DataFrame(dict(close=index, high=hi[valid], low=lo[valid]))
        urls["DXY"] = json.loads((ROOT / "markets/DXY.json").read_text())["url"]
        desc["DXY"] = dict(venue="DX-Y.NYB index")
    except (ValueError, OSError, KeyError, RuntimeError, IndexError, TypeError):
        index = published("DXY")
        full["DXY"] = index.to_frame("close").reindex(columns=["close","high","low"])
        urls["DXY"] = published_url("DXY")
        desc["DXY"] = dict(venue="C04 DX-Y.NYB index")
    added["DXY"] = pd.Series(index=index.index[:0], dtype=float)
    # CNY may enter only strictly before the first CNH observation. No
    # H.10, alternative clock, or mechanical conversion from offshore FX.
    start = full["USDCNH"].index.min()
    cny = full["USDCNY"].index.union(added["USDCNY"].index)
    if (cny < start).any():
        raise ValueError("CNY prefix discovered. Split the two venues explicitly before any analysis.")
    return full, added, desc, urls


def published_url(s):
    return f"https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/{C04}/assets/{s}.json"


def make_calendar(closes):
    """Process each admitted session once in order. Never revise a recorded turn."""
    closes = closes.dropna()
    if closes.empty:
        return []
    assert closes.gt(0).all() and closes.index.is_unique and closes.index.is_monotonic_increasing
    assert (closes.index.weekday < 5).all()
    # h and the reversal deadline count weekdays. No return crosses a missing weekday.
    x = np.log(closes.asfreq("B"))
    dates, level = x.index, x.to_numpy()
    sigma = x.diff().rolling("365D", min_periods=126).std(ddof=1)
    sigma = sigma.where(dates >= dates[0] + pd.Timedelta(days=365))
    # A gap splits both impulse and reversal. Never splice a venue at the same date.
    groups = closes.index.to_series().diff().dt.days.gt(7).cumsum().reindex(dates)
    proposed = {}
    for h in (21, 42, 63):
        floor = int(np.ceil(.8 * (h + 1)))
        scale = sigma.shift(h)
        z = x.diff(h) / (scale * np.sqrt(h))
        is_peak = x.eq(x.rolling(h + 1, min_periods=floor).max()) & z.ge(2)
        is_trough = x.eq(x.rolling(h + 1, min_periods=floor).min()) & z.le(-2)
        keep = ((is_peak | is_trough) & scale.gt(0) & groups.eq(groups.shift(h)))
        for i in np.flatnonzero(keep):
            proposed.setdefault(i, []).append((h, z.iat[i], scale.iat[i]))
    events, pending = [], None
    last_confirmed, prev = -1, None
    for i in np.flatnonzero(x.notna()):
        if prev is not None and (dates[i] - dates[prev]).days > 7:
            pending = None
        prev = i
        if pending is not None:
            j, sign, h, vol = pending
            change = sign * (level[j] - level[i])
            if i - j > 21 or change <= 0:
                # The latest occurrence of a tie must independently qualify.
                pending = None
            elif change >= vol * np.sqrt(21):
                events.append(dict(event="peak" if sign > 0 else "trough",
                                   date=dates[j].date().isoformat(), known=dates[i].date().isoformat(),
                                   start=dates[j-h].date().isoformat(), horizon=h))
                last_confirmed, pending = i, None
        if pending is None and i in proposed:
            eligible = [c for c in proposed[i] if i - c[0] >= last_confirmed]
            if eligible:
                h, z, vol = max(eligible, key=lambda c: abs(c[1]))
                pending = i, np.sign(z), h, vol
    return events


def check_turns(closes, events):
    """Validate every extreme and first crossing against the observed, unfilled history."""
    if not events:
        return
    x = np.log(closes.dropna().asfreq("B"))
    previous = None
    for e in events:
        start, extreme, known = (pd.Timestamp(e[k]) for k in ("start", "date", "known"))
        assert start < extreme < known and (previous is None or start >= previous)
        assert len(x.loc[start:extreme]) == e["horizon"] + 1
        assert len(x.loc[extreme:known]) <= 22
        signed = x if e["event"] == "peak" else -x
        run = signed.loc[start:extreme]
        assert run.count() >= .8 * len(run)
        assert run.max() == signed[extreme]
        risk = x.diff().loc[:start].loc[lambda a: a.index > start - pd.Timedelta(days=365)].dropna()
        assert len(risk) >= 126 and start >= x.index[0] + pd.Timedelta(days=365)
        assert run.iloc[-1] - run.iloc[0] >= 2 * np.sqrt(e["horizon"]) * risk.std() - 1e-12
        reversal = signed[extreme] - signed.loc[extreme:known].dropna().iloc[1:]
        assert reversal.gt(0).all()
        threshold = risk.std() * np.sqrt(21)
        assert reversal.iloc[-1] >= threshold - 1e-12
        assert reversal.iloc[:-1].lt(threshold + 1e-12).all()
        assert x.loc[start:known].dropna().index.to_series().diff().dt.days.dropna().le(7).all()
        previous = known


def url_lookup(symbol, default):
    """A native event URL goes to the actual chart page containing the closing hour."""
    receipts = []
    for meta in (ROOT / "raw/duka" / symbol).glob("*.meta"):
        receipts.append((int(meta.name.split("_")[0]), json.loads(meta.read_text())["url"]))
    receipts.sort()

    def lookup(date):
        if "dukascopy" not in default:
            return default
        first = (pd.Timestamp(date) + pd.Timedelta(hours=16)).tz_localize(NY)
        return next(url for cursor, url in receipts if cursor >= first.timestamp())

    return lookup


def ledger_entry(symbol, strict, extra, src, desc, turns=None):
    used = pd.concat([strict, extra]).sort_index()
    elapsed = used.index.to_series().diff().dt.days
    assert used.index.is_unique and np.isfinite(used).all() and used.gt(0).all()
    assert (used.index.weekday < 5).all() and used.index[-1] <= ASOF
    old = published(symbol)
    take = strict.index.intersection(old.index)
    diff_n = ""
    if len(take) > 1:
        # Rounding independently log-rebased closes in C04 costs at most 1e-8 per return.
        delta = np.log(strict.loc[take]).diff() - np.log(old.loc[take]).diff()
        diff_n = int(delta.abs().gt(1.01e-8).sum())
    lag = (ASOF - used.index[-1]).days
    audit = used.rename("close").to_frame()
    audit["extra"] = audit.index.isin(extra.index)
    digest = hashlib.sha256(audit.to_csv(index_label="date").encode()).hexdigest()
    age = f"stale by {lag} day" + ("s" if lag != 1 else "") if lag else "at cutoff"
    return dict(instrument=symbol, economy=PAIR.get(symbol, ""), first=used.index[0].date(),
                last=used.index[-1].date(), stale_days=lag, status=age,
                sha256=digest,
                n=len(used), strict_n=len(strict), close_only_n=len(extra), gaps_gt_7d=elapsed.gt(7).sum(),
                adjacent_pairs=int(used.asfreq("B").diff().count()),
                max_adjacent_1y=used.asfreq("B").diff().rolling("365D").count().max(),
                max_gap_days=elapsed.max(), c04_common=len(take), changed=diff_n,
                turns=turns, source=src, **desc)


def save_text(path, text):
    """A replay that agrees leaves the original timestamp unchanged."""
    body = text.encode()
    if path.exists():
        if path.read_bytes() == body:
            return
        if path.parent == HERE / "events" or (HERE / "manifest.json").exists():
            raise ValueError(f"Changed C08 archive at {path.name}. Preserve the frozen version.")
    path.parent.mkdir(exist_ok=True, parents=True)
    temp = path.with_suffix(".pending")
    temp.write_bytes(body)
    temp.replace(path)


def save_panel(panel, suffix):
    """All input panels, including re-based C04 data, stay outside Git."""
    save_text(CACHE / f"fx{suffix}.csv", pd.DataFrame(panel).sort_index().rename_axis("date").to_csv())


def validate_closes(audit, root, symbol, samples):
    """Recheck closing hours against raw bytes with zoneinfo."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    if samples.empty:
        return 0
    dates = samples.index
    stamp = {d: int((datetime(d.year, d.month, d.day, 17, tzinfo=ZoneInfo(NY))
                     - timedelta(hours=1)).timestamp()) for d in dates}
    expected = set(stamp.values())
    candidates = [audit.raw_sample(root, symbol, "Yahoo 60m", expected)]
    # Some empty native responses have a null row. Only inspect a native
    # archive for closes that predate the actual hourly Yahoo window.
    if any(candidates[0].get(hour, [None]*4)[3] != samples.at[day] for day, hour in stamp.items()):
        candidates.append(audit.raw_sample(root, symbol, "Dukascopy", expected))
    for day, hour in stamp.items():
        assert any(hour in source and source[hour][3] == samples.at[day]
                   and all(x is not None and x > 0 for x in source[hour]) for source in candidates)
    return len(dates)


def other_hourly():
    """Supplemental currencies only for local markets touched by the alt series."""
    fx, _, audit = c01()
    fx.sources(OTHER, OTHER)
    receipts = pd.read_csv(OTHER / "sources.csv")
    context, rows = {}, []
    for s, economy in CONTEXT.items():
        for provider in ("chart","yahoo"):
            status = json.loads((OTHER / "raw/status" / provider / f"{s}.json").read_text())
            if status["reason"]:
                raise ValueError(f"{s} context {provider} missing. Inspect the private capture receipt.")
        native = fx.hourly_duka(OTHER, s, [])
        y = read_yahoo(fx, s, OTHER)
        joined = pd.concat([x.close[~x.index.duplicated(keep="last")] for x in (native, y)],
                           axis=1, join="inner").dropna()
        if len(joined) >= 20 and (joined.iloc[:,0]/joined.iloc[:,1]-1).abs().median() > .01:
            native = fx.empty()
        d = fx.daily(s, native, ASOF, [])
        b = fx.daily(s, y, ASOF, [])
        q, skips = observed_last_hour(y, b)
        first = b.index.union(q.index).min()
        prefix = 0
        venue = "Yahoo 60m"
        if len(d) and (pd.isna(first) or (first-d.index.max()).days > 14):
            prefix = len(d)
            b = pd.concat([d,b])
            venue = "Dukascopy BID then Yahoo 60m"
        if len(b) + len(q) == 0:
            rows.append(dict(instrument=s, economy=economy, role="no data", n=0))
            continue
        count = validate_closes(audit, OTHER, s, pd.concat([b.close, q]))
        url = receipts[receipts.path.str.startswith("raw/yahoo_hour/"+s+"/")].url.iloc[-1]
        note = dict(venue=venue, prefix_n=prefix, flat_skips=skips, context_checked=count)
        eligible = len(b) + len(q) >= 20
        rows.append(ledger_entry(s, b.close, q, url, note) |
                    dict(economy=economy, role="local context" if eligible else "sparse context excluded"))
        if eligible:
            context[s] = pd.concat([b.close, q]).sort_index()
    return context, rows


def more_fx():
    """Local-currency context for alternative data. These are not additional turn targets."""
    extra = dict(zip("USDHKD USDMXN USDSEK USDNOK USDZAR".split(), "HKG MEX SWE NOR ZAF".split(), strict=True))
    panel = {s: published(s) for s in extra}
    other, rows = other_hourly()
    save_panel(panel | other, "_other")
    return rows + [ledger_entry(s, v, v.iloc[:0], published_url(s),
                         dict(venue="C04 rebased 17 NY")) | dict(economy=extra[s], role="local context")
            for s, v in panel.items()]


def verify_sources(events, panel):
    """Match each event close to the precise public response named on its row."""
    import gzip
    from analogs import markets
    receipts = pd.read_csv(ROOT / "sources.csv").set_index("url")
    for url, rows in events.groupby("source"):
        assert url.startswith("https://")
        if rows.instrument.eq("DXY").all():
            index = (published("DXY") if url == published_url("DXY") else
                     markets._chart(markets._Archive(ROOT, True), "DXY", NOW)[0].close)
            for date in rows.date:
                assert panel["DXY"].at[pd.Timestamp(date)] == index.loc[date]
            continue
        payload = gzip.decompress((ROOT / receipts.at[url, "path"]).read_bytes()).strip()
        if "dukascopy" in url:
            lookup = {r[0] // 1000: r[4] for r in json.loads(payload[4:-2]) if r and r[5] > 0}
        else:
            y = json.loads(payload)["chart"]["result"][0]
            lookup = dict(zip(y["timestamp"], y["indicators"]["quote"][0]["close"], strict=True))
        for row in rows.itertuples():
            date = pd.Timestamp(row.date)
            stamp = int((date + pd.Timedelta(hours=16)).tz_localize(NY).timestamp())
            assert lookup[stamp] == panel[row.instrument].at[date]


def write_results(full, added, desc, urls):
    rows, ledger = [], []
    rng = np.random.default_rng(SEED)
    strict = {s: full[s].close for s in PAIR}
    complete = {s: pd.concat([strict[s], added[s]]).sort_index() for s in PAIR}
    for s, economy in PAIR.items():
        turns = make_calendar(complete[s])
        check_turns(complete[s], turns)
        # Prefix invariance at actual reversals, and the weekday before them.
        for j in rng.choice(len(turns), size=min(3, len(turns)), replace=False):
            end = pd.Timestamp(turns[j]["known"])
            assert make_calendar(complete[s].loc[:end]) == turns[:j + 1]
            assert make_calendar(complete[s].loc[:end - pd.Timedelta(days=1)]) == turns[:j]
        endpoint = url_lookup(s, urls[s])
        for event in turns:
            # Audit the prior volatility window as well as the dated move.
            risk_start = pd.Timestamp(event["start"]) - pd.Timedelta(days=364)
            start = pd.bdate_range(risk_start, periods=1)[0] - pd.offsets.BDay()
            use_extra = len(added[s].loc[start:event["known"]]) > 0
            basis = "index" if s == "DXY" else "with_closes" if use_extra else "complete"
            rows.append(dict(economy=economy, family="fx", instrument=s, event=event["event"],
                             date=event["date"], known=event["known"], source=endpoint(event["date"]),
                             start=event["start"], horizon=event["horizon"], basis=basis))
        ledger.append(ledger_entry(s, strict[s], added[s], urls[s], desc[s], len(turns)) | dict(role="turn"))
    ledger.append(ledger_entry("USDCNY", full["USDCNY"].close, added["USDCNY"], urls["USDCNY"],
                               desc["USDCNY"]) | dict(role="no pre-CNH dates", economy="CHN"))
    ledger.extend(more_fx())
    save_panel(complete, "")
    save_panel(strict, "_strict")
    save_panel({s: added[s] for s in PAIR}, "_closes")
    for field in ("high", "low"):
        save_panel({s: full[s][field] for s in PAIR}, "_" + field)
    events = pd.DataFrame(rows).sort_values(["instrument","date"])
    coverage = pd.DataFrame(ledger).convert_dtypes()
    verify_sources(events, complete)
    write_notes(coverage, events)
    save_text(HERE / "events/fx.csv", events.to_csv(index=False))
    save_text(HERE / "fx_coverage.csv", coverage.to_csv(index=False))
    print(coverage[["instrument","first","last","strict_n","close_only_n","adjacent_pairs",
                    "turns","c04_common","changed"]].to_string(index=False))


def write_notes(coverage, events):
    focus = coverage[coverage.role == "turn"]
    spot = focus[focus.instrument != "DXY"]
    thin = spot[spot.close_only_n > 0]
    additional = coverage[coverage.role == "local context"]
    sparse = coverage[coverage.role == "sparse context excluded"]
    old = coverage[coverage.instrument == "USDCNY"].iloc[0]
    n_extra = events.basis.eq("with_closes").sum()
    n_short = len(focus) - events.instrument.nunique()
    archive = pd.read_csv(ROOT / "sources.csv")
    index = focus[focus.instrument == "DXY"].iloc[0]
    log = pd.read_csv(ROOT / "cleaning_log.csv")
    quarantine = log[log.action == "quarantine"]
    link = "https://github.com/mayank201181/Claudemacrotrades/blob/"
    lines = [
        "# FX calendar and data audit",
        "",
        f"**DESCRIPTIVE · {ASOF.date()} cut.** {len(events):,} confirmed extremes across "
        f"{events.instrument.nunique()} of {len(focus)} targets. {n_extra} use supplemental closes "
        "in the move, reversal or volatility history. Lack of an event can reflect limited history.",
        "",
        f"- [C01 reconstruction]({link}{C01}/research/c01/fx.py) replays "
        f"{len(archive):,} archived public hourly responses, including empty responses and the CNY check. "
        "It checks both payload and compressed hashes. The native quote guard runs in time order. "
        "A same-hour median absolute difference over 1% on 20 or more matched observations rejects "
        "the native source. If the native series ends more than seven days early or is empty, a newer "
        "Yahoo hourly series can replace it. These checks are specific to the vendor snapshot.",
        f"- {int(spot.strict_n.sum()):,} complete 24-hour rolls and {int(spot.close_only_n.sum()):,} "
        "separately marked closing-hour observations. Each spot close must come from the hour ending "
        "at 17:00 New York. Yahoo quotes are indicative. Thin markets can close locally hours earlier. "
        "An unchanged, flat closing hour is insufficient for a supplemental observation. "
        "The five thin pairs are listed below. No synthetic quotes, delayed fixings or missing-hour fills.",
        f"- DXY spans {index['first']} to {index['last']} ({index.status}). "
        "The early segment is a vendor reconstruction. C04 requires the previous close of the exchange index "
        "to agree with its closing window when the daily field is unavailable. No Yahoo daily currency candle "
        "enters any pair.",
        f"- The earliest accepted onshore CNY observation was {old['first']}, later than the first "
        f"offshore observation ({focus[focus.instrument == 'USDCNH'].iloc[0]['first']}). "
        "It cannot extend CNH. Empty native responses for several Asian pairs leave the "
        "rolling 730-day Yahoo hourly window. The separate Dukascopy binary archive returned "
        f"HTTP 429 on the KRW probe, as in [C04]({link}{REFS['astra/c04-analogs']}/research/c04/fx_notes.md). "
        "The public chart service supplied the other histories.",
        "",
        "## Thin-market coverage",
        "",
        "| Pair | Complete | Additional | Adjacent weekdays | Last close | Age | Confirmed turns |",
        "|---|---:|---:|---:|---|---|---:|",
    ]
    for r in thin.itertuples():
        lines.append(f"| {r.instrument} | {r.strict_n} | {r.close_only_n} | {r.adjacent_pairs} | "
                     f"{r.last} | {r.status} | {r.turns} |")
    absent = sorted(set(focus.instrument) - set(events.instrument))
    if n_short:
        insufficient = [s for s in absent if focus.loc[focus.instrument == s, "max_adjacent_1y"].iloc[0] < 126]
        none = sorted(set(absent) - set(insufficient))
        lines.append("")
        if insufficient:
            lines.append("Insufficient consecutive weekday returns to estimate risk for " +
                         ", ".join(insufficient) + ".")
        if none:
            lines.append("No qualifying confirmed turn for " + ", ".join(none) + ".")
    lines += [
        "",
        "## Checks and omissions",
        "",
        f"- The pinned C01 raw-hour audit exactly reproduced {int(spot.raw_checked.sum()):,} "
        "complete spot sessions. A separate comparison checked "
        f"{int(spot.extra_checked.sum()):,} additional closes against the source bytes. "
        "Each event close matched the archived response at its source URL. "
        "Every event passed the prior-risk, excursion, time limit and first-reversal checks. "
        "Truncated histories gave the same sequence at up to three random confirmations per pair "
        "and excluded the corresponding reversal one day earlier.",
        f"- [Coverage](fx_coverage.csv) counts {int(focus.c04_common.sum()):,} common primary "
        f"dates with the pinned C04 packed history. {int(pd.to_numeric(focus.changed).sum())} "
        "log moves between consecutive matched dates fell outside the rounding bound. "
        "The SHA-256 binds the dated input closes and supplemental flags. "
        "C01 and each primary input retain their own clocks. No attempt is made to restore "
        "quarantined extremes, which can understate tail exposure.",
    ]
    for s, q in quarantine.groupby("asset"):
        if s in PAIR:
            reason = q.reason.iloc[0].removeprefix("duka_guard_")
            if len(q) == 1:
                lines.append(f"- The {reason} check excluded {s} on {q.date.min()}.")
            else:
                lines.append(f"- The {reason} check excluded {len(q)} sessions for {s} "
                             f"from {q.date.min()} through {q.date.max()}.")
    for r in focus[focus.max_gap_days > 90].itertuples():
        lines.append(f"- {r.instrument} has a {r.max_gap_days:,}-calendar-day gap between observed closes.")
    lines += [
        "",
        "## Additional local currencies",
        "",
        "Only the matched local-market comparisons can use "
        + ", ".join(additional.instrument.sort_values()) + ". "
        "The C04 archive supplies rebased histories for the available G10 and EM crosses. "
        "Other currencies use the same hourly checks, including the observed final-hour supplement. "
        "Separate provider epochs require more than 14 calendar days between them. "
        "A minimum of 20 closes applies to these context-only inputs.",
    ]
    if not sparse.empty:
        lines.append("Excluded for sparse closing-hour coverage — " +
                     ", ".join(f"{r.instrument} ({r.n})" for r in sparse.itertuples()) + ".")
    lines += ["", "## Replay", "",
              "Run `python research/c08/fx_data.py --fetch` from the repository root with the "
              "[pinned revisions](revisions.json) available locally and the C01 dependencies. "
              "Use `--replay` with the captured private cache to recheck the bytes offline. "
              "A later download can differ as the hourly window rolls forward or vendors revise history.", ""]
    save_text(HERE / "fx_notes.md", "\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fetch", action="store_true")
    mode.add_argument("--replay", action="store_true")
    options = parser.parse_args()
    if options.fetch:
        capture()
    write_results(*build_inputs())
