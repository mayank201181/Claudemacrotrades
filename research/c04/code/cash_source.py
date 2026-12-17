"""Public exchange data for C04. Private input files and receipts stay outside Git.

Use build(raw, target, cutoff, fetch). Only a refresh contacts the network.
"""
from __future__ import annotations

import argparse
import gzip
import json
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote, urlencode
from cash_nikkei import nikkei

import pandas as pd
import numpy as np
from hybrid import market_sources, transport
from technicals import data, feeds

EQ = "SPX NDX SX5E DAX N225 HSI KOSPI TAIEX ASX200".split()
FUT = "WTI BRENT COPPER GOLD_FUT".split()
CONTEXT = ["DXY", "VIX"]
SYMBOLS = EQ + FUT + CONTEXT
Y = {s: feeds.YAHOO[s] for s in SYMBOLS}
NY = "America/New_York"


def yahoo(ticker, cutoff):
    if ticker.upper().endswith("=X"):
        raise ValueError("Yahoo daily spot FX is prohibited")
    q = dict(interval="1d", period1=int(pd.Timestamp(year=1900, month=1, day=1, tz="UTC").timestamp()),
             period2=int((cutoff + pd.Timedelta(days=1)).normalize().timestamp()))
    return market_sources.YAHOO + quote(ticker, safe="") + "?" + urlencode(q)


