"""The programme list is a fixed input. Only the turnover and pre-news columns are derived."""

from __future__ import annotations

import csv
import hashlib
import io

import numpy as np
import pandas as pd

from .design import (
    DAYS,
    MAIN,
    NY,
    OUT,
    N,
    event_index,
    frame,
    idx,
    label,
    qualify,
)


def read_terms():
    with (OUT / "programmes.csv").open() as f:
        table = csv.DictReader(f)
        fields = table.fieldnames
        if "sample" in fields:
            fields = fields[: fields.index("sample")]
        rows = [{k: item[k] for k in fields} for item in table]
    stream = io.StringIO()
    out = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    pin = (OUT / "evidence" / "list.sha256").read_text().split()[0]
    if hashlib.sha256(stream.getvalue().encode()).hexdigest() != pin:
        raise ValueError("Terms differ from the pre-price ledger")
    assert len({r["id"] for r in rows}) == len(rows)
    assert set(r["currency"] for r in rows) <= set(MAIN)
    return rows


def day_before(r):
    # Unknown clocks use the day before the local dateline, even for an after-NY proxy.
    if not r["news"]:
        return None
    i = min(event_index(r), idx(r["news"])) - 1
    return i if 0 <= i < N else None


def size(r, usd, survey, refs=None):
    """USD mn equivalent from the last wholly prior observation. Survey years never interpolated."""
    i = day_before(r)
    if i is None and r["start"] and 0 < idx(r["start"]) < N:
        i = idx(r["start"]) - 1  # descriptive conversion only for an undated schedule
    year = int((r["news"] or r["start"] or r.get("month", ""))[:4])
    start_year = int(r["start"][:4]) if r["start"] else ""
    c = r["currency"]
    candidates = [y for (symbol, y) in survey if symbol == c and y < year]
    known = max(candidates) if candidates else None
    by_year = survey.get((c, start_year), (None, None))
    # A dated first auction can support descriptive sizing, never a missing notice year.
    at_notice = survey.get((c, year), (None, None)) if r["news"] else (None, None)
    old = survey.get((c, known), (None, None))
    amount, lo, hi = np.nan, np.nan, np.nan
    den = r["pace_ccy"]
    ref, source = "", ""
    basis = "no constant announced pace"
    if r["id"] == "SE2023" and i is not None:
        ref, source = label(i), "NY17"
        total = 8000 + 2000 * np.exp(usd.EUR.iloc[i] / 10000)
        amount, lo, hi = total / 100, total / 120, total / 80
        basis = "USD 8bn + EUR 2bn, 80–120 sessions"
    elif r["daily_m"] and den:
        if den == "USD":
            amount = float(r["daily_m"])
            source = "USD direct"
        elif i is not None:
            rate = usd[den].iloc[i] if den in usd else np.nan
            if np.isfinite(rate):
                ref, source = label(i), "NY17"
            elif refs is not None and den in refs and i > 1:
                x = refs[den].loc[: DAYS[i - 1]].dropna()
                if len(x) and (DAYS[i] - x.index[-1]).days <= 7:
                    rate, ref, source = x.iloc[-1], str(x.index[-1].date()), "prior BIS fix for sizing only"
            amount = float(r["daily_m"]) * np.exp(rate / 10000)
        basis = r.get("pace_basis") or "reported or schedule equivalent"
        if r["kind"] == "cap" and not r.get("pace_basis"):
            basis = "ceiling only"
        if not np.isfinite(amount):
            basis = "missing earlier FX mark"
        lo = hi = amount
        if r["id"] == "SE2027":
            lo, hi = amount * 16 / 21, amount * 26 / 21
        if r["id"] == "RU2015":
            lo, hi = 100, 200

    def pct(x, legs):
        return 100 * x / sum(legs) if all(v is not None for v in legs) and sum(legs) > 0 else np.nan

    return dict(
        sample=qualify(r),
        news_ny=label(event_index(r)),
        fx_conversion_date=ref,
        conversion_source=source,
        usd_m_day=amount,
        usd_m_low=lo,
        usd_m_high=hi,
        size_basis=basis,
        prior_bis=known or "",
        prior_spot_m=old[0],
        prior_outright_m=old[1],
        prior_pct=pct(amount, old),
        prior_low_pct=pct(lo, old),
        prior_high_pct=pct(hi, old),
        start_year=start_year,
        same_year_bis=start_year if by_year[0] is not None else "",
        same_year_spot_m=by_year[0],
        same_year_outright_m=by_year[1],
        same_year_pct=pct(amount, by_year),
        same_year_low_pct=pct(lo, by_year),
        same_year_high_pct=pct(hi, by_year),
        news_year_pct=pct(amount, at_notice),
    )


