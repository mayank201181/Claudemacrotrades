"""C11. Reuse the completed A51 study tapes before the jobs discard them.

Compare daily and weekly readings over the same windows as ta_comparisons.
For 4H, compare only prior bars closing at this New York grid hour. A routine
opening gap should not be exceptional against quieter intraday slots.
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from attention.score import expires_at, report, score, write_report
from attention.score import TOP, big_change, place, validate_forward
from hybrid.audit_output import bounded_list, fields, numeric, require
from scripts import freshness
from scripts.trendlabels.ta_metrics import ALIASES, rank
from . import data, indicators
from .h4_calendar import HOUR, NY
from .release_clock import due

# Prior bars, minimum valid observations, change horizons in sampled bars.
WINDOWS = {"D": (1260, 252, (5, 21)), "W": (260, 52, (1, 4)), "H4": (504, 126, (5, 21))}
STUDIES = {s["id"]: s for s in indicators.CATALOG}
NAMES = {
    "bollinger": "Bollinger %B", "highlow52": "Gap to prior 52w high / ATR",
    "macd": "MACD histogram / ATR", "stretch200": "SMA200 gap / ATR",
    "ichimoku": "Cloud gap / ATR", "contraction": "Range / ATR",
    "sar": "SAR gap / ATR", "supertrend": "Supertrend gap / ATR",
    "keltner": "Keltner gap / ATR10", "adx": "ADX (14)",
}
PEGGED = {"USDTRY", "USDHKD"}  # Same exclusions as site/technicals.js.
STRENGTH = {"adx", "contraction"}  # How strong or wide the moves are. A high reading has no price side.


def _h4_expiry(asset, end, meta=None):
    """Earlier of the next due NY grid slot and the native quiet limit."""
    from .h4 import is_current
    wall = end.tz_convert(NY).tz_localize(None)
    venue = data.WEEK_CALENDARS.get(asset)
    if venue:
        try:
            sessions = data.exchange_calendar(venue, end.year).schedule
            opening = sessions.loc[sessions.close > end, "open"].iloc[0]
            wall = max(wall, opening.tz_convert(NY).tz_localize(None))
        except (ValueError, KeyError, IndexError):
            pass  # Unknown future closures expire conservatively at the next grid.
    grid = wall.ceil("4h") + HOUR
    # As in h4_calendar, NY 17:00 belongs to today but 21:00 to tomorrow.
    while not venue and not freshness.is_session("FX", (grid + 6*HOUR).date()):
        grid += 4*HOUR
    expires = grid.tz_localize(NY, ambiguous=False).tz_convert("UTC")
    if not meta or not meta["current"] or not meta.get("last_trade_utc"):
        return expires
    trade = pd.Timestamp(meta["last_trade_utc"])
    # h4.one uses the commodity quiet limit for these three exchange-traded funds.
    commodity = venue == "CMES" or asset in {"CPER", "GLD", "USO"}
    market = "commodities" if commodity else "equities" if asset in data.EXCHANGES else "fx"
    # Recheck the underlying quote, even if the file was built just now.
    return expires_at(end, expires, lambda t: is_current(market, t, trade, end, asset))


def _expiry(asset, tf, stamp):
    """Find the next change of the native publication clock, including holidays and DST."""
    now = pd.Timestamp(stamp).floor("min")

    def expected(t):
        day, fri = data.clock(asset, t)
        if tf == "D":
            return due(asset, str(day.date()), None)
        if asset[:3] in freshness.ISO and asset[3:] in freshness.ISO:
            return freshness.technical_fx_week(fri.date())
        return fri.date()

    baseline = expected(now)
    return expires_at(now, now + pd.Timedelta(days=32), lambda t: expected(t) == baseline).isoformat()


def _event_label(event):
    # Use the same neutral description as the Technicals asset card for TD.
    return event["label"].replace("Buy ", "Downside ").replace("Sell ", "Upside ")


def _sides(x):
    """Name the end the extreme studies sit at. Their count alone ranks near p100 on either side."""
    low, high = x["n_low"], x["n_high"]
    if low and high:
        side = "mostly low" if low >= 3 * high else "mostly high" if high >= 3 * low else "both sides"
        return side, f", {low} low and {high} high,"
    end, n = ("low", low) if low else ("high", high)
    return f"{end} side", f", {'all' if n == x['tails'] else n} {end},"


def _explain(row):
    x = row["x"]
    frame, study = x["frame"], STUDIES[x["study"]]
    prefix = {"D": "Daily", "W": "Weekly", "H4": "4H"}[frame]
    name = NAMES.get(x["study"], study["name"])
    title = "Extreme count" if row["signal"] == "CONFLUENCE" else name
    side, split = _sides(x) if x.get("n_low") or x.get("n_high") else ("", "")
    if row["signal"] == "CONFLUENCE" and side:
        title += ", " + side
    if x["state_only"]:
        title = study["name"] + " state"
    label = f"{row['id']} · {prefix} {title}"
    window = f"{x['n']} prior " + ("same-hour bars" if frame == "H4" else "bars")
    reasons = []
    if frame == "H4":
        reasons.append(x["bar_end_utc"][11:16] + " UTC")
    if x["event"]:
        reasons.append(f"{x['event']} ({x['hits']} in {window})")
    else:
        # The rank of a count, not of a price. Say so next to a study that may sit at p0.
        what = "count " if row["signal"] == "CONFLUENCE" and side else ""
        reasons.append(f"{what}p{row['pctl']:g} vs {window}")
        moves = [(row["chg_1w_sd"], "1w"), (row["chg_1m_sd"], "1m")]
        move, horizon = max(moves, key=lambda pair: abs(pair[0] or 0))
        if move is not None:
            reasons.append(f"{move:+.1f} sd in {horizon}")
    if x["tails"] >= 2:
        unit = "family" if x["families"] == 1 else "families"
        reasons.append(f"{x['tails']}/{x['eligible']} studies in the outer 2%{split} across {x['families']} {unit}")
    if row["signal"] == "CONFLUENCE":
        reasons.append(f"{name} p{x['lead_pctl']:g}")
    return label, " · ".join(reasons)


def _percentiles(values, window, minimum):
    """Point-in-time ranks and prior observation counts, including precise ties."""
    panel = pd.DataFrame(values)
    rolling = panel.rolling(window + 1, min_periods=minimum + 1)
    # Average rank counts the current observation. Subtract it from numerator
    # and denominator for the prior-only midrank even with clipped channel ties.
    n = rolling.count() - 1
    return 100 * (rolling.rank(method="average") - 1) / n, n


def _breadth(values, window, minimum):
    """Point-in-time tail count. Compare an identical set of studies at every eligible date."""
    pct, _ = _percentiles(values, window, minimum)
    return ((pct <= 2) | (pct >= 98)).sum(axis=1).where(pct.notna().all(axis=1))


def _reading(sid, tape, frame):
    values = tape.reading.where(tape.reading.abs() <= 1e6)
    if sid == "bollinger":
        from .comparisons import band_order
        ordered = band_order(frame, values)
        if ordered is not values:  # Undo signed squaring after resolving whole-bp ties.
            values = .5 + np.sign(ordered) * np.sqrt(ordered.abs()) / 4
    return values


def _direction(row):
    """Direction of the reading, independent of the attention score."""
    x = row["x"]
    if x.get("event"):
        flag = next(f for f in STUDIES[x["study"]]["flags"].values() if _event_label(f) == x["event"])
        side = {"bull": 1, "bear": -1, "neutral": 0}[flag["side"]]
        # TD displays the run that exhausted, not the contrarian buy/sell vote.
        return -side if x["study"] == "td" else side
    if x["study"] in STRENGTH:
        return 0  # A level or a count led by strength/width has no directional vote.
    if row["signal"] == "CONFLUENCE":
        return 1 if x["lead_pctl"] > 50 else -1
    return {"EXTREME LOW": -1, "EXTREME HIGH": 1, "SURGE": 1, "DROP": -1}[row["signal"]]


def _best(candidates, extremes, eligible, score_breadth):
    """Same family, confluence and tie rules for a live bar and each replay prefix.

    extremes maps each study in its outer 2% to the end it is at, -1 low or +1 high.
    """
    if not candidates:
        return None
    families = len({STUDIES[sid]["family"] for sid in extremes})
    if len(extremes) >= 3 and families >= 2:
        leader = max((r for r in candidates if r["x"]["study"] in extremes), key=lambda r: r["score"])
        item = score_breadth(leader["x"]["study"])
        if item and item["signal"] in {"EXTREME HIGH", "SURGE"}:
            item["signal"] = "CONFLUENCE"
            item["x"]["lead_pctl"] = leader["pctl"]
            candidates.append(item)
    best = max(candidates, key=lambda row: (row["score"], row["signal"] == "CONFLUENCE"))
    ends = [side for sid, side in extremes.items() if sid not in STRENGTH]
    best["x"].update(tails=len(extremes), families=families, eligible=eligible, n_low=ends.count(-1),
                     n_high=ends.count(1), direction=_direction(best))
    best["label"], best["reason"] = _explain(best)
    return best


def scan(meta, tf, frame, tapes, stamp):
    """Return the strongest unusual reading, rare fresh event or cluster for one asset/frame."""
    asset = meta["id"]
    if asset in PEGGED or meta.get("retained") or meta.get("historyWarning"):
        return None
    window, minimum, lags = WINDOWS[tf]
    end = frame.index[-1]
    now = pd.Timestamp(stamp)
    as_of = now.date()
    calendar = freshness.symbol_calendar(asset, "technicals")
    x = dict(instrument=ALIASES.get(asset, asset), frame=tf)
    if tf == "H4":
        # Both metal spot stand-ins repeat the same COMEX contract.
        if asset in {"XAUUSD", "XAGUSD"} or end > now or meta["calendar_year"].get("blocked"):
            return None
        require(end == pd.Timestamp(meta["last_bar_end_utc"]), "4H bar mismatch")
        hour = frame.index.tz_convert("America/New_York").hour
        sample = np.flatnonzero(hour == hour[-1])
        expires = _h4_expiry(asset, end, meta)
        obs, age = end.date(), freshness.lag(calendar, end.date(), as_of)
        stale = not meta["current"] or now >= expires
        x.update(bar_end_utc=end.isoformat(), stale_after=expires.isoformat())
    else:
        weekly = tf == "W"
        require(str(end.date()) == meta["weekly" if weekly else "daily"], "Study date mismatch")
        obs = date.fromisoformat(meta["weeklySession" if weekly else "daily"])
        sample = np.arange(len(frame))
        stale = meta["weeklyStatus" if weekly else "status"] != "fresh" or bool(meta["sessions_behind"])
        age = (meta["sessions_behind"] or 0) + freshness.lag(calendar, obs, date.fromisoformat(meta["daily"]))
    if len(sample) <= minimum or obs > as_of:
        return None
    sample = sample[-2*window-1:]
    dates = frame.index[sample].date
    dates[-1] = obs  # Actual observed Thursday on a Friday exchange holiday.
    require(all(a < b for a, b in zip(dates, dates[1:])), "Non-increasing study dates")
    # Keep the A51 rank denominator. Insert empty periods for changes only.
    # A NY slot can disappear for months when local trading hours shift.
    prior = dates[-window-1:-1]
    missing = {}
    d = prior[0]
    observed = set(prior)
    while d < obs:
        if d not in observed and (d.weekday() == 4 if tf == "W" else freshness.is_session(calendar, d)):
            missing[d] = None
        d += freshness.DAY
    settings = dict(tab="technicals", item_id=asset, label=asset, obs_date=obs, as_of=as_of,
                    stale=stale, age=age, min_n=minimum, lags=lags)

    def scored(series, sid, event=None, hits=None, state_only=False):
        values = series.to_numpy()[-window-1:]
        return score(values[-1], missing | dict(zip(prior, values[:-1])),
                     x=dict(x, study=sid, event=event, hits=hits, state_only=state_only),
                     signal=("NEW" if not hits else "RARE EVENT") if event else None, **settings)

    candidates, continuous, extremes = [], {}, {}
    for sid, tape in tapes.items():
        study = STUDIES[sid]
        values = _reading(sid, tape, frame).iloc[sample]
        pc, n = rank(values, window, minimum)
        # Close-only curves can cross moving averages without supplying the
        # range needed to normalize a spread. Compare the actual state there.
        state_only = not np.isfinite(values.iat[-1]) and any(f.iat[-1] for f in tape.flags.values())
        if state_only:
            values = tape.state.iloc[sample]
            pc, n = rank(values, window, minimum)
        if pc is None:
            continue
        tail = False
        if not state_only and study["unit"] not in {"Pattern", "Direction", "Count"}:
            continuous[sid] = values
            tail = pc <= 2 or pc >= 98
            if tail:
                extremes[sid] = 1 if pc >= 98 else -1
        # A cross fires on this completed bar only. Rank the associated study,
        # not a sparse 0/1 series for which all rare flags would score alike.
        events = []
        for key, flags in tape.flags.items():
            if flags.iat[-1]:
                hits = int((flags.iloc[sample[-window-1:-1]] & values.iloc[-window-1:-1].notna()).sum())
                if hits / n <= .02:
                    events.append((hits, _event_label(study["flags"][key])))
        if events or tail:
            hits, event = min(events) if events else (None, None)
            item = scored(values, sid, event, hits, state_only)
            if item and item["signal"]:
                candidates.append(item)
    return _best(candidates, extremes, len(continuous),
                 lambda sid: scored(_breadth(continuous, window, minimum), sid))


def _h4_reversals(source):
    """Keep a TL1 transition only across adjacent, completed NY grid bars."""
    from attention.squeeze import QUOTES, h4_grid

    out = {}
    built = pd.Timestamp(source["generated_utc"])
    for asset, row in source["assets"].items():
        symbol = ALIASES.get(asset, asset)
        # The spot metal stand-ins repeat the COMEX futures.
        if symbol not in QUOTES or asset in {"XAUUSD", "XAGUSD"}:
            continue
        try:
            t = row["trend"]
            if (row["id"] != asset or row["current"] is not True or row.get("reversal_window_ok") is not True
                    or row["calendar_year"].get("blocked")
                    or not t or type(t["s"]) is not int or abs(t["s"]) != 1
                    or any(type(t[k]) is not int or abs(t[k]) > 2 for k in ("m", "prev_m"))):
                continue
            end, previous, hour, trade = (pd.Timestamp(row[k]) for k in
                ("last_bar_end_utc", "prior_bar_end_utc", "last_hour_end_utc", "last_trade_utc"))
            if (not previous < end <= built or not h4_grid(previous) or not h4_grid(end)
                    or _h4_expiry(asset, previous) != end
                    or not end - 4 * HOUR < hour <= end or not end - 4 * HOUR < trade <= built):
                continue
            expires = _h4_expiry(asset, end, row)
            turned = t["m"] == -2 * t["s"] and t["prev_m"] != t["m"]
            if built >= expires or t["turned"] is not turned:
                continue
            out[symbol] = dict(obs_date=str(end.date()), previous=previous.isoformat(),
                               bar_end_utc=end.isoformat(), observed_utc=min(hour, trade).isoformat(),
                               stale_after=expires.isoformat(), momentum=t["m"] // 2 if turned else 0)
        except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError):
            continue
    return out


def _places(found, source):
    """Percent of the 52-week closing range by market, for this edition's daily closes only."""
    daily = {m["id"]: m["daily"] for m in source["assets"]}
    return {k: [day, pct] for k, (day, pct) in sorted(found.items())
            if daily.get(k) == day and numeric(pct) and 0 <= pct <= 100}


