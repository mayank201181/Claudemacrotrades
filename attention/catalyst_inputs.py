"""Bounded public reads for Potential trades. No provider calls or private stores."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from http.client import HTTPException
import json
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen

from cftc_live.attention import LABEL, _candidate, net_change
from cftc_live.schedule import expected_report

from . import calendar_events
from .calendar_markets import CCY
from .desk import RAW, SGT, canonical
from .feeds import last_close
from .forward import number
from .score import session_age

MAX_BYTES = 3_000_000
GROUPS = ("commodities", "equities", "fx", "rates", "vol")
FILES = ("trend/ta_summary.json", "drivers/laggards.json", "cftc/cftc.json", "cftc/hist.json",
         "seasonality/meta.json", "seasonality/upcoming.json",
         *(f"seasonality/calendar_{g}.json" for g in GROUPS))
BAD_INPUT = (HTTPException, OSError, ValueError, TypeError, KeyError, AttributeError, IndexError,
             OverflowError, RecursionError)
# Keep bond futures separate from yields, even when C11 deduplicates their desk seats.
ALIASES = {"BOND": "BOND", "UST2 FUT": "UST2_FUT", "UST10 FUT": "UST10_FUT",
           "CRV_AU_GOV_10Y": "AU10Y", "CRV_JP_GOV_10Y": "JGB10Y",
           **{f"CRV_US_GOV_{n}Y": f"UST{n}Y" for n in (2, 5, 10, 30)}}


def market(symbol):
    return ALIASES.get(symbol.upper()) or canonical(symbol)


def _read(root, path):
    source, filename = path.split("/")
    try:
        if root is not None:
            stream = (Path(root) / path).open("rb")
        else:
            # Use the same cache policy as the desk after waiting for the tab jobs.
            url = f"{RAW}/{source}-data/{filename}?edition={int(time.time())}"
            stream = urlopen(Request(url, headers={"Cache-Control": "no-cache"}), timeout=8)
        with stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) <= MAX_BYTES:
            return json.loads(raw), sha256(raw).hexdigest()
    except BAD_INPUT:
        pass
    return None, None


def _clock(stamp, now, hours=30):
    built = datetime.fromisoformat(stamp)
    if not built.tzinfo or not timedelta(0) <= now - built <= timedelta(hours=hours):
        raise ValueError("Unavailable edition")
    return built


def _inverse(symbol):
    if len(symbol) == 6 and symbol.startswith("USD") and symbol[3:] in CCY:
        return symbol[3:] + "USD"


def momentum(summary, now):
    """TA summary is the point-in-time authority. Never infer a turn from a level."""
    built = _clock(summary["as_of"], now)
    due = last_close(now)
    fresh = {}
    for r in summary["rows"]:
        day = date.fromisoformat(r["last_bar_date"]) if r.get("last_bar_date") else None
        if (day and due <= day <= built.astimezone(UTC).date() and r["status"] == "fresh"
                and r["sessions_behind"] == 0 and r["as_of"] == summary["as_of"]
                and not r.get("bar_note")
                and (not r["cls"].endswith("_fx") or day == last_close(built))):
            fresh[r["asset"]] = r
    if not fresh:
        raise ValueError("No current Trend markets")
    out = {}
    for symbol, m in summary.get("catalyst_metrics", {}).items():
        parent = m["asset"]
        if parent not in fresh or symbol not in (parent, _inverse(parent)):
            continue
        turn, recent, side, run = m["turn"], m["recent"], m["ma_side"], m["run5_sd"]
        if (any(type(v) is not int or abs(v) > 1 for v in (turn, recent, side))
                or turn and (turn != recent or turn != side) or run is not None and not number(run)):
            continue
        peers = {market(k): v for k, v in m["peers"].items() if number(v) and .5 <= v <= 1}
        out[market(symbol)] = dict(turn=turn, recent=recent, ma_side=side, run5_sd=run, peers=peers)
    # On older Trend editions use an explicit, dated TL1 momentum turn only.
    for change in summary.get("changes", []):
        r = fresh.get(change["asset"])
        if (r and change["kind"] == "momentum_turn" and r["mom_state"] in (-2, 2)
                and change["as_of"] == summary["as_of"] and not change["sessions_behind"]
                and change["last_bar_date"] == r["last_bar_date"]):
            out.setdefault(market(r["asset"]), dict(turn=r["mom_state"] // 2, tl1=True))
    return out


def laggards(doc, now):
    """Keep only the named contributor to a fresh laggard flag. Discard trigger levels."""
    _clock(doc["built_at"], now)
    due = last_close(now).isoformat()
    if doc["expected_session"] != due:
        raise ValueError("Old laggards")
    out = {}
    for row in doc["fx"]:
        if row["flag"] != "laggard" or row["overdue_sessions"] or row["obs_date"] != due:
            continue
        horizon = row["h"][row["horizon"]]
        if (horizon["flag"] == "laggard" and horizon["date"] == due and horizon["panel_date"] == due
                and not horizon["carried_sessions"] and horizon.get("largest")):
            key, leader = row["key"], horizon["largest"]
            out[market(key)] = market(leader)
            if inverse := _inverse(key):
                out[inverse] = _inverse(leader) or market(leader)
    return out


def changes(table, history, now):
    """Re-score every published group, including those below the C11 winner."""
    meta = table["meta"]
    built = _clock(meta["generated"], now, hours=14 * 24)
    due = expected_report(now)[0]
    if not due or due != expected_report(built)[0] or meta["report_date"] != due:
        raise ValueError("Wrong CFTC release")
    out, matched = [], False
    for contract in table["rows"]:
        key = contract["key"]
        if contract["d"] != due or key not in history or not re.fullmatch("[A-Z0-9_]{1,24}", key):
            continue
        chart = history[key]
        if not chart.get("d") or chart["d"][-1] != due:
            continue
        matched = True
        for group, values in contract["g"].items():
            if group not in LABEL:
                continue
            change = net_change(contract, chart, group, values)
            if not change:
                continue
            row = _candidate(contract, chart, group, values, now.astimezone(SGT).date(),
                             due, include_quiet=True)
            if row:
                signal, side, label = change
                # Only derived scores, group and direction leave the adapter.
                x = row["x"]
                out.append(dict(row, signal=signal, reason=label,
                                x=dict(instrument=x["instrument"], group=group, n=x["n"],
                                       direction=side, change_only=True)))
    if not matched:
        raise ValueError("No matching CFTC chart")
    return out


def _strength(values):
    """At least seven tenths of valid prior years in one direction. Zero means mixed."""
    valid = [x for x in values if number(x)]
    if len(valid) < 5:
        return None
    for sign in (1, -1):
        if 10 * sum(sign * x > 0 for x in valid) >= 7 * len(valid):
            return sign
    return 0


def _season(meta, upcoming, weekly, day):
    """Prior completed ISO week(s) and published 5/10-session forecast, trailing ten years."""
    start = meta["entries"].index(day.isoformat())
    sunday = day - timedelta(days=(day.weekday() + 1) % 7)
    weeks = [(sunday - timedelta(weeks=i)).isocalendar()[:2] for i in (0, 1)]
    result = {}
    for item in meta["series"]:
        sid = item["id"]
        if (item["status"] != "ok" or item["stale"] or not item["last"]
                or not meta["asof"] <= item["last"] <= day.isoformat()
                or sid not in upcoming or sid.startswith("FWD_")):
            continue
        forecast = upcoming[sid][start]
        history = weekly.get(sid, {}).get("w", {})
        shifts = {}
        for h in (5, 10):
            later = _strength(forecast[meta["horizons"].index(h)][:10])
            if later is None:
                continue
            past = []
            for lag in range(1, 11):
                # ISO years can differ across January. Leave week 53 blank
                # when absent, never silently replace it with week 52.
                pair = []
                for year, week in weeks[:h//5]:
                    row = history.get(str(year - lag)) or []
                    pair.append(row[week-1] if week <= len(row) else None)
                if all(number(x) for x in pair):
                    past.append(sum(pair))
            shifts[h] = (_strength(past), later)
        if shifts:
            result[market(sid)] = shifts
            if inverse := _inverse(sid):
                result[inverse] = {h: (-a if a is not None else None, -b) for h, (a, b) in shifts.items()}
    return result


def seasonality(files, now):
    meta = files["seasonality/meta.json"][0]
    built = _clock(meta["generated"], now, hours=72)
    # The morning build can precede the new seasonality publication. Use
    # only its explicitly dated forecast for the latest completed close.
    day = last_close(now)
    asof = date.fromisoformat(meta["asof"])
    if asof > min(day, built.astimezone(SGT).date()) or session_age(asof, day) > 1:
        raise ValueError("No current forecast")

    def matched(name):
        data, digest = files["seasonality/" + name]
        if digest is None or meta["sha256"][name] != digest:
            raise ValueError("Mixed seasonality editions")
        return data

    weekly = {}
    for group in GROUPS:
        weekly.update(matched(f"calendar_{group}.json"))
    return _season(meta, matched("upcoming.json"), weekly, day)


def load(root, now):
    """Each optional source can fail independently. Never echo payloads or URLs."""
    with ThreadPoolExecutor(max_workers=8) as pool:
        calendar = pool.submit(calendar_events.load, root, now)
        files = dict(zip(FILES, pool.map(lambda path: _read(root, path), FILES)))
    adapters = {
        "calendar": (calendar.result, [], ()),
        "trend": (momentum, {}, (files["trend/ta_summary.json"][0], now)),
        "seasonality": (seasonality, {}, (files, now)),
        "drivers": (laggards, {}, (files["drivers/laggards.json"][0], now)),
        "changes": (changes, [], (files["cftc/cftc.json"][0], files["cftc/hist.json"][0], now)),
    }
    data, states = {}, {}
    for name, (adapter, fallback, args) in adapters.items():
        try:
            data[name], states[name] = adapter(*args), "ok"
        except BAD_INPUT:
            data[name], states[name] = fallback, "missing"
    for name in ("calendar", "seasonality"):
        if not data[name]:
            states[name] = "missing"
    if states["trend"] == "ok" and not any("peers" in r for r in data["trend"].values()):
        states["turns"] = "missing"  # legacy TA edition can supply only explicit TL1 changes
    return data, states
