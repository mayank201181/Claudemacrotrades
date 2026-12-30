"""Descriptive checks with no path into the decision rule or choice of dates."""

from __future__ import annotations


import numpy as np
import pandas as pd

from ledger import OUT, SRC
from panel import CORE, fx_pair, load, days
from providers import G10


def span(series, a, b):
    """Continuous close-to-close observations. No missing observations bridged."""
    if not a or not b or b < a:
        return {}
    i, j = series.index.searchsorted([pd.Timestamp(a), pd.Timestamp(b)])
    if not (0 <= i < j < len(series)):
        return {}
    sl = series.iloc[i + 1 : j + 1]
    if not sl.move.notna().all():
        return {}
    gross = sl.move.sum()
    cost = sl.cost.iloc[0]
    return dict(
        entry=series.index[i].date().isoformat(),
        exit=series.index[j].date().isoformat(),
        sessions=j - i,
        gross_bp=gross,
        initial_z=gross / sl.normal.iloc[0],
        cost_bp=cost,
        net_bp=gross - cost,
    )


def takeover_pairs(data):
    events = data[data.family == "takeover"].set_index(["label", "kind"])
    terms = pd.read_csv(SRC / "deals_evidence.csv", dtype=str, keep_default_na=False)
    assert terms.label.is_unique
    assert events.index.is_unique
    records = []
    for deal in terms.itertuples():

        def event(stage):
            key = (deal.label, "takeover_" + stage)
            return events.loc[key] if key in events.index else None

        ann = event("announce")
        close = event("close")
        proxy = event("proxy")
        end = close if close is not None else proxy
        finish = end.date if end is not None else ""
        status = (
            "completion"
            if close is not None
            else "proxy"
            if proxy is not None
            else "cancelled"
            if event("cancel") is not None
            else "open or missing"
        )
        ok = (
            ann is not None
            and ann.knowledge in ("exact", "by")
            and ann.known_date != ""
            and ann.sign == 1
        )
        base = dict(
            case=deal.case,
            deal=deal.label,
            screen_usd_m=deal.screen_usd_m,
            hypothesis=deal.ccy if int(deal.sign) == 1 else "unassigned",
            market=deal.ccy,
            announced=deal.announcement,
            terms_by=deal.terms_by,
            finance=deal.finance,
            finance_by=deal.finance_by,
            draw=deal.draw,
            endpoint=finish,
            evidence=status,
            public_by=deal.public_by,
            amount_converted="not published",
            signed_asof=ok,
            terms=deal.terms,
            financing=deal.financing,
            source=deal.source,
            endpoint_source=deal.endpoint_source,
        )
        for key, stage in [("announcement", ann), ("finance", event("finance")), ("endpoint", end)]:
            if stage is None:
                continue
            for col in ["day_session", "day_bp", "day_z", "day_cost", "peer_bp", "peer_z", "peer_cost"]:
                base[key + "_" + col] = stage[col]
        if ann is not None and finish:
            for lens, pair in zip(["usd", "peer"], fx_pair(deal.ccy)):
                if pair is None:
                    continue
                # Ex-post event alignment, even where terms or exit date came later.
                for k, v in span(pair, ann.date, finish).items():
                    base[lens + "_ann_to_end_" + k] = v
                if ok:
                    # A date-stamped notice is allowed only after a full day.
                    after = max(ann.date, ann.known_date)
                    after = (pd.Timestamp(after) + pd.Timedelta(days=1)).date().isoformat()
                    for k, v in span(pair, after, finish).items():
                        base[lens + "_public_to_end_" + k] = v
        records.append(base)
    pairs = pd.DataFrame(records)
    pairs.to_csv(OUT / "takeover_paths.csv", index=False, float_format="%.7g")
    summary = []
    for what in ["completion", "proxy"]:
        sub = pairs[(pairs.evidence == what) & pairs.hypothesis.ne("unassigned")]
        for horizon in ("ann_to_end", "public_to_end"):
            for lens in ["usd", "peer"]:
                key = lens + "_" + horizon + "_"
                x = sub.dropna(subset=[key + "gross_bp"]).copy()
                x["period"] = np.select(
                    [x[key + "exit"] < "2019", x[key + "entry"] >= "2019"],
                    ["through 2018", "since 2019"],
                    default="straddle",
                )
                for period in ["all", "through 2018", "since 2019", "straddle"]:
                    rows = x if period == "all" else x[x.period == period]
                    g = rows.groupby(key + "entry")[
                        [key + k for k in ("gross_bp", "cost_bp", "net_bp", "sessions")]
                    ].mean()
                    z = g[key + "gross_bp"]
                    summary.append(
                        dict(
                            evidence=what,
                            horizon=horizon,
                            lens=lens,
                            period=period,
                            deals=len(rows),
                            n=len(g),
                            hit=(z > 0).mean(),
                            gross_bp=z.mean(),
                            median_bp=z.median(),
                            cost_bp=g[key + "cost_bp"].mean(),
                            net_bp=g[key + "net_bp"].mean(),
                            median_sessions=g[key + "sessions"].median(),
                            worst_net=g[key + "net_bp"].min(),
                        )
                    )
    pd.DataFrame(summary).to_csv(OUT / "takeover_summary.csv", index=False, float_format="%.7g")


