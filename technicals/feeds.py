"""Source-native, private A49 downloads. Raw responses never enter the dashboard branch."""

from __future__ import annotations
import gzip
import json
import math
import os
from urllib.parse import quote, urlencode
from itertools import combinations
from datetime import timezone, datetime, timedelta
from zoneinfo import ZoneInfo
import pandas as pd
from hybrid import collect, market_sources, transport, duka_guard
from scripts.trendlabels.trendlabels import checked_overnight, dated_contract, hourly_url
from vol import source_bars
from . import real_rates, sdr_feed
from .swap_feed import SWAPS

UTC = timezone.utc
OHLC = ["open", "high", "low", "close"]
G10 = set("USD EUR GBP JPY CHF CAD AUD NZD NOK SEK".split())
FX_METALS = {"XAUUSD", "XAGUSD"}
SLOPES = set(market_sources.SLOPES)
CASH_ENERGY = {key + "_SPOT": value for key, value in market_sources.ENERGY.items()}
ECB_CURVE = {"EU2Y": "SR_2Y", "EU10Y": "SR_10Y"}
FUTURES = dict(
    WTI="CL=F",
    BRENT="BZ=F",
    NATGAS="NG=F",
    COPPER="HG=F",
    GOLD_FUT="GC=F",
    SILVER_FUT="SI=F",
)
YAHOO = (
    {k: v[1] for k, v in market_sources.INDEX.items()}
    | {k: v[1] for k, v in market_sources.FUNDS.items()}
    | {"CPER": "CPER"}
    | FUTURES
    | {s: "^" + s for s in ("VIX", "VXN", "OVX")}
)


def assets():
    inv = collect.inventory()
    # Technicals already uses the plain symbols for these same front contracts.
    for symbol in market_sources.ENERGY_FUTURES:
        inv[symbol.removesuffix("_FUT")] = inv.pop(symbol)
    for sym in ECB_CURVE:
        inv[sym]["name"] = f"Euro area AAA {sym[2:]} zero-coupon yield"
    for s in ("USDHKD", "USDMYR"):
        inv.setdefault(s, dict(name=s, asset_class="fx"))
    # Complete G10 pairs, retaining Hybrid's existing quote orientation.
    for a, b in combinations("EUR GBP AUD NZD USD CAD CHF NOK SEK JPY".split(), 2):
        if b + a not in inv:
            inv.setdefault(a + b, dict(name=a + b, asset_class="fx"))
    for s in ("GOLD_FUT", "SILVER_FUT"):
        inv[s] = dict(name=s.replace("_FUT", " futures"), asset_class="commodities")
    inv["CPER"] = dict(
        name="United States Copper Index Fund", asset_class="commodities"
    )
    for symbol, name in real_rates.SYMBOLS.items():
        inv[symbol] = dict(name=name, asset_class="rates")
    for symbol in sdr_feed.ASSETS:
        inv[symbol] = dict(name=sdr_feed.name(symbol), asset_class="rates")
    for symbol, name in SWAPS.items():
        inv[symbol] = dict(name=name, asset_class="rates")
    out = {}
    for s, i in inv.items():
        g = i["asset_class"]
        klass = (
            "Metals"
            if s in FX_METALS
            else "FX G10"
            if g == "fx" and (s == "DXY" or {s[:3], s[3:]} <= G10)
            else "FX Asia/EM"
            if g == "fx"
            else "Rates"
            if g == "rates"
            else "Commodities"
            if g == "commodities"
            else "Indices"
        )
        klass = {"GLD": "Metals", "USO": "Commodities", "TLT": "Rates"}.get(s, klass)
        out[s] = (klass, i["name"])
    return out


def rawsave(file, data):
    file.parent.mkdir(parents=True, exist_ok=True)
    temp = file.with_suffix(file.suffix + f".{os.getpid()}.tmp")
    temp.write_bytes(gzip.compress(data, compresslevel=3, mtime=0))
    os.replace(temp, file)


