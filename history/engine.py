"""Revision boundary, session clock, provenance and comparisons. All dates are observation dates."""
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from math import isfinite
from zoneinfo import ZoneInfo

from scripts.freshness import is_session, prior_close
from technicals.sdr_calendars import ZONES

from .publication import annotate

DAY = timedelta(days=1)
COLUMNS = "dohlc"
META = ("id name aliases asset_class sub_class region unit bar_type source symbol second "
        "convention calendar roll_note licence prefix source_url source_note second_source_url "
        "second_source_note prefix_url prefix_note").split()
# Session deadlines are the local close or (for mixed and OTC sources) the
# conservative desk cut. A holiday comes from the desk session calendar.
MARKETS = {
    **dict.fromkeys("XAMS XMAD XMIL XSWX XSTO XPAR".split(), ("Europe/Berlin", 17, 35)),
    "IFEU": ("Europe/Amsterdam", 18, 0), "XTSE": ("America/Toronto", 16, 0),
    "XIDX": ("Asia/Jakarta", 16, 15), "XMEX": ("America/Mexico_City", 15, 0),
    "XJSE": ("Africa/Johannesburg", 17, 5), "GBP": ("Europe/London", 18, 0),
    "JPY": ("Asia/Tokyo", 18, 0), "AUD": ("Australia/Sydney", 18, 0),
    "XNYS": ("America/New_York", 16, 0), "XCME": ("America/New_York", 17, 0),
    "XSES": ("Asia/Singapore", 17, 16), "XSHG": ("Asia/Shanghai", 15, 0),
    "XASX": ("Australia/Sydney", 16, 15), "XJPX": ("Asia/Tokyo", 15, 30),
    "XKRX": ("Asia/Seoul", 15, 30), "XTAI": ("Asia/Taipei", 13, 30),
    "XNSE": ("Asia/Kolkata", 15, 30), "BVMF": ("America/Sao_Paulo", 18, 0),
    "XHKG": ("Asia/Hong_Kong", 16, 10), "XLON": ("Europe/London", 16, 35),
    "XETR": ("Europe/Berlin", 17, 35), "XECB": ("Europe/Brussels", 18, 0),
    "DE": ("Europe/Berlin", 18, 0), "FR": ("Europe/Paris", 18, 0),
    "IT": ("Europe/Rome", 18, 0), "ES": ("Europe/Madrid", 18, 0),
}
# Minutes after the local close before the publisher's daily page carries the
# session. Yahoo Finance Japan lists the TOPIX close several minutes after
# 15:30 JST, so a run just after the bell must not call the session overdue.
PUBLICATION_GRACE = {"XJPX": 45}


@lru_cache(maxsize=512)
def schedule(calendar, fx, now, *, new_york=False, selic=False):
    venue = calendar.split("+")[0]
    zone, hour, minute = (("America/New_York", 17, 0) if fx or new_york else
                          MARKETS.get(venue, (ZONES.get(venue, "America/New_York"), 17, 0)))
    tz = ZoneInfo(zone)
    grace = timedelta(minutes=0 if fx or new_york else PUBLICATION_GRACE.get(venue, 0))
    def cutoff(d):
        close = datetime.combine(d, time(hour, minute), tz).astimezone(UTC) + grace
        if selic and d.month == 12:
            # BCB may already have published on the shortened December days.
            from .release_clock import BY_ID, _release
            return min(close, _release(d, BY_ID["SELIC"]))
        return close

    end = now.astimezone(tz).date()
    if cutoff(end) > now:
        end -= DAY
    while not is_session(calendar, end):
        end -= DAY
    forward = []
    day = end
    while len(forward) < 15:
        day += DAY
        if is_session(calendar, day):
            forward.append(cutoff(day).isoformat().replace("+00:00", "Z"))
    return end.isoformat(), forward


