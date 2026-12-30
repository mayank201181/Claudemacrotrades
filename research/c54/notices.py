"""Notice clocks, direction screen, distinct episodes and the local companion calendar."""

from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

from .design import (
    ASOF,
    CAL,
    CLOSE,
    DAYS,
    END,
    FAMILIES,
    FIRST,
    LIVE_FROM,
    OUT,
    SIGN,
    ZONE,
    N,
    fmt_date,
    write_csv,
)

FIELDS = [
    "news_date",
    "local_time",
    "ccy",
    "authority",
    "family",
    "series",
    "effective_date",
    "before",
    "after",
    "local_direction",
    "size",
    "notice",
    "link",
    "terms",
    "status",
    "notes",
]
POSITION = {
    "cash_fx_position_floor",
    "dealer_fx_positions",
    "bank_forward_cap",
    "corporate_forward_limit",
    "open_fx",
    "ndf_gross",
    "open_position",
    "nop",
    "forward_position",
    "net_open_position",
    "bank_position",
    "bank_nop",
    "noopl",
    "ndf_limit",
    "bank_daylight",
    "bank_etcd",
    "fpi_etcd",
    "bank_netting",
    "resident_nop",
    "bank_net_fx_limit",
    "insurance_net_fx_limit",
    "investment_firm_net_limit",
    "ndf_position",
    "forward_cap",
    "bank_open_position",
}
EXPORT = {
    "repatriation",
    "current_receipts_retention",
    "eefc_purchase",
    "eefc_retention",
    "eefc_interest",
    "dhe",
    "dhe_sda",
    "dhe_retention",
    "export_fx_verification",
    "export_receipts_offshore",
    "export_proceeds",
    "export_surrender",
    "export_use",
    "export_netting",
    "export_conversion",
    "export_deadline",
    "export_extensions",
    "export_sez",
}


def channel(family, series):
    if family == "limit":
        return (
            "positions"
            if series in POSITION or "position" in series
            else "other_limits"
        )
    if family == "conversion":
        return (
            "exporter"
            if (series in EXPORT or series.startswith(("export_", "dhe_")))
            else "other_conversion"
        )
    if family == "hedge":
        return "pension_hedge" if series.startswith("nps_") else "other_hedge"
    if family == "window":
        return "pension_swap" if series == "nps_swap" else "other_window"
    return "cost"


def stamp(day, hour, currency):
    """First close at/after public time. Day-only clocks retain a conservative state cutoff."""
    date = pd.Timestamp(day)
    earliest = (
        pd.Timestamp(day + " " + (hour or "00:00"))
        .tz_localize(ZONE[currency])
        .tz_convert("UTC")
    )
    latest = (
        earliest
        if hour
        else (date + pd.Timedelta(days=1)).tz_localize(ZONE[currency]).tz_convert("UTC")
        - pd.Timedelta(nanoseconds=1)
    )
    d = int(CLOSE.searchsorted(latest))
    state = int(CLOSE.searchsorted(earliest)) - 1
    if d - state not in (1, 2):
        raise ValueError(f"Unexpected guard for {day} {hour} {currency}")
    return d, state


