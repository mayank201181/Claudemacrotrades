"""Observed cases. Include missing endpoints, contradictory coverage and calendar censoring."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .design import FAMILIES, OBS, SPLIT, N, fmt_date
from .windows import label_trend, outcome

PLACE = {9: "unknown", 1: "high", -1: "low", 0: "interior"}


def state(path, d, sign):
    trend = path.t60[d]
    usd = path.dollar[d]
    return {
        "trend_60_bp": trend,
        "trend": label_trend(trend, sign) if sign else "unsigned",
        "high_gap_bp": path.high[d],
        "low_gap_bp": path.low[d],
        "location": PLACE[path.place[d]],
        "dollar_20_bp": usd,
        "dollar": (
            "unknown"
            if not np.isfinite(usd)
            else "up"
            if usd > 0
            else "down"
            if usd < 0
            else "flat"
        ),
        "state_normal_bp": path.norm_state[d],
    }


def sample(d, h):
    if d < SPLIT <= d + h:
        return "crosses_split"
    return "early" if d < SPLIT else "late"


def metric_info(k):
    leg, h = k.split("_")
    return leg, int(h), leg in ("rv", "iv")


def observe(paths, events, book):
    records = []
    for i, r in events.iterrows():
        d = int(r.day)
        p = paths[book, r.pair, r.lag]
        info = dict(book=book, **r.to_dict(), clock=p.source, **state(p, d, r.sign))
        info["event_no"] = i
        for k in OBS:
            if k not in p.measures:
                continue
            m = p.measures[k]
            leg, h, vol = metric_info(k)
            side = 1 if vol else r.sign
            gross = m.change[d] * side
            ok = np.isfinite(gross)
            cost = m.cost[d]
            net = gross - cost
            scale = m.scale[d]
            start = d - 1 if h == 0 or vol else d
            end = d + h
            why = ""
            if end >= N:
                why = "right edge"
            elif not ok:
                if vol:
                    why = "incomplete pre or post"
                elif leg == "basket" and p.peer_n[d] < 2:
                    why = "fewer than two peers"
                elif not np.isfinite(p.px[start]):
                    why = "missing start"
                elif not np.isfinite(p.px[end]):
                    why = "missing end"
                else:
                    why = "incomplete peer endpoints"
            dates, cg, cc, cn = (
                m.paired(d, side, p.choices) if ok else ([], np.nan, np.nan, np.nan)
            )
            raw = m.change[d] if not vol else np.nan
            pre, post = (m.pre[d], m.post[d]) if vol else (np.nan, np.nan)
            z = gross / scale if scale > 0 else np.nan
            label = outcome(gross, scale, p.t60[d], side) if not vol else ""
            control_turn = paired_turn = np.nan
            control_net_z = np.nan
            control_z_n = control_class_n = 0
            if not vol and len(dates):
                scaled = dates[np.isfinite(m.scale[dates])]
                control_z_n = len(scaled)
                if control_z_n:
                    control_net_z = np.mean(
                        (m.change[scaled] * side - m.cost[scaled]) / m.scale[scaled]
                    )
            if label and len(dates):
                peers = [
                    outcome(m.change[j] * side, m.scale[j], p.t60[j], side)
                    for j in dates
                ]
                classes = [v for v in peers if v]
                control_class_n = len(classes)
                if classes:
                    control_turn = 100 * classes.count("turn") / len(classes)
                    paired_turn = 100 * (label == "turn")
            records.append(
                dict(
                    **info,
                    metric=k,
                    period=sample(d, h),
                    unit="vol pts" if vol else "bp",
                    h=h,
                    start=fmt_date(start),
                    end=fmt_date(end) if end < N else "",
                    coverage=why or "measured",
                    source0=p.source_labels[start] if not vol else "",
                    source1=p.source_labels[end] if not vol and end < N else "",
                    cross_used=int(m.synthetic[d]) if not why else np.nan,
                    direct_ok=int(ok and not m.synthetic[d]),
                    peers=p.basket(d) if leg == "basket" else "",
                    peer_n=int(p.peer_n[d]) if leg == "basket" else 0,
                    raw_bp=raw,
                    gross=gross,
                    cost_bp=np.nan if vol else cost,
                    net=net,
                    pre_vol=pre,
                    post_vol=post,
                    normal_bp=scale,
                    at_floor=int(m.floor[d]) if scale > 0 else np.nan,
                    z=z,
                    net_z=net / scale if scale > 0 else np.nan,
                    big=int(abs(z) >= 2) if not h and np.isfinite(z) else np.nan,
                    result=label,
                    control_class_n=control_class_n,
                    control_turn_pct=control_turn,
                    control_z_n=control_z_n,
                    control_net_z=control_net_z,
                    paired_net_z=net / scale if scale > 0 and control_z_n else np.nan,
                    excess_z=net / scale - control_net_z
                    if scale > 0 and control_z_n
                    else np.nan,
                    paired_turn_pct=paired_turn,
                    paired_net=net if len(dates) else np.nan,
                    control_n=len(dates),
                    controls="|".join(fmt_date(v) for v in dates),
                    control_gross=cg,
                    control_cost_bp=np.nan if vol else cc,
                    control_net=cn,
                    excess=net - cn,
                )
            )
    return pd.DataFrame(records)


def sequence(rules, events):
    """Counts do not depend on having prices. First follow-up per family and series."""
    include = rules.loc[rules.screen.eq("included")]
    cases = []
    for f in (
        *FAMILIES,
        "all",
        "exporter",
        "positions",
        "pension_hedge",
        "pension_swap",
        "other_limits",
    ):
        a = (
            include.loc[include.family.eq(f) | include.channel.eq(f)]
            if f != "all"
            else include
        )
        tags = {
            (k, day): set(x.series) for (k, day), x in a.groupby(["ccy", "session"])
        }
        for c, g in events.groupby("ccy"):
            seq = list(g.itertuples())
            for r in seq:
                if (c, r.session) not in tags:
                    continue
                tool = tags[c, r.session]
                aft = [v for v in seq if r.day < v.day <= r.day + 60]
                typ = [v for v in aft if (c, v.session) in tags]
                same = [v for v in typ if tool & tags[c, v.session]]
                item = {
                    "family": f,
                    "event_id": r.event_id,
                    "ccy": c,
                    "session": r.session,
                    "direction": int(r.sign),
                    "tools": "|".join(sorted(tool)),
                    "complete": int(r.day + 60 < N),
                    "period": sample(r.day, 60),
                }
                for title, rows in [("any", aft), ("type", typ), ("tool", same)]:
                    item["next_" + title] = rows[0].session if rows else ""
                    item["delay_" + title] = rows[0].day - r.day if rows else np.nan
                    item["action_" + title] = (
                        ("reinforce" if rows[0].sign == r.sign else "reverse")
                        if rows
                        else ""
                    )
                    item["reinforce_" + title] = next(
                        (v.session for v in rows if v.sign == r.sign), ""
                    )
                cases.append(item)
    return pd.DataFrame(cases)


def follow_counts(seqs):
    """Fraction of date clusters, giving each same-date jurisdiction equal weight."""
    rows = []
    for family, x in seqs.groupby("family"):
        for period in ("all", "early", "late"):
            s = x if period == "all" else x.loc[x.period.eq(period)]
            full = s.loc[s.complete.eq(1)].copy()
            item = {
                "family": family,
                "period": period,
                "announcements_n": s.session.nunique(),
                "n": full.session.nunique(),
                "currency_dates": len(full),
                "censored_currency_dates": len(s) - len(full),
            }
            for key in ("any", "type", "tool"):
                for field in ("next", "reinforce"):
                    m = full[field + "_" + key].ne("").groupby(full.session).mean()
                    item[field + "_" + key + "_pct"] = 100 * m.mean()
            rows.append(item)
    return pd.DataFrame(rows)
