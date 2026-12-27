"""Publication-safe weekly gas context and ex-post case investigation."""
from __future__ import annotations

from functools import lru_cache
from io import BytesIO
import json
import re
import subprocess

import numpy as np
import pandas as pd

from sources import (END, LOCAL, WORK, STUDIES, cot_urls, external, extra,
                     features, inputs, physical)


@lru_cache(maxsize=1)
def gas():
    s = physical.Store(WORK, True)
    polls = physical.surveys(s)
    g = features.stocks("gas", physical.gas(s, polls))
    if (g.known <= g.index).any():
        raise ValueError("An observation has leaked into its release history")
    return g


@lru_cache(maxsize=1)
def positions():
    """C44 archive reader restricted to 023651. Add separate legacy speculators."""
    archives = {"mm": [], "legacy": []}
    for k, url in cot_urls().items():
        if not k.endswith(".zip"):
            continue
        raw = extra(k, url, True, "position")
        legacy = k.startswith("legacy")
        ix = [0, 2, 3, 7]+([8, 9] if legacy else [13, 14])
        d = pd.read_csv(BytesIO(raw), compression="zip", encoding="latin1",
                        usecols=ix, dtype=str)
        expected = "noncommercial" if legacy else "m_money"
        if not all(expected in s.lower() for s in d.columns[-2:]) or "long" not in d.columns[-2].lower():
            raise ValueError("CFTC fields "+k)
        d.columns = ["name", "report", "code", "oi", "long", "short"]
        d = d[d.code.str.strip().eq("023651")].copy()
        d["source"] = k
        if not (d.name.str.upper().str.contains("GAS") & d.name.str.contains("YORK")).all():
            raise ValueError("Wrong contract")
        archives["legacy" if legacy else "mm"].append(d)
    clock = pd.read_csv(BytesIO(inputs.obj(inputs.C33, "research/c33/sources/cot_releases.csv")),
                        parse_dates=["asof"])
    by = {}
    for key, blocks in archives.items():
        a = pd.concat(blocks, ignore_index=True)
        a.report = pd.to_datetime(a.report)
        a = a[a.report.between("2010-01-01" if key == "mm" else "2000-01-01", END)].copy()
        if a.report.duplicated().any():
            raise ValueError("Duplicate positions")
        a = a.merge(clock[["asof", "release", "timing"]], left_on="report", right_on="asof",
                    how="inner", validate="1:1")
        a["published"] = pd.to_datetime(a.release, utc=True).dt.tz_convert(
            "America/New_York").dt.tz_localize(None)
        a = a[a.published.notna() & (a.published < END+pd.Timedelta(1, "d"))].copy()
        for col in ("oi", "long", "short"):
            a[col] = pd.to_numeric(a[col])
        if (a.published <= a.report).any() or (a.oi <= 0).any() or (a[["long", "short"]] < 0).any().any():
            raise ValueError("Invalid timing or exposure")
        a["market"] = key
        by[key] = features.positions(a)[key]
    return by


@lru_cache(maxsize=1)
def weather():
    s = physical.Store(WORK, True, "external")
    r = {k: s.get(k, url) for k, url in external.sources().items() if k.startswith("us_")}
    obs = pd.read_csv(BytesIO(r["us_observed"]), parse_dates=["date"], index_col="date")
    fc = pd.read_csv(BytesIO(r["us_forecast"]), parse_dates=["issue_date"])
    t = pd.read_csv(BytesIO(r["us_times"]), parse_dates=["issue_date"])
    external._us_check(r, obs, t.astype(object).where(t.notna(), None))
    revision = external.revisions(external.us_issues(fc, t), "NOAA gas weighted HDD")
    history = pd.read_csv(BytesIO(extra("weather.csv", STUDIES["weather.csv"])),
                          parse_dates=["date"], index_col="date").loc[:END]
    if history.index.has_duplicates or not history.index.is_monotonic_increasing:
        raise ValueError("Daily weather is ambiguous")
    return history.asfreq("D"), obs.asfreq("D").conus, revision


def context(day):
    """No 15:30 COT release can be used for the same NYMEX settlement."""
    day = pd.Timestamp(day)
    row = {}
    s = gas()
    s = s[(s.known <= day) & (s.known > day-pd.Timedelta(15, "d"))]
    if not s.empty:
        r = s.iloc[-1]
        row.update(storage_week=r.name, storage_public=r.release_date, storage_time_ny=r.released,
                   storage_bcf=r.value, reported_change_bcf=r.delta, consensus_change_bcf=r.forecast,
                   change_minus_consensus_bcf=r.poll_error, storage_gap_bcf=r.gap,
                   storage_rank_pct=100*r.rank5, storage_peers=r.peers,
                   storage_source=r.source, storage_vintage=r.vintage, survey=r.survey)
    for code, data in positions().items():
        a = data[(data.published < day) & (data.published >= day-pd.Timedelta(14, "d"))]
        if a.empty:
            continue
        r = a.iloc[-1]
        row.update({code+"_"+k: v for k, v in dict(
            report=r.report, public_ny=r.published, timing=r.timing, long=r.long, short=r.short,
            net_contracts=r.long-r.short, oi=r.oi, share_pct=r.net*100, rank_pct=r.pct*100,
            source=r.source).items()})
    return row