def gold(data):
    months = data.loc[
        data.kind == "gold_import_month", ["date", "quantity_kg", "usd_m", "source"]
    ].copy()
    dates = pd.PeriodIndex(months.date, freq="M")
    festival = pd.PeriodIndex(data.loc[data.kind == "diwali", "date"], freq="M")
    s = pd.Series(pd.to_numeric(months.quantity_kg).values, index=dates)
    avg = s.reindex(pd.period_range(dates.min(), dates.max(), freq="M")).shift().rolling(12).mean()
    months["diwali_month"] = dates.isin(festival)
    months["prior_12m_kg"] = avg.reindex(dates).values
    months["multiple_of_prior"] = s.values / months.prior_12m_kg
    months.to_csv(OUT / "gold_imports.csv", index=False, float_format="%.7g")


def archive(book):
    """All dated observations with a proposed side, including late disclosures.

    This is the deliberately unfiltered companion to the advance-date study.
    Timely and late are distinguished before grouping. These are not additional
    discovery tests, and no apparent effect can promote a late record.
    """
    d = book.meta
    parts = []
    for w, key in enumerate(CORE):
        ix = np.flatnonzero(d.historical & np.isfinite(book.z[:, w, 0]) & (book.sign[:, w] != 0))
        part = d.iloc[ix][["asset_class", "lens", "kind", "market", "ccy"]].copy()
        part["window"] = key
        part["timely"] = book.dates_valid(w)[ix]
        part["session"] = book.anchor[ix]
        part["gross"] = book.bp[ix, w, 0]
        part["cost"] = book.fee[ix, w]
        part["z"] = book.z[ix, w, 0]
        part["period"] = np.select(
            [book.b[ix, w] < days("2019-01-01"), book.a[ix, w] >= days("2019-01-01")],
            ["through 2018", "since 2019"],
            default="straddle",
        )
        # Keep each market distinct. Date is the unit in both columns.
        grouping = ["asset_class", "lens", "kind", "ccy", "market", "window", "timely", "period"]
        part = (
            part.groupby(grouping + ["session"], sort=False)[["gross", "cost", "z"]].mean().reset_index()
        )
        part["net"] = part.gross - part.cost
        part["positive"] = part.gross > 0
        out = (
            part.groupby(grouping, sort=False)
            .agg(
                n=("session", "size"),
                gross=("gross", "mean"),
                median=("gross", "median"),
                cost=("cost", "mean"),
                net=("net", "mean"),
                worst_net=("net", "min"),
                mean_z=("z", "mean"),
                hit=("positive", "mean"),
            )
            .reset_index()
        )
        parts.append(out)
    pd.concat(parts, ignore_index=True).to_csv(
        OUT / "archive.csv.gz",
        index=False,
        float_format="%.7g",
        compression={"method": "gzip", "mtime": 0},
    )


def fix_check():
    # Same-clock round trip. This control is unconditional on the equity sign.
    outs = []
    dates = pd.read_csv(SRC / "calendar.csv", dtype=str, keep_default_na=False)
    end = pd.DatetimeIndex(dates.loc[dates.family.eq("hedge"), "date"].unique())
    for c in G10:
        x = load("fix_" + c).dropna().copy()
        x["market"] = c
        x["end"] = x.index.isin(end)
        x["cost"] = load(c).cost.reindex(x.index)
        x["date"] = x.index
        outs.append(x)
    all_data = pd.concat(outs)
    cross = all_data.groupby("date")[["into", "after", "cost"]].mean()
    cross = cross[all_data.groupby("date").size() >= 6].copy()
    cross["end"] = cross.index.isin(end)
    cross["market"] = "equal G10"
    records = []
    for m, x in pd.concat([all_data.drop(columns="date"), cross]).groupby("market"):
        for subset, mask in [
            ("through 2018", x.index.year <= 2018),
            ("since 2019", x.index.year >= 2019),
        ]:
            for flag in [False, True]:
                y = x[mask & x.end.eq(flag)]
                records.append(
                    dict(
                        market=m,
                        period=subset,
                        month_end=flag,
                        n=len(y),
                        cost_bp=y.cost.mean(),
                        local_into_bp=y.into.mean(),
                        local_after_bp=y.after.mean(),
                        correlation=y.into.corr(y.after) if len(y) >= 10 else np.nan,
                        reversal_rate=(y.into * y.after < 0).mean(),
                    )
                )
    pd.DataFrame(records).to_csv(OUT / "fix_control.csv", index=False, float_format="%.7g")


def diagnostics(book, events):
    takeover_pairs(events)
    gold(events)
    archive(book)
    fix_check()
