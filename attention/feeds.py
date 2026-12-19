"""Price-free adapters for the two stand-alone public-input feeders.

Keep the existing event filters. Rank each qualifying metric against its own
earlier readings. No close, absolute position, desk text, SQL or named coverage
from the private digest comparison is copied into the public schema.
"""
import datetime as dt
from zoneinfo import ZoneInfo

from cftc_live import legs
from cftc_live.schedule import expected_report, release_utc
from .score import report, score, session_age


def last_close(now):
    """Latest weekday for which the New York 17:00 cut has passed."""
    ny = now.astimezone(ZoneInfo("America/New_York"))
    day = ny.date() - dt.timedelta(days=int(ny.hour < 17))
    while day.weekday() >= 5:
        day -= dt.timedelta(days=1)
    return day


def extremes(flags, positioning, samples, now):
    rows = []
    due = last_close(now)
    cot, _ = expected_report(now)
    studies = {"BB_STREAK": "BB streak", "STRETCH": "20d stretch / ATR",
               "RSI": "RSI(14)", "Z20": "20d move z", "PAIR_DIV": "20d gap"}
    for flag in flags:
        label, study = flag["asset"], flag["signal"]
        dates, values = samples[label, study]
        instrument = "__".join(sorted(label.split(" vs "))) if study == "PAIR_DIV" else label
        # At most the last three years, even on a cold cache. Keep the exact
        # readings used by the scanner, including signed consecutive closes.
        age = session_age(dates[-1], due)
        r = score(values[-1], zip(dates[-757:-1], values[-757:-1]),
                  tab="scanner", item_id=instrument, label=f"{label} · {studies[study]}",
                  obs_date=dates[-1], as_of=now.date(), age=age,
                  x=dict(instrument=instrument, study=study, verdict=flag["verdict"]))
        if r:
            if not r["signal"]:
                r["signal"] = "HIGH" if flag["dir"] > 0 else "LOW"
            rows.append(r)
    for c in positioning:
        if not c.get("flag"):
            continue
        obs = dt.date.fromisoformat(c["asof"])
        released = release_utc(obs)
        if not cot or not released or released > now:
            continue
        # Keep the scanner's 5/95 event filter. Score that event on the CFTC
        # tab's 156 consecutive weeks, including today only as the target.
        dates, values, raw = samples[c["label"], "CFTC"]
        dates, values = dates[-156:], values[-156:]
        weeks = [(dt.date.fromisoformat(d).toordinal() - 1) // 7 for d in dates]
        if len(weeks) != 156 or dates[-1] != c["asof"] or weeks != list(range(weeks[-1] - 155, weeks[-1] + 1)):
            continue
        # Keep the native chart for levels, the matched tape for all changes.
        days = sorted(d for d in raw if d <= c["asof"])
        if not days or days[-1] != c["asof"] or raw[days[-1]][0] != c["net"]:
            continue
        prior = legs.week_slots(days, [raw[d][0] for d in days])[:-1]
        leg = legs.label(c["asof"])
        r = score(c["net"], zip(dates[:-1], values[:-1]),
                  tab="scanner", item_id=c["px"], label=f"{c['label']} · CFTC net",
                  obs_date=obs, as_of=now.date(), lags=(1, 4), stale=c["asof"] < cot,
                  change_slots=prior, lookback="3y", min_n=155,
                  x=dict(instrument=c["px"], study="CFTC", flow_leg=leg,
                         week_from=legs.baseline(dates, prior, 1), month_from=legs.baseline(dates, prior, 4)))
        if r:
            r["reason"] += f" · {leg}"
            r["signal"] = r["signal"] or ("HIGH" if c["flag"] > 0 else "LOW")
            rows.append(r)
    return report(rows, now.date(), built_at=now.isoformat(timespec="seconds"))


def moves(big, samples, now, closes_built, minimum_z):
    """Use ranked, citable rows only. The legacy minimum-list filler isn't an event."""
    rows = []
    for r in big:
        if not r["citable"] or not r["session"] or abs(r["z"]) < minimum_z:
            continue
        obs = dt.date.fromisoformat(r["session"])
        if r["src"] == "closes_latest":
            built = dt.datetime.fromisoformat(closes_built)
            if not dt.timedelta(0) <= now - built <= dt.timedelta(hours=20):
                continue
        if r["sym"].endswith("=X") and obs != last_close(now):
            continue
        history = samples[r["label"]]
        row = score(r["chg"], history, tab="moves", item_id=r["label"], label=r["label"],
                    obs_date=obs, as_of=now.date(), age=session_age(obs, last_close(now)),
                    x=dict(instrument=r["label"], move_z=round(r["z"], 3)))
        if row:
            # The flag refers to the one-day move, not a change in that move.
            row["signal"] = ("SURGE" if r["z"] > 0 else "DROP") if abs(r["z"]) >= 2 else (
                "HIGH" if r["z"] > 0 else "LOW")
            row["reason"] = (f"1d move {r['z']:+.1f} sd vs {row['x']['n']} prior moves"
                             f" · p{row['pctl']:.1f}")
            rows.append(row)
    return report(rows, now.date(), built_at=now.isoformat(timespec="seconds"))