def document_index():
    data = []
    for pattern in ("ngwu_*.json", "aga_*.json", "supp_[0-9]*.json"):
        for path in sorted((WORK/"physical/files").glob(pattern)):
            r = json.loads(path.read_bytes())
            d = pd.to_datetime(r["key"].split("_")[1], format="%Y%m%d")
            if r["status"] == 200:
                data.append(dict(issue=d, key=r["key"], link=r["url"]))
    return pd.DataFrame(data).sort_values("issue")


def issue_text(key):
    """Read public reports locally. Nothing is reproduced in bulk."""
    data = (WORK/"physical/files"/key).read_bytes()
    if data.startswith(b"%PDF"):
        return subprocess.run(["pdftotext", "-layout", "-", "-"], input=data,
                              capture_output=True, check=True).stdout.decode(errors="replace")
    return physical.plain(physical.visible(data))


def review_text(row, sources, path):
    for article in sources.itertuples():
        target = path/(article.key+".txt")
        if not target.exists():
            target.write_text(issue_text(article.key))
        text = target.read_text()
        hits = re.findall(r".{0,100}(?:freeze[- ]?offs?|wellhead freez|shut[- ]?ins?|frozen well|"
                          r"froze|disrupt\w* production|production (?:declin|fell|drop)).{0,160}",
                          re.sub(r"\s+", " ", text), re.I)
        yield dict(date=row.name, article=article.key, issue=article.issue, link=article.link,
                   mentions=len(hits), window="by peak" if article.issue <= row.peak else "later context")


def tail_weather(rows):
    """Ex-post weather over equal spans ending at entry & MAE, never a regressor."""
    hist, obs, rev = weather()
    docs = document_index()
    path = LOCAL/"review"
    path.mkdir(exist_ok=True, parents=True)
    reports, marks, changes = [], [], []
    stocks = gas()
    for d, case in rows.iterrows():
        a, b = case.entry, case.peak
        sources = docs[docs.issue.between(a-pd.Timedelta(days=7), max(b, case.exit)+pd.Timedelta(days=14))]
        reports.extend(review_text(case, sources, path))
        start = context(a)
        peak = context(b)
        exit_ = context(case.exit)
        issues = rev[rev.index.to_series().between(a+pd.Timedelta(days=1), b)]
        def trailing(series, date):
            return series.loc[date-pd.Timedelta(6, "d"):date].sum(min_count=7)
        item = dict(date=d, z=case.z, entry=a, peak=b, mae_cents=case.mae, exit=case.exit,
                    cost_cents=case.cost_cents, gross_cents=case.gross, net_cents=case.net_cents,
                    n_revisions=len(issues), max_cold_revision=issues.value.max(),
                    coldest_revision_date=issues.value.idxmax() if len(issues) else pd.NaT,
                    cpc_hdd7_entry=trailing(obs, a), cpc_hdd7_peak=trailing(obs, b))
        for field in ("hdd_gw", "cdd_gw"):
            series = hist[field]
            for tag, day in [("entry", a), ("peak", b)]:
                current = trailing(series, day)
                peers = [trailing(series, day-pd.DateOffset(years=k)) for k in range(1, 6)]
                item[field+"7_"+tag] = current
                item[field+"7_"+tag+"_vs5"] = current-np.median(peers)
        for when, x in [("entry", start), ("peak", peak), ("exit", exit_)]:
            for k in ("storage_week", "storage_public", "storage_bcf", "storage_gap_bcf",
                      "reported_change_bcf", "consensus_change_bcf", "change_minus_consensus_bcf",
                      "storage_source", "storage_vintage"):
                item[when+"_"+k] = x.get(k)
        for day, q in stocks[(stocks.known > a) & (stocks.known <= case.exit)].iterrows():
            changes.append(dict(date=d, week=day, public=q.release_date, known=q.known,
                                by_peak=q.known <= b, vintage=q.vintage, source=q.source,
                                change_bcf=q.delta, consensus_bcf=q.forecast, surprise_bcf=q.poll_error,
                                gap_bcf=q.gap, storage_bcf=q.value))
        marks.append(item)
    return dict(tail_inputs=pd.DataFrame(marks), report_index=pd.DataFrame(reports),
                releases=pd.DataFrame(changes))