def _checked_chart(file, data, *, restored=False):
    blob = data.strip()
    if not (blob.startswith(b"a45(") and blob.endswith(b");")):
        raise ValueError("Invalid Dukascopy chart envelope")
    rows = json.loads(blob[4:-2])
    if rows is not None and not isinstance(rows, list):
        raise ValueError("Missing Dukascopy candle list")
    if not rows:
        return data
    symbol = file.parent.name
    with duka_guard.record(file.parents[3], symbol):
        checked = duka_guard.chart(symbol, rows, placeholders=True)
    if checked != rows:
        data = b"a45(" + json.dumps(checked, separators=(",", ":"), allow_nan=False).encode() + b");"
        if restored:
            rawsave(file, data)
    return data


def fetch(url, file, headers=None, *, contract=None):
    data = transport.get_bytes(url, timeout=18, headers=headers or {})
    # Never promote an error envelope to a valid private-cache window.
    try:
        if url.startswith(source_bars.DUKA):
            data = _checked_chart(file, data)
        elif url.startswith(market_sources.YAHOO):
            result = json.loads(data)["chart"]["result"]
            if not result or not result[0].get("timestamp"):
                raise ValueError("Missing Yahoo candle list")
            meta = result[0]["meta"]
            if not (meta["symbol"] == contract if contract else yahoo_matches(file.parent.name, meta)):
                raise ValueError("Yahoo instrument mismatch")
        elif url.startswith(market_sources.INVESTING):
            obj = json.loads(data)
            if (
                "data" not in obj
                or obj["data"] is not None
                and not isinstance(obj["data"], list)
            ):
                raise ValueError("Missing Investing candle list")
    except (KeyError, ValueError, TypeError, IndexError) as exc:
        if url.startswith(source_bars.DUKA):
            raise ValueError("Invalid Dukascopy chart envelope") from None
        failed = file.with_suffix(".failed")
        rawsave(failed, data)
        failed.with_suffix(".failed.url").write_text(url + "\n")
        raise ValueError(f"Rejected {file.parent.name} source response: {exc}") from exc
    rawsave(file, data)
    file.with_suffix("").with_suffix(".url").write_text(url + "\n")
    # A57-016: when the response was taken, so a candle fetched before its session closed is never read as a close.
    file.with_suffix("").with_suffix(".fetched").write_text(str(int(datetime.now(timezone.utc).timestamp())) + "\n")
    return data


def recent_window(s, root, now):
    """Allow a runner returning after downtime to repair older missing sessions."""
    barfile = root / "bars" / (s + ".csv")
    if not barfile.exists():
        return 2100, False
    dates = pd.read_csv(barfile, usecols=["date"])["date"]
    if dates.empty:
        return 2100, False
    last = pd.Timestamp(dates.iloc[-1], tz="UTC")
    return max(25, min(10000, (now - last).days + 16)), True


def week_file(now):
    return (
        "warm_"
        + (now - pd.Timedelta(days=now.weekday())).strftime("%Y%m%d")
        + ".json.gz"
    )


def duka_request(s, root, cut, limit, bucket=None, *, refresh=False):
    q = dict(
        path="chart/json3",
        instrument=s[:3] + "/" + s[3:],
        offer_side="BID",
        interval="1HOUR",
        time_direction="P",
        last_update=int(cut) * 1000,
        limit=limit,
        splits="true",
        stocks="true",
        jsonp="a45",
    )
    f = root / "raw" / "duka" / s / (str(int(cut)) + "_" + str(limit) + ".json.gz")
    url = source_bars.DUKA + urlencode(q)
    if bucket:
        f = f.with_name(bucket)
    url_file = f.with_suffix("").with_suffix(".url")
    reuse = not refresh and f.exists() and (
        not bucket or url_file.exists() and url_file.read_text().strip() == url
    )
    data = (
        _checked_chart(f, gzip.decompress(f.read_bytes()), restored=True)
        if reuse
        else fetch(
            source_bars.DUKA + urlencode(q),
            f,
            {"Referer": "https://freeserv.dukascopy.com/"},
        )
    )
    if not data.startswith(b"a45(") or not data.strip().endswith(b");"):
        raise ValueError("Dukascopy chart envelope mismatch")
    return [
        r
        for r in json.loads(data.strip()[4:-2]) or []
        if isinstance(r, list) and len(r) == 6
    ]


