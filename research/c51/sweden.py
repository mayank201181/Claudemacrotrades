"""Chronology, non-overlapping Swedish cuts and elapsed-session comparators."""

from __future__ import annotations

import csv
import json

import numpy as np
import pandas as pd

from .design import ASOF, DAYS, END, OUT, N, frame, idx, last, ranges
from .features import asof_rate
from .inference import PERIODS, cluster, filter_period, summary


def lookup(engine, name):
    return next(r for r in engine.terms if r["id"] == name)


def read_evidence(name):
    with (OUT / "evidence" / name).open() as f:
        return list(csv.DictReader(f))


def context(series, date, max_days=5):
    before = series.loc[:date].dropna()
    if before.empty or (date - before.index[-1]).days > max_days:
        return "", np.nan
    return before.index[-1].date().isoformat(), before.iloc[-1]


def weekly_sales():
    """The two issuer exports use the same Friday, cumulative EUR, cumulative USD order."""
    data = pd.read_csv(OUT / "evidence" / "hedge_weekly.csv", parse_dates=["week_end"])
    cumulative = data.set_index("week_end")[["cumulative_usd_m", "cumulative_eur_m"]]
    cumulative.columns = ["usd_m", "eur_m"]
    expected = pd.date_range("2023-09-29", "2024-01-26", freq="W-FRI")
    if not cumulative.index.equals(expected) or cumulative.isna().any().any():
        raise ValueError("Incomplete Riksbank weekly series")
    amounts = cumulative - cumulative.shift(1, fill_value=0)
    if (amounts < 0).any().any() or list(amounts.sum()) != [8000, 2000]:
        raise ValueError("Cumulative Riksbank amounts fail reconciliation")
    return amounts


def monthly_sales(weeks):
    """No assumption about which day within a week the bank executed.

    Lower bound counts weeks wholly inside a month. Upper adds either
    adjoining split week. The accounting report is a separate disclosure.
    """
    monday, friday = weeks.index - pd.Timedelta(days=4), weeks.index
    start, finish = monday.to_period("M"), friday.to_period("M")
    result = []
    for month in finish.unique():
        within = weeks[(start == month) & (finish == month)].sum()
        possible = weeks[(start == month) | (finish == month)].sum()
        reported = weeks[finish == month]
        entry = dict(month=str(month), through_friday=str(reported.index[-1].date()))
        for unit in ("usd_m", "eur_m"):
            entry[unit] = int(within[unit]) if within[unit] == possible[unit] else ""
            entry["friday_" + unit] = int(reported[unit].sum())
            entry["min_" + unit] = int(within[unit])
            entry["max_" + unit] = int(possible[unit])
        entry["status"] = (
            "All sales identified on the weekly reporting basis."
            if within.equals(possible)
            else "EUR identified. USD bounded by all allocations of the weeks spanning two months."
        )
        if str(month) in {"2023-12", "2024-01"}:
            entry["status"] += " See separate annual-report discrepancy in sweden_aggregates.csv."
        entry["archive_locator"] = "hedge_weekly.csv"
        result.append(entry)
    return result