def observation(spec, now):
    # All three EIA files are released in the US. The observed assessment
    # still follows its own holiday calendar, including London for Brent.
    last, future = schedule(spec["calendar"], spec["asset_class"] == "FX", now,
                            new_york=spec.get("source") == "EIA", selic=spec.get("id") == "SELIC")
    # A discontinued publication is assessed only through its final fixing.
    # It remains labelled with the final date and can never extend a live feed.
    through = spec.get("discontinued")
    return (through, []) if through and through <= last else (last, future)


def freshness(item, expected, forward, *, now=None):
    return annotate(item, expected, forward, now=now)


def blank(spec):
    return dict({key: spec.get(key) or "" for key in META}, first="", last="", rows=0, bytes=0,
                sha256="", splice="", status="unavailable", checked="", primary_first="", prefix_last="")


def as_rows(data):
    if not data:
        return {}
    dates = data["d"]
    if not dates or dates != sorted(set(dates)):
        raise ValueError("Unordered history")
    return {row[0]: row for row in zip(*(data[k] for k in COLUMNS), strict=True)}


def normal(rows, end):
    result = {}
    for stamp, o, h, l, c in rows:
        if date.fromisoformat(stamp).isoformat() != stamp:
            raise ValueError("Invalid provider date")
        if stamp > end or c is None:
            continue
        if isinstance(c, bool) or not isfinite(c):
            raise ValueError("Invalid close")
        if any(v is not None for v in (o, h, l)):
            if not all(v is not None and not isinstance(v, bool) and isfinite(v) for v in (o, h, l)):
                raise ValueError("Partial candle")
            if not l <= min(o, c) <= max(o, c) <= h:
                raise ValueError("Bad bounds")
        row = (stamp, o, h, l, c)
        if stamp in result and result[stamp] != row:
            raise ValueError("Conflicting provider observations")
        result[stamp] = row
    return result


def compare(spec, primary, other, *, expected=None):
    """Audit the whole overlap. A spot FX badge concerns only the expected NY close."""
    common = sorted(primary.keys() & other.keys())
    is_yield = spec["asset_class"] == "Rates" and spec["unit"] in {"bp", "%"}
    threshold = 2 if is_yield else (0.001 if spec["asset_class"] == "FX" else 0.0025)
    mismatches = []
    for stamp in common:
        a, b = primary[stamp][-1], other[stamp][-1]
        gap = abs(a - b)
        limit = threshold / (100 if spec["unit"] == "%" else 1) if is_yield else threshold * abs(a)
        if gap > limit + 1e-12:
            mismatches.append(stamp)
    audit = dict(overlap=len(common), mismatches=len(mismatches), dates=mismatches[-30:],
                 tolerance=threshold, basis="bp" if is_yield else "fraction")
    ny_spot = {"duka", "nyhour", "cross"}
    if expected and spec["asset_class"] == "FX" and spec.get("feed") in ny_spot:
        # H.10, ECB, local settlement rates and daily vendor fixes have
        # different observation times even when their date labels agree.
        # A bid and another NY-roll quote still face the full 10bp test.
        same_cut = spec.get("second_feed") in ny_spot
        current = same_cut and expected in primary and expected in other
        audit.update(current_date=expected, same_cut=same_cut, current_overlap=int(current),
                     current_mismatches=int(current and expected in mismatches))
    return audit


def _same_listing(spec, old, meta):
    # Only unchanged primary routes can extend the frozen part of a file.
    return (spec.get("feed") == "listed" and spec.get("unit") == "price"
            and old.get("id") == spec["id"] and meta is not None
            and all(spec.get(k) == meta.get(k) for k in ("id", "source", "symbol", "unit")))


def _repairable(spec):
    if spec["id"] == "TOPIX":
        return spec["source"] == "Yahoo Finance Japan" and spec["symbol"] == "998405.T"
    return (spec["id"] in {"XAUUSD", "XAGUSD"} and spec["symbol"] == spec["id"]
            and spec["source"] == "Dukascopy bid, NY 17:00")