def fetch_duka(s, root, now, mode):
    # Volume-zero placeholders are never treated as observations. Server caps replies even when more are requested.
    backfill = mode == "backfill"
    days, existing = recent_window(s, root, now)
    start = (
        pd.Timestamp("2000-01-01", tz="UTC")
        if backfill
        else now - pd.Timedelta(days=days)
    )
    # last_update is exclusive of an hour starting exactly at the cursor.
    # Asking for 16:00 NY used to end at 15:00 and exclude the closing hour.
    cut = int(now.floor("h").timestamp()) - 1
    num = 30000 if backfill or not existing else min(30000, days * 24 + 24)
    earliest = None
    for _ in range(35):
        bucket = (
            week_file(now)
            if mode == "refresh" and existing and days <= 35 and earliest is None
            else None
        )
        rec = duka_request(s, root, cut, num, bucket,
                           refresh=mode == "refresh" and earliest is None)
        if not rec:
            break
        stamp = min(int(r[0]) for r in rec) // 1000
        if earliest is not None and stamp >= earliest:
            raise ValueError("Dukascopy cursor did not advance")
        earliest = stamp
        if stamp <= int(start.timestamp()):
            break
        cut = stamp - 1
    return earliest


def yahoo_ticker(s):
    return ({"USDCNH": "CNH=X"}.get(s, s + "=X")) if s not in YAHOO else YAHOO[s]


def yahoo_matches(s, meta):
    got = meta["symbol"].upper()
    if got == yahoo_ticker(s).upper():
        return True
    return (
        s.startswith("USD")
        and len(s) == 6
        and got == s[3:] + "=X"
        and (
            meta.get("shortName", "").replace("/", "") == s
            or meta.get("longName", "").replace("/", "") == s
        )
    )


def fetch_yahoo(s, root, now, mode, hourly):
    days, existing = recent_window(s, root, now)
    q = (
        {
            "interval": "60m",
            "range": "730d"
            if mode == "backfill" or not existing or days > 30
            else "1mo",
        }
        if hourly
        else {
            "interval": "1d",
            "period1": int(
                (
                    pd.Timestamp("2000-01-01", tz="UTC")
                    if mode == "backfill"
                    else now - pd.Timedelta(days=days)
                ).timestamp()
            ),
            "period2": int((now + pd.Timedelta(days=1)).normalize().timestamp()),
        }
    )
    ticker = yahoo_ticker(s)
    g = "yahoo_hour" if hourly else "yahoo_day"
    url = market_sources.YAHOO + quote(ticker, safe="") + "?" + urlencode(q)
    f = root / "raw" / g / s / (now.strftime("%Y%m%dT%H%M") + "_" + mode + ".json.gz")
    warm = mode == "refresh" and existing and days <= 30
    if warm:
        f = f.with_name(week_file(now))
    if mode == "refresh" or not f.exists():
        fetch(url, f, {"User-Agent": "Mozilla/5.0"})
    r = json.loads(gzip.decompress(f.read_bytes()))["chart"]["result"][0]
    if not yahoo_matches(s, r["meta"]):
        raise ValueError("Yahoo ticker mismatch")
    if not hourly and (s in FUTURES or s == "DXY"):
        from .data import clock
        session = clock(s, now)[0].date()
        day = root / "raw" / "yahoo_overnight" / s / f"{session}.json.gz"
        if mode == "refresh" or not day.exists():
            fetch(hourly_url(ticker, session), day, {"User-Agent": "Mozilla/5.0"})
        if s in FUTURES:
            info = json.loads(gzip.decompress(day.read_bytes()))["chart"]["result"][0]["meta"]
            symbol = dated_contract(info)
            if symbol:
                leg = contract_file(root, s, session, symbol)
                if mode == "refresh" or not leg.exists():
                    fetch(hourly_url(symbol, session), leg, {"User-Agent": "Mozilla/5.0"}, contract=symbol)
    return len(r.get("timestamp", []))


def contract_file(root, asset, session, contract):
    return root / "raw" / "yahoo_contract" / asset / f"{session}_{contract}.json.gz"