def audit(doc, source):
    """No tapes, OHLC, unknown strings or mixed releases in the optional file."""
    intraday = source.get("frame") == "H4"
    keys = "as_of built_at count rows" + ("" if intraday else " build_id")
    fields(doc, keys + " extra_changes reversals places", keys.split(),
           ("rows", "extra_changes", "reversals", "places"))
    if "reversals" in doc:
        require(intraday and doc["reversals"] == _h4_reversals(source), "Invalid intraday reversals")
    if "places" in doc:
        require(not intraday and isinstance(doc["places"], dict)
                and doc["places"] == _places(doc["places"], source), "Invalid places in range")
    stamp = source["generated_utc" if intraday else "snapshot_utc"]
    require(doc["built_at"] == stamp and doc["as_of"] == stamp[:10] and
            doc.get("build_id") == source.get("build_id"), "Wrong study edition")
    assets = source["assets"] if intraday else {m["id"]: m for m in source["assets"]}
    rows = bounded_list(doc["rows"], TOP)
    require(len(rows) == len({r["id"] for r in rows}) == min(TOP, doc["count"])
            and doc["count"] <= len(assets), "Wrong shortlist count")
    changes = bounded_list(doc.get("extra_changes", []), doc["count"] - len(rows))
    require(len({r["id"] for r in rows + changes}) == len(rows) + len(changes)
            and all(big_change(r) and "fwd" not in r for r in changes), "Invalid supplementary changes")
    for row in rows + changes:
        keys = "tab id label signal score pctl z chg_1w_sd chg_1m_sd obs_date age stale reason link x"
        fields(row, keys + " fwd", keys.split(), ("x", "fwd"))
        validate_forward(row, doc["as_of"])
        asset, extra = row["id"], row["x"]
        require(asset in assets and asset not in PEGGED and row["tab"] == "technicals"
                and row["link"] == "?view=technicals", "Invalid Technicals link")
        keys = "instrument study frame n z_plain magnitude significance rarity depth tails families eligible event hits state_only"
        if row["signal"] == "CONFLUENCE":
            keys += " lead_pctl"
        keys += " stale_after bar_end_utc" if intraday else " stale_after"
        fields(extra, keys + " direction n_low n_high", keys.split())
        if "n_low" in extra or "n_high" in extra:  # Editions before 23 Dec 2026 have the total only.
            require(all(type(extra.get(k)) is int and extra[k] >= 0 for k in ("n_low", "n_high"))
                    and extra["n_low"] + extra["n_high"] <= extra["tails"], "Invalid count of extreme studies")
        tf, meta = extra["frame"], assets[asset]
        require(extra["instrument"] == ALIASES.get(asset, asset) and extra["study"] in STUDIES
                and tf in (("H4",) if intraday else ("D", "W")), "Unknown study")
        if intraday:
            require(extra["bar_end_utc"] == meta["last_bar_end_utc"] and
                    pd.Timestamp(extra["bar_end_utc"]) <= pd.Timestamp(stamp), "Wrong intraday clock")
            obs = extra["bar_end_utc"][:10]
            expires = _h4_expiry(asset, pd.Timestamp(extra["bar_end_utc"]), meta)
            require(extra["stale_after"] == expires.isoformat(), "Wrong next grid")
            stale = not meta["current"] or pd.Timestamp(stamp) >= expires
        else:
            require(pd.Timestamp(extra["stale_after"]) > pd.Timestamp(stamp), "Invalid cutoff")
            obs = meta["weeklySession" if tf == "W" else "daily"]
            stale = meta["weeklyStatus" if tf == "W" else "status"] != "fresh" or bool(meta["sessions_behind"])
        require(row["obs_date"] == obs <= doc["as_of"] and 0 <= row["score"] <= 100
                and 0 <= row["pctl"] <= 100 and row["stale"] is stale and type(extra["state_only"]) is bool
                and type(row["age"]) is int and row["age"] >= 0
                and all(row[k] is None or numeric(row[k]) for k in ("z", "chg_1w_sd", "chg_1m_sd")),
                "Invalid study statistics")
        require(all(v is None or numeric(v) for k, v in extra.items()
                    if k not in {"instrument", "frame", "study", "event", "stale_after", "bar_end_utc", "state_only"}),
                "Unexpected public statistic")
        flags = STUDIES[extra["study"]]["flags"]
        require(extra["event"] in {None, *map(_event_label, flags.values())}
                and row["signal"] in {"NEW", "RARE EVENT", "EXTREME LOW", "EXTREME HIGH", "CONFLUENCE"}
                and (row["label"], row["reason"]) == _explain(row), "Unexpected public text")
        if "direction" in extra:
            require(type(extra["direction"]) is int and extra["direction"] == _direction(row),
                    "Invalid Technicals direction")