def request(raw, key, url, fetch):
    """Save UTF-8 receipt even when public source has no observations."""
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / (key + ".gz")
    rec = raw / (key + ".json")
    if fetch and not rec.exists():
        info = dict(key=key, url=url, fetched=pd.Timestamp.now(tz="UTC").isoformat(),
                    status="ok", bytes=0, sha256="")
        try:
            content = transport.get_bytes(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            info.update(sha256=sha256(content).hexdigest(), bytes=len(content))
            feeds.rawsave(path, content)
        except (OSError, RuntimeError, ValueError) as exc:
            info["status"] = type(exc).__name__ + " " + str(getattr(exc, "code", ""))
        rec.write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    info = json.loads(rec.read_text())
    assert info["url"] == url
    if info["status"] != "ok":
        raise ValueError(info["status"])
    raw_bytes = gzip.decompress(path.read_bytes())
    assert sha256(raw_bytes).hexdigest() == info["sha256"]
    return raw_bytes, info


def chart(raw, key, ticker, cutoff, fetch):
    body, receipt = request(raw, key, yahoo(ticker, cutoff), fetch)
    rows = json.loads(body)["chart"]["result"]
    if not rows or not rows[0].get("timestamp"):
        raise ValueError("No daily history")
    r = rows[0]
    meta = r["meta"]
    if meta["symbol"].upper() != ticker.upper() or meta.get("dataGranularity") != "1d":
        raise ValueError("Ticker or frequency mismatch")
    zone = meta["exchangeTimezoneName"]
    idx = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert(zone).tz_localize(None).normalize()
    frame = pd.DataFrame({k: r["indicators"]["quote"][0][k] for k in feeds.OHLC}, index=idx)
    forming = feeds.forming_day(meta, zone, int(pd.Timestamp(receipt["fetched"]).timestamp()))
    if len(frame) and forming == frame.index[-1]:
        frame = frame.iloc[:-1]
    return frame[~frame.index.duplicated(keep="last")].sort_index(), meta


# The quote fields in this workbook are exchange settlements.  EIA publishes an
# archive. Its weekly republication date is not the first trading information date.
EIA = "https://www.eia.gov/dnav/pet/xls/PET_PRI_FUT_S1_D.xls"
NIKKEI = "https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_en.csv"
TWSE = "https://www.twse.com.tw/rwd/en/TAIEX/MI_5MINS_HIST?"
# S&P DJI index launch, verified against its S&P/ASX series brochure.
ASX_LAUNCH = pd.Timestamp("2000-04-03")
# JPX records Saturday trading through January 1989.
SATURDAY_END = pd.Timestamp("1989-02-01")


def _supplement(asset, raw, expected, fetch):
    """Separate, whole official endpoint candle. Never splice an opening or close."""
    from io import BytesIO
    if asset == "N225":
        body, _ = request(raw, "publisher_N225", NIKKEI, fetch)
        df = pd.read_csv(BytesIO(body), encoding="cp932", encoding_errors="replace")
        df = df.rename(columns={"Date of Data": "Date"})
    elif asset == "TAIEX":
        url = TWSE + urlencode(dict(date=expected.strftime("%Y%m01"), response="json"))
        body, _ = request(raw, "publisher_TAIEX", url, fetch)
        payload = json.loads(body)
        if payload.get("stat") != "OK" or "TAIEX" not in payload.get("title", ""):
            raise ValueError("No official TAIEX OHLC")
        df = pd.DataFrame(payload["data"], columns=payload["fields"]).rename(
            columns={"Opening Index": "Open", "Highest Index": "High",
                     "Lowest Index": "Low", "Closing Index": "Close"})
    else:
        raise ValueError(asset)
    df.index = pd.to_datetime(df.pop("Date"), format="%Y/%m/%d", errors="coerce")
    df = df.rename(columns=str.lower)[feeds.OHLC].replace(",", "", regex=True)
    df = df.loc[df.index.notna()].astype(float).sort_index()
    assert df.index.is_unique
    return df.loc[:expected]


def _settlements(raw, fetch):
    from io import BytesIO
    workbook, _ = request(raw, "eia_cl", EIA, fetch)
    sheet = pd.read_excel(BytesIO(workbook), sheet_name="Data 1", header=2, index_col=0)
    if not all(str(k).startswith(f"Cushing, OK Crude Oil Future Contract {i} (Dollars per Barrel)")
               for i, k in enumerate(sheet.columns[:2], 1)):
        raise ValueError("Unidentified EIA contracts")
    curve = sheet.iloc[:, :2].copy()
    curve.columns = ["f1", "f2"]
    curve.index = pd.DatetimeIndex(curve.index)
    assert curve.index.is_unique
    return curve.sort_index()


def expiries(idx):
    """Planned NYMEX CL expiry dates, using the regular US exchange holidays.

    Regular holidays exclude unscheduled closures identified after a listing.
    See EIA's definitions and NYMEX Rule 200102.F. Never use outcome prices to
    infer a contract switch or to shift an expiry date.
    """
    import exchange_calendars as xc
    months = pd.period_range(idx[0], idx[-1], freq="M")
    start, end = months[0].start_time, months[-1].end_time.normalize()
    holidays = xc.get_calendar("XNYS").regular_holidays.holidays(start=start, end=end)
    planned = np.busdaycalendar(holidays=holidays.to_numpy(dtype="datetime64[D]"))
    anchors = (months.start_time + pd.Timedelta(days=24)).to_numpy(dtype="datetime64[D]")
    return pd.DatetimeIndex(np.busday_offset(anchors, -3, "backward", busdaycal=planned))


def _verified_roll_open(archive, asset, ticker, history, day):
    """Read an observed Globex open only from cached same-symbol endpoint checks.

    An intraday front can switch on a different clock from the daily series.
    Require both resolutions at the exact session start and check their
    convention against the two preceding daily opens. Never use a later tick.
    """
    if asset not in {"WTI", "NATGAS"} or day.weekday() >= 5:
        return None
    prior = history.loc[history.index < day, "open"].tail(2)
    if len(prior) != 2 or prior.isna().any():
        return None
    starts = prior.index.append(pd.DatetimeIndex([day])) - pd.Timedelta(hours=6)
    try:
        bars = []
        for interval in ("1m", "5m"):
            frame, meta = intraday(archive, asset, ticker, interval, False, "FUTURE")
            if meta["exchangeTimezoneName"] != NY or not frame.index.is_unique:
                return None
            q = frame.reindex(starts)[[*feeds.OHLC, "volume"]]
            if not np.isfinite(q).all().all() or not q.gt(0).all().all():
                return None
            if (q.high < q[["open", "close"]].max(axis=1)).any() or (
                    q.low > q[["open", "close"]].min(axis=1)).any():
                return None
            if not np.allclose(q.open.iloc[:-1], prior, rtol=1e-6, atol=0):
                return None
            bars.append(q)
    except (FileNotFoundError, KeyError, IndexError, TypeError, ValueError):
        return None
    short, long = bars
    if (not np.allclose(short.open, long.open, rtol=1e-6, atol=0)
            or (short.high > long.high).any() or (short.low < long.low).any()):
        return None
    return float(short.open.iloc[-1])


def _roll(yahoo_frame, eia, expected, *, calendar=expiries, terminal_open=None, notes=None):
    """Use contemporaneous settlement pairs and never rewrite old observations."""
    archive = eia.loc[eia.dropna().index[0]:expected]
    observed = archive.f1.dropna().rename("close").to_frame().reindex(columns=feeds.OHLC)
    x = pd.concat([observed, yahoo_frame.loc[yahoo_frame.index > observed.index[-1]]])
    x = x.copy()
    x["unscaled_close"] = x.close
    idx = x.index
    adjustment = pd.Series(1., index=idx)
    events = []
    paired = archive.dropna()
    for ex in calendar(idx):
        i = idx.searchsorted(ex, side="right")
        if not (0 < i < len(x)):
            continue
        new, old = idx[i], idx[i - 1]
        pair = paired.loc[:ex].tail(1)
        if ex <= observed.index[-1] and len(pair) and (ex - pair.index[0]).days <= 7:
            pair_day = pair.index[0]
            if len(archive.loc[pair_day:ex].f1.dropna()) > 6:
                raise ValueError("Old expiry tape")
            f1, f2 = pair.iloc[0]
            if min(f1, f2) <= 0:
                raise ValueError("Nonpositive pair at switch")
            method = "expiry" if pair_day == ex else "prior_pair"
            factor = f1 / f2
        else:
            method, pair_day = "open_link", None
            # After the published settlement archive ends, omit only the
            # roll-night gap. Leave the genuine new-session change untouched.
            if i == len(x)-1 and pd.isna(x.open.iat[i]):
                opening = terminal_open(new) if terminal_open is not None else None
                if opening is None:
                    # The missing session is the very last observation, so
                    # trimming it cannot bridge an interior contract switch.
                    if notes is not None:
                        notes.append(f"Withheld {new.date()} close after {ex.date()} expiry. "
                                     "No verified post-expiry open.")
                    x = x.iloc[:-1].copy()
                    adjustment = adjustment.iloc[:-1]
                    break
                x.at[new, "open"] = opening
                if notes is not None:
                    notes.append(f"Post-expiry open for {new.date()} verified on same-symbol "
                                 "1m and 5m 18:00 New York bars and two prior daily opens.")
            factor = x.close.iat[i - 1] / x.open.iat[i]
        if not (np.isfinite(factor) and factor > 0):
            raise ValueError("Unsupported nonpositive roll link")
        adjustment.iat[i] *= factor
        events.append(dict(expiry=ex.date(), old_session=old.date(), new_session=new.date(),
                           pair_day=pair_day.date() if pair_day is not None else "",
                           method=method, link=factor))
    x["raw_to_adjusted"] = adjustment.cumprod()
    x[feeds.OHLC] = x[feeds.OHLC].mul(x.raw_to_adjusted, axis=0)
    return x, pd.DataFrame(events)


def _stamp(asset, dates):
    """C01 cap on external features. Later standard close for cross-market access."""
    import exchange_calendars as xc
    symbol = asset
    zone, hour, minute = data.CLOCKS.get(
        symbol, (NY, 17 if asset in CONTEXT or asset in FUT else 16, 0))
    def utc_clock(h, m):
        return (dates + pd.Timedelta(hours=h, minutes=m)).tz_localize(zone).tz_convert("UTC")
    available = utc_clock(hour, minute)
    info = utc_clock(12, 0) if asset in FUT else available
    exchange = data.EXCHANGES.get(symbol)
    if asset in EQ and exchange:
        start = dates.min() - pd.Timedelta(days=4)
        stop = dates.max() + pd.Timedelta(days=4)
        earliest, latest = xc.get_calendar(exchange).bound_min(), xc.get_calendar(exchange).bound_max()
        if earliest is not None:
            start = max(start, earliest)
        if latest is not None:
            stop = min(stop, latest)
        if start < stop:
            schedule = xc.get_calendar(exchange, start=start, end=stop).closes
            actual = pd.DatetimeIndex(schedule.reindex(dates))
            info = info.where(actual.isna() | (info <= actual), actual)
            available = available.where(actual.isna() | (available >= actual), actual)
            if exchange == "XTKS":  # Unknown early holiday schedule, conservative time.
                info = info.where(actual.notna(), utc_clock(15, 0))
    return info, available


def intraday(archive, asset, ticker, interval, fetch, kind):
    url = market_sources.YAHOO + quote(ticker, safe="") + "?" + urlencode(
        dict(interval=interval, range="5d"))
    body, _ = request(archive / interval, asset, url, fetch)
    r = json.loads(body)["chart"]["result"][0]
    m = r["meta"]
    if (m["symbol"].upper() != ticker.upper() or m["dataGranularity"] != interval or
            m["instrumentType"] != kind):
        raise ValueError("Intraday identity mismatch")
    idx = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert(
        m["exchangeTimezoneName"]).tz_localize(None)
    x = pd.DataFrame(r["indicators"]["quote"][0], index=idx)
    return x.dropna(subset=["close"]), m


def endpoint(archive, asset, ticker, kind, day, fetch, settlement=None):
    """Verify a published closing field against both native intraday resolutions.

    A daily bar still forming is never used as a completed close. On an
    overnight instrument only the previousClose field may enter, never a tick
    observed after the specified session ended.
    """
    answers = []
    for interval in ("1m", "5m"):
        intr, m = intraday(archive, asset, ticker, interval, fetch, kind)
        within = intr.loc[intr.index.normalize() == day]
        if within.empty:
            raise ValueError("No intraday confirmation")
        quote_day = pd.Timestamp(m["regularMarketTime"], unit="s", tz="UTC").tz_convert(
            m["exchangeTimezoneName"]).tz_localize(None)
        if settlement is not None:
            if not (day + pd.Timedelta(hours=18) <= quote_day < day + pd.Timedelta(days=1, hours=17)):
                raise ValueError("Next contract session is not the adjacent session")
            value = float(m["previousClose"])
            if asset != "DXY" and not np.isclose(
                    m["fulldayPrice"] - m["fulldayChange"], value, rtol=1e-6):
                raise ValueError("Ambiguous underlying settlement")
            edge = day + pd.Timedelta(minutes=settlement)
            window = within.loc[(within.index >= edge - pd.Timedelta(minutes=5)) & (within.index < edge)]
            margin = max(1e-7, abs(value) * 1e-6)
            if window.empty or not window.low.min() - margin <= value <= window.high.max() + margin:
                raise ValueError("Unconfirmed settlement field")
            evidence = "previousClose in settlement window"
        else:
            if quote_day.normalize() == day:
                value = float(m["regularMarketPrice"])
                evidence = "completed session terminal quote"
            elif quote_day.normalize() > day:
                later = intr.index[intr.index.normalize() > day].normalize().unique()
                if len(later) != 1:
                    raise ValueError("Previous close date is ambiguous")
                value = float(m["previousClose"])
                evidence = "previousClose confirmed by terminal print"
            else:
                raise ValueError("No session endpoint")
            if not np.isclose(within.close.iloc[-1], value, rtol=1e-6):
                raise ValueError("Terminal observation differs from the reported close")
        answers.append(value)
    if not np.isfinite(answers).all() or not np.isclose(*answers, rtol=1e-6):
        raise ValueError("Endpoint quote disagreement")
    return answers[0], evidence


def close_frame(frame, asset, log, weekends=False):
    """Preserve observed closes where an open or trading range is unavailable."""
    x = frame[feeds.OHLC].apply(pd.to_numeric, errors="coerce").sort_index().copy()
    x.index = pd.DatetimeIndex(x.index).normalize()
    if not x.index.is_unique:
        raise ValueError("Duplicate daily labels")
    def remove(mask, reason):
        nonlocal x
        data.record(log, asset, x.index[mask], "drop", reason)
        x = x.loc[~mask]
    remove(~np.isfinite(x.close) | (x.close == 0), "absent or zero close")
    if asset != "WTI":
        remove(x.close < 0, "invalid negative index or metal price")
    if not weekends:
        weekend = x.index.weekday >= 5
        if asset == "N225":
            weekend &= ~((x.index < SATURDAY_END) & (x.index.weekday == 5))
        remove(weekend, "non-session weekend")
    if asset == "ASX200":
        remove(x.index < ASX_LAUNCH, "before S&P/ASX 200 launch")
    same = x.close.ne(x.close.shift()).cumsum()
    remove(x.groupby(same).cumcount() >= 2, "third repeated identical close")
    ok = (np.isfinite(x[feeds.OHLC]).all(axis=1) & x.high.gt(x.low) &
          x.high.ge(x[["open", "close"]].max(axis=1)) & x.low.le(x[["open", "close"]].min(axis=1)))
    x.loc[~ok, ["open", "high", "low"]] = np.nan
    return x.rename_axis("date")


def _source(asset, archive, expected, cutoff, fetch, log):
    details = []
    source = f"Yahoo Finance {Y[asset]} daily"
    frame, meta = chart(archive, asset, Y[asset], cutoff, fetch)
    kind = "FUTURE" if asset in FUT else "INDEX"
    if meta.get("instrumentType") != kind:
        raise ValueError("Ticker metadata is not the requested market")
    frame = frame.loc[:expected].copy()
    if asset in ("N225", "TAIEX"):
        try:
            official = _supplement(asset, archive, expected, fetch)
            if expected in official.index and pd.notna(official.at[expected, "close"]):
                frame = pd.concat([frame.loc[frame.index != expected], official.loc[[expected]]]).sort_index()
                source += " + " + ("Nikkei" if asset == "N225" else "TWSE") + " latest official"
        except (KeyError, ValueError, TypeError):
            details.append("Publisher supplement unavailable.")
    if asset == "N225":
        history = nikkei(archive / "nikkei", fetch, SATURDAY_END)
        history = history.loc[:expected]
        compare = history.close.rename("official").to_frame().join(frame.close, how="inner").dropna()
        same = np.isclose(compare.close, compare.official, rtol=1e-6, atol=.005)
        if not len(same) or same.mean() < .90:
            raise ValueError("Insufficient Nikkei overlap")
        source += " + Nikkei historical archive"
        details.append(f"Official early history including Saturday sessions. {same.sum()}/{len(same)} matching closes.")
        frame = pd.concat([history, frame.loc[frame.index > history.index[-1]]])
    if expected not in frame.index or pd.isna(frame.at[expected, "close"]):
        settle = {"WTI": 870, "BRENT": 870, "COPPER": 780, "GOLD_FUT": 810, "DXY": 1020}
        try:
            value, evidence = endpoint(archive, asset, Y[asset], kind, expected, fetch, settle.get(asset))
            frame.loc[expected, feeds.OHLC] = [np.nan, np.nan, np.nan, value]
            details.append("Endpoint from 1m and 5m " + evidence + ".")
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            details.append("No verified terminal field (" + type(exc).__name__ + ").")
    x = close_frame(frame, asset, log)
    if x.empty:
        raise ValueError("No usable observations")
    x["unscaled_close"] = x.close
    x["raw_to_adjusted"] = 1.
    rolls = None
    if asset == "WTI":
        curve = _settlements(archive, fetch)
        common = x.close.to_frame().join(curve.f1).dropna()
        same = (common.close - common.f1).abs() <= .0051
        if len(common) < 250 or same.mean() < .90:
            raise ValueError("Unverified first tenor")
        x, rolls = _roll(x, curve, expected, notes=details,
                         terminal_open=lambda day: _verified_roll_open(archive, asset, Y[asset], x, day))
        source = "EIA NYMEX F1/F2 + " + source
        details.append(f"Continuous adjusted WTI. {same.sum()}/{len(same)} common closes within half tick.")
    elif asset in FUT:
        details.append("Vendor front contract, roll gaps retained.")
    if asset == "DAX":
        details.append("Performance index.")
    if asset == "DXY":
        details.append("Exchange index. Early vendor reconstruction predates launch.")
    if asset == "SPX":
        details.append("Includes predecessor history.")
    x.index.name = "date"
    x["cut_utc"], x["available_utc"] = _stamp(asset, x.index)
    x = x.loc[x.available_utc <= cutoff].copy()
    return x, source, details, rolls


def source_ledger(raw, archive, symbols):
    receipts = []
    for p in sorted(archive.rglob("*.json")):
        rec = json.loads(p.read_text())
        if rec["key"] not in symbols and not rec["key"].startswith(("publisher_", "nikkei_", "eia_cl")):
            continue
        if "snapshots" in p.parts:
            continue
        if rec["status"] == "ok":
            path = p.with_suffix(".gz")
            body = path.read_bytes()
            if sha256(gzip.decompress(body)).hexdigest() != rec["sha256"]:
                raise ValueError("Cash archive digest mismatch")
            rec.update(path=str(path.relative_to(raw)), fetched_utc=rec.pop("fetched"),
                       body_sha256=rec["sha256"], sha256=sha256(body).hexdigest())
        receipts.append(rec)
    return pd.DataFrame(receipts)


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    """Return the same table written to coverage_cash.csv."""
    raw, target = Path(raw), Path(target)
    cutoff = pd.Timestamp(cutoff).tz_convert("UTC")
    archive = raw / cutoff.strftime("%Y%m%dT%H%M%SZ")
    (target / "bars").mkdir(parents=True, exist_ok=True)
    log, rows = [], []
    for asset in SYMBOLS:
        expected = data.clock(asset, cutoff)[0]
        bars, source, details, rolls = _source(asset, archive, expected, cutoff, fetch, log)
        if rolls is not None:
            rolls.to_csv(target / "cash_rolls.csv", index=False, float_format="%.17g")
        assert bars.index.is_unique and bars.index.is_monotonic_increasing
        assert (bars.available_utc >= bars.cut_utc).all()
        assert bars.available_utc.is_monotonic_increasing
        assert np.isfinite(bars.close).all()
        for col in ("cut_utc", "available_utc"):
            bars[col] = bars[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        lag = int((expected - bars.index[-1]).days)
        status = "stale" if lag else "fresh"
        if lag:
            details.append(f"Stale by {lag} calendar days vs expected.")
        fields = [*feeds.OHLC, "cut_utc", "available_utc", "unscaled_close", "raw_to_adjusted"]
        bars[fields].to_csv(target / "bars" / (asset + ".csv"), float_format="%.17g")
        cls = "Equities" if asset in EQ else "Commodities" if asset in FUT else (
            "FX" if asset == "DXY" else "Conditioning")
        rows.append(dict(asset=asset, asset_class=cls, source=source, status=status,
                         detail=" ".join(details), first=bars.index[0].date(),
                         last=bars.index[-1].date(), n=len(bars),
                         unit="index" if asset not in FUT else "quote", expected=expected.date(),
                         bar_type="close plus available OHLC", last_available_utc=bars.available_utc.iloc[-1]))
    table = pd.DataFrame(rows)
    table.to_csv(target / "coverage_cash.csv", index=False)
    pd.DataFrame(log, columns=["asset", "date", "action", "reason"]).to_csv(
        target / "cleaning_cash.csv", index=False)
    source_ledger(raw, archive, SYMBOLS).to_csv(target / "sources_cash.csv", index=False)
    return table


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("cutoff", type=pd.Timestamp)
    parser.add_argument("--fetch", action="store_true")
    print(build(**vars(parser.parse_args())).to_string(index=False))