def provisional_tail(root, s, tail, frame):
    """A failed optional quote check never discards the audited D1 history."""
    session = pd.Timestamp(tail.name[:10])
    fetched = tail.with_suffix("").with_suffix(".fetched")
    valid = frame.dropna()
    if not fetched.is_file() or (not valid.empty and session <= valid.index[-1]):
        return
    try:
        def read(contract):
            path = contract_file(root, s, session.date(), contract)
            return json.loads(gzip.decompress(path.read_bytes()))["chart"]["result"][0]
        result = json.loads(gzip.decompress(tail.read_bytes()))["chart"]["result"][0]
        at = datetime.fromtimestamp(int(fetched.read_text()), UTC)
        prior = (valid.index[-1].date(), float(valid.high.iloc[-1]), float(valid.low.iloc[-1])) if len(valid) else None
        bar, note = checked_overnight(result, yahoo_ticker(s), session.date(), at, prior, read)
        if bar:
            frame.loc[session, OHLC] = bar
        frame.attrs["tail_note"] = note
    except (OSError, KeyError, ValueError, IndexError, TypeError, EOFError) as exc:
        frame.attrs["tail_note"] = "Hourly verification failed: " + type(exc).__name__


def forming_day(meta, zone, fetched):
    """The session date (naive, exchange time) whose regular session had not closed when this Yahoo response was
    fetched (epoch seconds, from the .fetched sidecar), or None. Without a fetch time nothing is dropped: Yahoo's own
    last trade time can sit before the session end after the close (HSI, futures), so it cannot decide this."""
    reg = ((meta or {}).get("currentTradingPeriod") or {}).get("regular") or {}
    end, start = reg.get("end"), reg.get("start")
    if not (fetched and end and start) or fetched >= end:
        return None
    return pd.Timestamp(start, unit="s", tz="UTC").tz_convert(zone).tz_localize(None).normalize()


def quoted_close(meta, zone, day):
    """The day's close from Yahoo's quote, for the hours in which its newest daily bar has none: US funds and stocks from
    20:00 New York, when late trading ends, other markets once Yahoo's trading period is on the next session.

    None while the day can still trade: the quote must be of that exchange date, and stamped at the end of its session or
    after it, unless Yahoo has moved on to a later session."""
    price, stamp = meta.get("regularMarketPrice"), meta.get("regularMarketTime")
    period = (meta.get("currentTradingPeriod") or {}).get("regular") or {}
    start, end = period.get("start"), period.get("end")
    if not all(type(v) in (int, float) for v in (price, stamp, start, end)) or not math.isfinite(price):
        return None
    if start <= stamp < end or datetime.fromtimestamp(stamp, zone).date() != day:
        return None
    return float(price)


def yahoo_frame(s, root, hourly, *, carry_quiet=True):
    files = sorted(
        (root / "raw" / ("yahoo_hour" if hourly else "yahoo_day") / s).glob("*.gz")
    )
    frames = []
    zone = None
    for f in files:
        r = json.loads(gzip.decompress(f.read_bytes()))["chart"]["result"][0]
        if not yahoo_matches(s, r["meta"]):
            raise ValueError("Yahoo instrument mismatch")
        zone = r["meta"]["exchangeTimezoneName"]
        idx = pd.to_datetime(r["timestamp"], unit="s", utc=True)
        if not hourly:
            idx = idx.tz_convert(zone).tz_localize(None).normalize()
        one = pd.DataFrame({k: r["indicators"]["quote"][0][k] for k in OHLC}, index=idx)
        stamp = f.with_suffix("").with_suffix(".fetched")
        fetched = int(stamp.read_text().strip() or 0) if stamp.exists() else None
        if hourly and fetched:
            # An incomplete hour in a private cache never matures into a close.
            one = one.loc[one.index + pd.Timedelta(hours=1) <= pd.Timestamp(fetched, unit="s", tz="UTC")]
        if not hourly and fetched and (s in FUTURES or s == "DXY"):
            # A D1 row labelled today can contain the *next* session's quote.
            local = pd.Timestamp(fetched, unit="s", tz="America/New_York")
            one = one.loc[one.index < local.tz_localize(None).normalize()]
        if not hourly and len(one) and forming_day(r["meta"], zone, fetched) == one.index[-1]:
            one = one.iloc[:-1]  # A57-016: a candle still trading when fetched is never archived as a close
        if not hourly and len(one) and r["meta"].get("instrumentType") == "ETF" and pd.isna(one.close.iloc[-1]):
            # A cash index needs a second source for this (verified_last_close).
            one.loc[one.index[-1], "close"] = quoted_close(r["meta"], ZoneInfo(zone), one.index[-1].date())
        frames.append(one)
    if not frames:
        raise ValueError("No Yahoo raw response")
    frame = pd.concat(frames)
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    if not hourly and (s in FUTURES or s == "DXY"):
        # A settled native D1 always wins. Only the newest date can be provisional.
        tail = max((root / "raw" / "yahoo_overnight" / s).glob("*.json.gz"), default=None)
        if tail is not None:
            provisional_tail(root, s, tail, frame)
            frame = frame.sort_index()
    if hourly and carry_quiet:
        frame = fill_quiet_hours(frame)
    return frame, zone