def history(engine, policy, world, yields):
    daily, monthly = yields
    r = lookup(engine, "SE2023")
    bounds = ranges(r, observed=True)
    i, j = idx(r["news"]), idx(r["start"])
    finish = last(r["end"])
    intervals = [
        ("review", idx("2023-06-29"), idx("2023-06-29")),
        ("review_to_news", idx("2023-06-29") + 1, i - 1),
        ("news", i, i),
        ("wait", i + 1, j - 1),
        ("news_close_to_start_close", i + 1, j),
        ("pre_news_close_to_last_wait", i, j - 1),
        ("start", j, j),
        ("first20", *bounds["first20"]),
        ("rest", *bounds["rest"]),
        ("through_2023", j, last("2023-12-31")),
        ("full_execution", j, finish),
        ("from_news_close", i + 1, finish),
    ]
    # Outcomes only. Never use these ex-post amounts for eligibility, sizing or signs.
    weeks = weekly_sales()
    months = monthly_sales(weeks)
    frame("evidence/hedge_months", months)
    sales = {x["month"]: x for x in months}
    for month in pd.period_range("2023-09", "2024-01", freq="M"):
        a, b = idx(str(month.start_time.date())), last(str(month.end_time.date()))
        intervals.extend(
            [("active_" + str(month), max(a, j), min(b, finish)), ("calendar_" + str(month), a, b)]
        )
    lines = []
    for name, a, b in intervals:

        def policy_gap(k):
            return 100 * (asof_rate(policy.get("SEK"), DAYS[k]) - asof_rate(policy.get("EUR"), DAYS[k]))

        p0, p1 = policy_gap(a - 1), policy_gap(b)
        q0, x0 = context(daily, DAYS[a - 1])
        q1, x1 = context(daily, DAYS[b])
        d0, w0 = context(world, DAYS[a - 1])
        d1, w1 = context(world, DAYS[b])
        month = name.split("_")[-1] if name.startswith(("active_", "calendar_")) else ""
        complete_month = (
            month
            and a == idx(str(pd.Period(month).start_time.date()))
            and b == last(str(pd.Period(month).end_time.date()))
        )
        actuals = sales.get(month, {})
        if name in ("first20", "rest", "full_execution", "through_2023"):
            assert DAYS[a].weekday() == 0 and DAYS[b].weekday() == 4
            actuals = weeks.loc[DAYS[a] : DAYS[b]].sum().to_dict()
            actuals["status"] = "Sum of complete Riksbank reporting weeks."
            if name == "through_2023":
                actuals["status"] += " Annual report separately states USD 6.7bn and EUR 1.2bn."
        for other in ("EUR", "USD", "NOK"):
            v = engine.window(r, other, name, a, b)
            lines.append(
                dict(
                    **v,
                    quoted_pair_bp=-v.get("gross_bp", np.nan),
                    policy_gap_end_bp=p1,
                    policy_gap_change_bp=p1 - p0,
                    gov10_first=q0,
                    gov10_last=q1,
                    gov10_end_bp=x1,
                    gov10_change_bp=x1 - x0,
                    gov10_calendar_month_avg_bp=monthly.get(month, np.nan) if complete_month else np.nan,
                    gov10_avg_change_from_prior_month_bp=monthly.diff().get(month, np.nan)
                    if complete_month
                    else np.nan,
                    acwi_base=d0,
                    acwi_end=d1,
                    acwi_total_return_bp=w1 - w0,
                    usd_sold_m=actuals.get("usd_m", ""),
                    eur_sold_m=actuals.get("eur_m", ""),
                    usd_sold_min_m=actuals.get("min_usd_m", actuals.get("usd_m", "")),
                    usd_sold_max_m=actuals.get("max_usd_m", actuals.get("usd_m", "")),
                    reporting_friday_usd_m=actuals.get("friday_usd_m", ""),
                    reporting_friday_eur_m=actuals.get("friday_eur_m", ""),
                    sales_basis=actuals.get("status", ""),
                )
            )
    frame("sweden", lines)
    return lines


