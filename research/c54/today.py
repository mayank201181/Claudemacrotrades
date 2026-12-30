"""Six-month inventory with age-matched predecessors. No raw spot or option marks."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .cases import state
from .design import ASOF, CAL, COST, END, LIVE_FROM, OUT, SIGN, N, fmt_date
from .notices import stamp, week_flags
from .windows import assignments


def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [clean(y) for y in x]
    if isinstance(x, (float, np.floating)):
        return round(float(x), 5) if np.isfinite(x) else None
    if isinstance(x, (np.bool_, np.integer)):
        return x.item()
    return x


def summarise(rows):
    if not rows:
        return {
            "n_dates": 0,
            "n_currency_dates": 0,
            "dates": [],
            "mean_net_bp": None,
            "median_net_bp": None,
            "mean_net_z": None,
            "z_dates": 0,
        }
    grouped = pd.DataFrame(rows).groupby("date")
    move = grouped.net_bp.mean()
    return {
        "n_dates": len(move),
        "n_currency_dates": len(rows),
        "dates": [x["pair"] + " " + x["date"] for x in rows],
        "mean_net_bp": move.mean(),
        "median_net_bp": move.median(),
        "positive_date_pct": 100 * (move > 0).mean(),
        "mean_news_bp": grouped.news_signed_bp.mean().mean(),
        "mean_net_z": grouped.net_z.mean().mean(),
        "z_dates": int(grouped.net_z.mean().count()),
        "warning": "Fewer than ten dates. Description only."
        if len(move) < 10
        else "Descriptive comparison.",
    }


def family_of(rule):
    return (
        rule.channel
        if rule.channel in ("pension_hedge", "pension_swap", "exporter", "positions")
        else rule.family
    )


def analogues(paths, pool, book, pair, rule, d, a, age, current):
    """No predecessor outcome extends beyond the current conservative information cutoff."""
    if current["trend"] not in ("with", "against"):
        return {"reason": "Pre-news trend unavailable or flat"}
    key = family_of(rule)
    cases = []
    for r in pool.itertuples():
        if r.day + age > a or r.day >= d:
            continue
        if key not in (r.channels + "|" + r.families).split("|"):
            continue
        p = paths[book, r.pair, r.lag]
        old = state(p, r.day, r.sign)
        if old["trend"] != current["trend"]:
            continue
        ret = p.point(r.day, age)
        if not np.isfinite(ret):
            continue
        old.update(
            stage=r.stage,
            week=r.week,
            prior_action=bool(r.prior_action),
            rate_covered=bool(r.rate_covered),
        )
        pre = (
            old["rate_covered"]
            and current["rate_covered"]
            and all(
                old[k] == current[k] and old[k] != "unknown"
                for k in ("location", "dollar", "stage", "prior_action")
            )
        )
        full = all(
            old[k] == current[k] and old[k] not in ("unknown", "rate_unknown")
            for k in ("location", "dollar", "stage", "week")
        )
        fee = COST[r.pair] if age else 0.0
        news = p.measures["usd_0"].change[r.day] * r.sign
        cases.append(
            {
                "pair": r.pair,
                "date": r.session,
                "exit": fmt_date(r.day + age),
                "exact": full,
                "pre_news_match": pre,
                "sign": r.sign,
                "news_signed_bp": news,
                "signed_bp": ret * r.sign,
                "cost_bp": fee,
                "net_bp": ret * r.sign - fee,
                "normal_bp": p.scale[r.day],
                "net_z": (ret * r.sign - fee) / p.scale[r.day],
                "same_tool": rule.series in r.tools.split("|"),
                "same_pair": r.pair == pair,
            }
        )
    return {
        "type": key,
        "elapsed": age,
        "pre_news_state": summarise([r for r in cases if r["pre_news_match"]]),
        "pre_news_state_same_pair": summarise(
            [r for r in cases if r["pre_news_match"] and r["same_pair"]]
        ),
        "exact_state": summarise([r for r in cases if r["exact"]]),
        "exact_state_same_pair": summarise(
            [r for r in cases if r["exact"] and r["same_pair"]]
        ),
        "type_and_trend": summarise(cases),
        "type_and_trend_same_pair": summarise([r for r in cases if r["same_pair"]]),
        "same_tool_and_trend": summarise([r for r in cases if r["same_tool"]]),
        "details": cases,
    }


def snapshot(paths, events, book, pair, rule, lookup):
    d, a = stamp(rule.news_date, rule.local_time, rule.ccy)
    age = N - 1 - d
    if d >= N:
        return {"reason": "No completed news close"}
    p = paths[book, pair, d - a]
    fee = COST[pair]
    sign = SIGN[rule.local_direction] if rule.screen == "included" else 0
    news = p.measures["usd_0"].change[d]
    follow = p.point(d, age)
    peers = p.point(d, age, True)
    valid = np.flatnonzero(np.isfinite(p.px))
    last = int(valid[-1]) if len(valid) else -1
    result = {
        "book": book,
        "pair": pair,
        "clock": p.source,
        "news_session": fmt_date(d),
        "guard_through": fmt_date(a),
        "completed_after_news": age,
        "source_start": p.source_labels[d],
        "source_end": p.source_labels[-1],
        "latest_observation": fmt_date(last),
        "stale_sessions": N - 1 - last if last >= 0 else None,
        "news_usd_bp": news,
        "from_news_close_usd_bp": follow,
        "pre_news_through_cut_usd_bp": p.px[-1] - p.px[d - 1],
        "round_trip_bp": fee,
        "normal_bp": p.scale[d],
        "relative_normal_bp": p.rel_scale[d],
        "peer_roster": p.basket(d),
        "relative_from_news_bp": peers,
        "relative_round_trip_bp": p.cross_cost[d],
    }
    if d <= last < N - 1:
        result["earlier_endpoint"] = {
            "sessions": last - d,
            "from_news_close_usd_bp": p.point(d, last - d),
            "date": fmt_date(last),
        }
    if not sign:
        result["interpretation"] = "Inventory only. No signed comparison."
        return result
    prior = events[(events.ccy == rule.ccy) & (events.day < d) & (events.day >= d - 60)]
    stage = (
        "repeat" if any(rule.series in s.split("|") for s in prior.tools) else "first"
    )
    known = week_flags(lookup, rule.ccy, pd.Timestamp(rule.news_date))
    condition = dict(**state(p, d, sign), stage=stage, **known)
    result.update(
        state=condition,
        news_signed_net_bp=sign * news - fee,
        news_signed_z=sign * news / p.scale[d],
        news_signed_net_z=(sign * news - fee) / p.scale[d],
        from_news_signed_net_z=(sign * follow - (fee if age else 0.0)) / p.scale[d],
        relative_signed_net_z=(sign * peers - (p.cross_cost[d] if age else 0.0))
        / p.rel_scale[d],
        from_news_signed_net_bp=sign * follow - (fee if age else 0.0),
        relative_signed_net_bp=sign * peers - (p.cross_cost[d] if age else 0.0),
    )
    if rule.status == "active":
        pool = events.loc[events.pool]
        if pair == "CNY" and book == "ny17":
            pool = events.loc[events.pair.ne("CNH")]
        result["past"] = analogues(paths, pool, book, pair, rule, d, a, age, condition)
        if "earlier_endpoint" in result and np.isfinite(p.px[d]):
            result["earlier_endpoint"]["past_to_earlier_date"] = analogues(
                paths, pool, book, pair, rule, d, a, last - d, condition
            )
    return result


def earlier_print(tape, pair, d):
    if pair not in tape["asof"] or d >= N:
        return None
    px = tape["asof"][pair].to_numpy()
    early = tape["age"][pair].to_numpy()
    if not np.isfinite(px[d] + px[-1]):
        return None
    return {
        "pair": pair,
        "from_news_close_usd_bp": px[-1] - px[d],
        "cost_bp": COST[pair],
        "start_hours_early": early[d],
        "end_hours_early": early[-1],
        "date": fmt_date(N - 1),
        "clock": "Last active or changed Yahoo hourly observation by NY cut, supplemental only.",
    }


def inventory(rules, tape, paths, events, lookup):
    data = {
        "as_of": ASOF,
        "last_complete_session": str(END.date()),
        "inclusive_news_start": LIVE_FROM,
        "conventions": [
            "USD up is positive in unsigned moves. Signed net is positive in the intended direction.",
            "Elapsed excludes D0. Age zero means no subsequent close and incurs no holding cost.",
            "Exact adds range location, dollar trend, same-tool stage and documented companion week to type and trend. Week information is retrospective.",
            "The pre-news match instead checks only earlier dated companion actions in the local week, in periods with rate coverage.",
            "Each predecessor exit had to be observed by the conservative pre-news cutoff. Reference observations are a separate historical comparison.",
            "For a missing final close, earlier_endpoint separately compares the actual shorter elapsed horizon. It never supplies the cut-date return.",
            "No rescaling of short histories. Pending, expired, superseded and unresolved rows are separated. An active extension can have a future first added day.",
        ],
        "active": [],
        "other_recent": [],
    }
    books = {book: assignments(events, book) for book in ("ny17", "reference")}
    for r in rules.loc[rules.news_date.ge(LIVE_FROM)].itertuples(index=False):
        d, _ = stamp(r.news_date, r.local_time, r.ccy)
        item = dict(r._asdict())
        item["completed_sessions_since_news"] = max(0, N - 1 - d)
        item["completed_sessions_since_effective"] = (
            max(0, N - 1 - int(CAL.searchsorted(pd.Timestamp(r.effective_date))))
            if r.effective_date and r.effective_date <= ASOF
            else None
        )
        ls = []
        for book, ev in books.items():
            cc = (
                [r.ccy]
                if r.ccy != "CNH"
                else (["CNH", "CNY"] if book == "ny17" else ["CNY"])
            )
            for c in cc:
                if (book, c, 1) in paths:
                    ls.append(snapshot(paths, ev, book, c, r, lookup))
        item["panels"] = ls
        item["earlier_hour"] = earlier_print(tape, r.ccy, d)
        data["active" if r.status == "active" else "other_recent"].append(item)
    return clean(data)


def write_today(data):
    (OUT / "today.json").write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    )