# Yahoo's 60m series for onshore-traded Asia/EM pairs (PHP, INR, IDR, MYR, CNY, BRL) returns the hour with no OHLC when
# no quote printed. The 17:00 New York roll needs all 24 hours, so every session failed and USDPHP froze on 27 Aug 2026
# (owner, 6 Dec 2026). A quiet hour is carried flat at the previous hour's close, at most QUIET_HOURS in a row; an
# hour that never had a quote before it stays empty, so a session still needs a real print near its start.
# A57-019 (12 Dec 2026, judged, kept): the row limit lets a quote-less Sunday open carry Friday's close. That is the
# last traded price, and bounding the carry by elapsed hours would leave every Monday session of the onshore pairs
# (no print before ~20:30 New York) incomplete, the 27 Aug freeze again. The cost is a Monday range that can include
# Friday's close.
# 26 Dec 2026: spot FX has no session on 25 December or 1 January (scripts/freshness.py). Yahoo's quotes stop there about
# 03:00 New York, and carrying that print for the remaining hours made a "17:00 close" nobody traded. Hours of a
# closed day therefore stay empty, and its session incomplete. Yahoo later fills some pairs' missing hours with the same
# frozen quote (USDHUF and USDCAD, 25 Dec 2026), so the hours it does return for a closed day are left out as well; the
# last of them still carries into the next session.
QUIET_HOURS = 16
FX_CLOSED = ((1, 1), (12, 25))


def fx_closed(session):
    """True where a DatetimeIndex of 17:00 New York session dates is a global FX closure."""
    return pd.MultiIndex.from_arrays([session.month, session.day]).isin(FX_CLOSED)


def _absent_session_hours(frame):
    """On-hour stamps of a weekday 17:00 New York session that Yahoo left out entirely.

    15 Dec 2026: Yahoo omits the Sunday 17:00-18:59 New York rows of onshore pairs instead of returning them
    empty (USDKRW: Fri 22:00 and 23:00 UTC present, next row Mon 00:00 UTC), so the carry above never saw them
    and every Monday session of USDKRW/INR/TWD/IDR/PHP/THB/... was dropped as incomplete. Only hours inside the
    observed span whose session is Monday-Friday are added; the weekend itself stays absent.
    """
    hours = frame.index[(frame.index.minute == 0) & (frame.index.second == 0)]
    if len(hours) < 2:
        return pd.DatetimeIndex([], tz=frame.index.tz)
    full = pd.date_range(hours.min(), hours.max(), freq="h")
    missing = full.difference(frame.index)
    if missing.empty:
        return missing
    session = (missing.tz_convert("America/New_York").tz_localize(None) + pd.Timedelta(hours=7)).normalize()
    return missing[session.weekday < 5]