def prepare(raw):
    """Input is the manually read and signed notice inventory, never price data."""
    z = raw[FIELDS].fillna("").astype(str).apply(lambda s: s.str.strip())
    if z.duplicated().any():
        raise ValueError("Duplicate rule rows")
    for field, allowed in [
        ("ccy", ZONE),
        ("family", FAMILIES),
        ("local_direction", SIGN),
        ("notice", ("announced", "surprise")),
    ]:
        if not z[field].isin(allowed).all():
            raise ValueError((field, set(z[field]) - set(allowed)))
    for c in [
        "news_date",
        "ccy",
        "authority",
        "series",
        "before",
        "after",
        "link",
        "terms",
    ]:
        if z[c].eq("").any():
            raise ValueError(f"Empty {c}")
    if not z.link.str.startswith(("https://", "http://")).all():
        raise ValueError("Missing link")
    for date in (z.news_date, z.effective_date):
        d = date.loc[date.ne("")]
        if not pd.to_datetime(d, format="%Y-%m-%d").dt.strftime("%Y-%m-%d").eq(d).all():
            raise ValueError("Non-ISO date")
    if not z.news_date.between("2005-01-01", ASOF).all():
        raise ValueError("News outside scope")
    live = z.news_date.ge(LIVE_FROM)
    if (
        not z.loc[live, "status"]
        .isin(["active", "pending", "expired", "superseded", "unknown"])
        .all()
    ):
        raise ValueError("Live status unresolved")
    if not z.local_time.str.fullmatch(r"((?:[01][0-9]|2[0-3]):[0-5][0-9])?").all():
        raise ValueError("Bad time")
    z = z.sort_values(
        ["news_date", "ccy", "local_time", "family", "series", "after", "link"]
    ).reset_index(drop=True)
    ordinal = 1 + z.groupby(["ccy", "news_date"]).cumcount()
    z.insert(
        0,
        "rule_id",
        z.ccy
        + "-"
        + z.news_date.str.replace("-", "")
        + "-"
        + ordinal.astype(str).str.zfill(2),
    )
    z["time_zone"] = z.ccy.map(ZONE)
    z["start_relative_to_news"] = np.select(
        [
            z.effective_date.eq(""),
            z.effective_date.lt(z.news_date),
            z.effective_date.eq(z.news_date),
        ],
        ["unknown", "earlier", "same day"],
        default="later",
    )
    z["channel"] = [channel(r.family, r.series) for r in z.itertuples()]
    stamps = [stamp(r.news_date, r.local_time, r.ccy) for r in z.itertuples()]
    z["session"] = [fmt_date(t[0]) for t in stamps]
    z["state_through"] = [fmt_date(t[1]) for t in stamps]
    z["screen"] = np.select(
        [
            z.notes.str.contains("Screen only", case=False, regex=False),
            z.local_direction.eq("unclear"),
        ],
        ["evidence only", "unclear"],
        default="included",
    )
    elig = z[z.screen.eq("included")]
    clash = elig.groupby(["ccy", "session"]).local_direction.transform("nunique") > 1
    z.loc[elig.index[clash], "screen"] = "opposite directions"
    return z


def assemble(paths):
    source = pd.concat(
        [pd.read_csv(p, dtype=str, keep_default_na=False) for p in paths],
        ignore_index=True,
    )
    table = prepare(source)
    write_csv(table, "rules.csv")


def load_rules():
    x = pd.read_csv(OUT / "rules.csv", dtype=str, keep_default_na=False)
    pd.testing.assert_frame_equal(x, prepare(x))
    return x


def week_start(t):
    return t - pd.Timedelta(days=t.weekday())


def companions(rates):
    """Merge reported effective dates with dated official acknowledgements and plans."""
    rows = pd.read_csv(OUT / "companions.csv", keep_default_na=False, dtype=str)
    steps = defaultdict(set)
    coverage = {}
    for c, s in rates.items():
        q = s.dropna().loc[:END]
        if len(q):
            steps[c].update(q.index[q.diff().abs().gt(1e-8)])
            coverage[c] = (q.index[0], q.index[-1])
    # Direct, dated central-bank histories override the generic series in these two markets.
    for market in ("KRW", "TWD"):
        steps[market].clear()
        coverage[market] = (DAYS[0], END)
    for r in rows.itertuples():
        if r.kind in ("rate", "regime"):
            steps[r.ccy].add(pd.Timestamp(r.date))
    # The Monday-Sunday of the *local* notice can precede the reaction session's week.
    lookup = {}
    for c in ZONE:
        data = rows.loc[rows.ccy.eq(c)]
        spot = set(pd.to_datetime(data.loc[data.kind.eq("spot"), "date"]))
        plans = set(pd.to_datetime(data.loc[data.kind.eq("plan"), "date"]))
        regime = set(pd.to_datetime(data.loc[data.kind.eq("regime"), "date"]))
        start, stop = coverage.get(c, (pd.Timestamp.max, pd.Timestamp.min))
        monday = pd.date_range(
            week_start(DAYS[0]) - pd.Timedelta(days=7),
            week_start(CAL[-1]),
            freq="W-MON",
        )
        flags = {}
        for kind, dates in [
            ("rate", steps[c]),
            ("spot", spot),
            ("plan", plans),
            ("regime", regime),
        ]:
            byweek = defaultdict(list)
            for date in sorted(dates):
                byweek[week_start(date)].append(date)
            flags[kind] = byweek
        lookup[c] = {"flags": flags, "start": start, "stop": stop, "mondays": monday}
    return lookup