def _listed_prefix(spec, old, meta, prior, primary, prefix, audit, exchange):
    """Cross-check the original seam even when Yahoo returns only today's quote."""
    from .listed_archive import ARCHIVES
    from .listed_replacements import CASH

    key = spec["id"]
    if key not in ARCHIVES or spec["source"] != "Yahoo Finance" or spec["unit"] != "price":
        raise ValueError("Unverified listed archive")
    publisher, symbol, link, _ = ARCHIVES[key]
    if (spec["prefix"], spec["prefix_url"], spec["second_symbol"], spec["symbol"]) != (
            publisher, link, symbol, CASH[key][0]):
        raise ValueError("Wrong archive identity")
    if prior and not _same_listing(spec, old, meta):
        raise ValueError("Changed listing")
    native = (meta or {}).get("primary_first") or min(prior or primary)
    anchors = {d: row for d, row in prior.items() if d >= native}
    anchors.update(primary)
    # A cold start can contain exchange sessions before the first completed
    # Yahoo candle. They cannot certify the archive that supplied them.
    for d in exchange:
        anchors.pop(d, None)
    edge = min(native, min(primary))
    if edge in exchange:
        edge = min(anchors, default=edge)
    preceding = prior_close(date.fromisoformat(edge), spec["calendar"], "daily").isoformat()
    check = audit["prefix_check"] = compare(spec, anchors, prefix)
    # Require both a preceding trading session and a real same-day join.
    # Every overlapping close faces the existing 0.25% cash-index test.
    if edge not in anchors or edge not in prefix or preceding not in prefix or check["mismatches"]:
        audit["warnings"].append("archive_join_unverified")
        return {}
    return {k: row for k, row in prefix.items() if k < edge}


_ARCHIVE_DATES = " Supplied during an open Yahoo session · "


def _snapshot(spec, old, meta, prior, primary, secondary, end, forming):
    """Keep the exact closed day or take it from its named local publisher.

    Date exceptions live with that publisher's link in the existing private
    index. Exclude them from comparisons on every refresh, including full
    runs, until a completed native candle actually takes their place.
    """
    from .listed_replacements import CASH, SNAPSHOTS
    from .listed_archive import ARCHIVES

    key = spec["id"]
    if (key not in SNAPSHOTS or spec.get("feed") != "listed" or spec["source"] != "Yahoo Finance"
            or spec["symbol"] != CASH[key][0] or spec["unit"] != "price"
            or prior and not _same_listing(spec, old, meta)):
        raise ValueError("Unverified snapshot")
    note = (meta or {}).get("second_source_note", "")
    dates = set(note.partition(_ARCHIVE_DATES)[2].split())
    if dates - prior.keys():
        raise ValueError("Unknown archive date")
    if key in ARCHIVES:
        publisher, symbol, url, _ = ARCHIVES[key]
        if (spec["second"], spec["second_symbol"], spec["second_source_url"]) != (publisher, symbol, url):
            raise ValueError("Unverified snapshot archive")
    if forming:
        if primary or prior and max(prior) > end:
            raise ValueError("Invalid snapshot window")
        if end in prior:
            primary[end] = prior[end]
        elif key in ARCHIVES and end in secondary:
            primary[end] = secondary[end]
            dates.add(end)
        else:
            raise ValueError("Missing completed snapshot")
    elif dates:
        # Match the revision floor and no-candle-downgrade rule in merge.
        floor = old["d"][-10:][0]
        dates = {d for d in dates if d < floor or d not in primary
                 or (prior[d][1] is not None and primary[d][1] is None)}
    for d in dates:
        secondary.pop(d, None)
    return dates