def fill_quiet_hours(frame):
    absent = _absent_session_hours(frame)
    if len(absent):
        frame = pd.concat([frame, pd.DataFrame(float("nan"), index=absent, columns=frame.columns)]).sort_index()
    on_hour = (frame.index.minute == 0) & (frame.index.second == 0)
    empty = frame[OHLC].isna().all(axis=1) & on_hour
    every = (frame.index.tz_convert("America/New_York").tz_localize(None) + pd.Timedelta(hours=7)).normalize()
    closed = fx_closed(every)
    if not empty.any() and not closed.any():
        return frame
    hours = frame[on_hour]
    carried = hours.close.where(~empty[on_hour]).ffill(limit=QUIET_HOURS)
    out = frame.copy()
    out[OHLC] = out[OHLC].astype(float)
    fill = empty[on_hour] & carried.notna()
    for column in OHLC:
        out.loc[fill[fill].index, column] = carried[fill]
    out.loc[closed, OHLC] = float("nan")
    return out


def duka_frame(s, root):
    frames = []
    for f in sorted((root / "raw" / "duka" / s).glob("*.json.gz")):
        blob = _checked_chart(f, gzip.decompress(f.read_bytes()), restored=True).strip()
        if not blob.startswith(b"a45(") or not blob.endswith(b");"):
            raise ValueError("Invalid historical chart envelope")
        rows = [
            r
            for r in json.loads(blob[4:-2]) or []
            if isinstance(r, list) and len(r) == 6
        ]
        if rows:
            frame = pd.DataFrame(rows, columns=["stamp", *OHLC, "volume"])
            # Preserve source timestamps with an explicit invalid bar for non-active records.
            frame.loc[frame.volume.le(0), OHLC] = float("nan")
            frame.index = pd.to_datetime(frame.pop("stamp"), unit="ms", utc=True)
            frames.append(frame[OHLC])
    if not frames:
        raise ValueError("No positive Dukascopy chart history")
    f = pd.concat(frames)
    return f[~f.index.duplicated(keep="last")].sort_index()


def spot_metals(s, root, mode, now):
    """Native OTC spot instrument, distinct from COMEX front-contract futures."""
    code = market_sources.METALS[s][1]
    dir = root / "raw" / "metal" / s
    days, existing = recent_window(s, root, now)
    cutoff = now.date()
    start = (
        pd.Timestamp("2000-01-01").date()
        if mode == "backfill"
        else cutoff - timedelta(days=days)
    )
    if mode != "replay":
        for y in range(start.year, cutoff.year + 1, 4):
            lo = max(start, datetime(y, 1, 1).date())
            hi = min(cutoff, datetime(y + 3, 12, 31).date())
            file = dir / (f"{lo}_{hi}.json.gz")
            if mode == "refresh" and existing and days <= 30:
                file = file.with_name(week_file(now))
            if file.exists() and hi < cutoff:
                continue
            u = (
                market_sources.INVESTING
                + code
                + "?"
                + urlencode({"start-date": lo, "end-date": hi, "time-frame": "Daily"})
            )
            fetch(u, file, source_bars.HEADERS)
    frames = []
    for file in sorted(dir.glob("*.gz")):
        r = json.loads(gzip.decompress(file.read_bytes()))["data"]
        if not r:
            continue
        data = pd.DataFrame(r)
        f = pd.DataFrame(index=pd.to_datetime(data.rowDateTimestamp.str[:10]).values)
        for tar, col in zip(
            OHLC, ["last_openRaw", "last_maxRaw", "last_minRaw", "last_closeRaw"]
        ):
            f[tar] = pd.to_numeric(data[col], errors="coerce").values
        frames.append(f)
    if not frames:
        raise ValueError("Native spot-metal OHLC could not be retrieved")
    f = pd.concat(frames)
    return f[~f.index.duplicated(keep="last")].sort_index()