def analogous(engine):
    today = lookup(engine, "SE2027")
    i = idx(today["news"])
    elapsed = N - 1 - i
    items = []
    for r in engine.terms:
        k = ranges(r)["news"][0]
        if k is None:
            continue
        for window, offset in [("inclusive", 0), ("after_close", 1)]:
            for which in ("main", "basket", "EUR", "USD", "Nordic_peer"):
                v = engine.window(r, which, window, k + offset, k + elapsed)
                j = idx(r["start"])
                v["exposure"] = (
                    "missing start"
                    if j is None
                    else "still waiting"
                    if j > k + elapsed
                    else "already started"
                )
                items.append(v)
    frame("elapsed", items)
    comps = []
    for period in PERIODS:
        for book in ("main", "basket", "EUR", "USD", "Nordic_peer"):
            for name in ("inclusive", "after_close"):
                pool = [
                    v
                    for v in items
                    if v["sample"] == "scheduled"
                    and not v["reason"]
                    and v["period"] in ("early", "late")
                    and v["stage"] == name
                    and v["book"] == book
                ]
                pool = filter_period(pool, period)
                for exposure in ("all", "still waiting", "already started"):
                    group = [v for v in pool if exposure == "all" or v["exposure"] == exposure]
                    live = next(
                        v for v in items if v["id"] == "SE2027" and v["book"] == book and v["stage"] == name
                    )
                    dist = list(cluster(group, lambda x: x["z"]).values())
                    bp = list(cluster(group, lambda x: x["gross_bp"]).values())
                    comps.append(
                        dict(
                            period=period,
                            book=book,
                            window=name,
                            exposure=exposure,
                            **summary(group),
                            live_z=live.get("z"),
                            live_bp=live.get("gross_bp"),
                            at_or_below_live_z=(sum(x <= live["z"] for x in dist) if "z" in live else None),
                            at_or_below_live_bp=(
                                sum(x <= live["gross_bp"] for x in bp) if "gross_bp" in live else None
                            ),
                        )
                    )
    frame("elapsed_summary", comps)
    return items, comps


def json_data(x):
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return round(float(x), 6) if np.isfinite(x) else None
    if isinstance(x, list):
        return [json_data(v) for v in x]
    if isinstance(x, dict):
        return {k: json_data(v) for k, v in x.items()}
    return x


def live(engine, comparisons, programme_data):
    t = lookup(engine, "SE2027")
    i, pre = idx(t["news"]), idx("2026-11-04")
    # Common completed endpoint for all three quotes. No Friday holiday carry.
    last_obs = engine.usd[["EUR", "NOK", "SEK"]].dropna().index[-1]
    if last_obs != END:
        raise ValueError("Missing latest common Swedish NY close. Check source and disclose staleness.")
    lines = []
    for s, a, b in (
        ("initial_intention", pre, pre),
        ("intention_to_decision", pre + 1, i - 1),
        ("news", i, i),
        ("after_close", i + 1, N - 1),
        ("inclusive", i, N - 1),
    ):
        for other in ("EUR", "USD", "NOK"):
            v = engine.window(t, other, s, a, b)
            lines.append(dict(**v, quoted_pair_bp=-v.get("gross_bp", np.nan)))
    frame("current", lines)
    options = read_evidence("options.csv")
    for row in options:
        for k in ("atm_pct", "rr25_vol_points"):
            row[k] = float(row[k]) if row[k] else None
    p = programme_data.set_index("id").loc["SE2027"]
    data = dict(
        as_of=ASOF,
        last_complete_close=END.strftime("%Y-%m-%dT17:00:00-05:00"),
        news=t["news"],
        sessions_after=N - 1 - i,
        sign="gross_bp and z are SEK strength. quoted_pair_bp has the market quote sign.",
        normal="Lagged 21 absolute daily moves times 1.2533, in log bp",
        implementation={
            k: p[k]
            for k in (
                "total",
                "pace",
                "prior_bis",
                "prior_spot_m",
                "prior_outright_m",
                "prior_low_pct",
                "prior_high_pct",
                "prior_pct",
                "fx_conversion_date",
                "usd_m_day",
                "usd_m_low",
                "usd_m_high",
                "start",
                "source",
                "secondary_check",
            )
        },
        Nordic_peer="Against NOK, except Norwegian programmes against SEK.",
        windows=lines,
        historical=[v for v in comparisons if v["period"] == "all"],
        implied=options,
        dates=read_evidence("calendar.csv"),
        source_files=["retrievals.csv", "evidence/calendar.csv", "programmes.csv"],
    )
    (OUT / "today.json").write_text(
        json.dumps(json_data(data), indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )
    return lines