def asof_rate(series, date, age=10):
    if date is None or series is None:
        return np.nan
    d = series.loc[:date].dropna()
    if len(d) and (date - d.index[-1]).days <= age:
        return float(d.iloc[-1])
    return np.nan


def state(net):
    if not np.isfinite(net):
        return "unknown"
    return "aligned" if net > 0 else "opposed" if net < 0 else "flat"


def programme_sizes(terms, engine, survey, refs=None):
    programmes = [{**r, **size(r, engine.usd, survey, refs)} for r in terms]
    return frame("programmes", programmes)


def augment(programmes, engine, policy, cot, output="features"):
    features = []
    for r in programmes.to_dict(orient="records"):
        tag, c, k = r["id"], r["currency"], int(r["sign"])
        item = r
        before = day_before(r)
        if before is None:
            continue
        cutoff = DAYS[before]
        trend = engine.book(c, "main").trend[before + 1]
        p = cot
        if not cot.empty:
            p = cot[
                (cot.currency == c) & (cot.published < (cutoff.tz_localize(NY) + pd.Timedelta(hours=17)))
            ]
        p = p.sort_values("published")
        pos, clock, as_of, released, code = np.nan, "", "", "", ""
        if len(p):
            d = p.iloc[-1]
            if (cutoff - pd.Timestamp(d["asof"])).days <= 21:
                pos, clock, as_of, released, code = (
                    d.net,
                    d.clock,
                    d["asof"],
                    d.published.isoformat(),
                    d.code,
                )
        rate_end = asof_rate(policy.get(c), cutoff)
        rate_start = asof_rate(policy.get(c), cutoff - pd.Timedelta(days=90))
        policy_move = round((rate_end - rate_start) * 100, 6)
        expected = r["expected"].lower()
        # A published idea is neither a private expectation nor a forecast of the amount.
        surprise = (
            "above sales forecast, ex post account"
            if "dnb forecast" in expected
            else "rollover expected, poll timing unclear"
            if "poll favoured" in expected
            else "single forecast"
            if "reuters expected" in expected or "reduction anticipated" in expected
            else "intention flagged"
            if any(
                x in expected
                for x in (
                    "partly",
                    "flagged",
                    "signalled",
                    "mechanism under consideration",
                    "formula announced",
                    "method announced",
                    "weekly schedule announced",
                    "monthly programme known",
                )
            )
            else "unknown"
        )
        pct = item["prior_pct"] if r.get("pace_day", "") <= r["news"] else np.nan
        # USD / NOK sign is reversed at input, policy change and COT are already domestic.
        delta = float(r.get("delta_nok_m") or "nan")
        daily_change_share = (
            pct * abs(delta) / float(r["daily_m"]) if np.isfinite(delta) and float(r["daily_m"]) else np.nan
        )
        if np.isfinite(delta) and not float(r["daily_m"]) and np.isfinite(engine.usd[c].iloc[before]):
            pair = (item["prior_spot_m"], item["prior_outright_m"])
            if all(v is not None and np.isfinite(v) for v in pair) and sum(pair) > 0:
                daily_change_share = (
                    100 * abs(delta) * np.exp(engine.usd[c].iloc[before] / 10000) / sum(pair)
                )
        features.append(
            dict(
                id=tag,
                currency=c,
                sample=item["sample"],
                news_ny=item["news_ny"],
                through=label(before),
                prior_pct=pct,
                pace=("unknown" if not np.isfinite(pct) else ">=0.25%" if pct >= 0.25 else "<0.25%"),
                surprise=surprise,
                change_pct=daily_change_share,
                change_pace=(
                    "unknown"
                    if not np.isfinite(daily_change_share)
                    else ">=0.25%"
                    if daily_change_share >= 0.25
                    else "<0.25%"
                ),
                expected=r["expected"],
                trend63_bp=trend,
                signed_trend_bp=trend * k,
                trend=state(trend * k),
                cot_contract=code,
                cot_asof=as_of,
                cot_released=released,
                cot_basis=clock,
                spec_net_contracts=pos,
                positioning=state(pos * k),
                policy90_bp=policy_move,
                policy=state(policy_move * k),
            )
        )
    # Keep the original strings 100% unchanged, including IDs and blank hour fields.
    return frame(output, features)