def investing_index(s, root, now, mode):
    """Cash index fallback only when Yahoo's exact listing returns no usable history."""
    code = market_sources.INDEX[s][2]
    dir = root / "raw" / "invest_idx" / s
    cutoff = now.date()
    days, existing = recent_window(s, root, now)
    start = (
        datetime(2000, 1, 1).date()
        if mode == "backfill"
        else cutoff - timedelta(days=days)
    )
    if mode != "replay":
        for y in range(start.year, cutoff.year + 1, 4):
            lo = max(start, datetime(y, 1, 1).date())
            hi = min(cutoff, datetime(y + 3, 12, 31).date())
            file = dir / f"{lo}_{hi}.json.gz"
            if mode == "refresh" and existing and days <= 30:
                file = file.with_name(week_file(now))
            if file.exists() and hi < cutoff:
                continue
            fetch(
                market_sources.INVESTING
                + code
                + "?"
                + urlencode({"start-date": lo, "end-date": hi, "time-frame": "Daily"}),
                file,
                source_bars.HEADERS,
            )
    frames = []
    for file in sorted(dir.glob("*.gz")):
        rows = json.loads(gzip.decompress(file.read_bytes()))["data"]
        if not rows:
            continue
        r = pd.DataFrame(rows)
        v = r[["last_openRaw", "last_maxRaw", "last_minRaw", "last_closeRaw"]].apply(
            pd.to_numeric, errors="coerce"
        )
        v.columns = OHLC
        v.index = pd.to_datetime(r.rowDateTimestamp.str[:10])
        frames.append(v)
    if not frames:
        raise ValueError("No Investing cash-index OHLC")
    f = pd.concat(frames)
    return f[~f.index.duplicated(keep="last")].sort_index()


def previous_cash_bar(s, root, target, daily):
    """Restore an entire already-closed native print when a revision blanks it.

    Only the same day's prior, successful acquisition qualifies. Never join
    OHLC columns across sources, use the next session's quote or replace a
    revised observation. The ordinary candle validator still runs afterwards.
    """
    ledger, bars = root / "coverage.csv", root / "bars" / f"{s}.csv"
    if (s not in market_sources.INDEX or s == "MOVE" or target not in daily.index
            or not daily.loc[target, OHLC].isna().any() or not ledger.is_file() or not bars.is_file()):
        return False
    proof = pd.read_csv(ledger, dtype=str, keep_default_na=False).set_index("asset")
    if s not in proof.index or proof.index.has_duplicates:
        return False
    row = proof.loc[s]
    source = f"Yahoo chart | {yahoo_ticker(s)} exchange daily OHLC"
    date = str(target.date())
    if (row.get("source") not in {source, source + "; last cash quote verified vs same-date Investing close"}
            or row.get("status") != "fresh" or row.get("bar_type") != "ohlc"
            or not all(row.get(k) == date for k in ("last", "state_last", "expected"))):
        return False
    old = pd.read_csv(bars, index_col="date", float_precision="round_trip")
    if old.empty or old.index[-1] != date or old.index.has_duplicates:
        return False
    saved = old.loc[date, OHLC]
    observed = daily.loc[target, OHLC].dropna()
    if saved.isna().any() or not saved.loc[observed.index].eq(observed).all():
        return False
    daily.loc[target, OHLC] = saved
    return True


def verified_last_close(s, root, target, mode, as_of=None):
    """Supply a missing Yahoo D1 close only with the same ticker's latest cash-index quote,
    its actual local session date and a separate same-day cash-index closing print."""
    if s not in market_sources.INDEX:
        return None
    file = root / "raw" / "verify_close" / s / f"{target.date()}.json.gz"
    if not file.exists():
        if mode == "replay":
            return None
        code = market_sources.INDEX[s][2]
        dt = target.date()
        fetch(
            market_sources.INVESTING
            + code
            + "?"
            + urlencode({"start-date": dt, "end-date": dt, "time-frame": "Daily"}),
            file,
            source_bars.HEADERS,
        )
    rows = json.loads(gzip.decompress(file.read_bytes()))["data"] or []
    independent = next(
        (
            float(row["last_closeRaw"])
            for row in rows
            if row["rowDateTimestamp"][:10] == str(target.date())
        ),
        None,
    )
    if independent is None:
        return None
    for file in reversed(sorted((root / "raw" / "yahoo_day" / s).glob("*.gz"))):
        r = json.loads(gzip.decompress(file.read_bytes()))["chart"]["result"][0]
        meta = r["meta"]
        dt = pd.Timestamp(meta["regularMarketTime"], unit="s", tz="UTC").tz_convert(
            meta["exchangeTimezoneName"]
        )
        if (
            not yahoo_matches(s, meta)
            or dt.date() != target.date()
            or (as_of is not None and dt > as_of)
        ):
            continue
        value = float(meta["regularMarketPrice"])
        if abs(value / independent - 1) <= 0.00005:
            return value
    return None