class Scanner:
    """A partial optional scan must never withhold the regular publication."""
    def __init__(self):
        self.rows = []
        self.places = {}
        self.failed = False

    def observe(self, meta, tf, frame, *args):
        if self.failed:
            return
        try:
            self.rows.append(scan(meta, tf, frame, *args))
        except Exception as exc:
            self.failed = True
            print("::warning::Technicals attention skipped", type(exc).__name__)
        # A side for every market, flagged or not. Other tabs' rows name these markets too.
        if tf == "D" and not meta.get("historyWarning"):
            try:
                pct = place(frame.close.loc[frame.index[-1] - pd.Timedelta(days=370):].items())
                if pct is not None:
                    self.places[meta["id"]] = meta["daily"], pct
            except Exception as exc:
                print("::warning::Place in the yearly range skipped", type(exc).__name__)

    def publish(self, public, source):
        if self.failed:
            return
        try:
            stamp = source.get("generated_utc") or source["snapshot_utc"]
            doc = report(self.rows, stamp[:10], built_at=stamp)
            if "build_id" in source:
                doc["build_id"] = source["build_id"]
                for item in doc["rows"] + doc.get("extra_changes", []):
                    item["x"]["stale_after"] = _expiry(item["id"], item["x"]["frame"], stamp)
                doc["places"] = _places(self.places, source)
            if source.get("frame") == "H4":
                try:
                    doc["reversals"] = _h4_reversals(source)
                except Exception as exc:
                    print("::warning::4H reversal check skipped", type(exc).__name__)
            audit(doc, source)
            write_report(public / "attention.json", doc)
        except Exception as exc:
            print("::warning::Technicals attention skipped", type(exc).__name__)