def restate(old, primary):
    """A DTCC series whose rule has changed: its new closes replace every stored one from their first day on."""
    new = {row[0]: tuple(row) for row in primary}
    rows = {d: row for d, row in as_rows(old).items() if d < min(new)} | new
    return dict(old, **{k: list(column) for k, column in
                        zip(COLUMNS, zip(*(rows[d] for d in sorted(rows))), strict=True)})


def merge(spec, old, feed, end, full=False, prior_meta=None):
    prior = as_rows(old)
    primary = normal(feed["primary"], end)
    secondary = normal(feed.get("secondary", []), end)
    forming = feed.get("forming_snapshot") is True
    exchange = set()
    if forming or _ARCHIVE_DATES in (prior_meta or {}).get("second_source_note", ""):
        exchange = _snapshot(spec, old, prior_meta, prior, primary, secondary, end, forming)
    recheck = feed.get("recheck_ks200") is True
    if recheck:
        # Only the original Yahoo print for this exact completed session
        # can anchor a backfill. No carry, commercial proxy or Naver tail.
        if (primary or not prior or max(prior) != end or end not in secondary
                or spec.get("stored_ks200_day") != end or spec["id"] != "KOSPI200"
                or not _same_listing(spec, old, prior_meta)
                or spec["source"] != "Yahoo Finance" or spec["symbol"] != "^KS200"
                or spec.get("second_symbol") != "KPI200" or spec.get("second") != "Naver Finance"
                or not prior_meta.get("primary_first") or prior_meta["primary_first"] > end
                or (prior_meta.get("prefix_last") or "") >= end):
            raise ValueError("Missing same-session KOSPI 200 anchor")
        primary[end] = prior[end]
    held = feed.get("held_session")
    # A session the publisher is withholding for now (a live futures bar after the reopen, an intraday-voided
    # Yahoo bar) keeps its stored row; the next clean run revises it inside the ten-session window.
    before = max((d for d in prior if d < held), default=None) if held and prior else None
    withheld = bool(held and prior and primary and max(prior) == held and max(primary) == before)
    if not primary or (prior and max(primary) < max(prior) and not withheld):
        raise ValueError("Primary unavailable or regressed")
    audit = compare(spec, primary, secondary, expected=end)
    if forming:
        audit["retained_session" if end in prior else "exchange_session"] = end
    if exchange:
        audit["exchange_sessions"] = sorted(exchange)
    if recheck:
        audit["rechecked_stored_session"] = end
    audit.update(convention=spec["convention"], second=spec["second"],
                 warnings=[str(x)[:120] for x in feed.get("warnings", [])][:8])
    # Prefixes are close-only except for verified raw cash-index OHLC.
    # Neither check quotes nor a historical proxy can patch an internal hole.
    prefix = normal(feed.get("prefix", []), end) if not prior or full else {}
    if prefix and not spec.get("prefix"):
        raise ValueError("Unlabelled prefix")
    edge = min(primary)
    if prefix and spec.get("feed") == "listed":
        fresh = _listed_prefix(spec, old, prior_meta, prior, primary, prefix, audit, exchange)
    else:
        if prefix:
            audit["prefix_check"] = compare(spec, primary, prefix)
        fresh = {k: (k, None, None, None, r[-1]) for k, r in prefix.items() if k < edge}
    fresh.update(primary)
    merged = prior.copy()
    if prior:
        # Ten actual stored sessions, even after a holiday, source lag or a missed week.
        # Backfill may additionally extend left, never overwrite frozen observations.
        floor = old["d"][-min(10, len(prior))]
        first = old["d"][0]
        fresh = {k: r for k, r in fresh.items() if (k >= floor and k in primary) or (full and k < first)}
        if full and _same_listing(spec, old, prior_meta) and _repairable(spec):
            # A full recovery can insert absent dates from the identical
            # primary. Existing frozen observations remain immutable.
            holes = {d: r for d, r in primary.items() if first < d < floor and d not in prior}
            fresh.update(holes)
            audit["recovered_internal_rows"] = len(holes)
        if not fresh:
            raise ValueError("Revision window unavailable")
    for stamp, row in fresh.items():
        if stamp in prior and prior[stamp][1] is not None and row[1] is None:
            continue  # A partial last print cannot degrade a completed candle.
        merged[stamp] = row
    ordered = [merged[k] for k in sorted(merged)]
    data = {k: list(column) for k, column in zip(COLUMNS, zip(*ordered), strict=True)}
    rolls = set(old["rolls"] if old else []) | set(feed.get("rolls", []))
    data.update(id=spec["id"], rolls=sorted(rolls & merged.keys()))
    if spec["id"].startswith("FWD_"):
        # The same-date spot is part of the observation. Freeze it alongside
        # the point, including when a correction only changes one field.
        spots = dict(zip(old["d"], old["spot"], strict=True)) if old else {}
        supplied = feed.get("spot", {})
        for day in fresh:
            value = supplied.get(day)
            if value is not None:
                if isinstance(value, bool) or not isfinite(value) or value <= 0:
                    raise ValueError("Invalid forward spot")
                spots[day] = value
            elif day in prior and fresh[day] != prior[day]:
                spots.pop(day, None)
        data["spot"] = [spots.get(d) for d in data["d"]]
    candle = next((r[0] for r in ordered if r[1] is not None), "")
    audit.update(added=len(merged)-len(prior), revised=sum(merged[k] != prior[k] for k in prior),
                 rolls=data["rolls"], primary_first=edge, primary_last=max(primary))
    if old and "spot" in data:
        pinned = dict(zip(old["d"], old["spot"], strict=True))
        audit["revised"] += sum(day in prior and prior[day] == merged[day] and pinned[day] != val
                                for day, val in zip(data["d"], data["spot"], strict=True))
    splice = candle if candle and candle != ordered[0][0] else ""
    # Publication dates for the historical fixing, the first native close and
    # the first complete candle need not coincide. A tail download cannot
    # move any of these boundaries just because its input window is shorter.
    used = [k for k in prefix if k < edge and k in fresh]
    prior_first = (prior_meta or {}).get("primary_first")
    origins = [d for d in (prior_first, min((k for k in primary if k in fresh), default="")) if d]
    first_native = min(origins) if origins else edge
    has_prefix = used or (prior_meta or {}).get("prefix_last")
    if not has_prefix:
        first_native = ordered[0][0]
    if first_native in exchange:
        first_native = min((d for d in merged if d >= first_native and d not in exchange), default=first_native)
    prefix_last = max((d for d in merged if d < first_native), default="")
    if not candle and prefix_last:
        splice = first_native
    item = blank(spec)
    if exchange:
        item["second_source_note"] += _ARCHIVE_DATES + " ".join(sorted(exchange))
        if len(item["second_source_note"]) > 2048:
            raise ValueError("Archive annotation exceeds private index limit")
    item.update(primary_first=first_native, prefix_last=prefix_last)
    if not prefix_last:
        item.update(prefix="", prefix_note="", prefix_url="")
    item.update(first=ordered[0][0], last=ordered[-1][0], rows=len(ordered),
                splice=splice,
                bar_type="ohlc" if candle else "close",
                checked=spec["second"] if audit.get("current_overlap", audit["overlap"]) else "",
                status="mismatch" if audit.get("current_mismatches", audit["mismatches"]) else "ok")
    # A single cash close cannot support a range change. Keep the actual
    # session clock and clear the label on the second distinct observation.
    if (spec.get("feed") == "listed" and spec["id"] in {"SET", "FTXIN9"} and
            spec["source"] == "Yahoo Finance" and item["rows"] == 1 and item["status"] == "ok"):
        item["status"] = "below_depth"
    if spec.get("feed") == "listed" and audit.get("prefix_check", {}).get("mismatches"):
        item.update(status="mismatch", checked=spec["second"])
    return item, data, audit