def week_flags(lookup, c, news):
    info = lookup[c]
    m = week_start(news)
    dates = {k: v.get(m, []) for k, v in info["flags"].items()}
    rate, spot = bool(dates["rate"]), bool(dates["spot"])
    observed = rate or info["start"] <= news <= info["stop"] + pd.Timedelta(days=6)
    before = any(d < news for d in dates["rate"] + dates["spot"])
    week = (
        "both"
        if spot and rate
        else "spot"
        if spot
        else "rate"
        if rate
        else "none_seen"
        if observed
        else "rate_unknown"
    )
    return {
        "week": week,
        "prior_action": before,
        "rate_covered": observed,
        "rate_dates": "|".join(str(x.date()) for x in dates["rate"]),
        "spot_dates": "|".join(str(x.date()) for x in dates["spot"]),
        "plan_dates": "|".join(str(x.date()) for x in dates["plan"]),
        "regime_dates": "|".join(str(x.date()) for x in dates["regime"]),
    }


def make_events(rules, lookup, all_rows=False):
    """Unclear rows can only enter the non-directional live inventory or block controls."""
    use = rules if all_rows else rules.loc[rules.screen.eq("included")]
    groups = use.groupby(["ccy", "session"], sort=False)
    out = []
    for (c, session), x in groups:
        sign = set(x.local_direction.map(SIGN))
        d = int(CAL.get_loc(session))
        a = int(CAL.get_loc(x.state_through.min()))
        news = pd.Timestamp(x.news_date.min())
        item = dict(
            event_id=c + "-" + session,
            ccy=c,
            day=d,
            session=session,
            news_date=str(news.date()),
            news_to_session_days=int((CAL[d] - news).days),
            lag=d - a,
            through=fmt_date(a),
            hour_known=bool(x.local_time.ne("").all()),
            deferred=bool(x.start_relative_to_news.eq("later").all()),
            retroactive=bool(x.start_relative_to_news.eq("earlier").any()),
            rule_ids="|".join(x.rule_id),
            families="|".join(sorted(set(x.family))),
            channels="|".join(sorted(set(x.channel))),
            tools="|".join(sorted(set(x.series))),
            sign=sign.pop() if len(sign) == 1 else 0,
            **week_flags(lookup, c, news),
        )
        out.append(item)
    events = pd.DataFrame(out).sort_values(["day", "ccy"]).reset_index(drop=True)
    if not all_rows and (
        not events.sign.isin([-1, 1]).all() or (events.day < FIRST).any()
    ):
        raise ValueError("Invalid direction or date")
    for _, g in events.groupby("ccy"):
        serial = g.tools.str.split("|", regex=False).map(set)
        for i, r in g.iterrows():
            # Ex-post follow-up variables are never used as a conditioning state.
            same = serial.map(lambda x, tool=serial.at[i]: bool(x & tool))
            prior = g[(g.day < r.day) & (g.day >= r.day - 60)]
            future = g[(g.day > r.day) & (g.day <= r.day + 60)]
            prior_tool = prior.loc[same.reindex(prior.index)]
            next_tool = future.loc[same.reindex(future.index)]
            current_families = set(r.families.split("|"))
            next_type = future.loc[
                future.families.map(
                    lambda x, f=current_families: bool(set(x.split("|")) & f)
                )
            ]
            events.at[i, "stage"] = "repeat" if len(prior_tool) else "first"
            events.at[i, "prior_tool"] = (
                prior_tool.session.iloc[-1] if len(prior_tool) else ""
            )
            events.at[i, "prior_any"] = prior.session.iloc[-1] if len(prior) else ""
            for k, t in [("tool", next_tool), ("type", next_type), ("any", future)]:
                events.at[i, "follow_" + k] = t.session.iloc[0] if len(t) else ""
                events.at[i, "follow_" + k + "_dir"] = (
                    ("reinforce" if t.sign.iloc[0] == r.sign else "reverse")
                    if len(t)
                    else ""
                )
            events.at[i, "mature_60"] = int(r.day + 60 < N)
    return events


def blocked(rules, c):
    out = np.zeros(N, dtype=bool)
    for session in rules.loc[
        rules.ccy.eq("CNH" if c == "CNY" else c), "session"
    ].unique():
        d = CAL.get_loc(session)
        out[max(0, d - 20) : d + 21] = True
    return out
