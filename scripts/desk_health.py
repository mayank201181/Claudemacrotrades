"""Daily desk health: is every GitHub-fed tab of the Macro Desk app current, and re-run the job if not.

python -m scripts.desk_health --out out/health.json [--previous prev.json] [--repair]

Owner's ask 13 Dec 2026: the app is to be his one daily place, so every tab must be verifiably current.
Reads the public data branches and History's count-only Actions receipt, compares each tab's
as-of date with the session it should carry by now, and with --repair dispatches the tab's workflow on main when it
is behind (GITHUB_TOKEN, so no Claude run and no safety-check prompt is involved). A dispatch is skipped while a
run of that workflow is queued, running or younger than 45 minutes, and capped at 3 per workflow per Singapore day.

Writes dates, counts and series ids only: no levels, so the public health-data branch carries no market data.
The Supabase-fed tabs (Themes, Trades, Grok, Positioning) are checked by the morning Claude task, which reads this
file too and emails the owner only when something is red.
"""

import argparse
import csv
import json
import os
import re
import urllib.error
import urllib.request
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from history import coverage
from history.diagnostics import PUBLISHERS
from scripts import close_consensus
from scripts.freshness import BRANCHES, build, download, prior_close, remote  # noqa: F401  (remote used by --all style fetch)

REPO = os.environ.get("GITHUB_REPOSITORY", "mayank201181/Claudemacrotrades")
RAW = f"https://raw.githubusercontent.com/{REPO}"
API = f"https://api.github.com/repos/{REPO}"
SGT = ZoneInfo("Asia/Singapore")
WORKFLOW = dict(technicals="technicals.yml", hybrid="hybrid.yml", vol="vol.yml", drivers="drivers.yml",
                countries="countries.yml", cftc="cftc.yml", trend="trendlabels.yml", history="history.yml",
                alt="alt.yml", flows="flows.yml", asiaflows="asiaflows.yml",
                seasonality="seasonality.yml", analogs="analogs.yml", nextdays="nextdays.yml",
                flowcal="flowcal.yml",
                **{"technicals-h4": "technicals_h4.yml", "moves-h4": "technicals_h4.yml"})
TAB = dict(technicals="Technicals", hybrid="Hybrid", vol="Vol", drivers="Drivers", countries="Countries",
           cftc="CFTC", trend="Trend", history="History", alt="Alt data", flows="Flows", asiaflows="Asia flows",
           seasonality="Seasonality", moves="Moves", analogs="Analogs", nextdays="Next 2 days",
           flowcal="Money due",
           **{"technicals-h4": "Technicals 4H", "moves-h4": "Movers 4H"})
# The 06:07 SGT push starts the jobs after the 17:00 New York close; give them until 07:15 SGT before the new
# session counts as due. Before that the previous session is the bar.
DUE_SGT = (7, 15)
MAX_DISPATCH = 3
# 17 Dec 2026: the hourly Technicals 4H schedule fired only five times in 24 h (23:01 then 03:12 UTC), so its
# publication passed the 3 h expiry and both the Technicals and Trend buttons showed the warning from 10:01 to
# 11:13 SGT. The watchdog now re-runs it once the edition is H4_REFRESH old, well before it expires, with a cap
# sized for an hourly job.
H4_REFRESH = timedelta(minutes=75)
# 22 Dec 2026: the owner opened Asia flows at 22:20 SGT on a 15:59 build. The 18:20 and 22:20 SGT runs had not started,
# so Korea's 19:30 print was missing. Its publishers print at up to eight different times a day; each one is followed
# by a run, and a source that was late is tried again after ASIA_RETRY.
ASIA_RETRY = timedelta(hours=2)
DISPATCH_CAP = {"technicals_h4.yml": 20, "asiaflows.yml": 10}
# 15 Dec 2026: the 06:07 SGT jobs start minutes after the 17:00 New York close, before many sources carry it, so a
# current tab can still hold dozens of lines one session behind (Hybrid 63 stale at 06:20 SGT; Technicals 90 -> 33
# on a 07:50 SGT re-run). A tab with at least REFRESH_MIN such lines is re-run once per Singapore day, from
# REFRESH_SGT, inside the same dispatch cap.
REFRESH_MIN = 10
REFRESH_SGT = (8, 0)
LATE_CLOSE = {"source_lag", "no_new_fx_observation"}
# Known, labelled publisher lags (STATUS Open items 0): a stale row with one of these reasons is shown, not repaired.
KNOWN_LAG = {"ecb_curve_publication", "print_depth_or_disclosure", "retained", "source_scheduled", "cftc_weekly",
             "legacy_energy_spot_publication"}
# Sovereign yields whose publishers post a day to a week late (STATUS Open items 0): flagged only past 6 sessions.
PUBLISHER_LAG = {"AU10Y", "UK10Y", "JP10Y", "DE2Y", "DE10Y", "EU2Y", "EU10Y", "CAD5YCORRA"}
# Countries blocks whose lines move markets; the trade, fiscal and structure detail lines are shown, not alarmed.
CORE_BLOCKS = {"policy", "inflation", "growth_fast", "growth_slow", "labour", "markets", "rates_curve", "fx_detail",
               "money_banking", "credit", "external", "consumer", "housing", "activity_detail", "financial_conditions"}


def get(url, token=None, raw=False):
    headers = {"User-Agent": "MacroDesk-health"}
    if token and url.startswith("https://api.github.com"):
        headers["Authorization"] = f"Bearer {token}"
        headers["Accept"] = "application/vnd.github+json"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=40) as f:
        body = f.read()
    return body if raw else json.loads(body)


def published(url):
    return json.loads(download(url))


def last_report():
    """The report this run follows, or None before the first one. Any other failure stops the run: publishing
    without it would erase every first-seen date and the count of today's re-runs."""
    try:
        return published(f"{RAW}/health-data/health.json")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def post(url, token, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST", headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "MacroDesk-health"})
    with urllib.request.urlopen(req, timeout=40) as f:
        return f.status


def expected_session(now):
    sgt = now.astimezone(SGT)
    day = sgt.date()
    if (sgt.hour, sgt.minute) < DUE_SGT:
        day -= timedelta(days=1)
    return prior_close(day, "FX", "daily")


def iso(s):
    return date.fromisoformat(s[:10]) if s else None


def fx_row_date(report, ids):
    """Newest observation among a branch's FX spot rows: the date the tab's prices are as of."""
    days = [iso(r["last"]) for r in report["series"] if r["id"] in ids and r["last"]]
    return max(days) if days else None


def market_tab(branch, report, expected):
    series = report["series"]
    spot = {r["id"] for r in series if "/" not in r["id"] and r["calendar"] == "FX"}
    as_of = fx_row_date(report, spot)
    if not as_of:
        if branch != "countries":
            raise ValueError("No dated FX rows")
        as_of = max((iso(r["last"]) for r in series if r["last"]), default=None)
    stale = [r for r in series if r["status"] == "stale"]
    def odd_row(r):
        base = r["id"].split("/")[0]
        if base in PUBLISHER_LAG or r["id"].split("/")[-1] in PUBLISHER_LAG:
            return r["lag_sessions"] > 6
        return r["reason"] not in KNOWN_LAG
    odd = [r for r in stale if odd_row(r) and not r["id"].endswith("/weekly")]
    behind = as_of is None or as_of < expected
    late_close = sum(r["lag_sessions"] == 1 and r["reason"] in LATE_CLOSE for r in odd)
    return dict(
        tab=TAB[branch], branch=branch, status="fail" if behind else ("warn" if odd else "ok"),
        as_of=as_of.isoformat() if as_of else None, expected=expected.isoformat(),
        rows=len(series), fresh=sum(r["status"] == "fresh" for r in series), stale=len(stale),
        stale_unexplained=[f'{r["id"]} {r["last"]} ({r["lag_sessions"]} behind, {r["reason"]})' for r in odd][:25],
        repair=WORKFLOW[branch] if behind else None,
        late_close=late_close, refresh=WORKFLOW[branch] if not behind and late_close >= REFRESH_MIN else None,
    )


def release_lags():
    lags = {}
    with (Path(__file__).resolve().parents[1] / "countries" / "source_map.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                lags[(r["country"], r["indicator"])] = float(r["release_lag_days_median_8"])
            except (TypeError, ValueError):
                slow = SLOW_QUARTERLY.get(r["module"]) or SLOW_QUARTERLY.get((r["module"], r["indicator"]))
                if slow and (r["frequency"] or "").lower().startswith("quarter"):
                    lags[(r["country"], r["indicator"])] = slow
    return lags


# Quarterly sources slower than the 75-day default, by the reader module or (module, indicator). Checked 29 Dec 2026:
# the publisher's own files ended at Q2 2026 (BIS bulk credit files of 22 Dec; Eurostat prc_hpi_q of 1 Oct, 93 days
# after the quarter, and nasq_10_ki of 18 Dec), so 75 days called about 110 current lines overdue.
SLOW_QUARTERLY = {"bis_credit": 165, ("detail_micro", "house_prices_quarterly"): 100,
                  ("detail_micro", "household_saving_rate"): 100}
PERIOD = (("month", 31, 45), ("quarter", 92, 75), ("week", 7, 10), ("fortnight", 14, 12))


def countries_tab(doc, report, now, expected):
    """Market rows through the freshness ledger; macro prints against their own release lag."""
    lags = release_lags()
    today = now.astimezone(SGT).date()
    rows = doc["rows"]
    failed = [r for r in rows if r.get("st") in ("retained", "unavailable") and r.get("b") in CORE_BLOCKS]
    overdue = []
    for r in rows:
        f = (r.get("f") or "").lower()
        if r.get("st") != "ok" or not r.get("d") or f.startswith(("daily", "annual", "semi")) or r.get("b") not in CORE_BLOCKS:
            continue
        for word, period, default_lag in PERIOD:
            if f.startswith(word):
                lag = lags.get((r["c"], r["i"]), default_lag)
                seen = iso(r["d"])
                if seen.day == 1 and word in ("month", "quarter"):
                    # FRED and BLS stamp a period by its first day: count the lag from its end, as for every other line.
                    seen += timedelta(days=period - 1)
                due = seen + timedelta(days=period + lag + 14)
                if today > due:
                    overdue.append(f'{r["c"]}/{r["i"]} last {r["d"]}, next print due about {(due - timedelta(days=14)).isoformat()}')
                break
    fetched = datetime.fromisoformat(doc["fetch_utc"])
    if not rows or fetched > now + timedelta(minutes=5):
        raise ValueError("Empty or future publication")
    behind = now - fetched > timedelta(hours=26)
    market = market_tab("countries", report, expected)
    by_country = {}
    for r in failed:
        by_country.setdefault(r["c"], []).append(f'{r["i"]}: fetch failed ({r.get("e") or r["st"]}), shown value from {r.get("d")}')
    status = "fail" if behind else ("warn" if failed or overdue or market["stale_unexplained"] else "ok")
    return dict(
        tab="Countries", branch="countries", status=status, as_of=doc.get("as_of"), fetched_utc=doc["fetch_utc"],
        expected=expected.isoformat(), rows=len(rows), ok=doc.get("ok"),
        fetch_failed=len(failed), fetch_failed_by_country={k: v[:12] for k, v in sorted(by_country.items())},
        overdue_prints=len(overdue), overdue=overdue[:40],
        market_stale_unexplained=market["stale_unexplained"],
        repair="countries.yml" if behind else None,
    )


def cftc_tab(doc, now):
    meta = doc["meta"]
    # Newest position date whose release (15:30 New York) is at least six hours old on the CFTC schedule:
    # Tuesday out Friday until 8 Dec 2026, then Monday out Wednesday and Wednesday out Friday (stdlib-only module).
    from cftc_live.schedule import expected_report
    exp, _ = expected_report(now - timedelta(hours=6))
    expected = iso(exp)
    got = iso(meta.get("report_date"))
    behind = got is None or (expected is not None and got < expected)
    incomplete = meta.get("lagging") or meta.get("missing")
    return dict(tab="CFTC", branch="cftc", status="fail" if behind else ("warn" if incomplete else "ok"),
                as_of=meta.get("report_date"), expected=exp, generated_utc=meta.get("generated"),
                missing=meta.get("missing", [])[:20],
                lagging=meta.get("lagging", [])[:20], repair="cftc.yml" if behind else None,
                note="twice weekly since 16 Dec 2026: CFTC releases Monday positions on Wednesday and Wednesday positions on Friday, 15:30 New York; a US holiday moves a release")


def alt_tab(doc, now):
    """Alt data: each series has its own publication lag (registry max_lag), so the tab is behind only when the job
    itself has not run for 30 h or every series failed; a series past its own lag is a warning, shown on the tab."""
    built = series_build(doc, now)
    day = now.astimezone(SGT).date()
    late = []
    for p in doc.get("series", []):
        if p.get("error") or not p.get("as_of"):
            late.append(f'{p["id"]} unavailable')
        elif p.get("kind") == "flash":
            # The 06:15 SGT edition can precede the next customs release by
            # under two hours. A missed print is a warning only, like any lag.
            try:
                item = p["latest"]
                release = datetime.fromisoformat(item["released_at"])
                expiry = datetime.fromisoformat(item["expires_at"])
                observed = date.fromisoformat(p["as_of"])
                current = (item["date"] == p["as_of"] and observed < release.date()
                           and release <= built <= now < expiry
                           and (expiry.date() - observed).days == p["max_lag"] <= 63)
            except (KeyError, TypeError, ValueError):
                current = False
            if not current:
                late.append(f'{p["id"]} {p["as_of"]}')
        elif (day - iso(p["as_of"])).days > p["max_lag"]:
            late.append(f'{p["id"]} {p["as_of"]}')
    behind = now - built > timedelta(hours=30) or len(doc.get("errors", [])) == len(doc["series"])
    return dict(tab="Alt data", branch="alt", status="fail" if behind else ("warn" if late else "ok"),
                as_of=built.astimezone(SGT).date().isoformat(), expected=None, generated_utc=doc["built_at"],
                stale=late[:20], repair="alt.yml" if behind else None,
                note="each series has its own publisher lag; a series past it is listed, the job re-runs after 30 h")


def asiaflows_tab(doc, now):
    """Asia flows: the job decides each series' lateness against its publisher's calendar (overdue sessions). The
    tab is behind when the job has not run for 12 h or every series failed. The job is also re-run once a publisher's
    next print is out, without marking the tab."""
    built = series_build(doc, now)
    late = [f'{p["id"]} unavailable' if p.get("error") or not p.get("as_of") else f'{p["id"]} {p["as_of"]}'
            for p in doc["series"] if p.get("error") or not p.get("as_of") or p.get("overdue")]
    series = doc.get("series", [])
    behind = now - built > timedelta(hours=12) or (series and all(p.get("error") for p in series))
    prints = [p.get("next_print_at") for p in series] + [
        c.get("expires_at") for p in series for c in p.get("context") or []]
    printed = any(built < datetime.fromisoformat(t) <= now for t in prints if t)
    rerun = behind or printed or (late and now - built >= ASIA_RETRY)
    return dict(tab=TAB["asiaflows"], branch="asiaflows", status="fail" if behind else ("warn" if late else "ok"),
                as_of=built.astimezone(SGT).date().isoformat(), expected=None, generated_utc=doc["built_at"],
                stale=late[:20], repair=WORKFLOW["asiaflows"] if rerun else None,
                note="each series is checked against the latest print its publisher should have made (venue holidays included)")


def nextdays_tab(doc, now):
    """Watch > Next 2 days: started with the morning jobs and every four hours or so. Behind after 14 h without an
    edition; a source it could not read is a warning, named on the page as well."""
    built = datetime.fromisoformat(doc["built_at"].replace("Z", "+00:00"))
    if built > now + timedelta(minutes=5) or not doc["markets"]:
        raise ValueError("Empty or future edition")
    gaps = [f"{name} {state}" for name, state in doc["sources"].items() if state != "ok"]
    behind = now - built > timedelta(hours=14)
    return dict(tab=TAB["nextdays"], branch="nextdays", status="fail" if behind else ("warn" if gaps else "ok"),
                as_of=built.astimezone(SGT).date().isoformat(), expected=None, generated_utc=doc["built_at"],
                rows=len(doc["events"]), stale=gaps[:20], repair=WORKFLOW["nextdays"] if behind else None)


def flowcal_tab(doc, now):
    """Watch > Money due: built at 07:03 and 19:03 SGT. Behind after 14 h without an edition; a source it could not
    read, or whose earlier rows it carries, is a warning."""
    built = datetime.fromisoformat(doc["built_at"].replace("Z", "+00:00"))
    if built > now + timedelta(minutes=5) or not doc["rows"]:
        raise ValueError("Empty or future edition")
    gaps = [f"{key} {source['state']}" for key, source in doc["sources"].items() if source["state"] != "ok"]
    behind = now - built > timedelta(hours=14)
    return dict(tab=TAB["flowcal"], branch="flowcal", status="fail" if behind else ("warn" if gaps else "ok"),
                as_of=built.astimezone(SGT).date().isoformat(), expected=None, generated_utc=doc["built_at"],
                rows=len(doc["rows"]), stale=gaps[:20], repair=WORKFLOW["flowcal"] if behind else None)


def publish_waiting_seasonality(tabs):
    """Ask for the Seasonality publisher when History has finished a newer session than the public edition.

    A History run dispatched with GITHUB_TOKEN starts no workflow_run, and the publisher's own half-hourly schedule
    lands only a few times a day (22 Dec 2026: built 07:25 SGT, still unpublished at 09:34). The publisher copies a
    finished artifact, or exits in seconds when there is none newer, so nothing is asked while History is behind.
    """
    tab = {t["branch"]: t for t in tabs}
    season, hist = tab.get("seasonality"), tab.get("history")
    if (season and hist and season.get("as_of") and hist.get("as_of") and not hist.get("error")
            and season["as_of"] < hist["as_of"]):
        season["repair"] = WORKFLOW["seasonality"]


def series_build(doc, now):
    if not doc.get("series") or not any(p.get("as_of") or p.get("error") for p in doc["series"]):
        raise ValueError("No dated series or failure reports")
    built = datetime.fromisoformat(doc["built_at"])
    if built > now + timedelta(minutes=5):
        raise ValueError("Future publication")
    return built


def moves_grid_due(now):
    """Only monitor completed trading bars, after a 100 minute publication allowance."""
    ny = now.astimezone(ZoneInfo("America/New_York"))
    session = ny.date() + timedelta(days=int(ny.hour >= 17))
    if prior_close(session + timedelta(days=1), "FX", "daily") != session:
        return None
    cutoff = ny - timedelta(minutes=100)
    end = cutoff.replace(minute=0, second=0, microsecond=0) - timedelta(hours=(cutoff.hour - 1) % 4)
    while True:
        day = (end + timedelta(hours=6)).date()
        if prior_close(day + timedelta(days=1), "FX", "daily") == day:
            return end.astimezone(UTC)
        end -= timedelta(hours=4)


def publication_tab(branch, doc, now):
    """Monitor these public editions. The hourly 4H edition is re-run here; Seasonality once History is known."""
    now = now.astimezone(UTC)
    if branch in ("seasonality", "moves"):
        # Both derived files follow History. Match the site's 20:00 NY grace. When its own step fails, Attention >
        # Moves keeps the last good file, so only the date tells.
        ny = now.astimezone(ZoneInfo("America/New_York"))
        due = prior_close(ny.date() + timedelta(days=int(ny.hour >= 20)), "FX", "daily")
        built = datetime.fromisoformat(doc["built_at" if branch == "moves" else "generated"])
        observed = iso(doc["asof"])
        rows = len(doc["rows" if branch == "moves" else "series"])
        if observed > prior_close(ny.date() + timedelta(days=int(ny.hour >= 17)), "FX", "daily"):
            raise ValueError("Future close")
    elif branch == "moves-h4":
        observed = datetime.fromisoformat(doc["bar_end"])
        due = moves_grid_due(now) or observed
        built = datetime.fromisoformat(doc["built_at"])
        rows = len(doc["rows"])
        if observed > now or observed > built:
            raise ValueError("Future bar")
    elif branch == "analogs":
        # Weekly analogs, Sunday 02:37 UTC. Allow the workflow its 75-minute run window.
        cutoff = now - timedelta(minutes=75)
        due = (cutoff - timedelta(days=(cutoff.weekday() + 1) % 7)).replace(
            hour=2, minute=37, second=0, microsecond=0)
        if due > cutoff:
            due -= timedelta(days=7)
        observed = built = datetime.fromisoformat(doc["cutoff"])
        rows = sum(bool(x.get("rev")) for x in doc["universe"])
    else:
        # Same expiry rule as both H4 consumers, including the Saturday collection gap.
        weekend = now.weekday() == 5 or (now.weekday() == 6 and now.hour < 23)
        due = now - timedelta(hours=30 if weekend else 3)
        observed = built = datetime.fromisoformat(doc["generated_utc"])
        if built > now:
            raise ValueError("Future 4H publication")
        rows = len(doc["assets"])
    if not rows or built > now + timedelta(minutes=5):
        raise ValueError("Empty or future publication")
    repair = WORKFLOW[branch] if branch == "moves-h4" and observed < due else None
    if branch == "technicals-h4" and (observed < due or (not weekend and now - built > H4_REFRESH)):
        repair = WORKFLOW[branch]
    return dict(tab=TAB[branch], branch=branch, status="fail" if observed < due else "ok",
                as_of=observed.isoformat(), expected=due.isoformat(), generated_utc=built.isoformat(),
                rows=rows, repair=repair)


# Onshore pairs whose Yahoo quotes can stop before noon New York (24 Dec 2026: last USDINR quote 11:00). A re-run cannot
# create the missing quote, so one session behind is listed as a stale line and does not date the whole tab.
THIN_FX = {"USDINR", "USDIDR", "USDBRL"}


def trend_tab(doc, expected):
    """Recomputed per asset at check time: the saved stale flags were set when the file was published."""
    rows = [r for r in doc["rows"] if r.get("last_date")]
    fx = [iso(r["last_date"]) for r in rows if r.get("cls") == "fx"]
    if rows and not fx:
        raise ValueError("No dated FX labels")
    before = prior_close(expected, "FX", "daily")
    fx = [iso(r["last_date"]) for r in rows if r.get("cls") == "fx"
          and not (r["asset"] in THIN_FX and before <= iso(r["last_date"]) < expected)] or fx
    as_of = min(fx) if fx else None
    behind = as_of is None or as_of < expected
    stale = [f'{r["asset"]} {r["last_date"]}' for r in rows if iso(r["last_date"]) < expected]
    return dict(tab="Trend", branch="trend", status="fail" if behind else ("warn" if stale or doc.get("errors") else "ok"),
                as_of=as_of.isoformat() if as_of else None, expected=expected.isoformat(),
                generated_utc=doc.get("generated_utc"), rows=doc.get("n_rows"), stale=stale[:20],
                errors=sorted(doc.get("errors") or {})[:20], repair="trendlabels.yml" if behind else None,
                note="FX labels dated by the oldest FX pair (a thin onshore pair one session behind is only listed); Asia closes and yields can lag a session")


def flows_enabled():
    # Set by the watchdog only when both the collector and publication guard are on main.
    return os.environ.get("CHECK_FLOWS", "").lower() == "true"


def flow_run_due(now):
    """Latest collection deadline, with the desk's 68 min grace after 06:07 SGT."""
    cutoff = now.astimezone(UTC) - timedelta(minutes=68)
    return max(t for day in (cutoff, cutoff - timedelta(days=1))
               for h, m in ((12, 37), (22, 7))
               if (t := day.replace(hour=h, minute=m, second=0, microsecond=0)) <= cutoff)


def flows_tab(doc, now):
    """Separate a missed collection from an on-time run waiting on publishers."""
    due = flow_run_due(now)
    generated = datetime.fromisoformat(doc["generated_utc"])
    if generated.tzinfo is None:
        raise ValueError("Missing collection timezone")
    generated = generated.astimezone(UTC)
    asof, week = date.fromisoformat(doc["as_of"]), date.fromisoformat(doc["week_end"])
    if doc["version"] != 1 or generated > now or max(asof, week) > generated.date() or week.weekday() != 4:
        raise ValueError("Invalid flows receipt")
    covered, stale = 0, []
    for origin in ("Japan", "Europe", "Korea", "Taiwan", "Canada", "Australia", "Other"):
        row = doc["origins"].get(origin)
        if row is None or (row["status"] == "unavailable" and not row["as_of"] and not row.get("due")):
            continue
        observed, expected = iso(row["as_of"]), iso(row["due"])
        if observed and observed > generated.date():
            raise ValueError("Future origin")
        covered += 1
        if (row["status"] != "ok" or not observed or (expected and observed < expected)
                or (row.get("next_due_utc") and datetime.fromisoformat(row["next_due_utc"]) <= now)):
            stale.append(origin)
    missed = generated < due
    status = "fail" if missed or covered == len(stale) else ("warn" if stale else "ok")
    out = dict(tab=TAB["flows"], branch="flows", status=status, as_of=asof.isoformat(),
               expected=due.isoformat(timespec="minutes"), generated_utc=generated.isoformat(timespec="seconds"),
               rows=covered, stale=stale, repair=WORKFLOW["flows"] if missed else None,
               # The marker starts Technicals and flows together. Give its FX history
               # one catch-up after 08:00 SGT within the existing dispatch cap.
               refresh=WORKFLOW["flows"] if stale and not missed else None)
    if missed:
        out["error"] = "Missed flows collection"
    elif status == "fail":
        out["error"] = "No current origin"
    return out


def runs(workflow, token):
    suffix = "&branch=main" if workflow in (WORKFLOW["history"], WORKFLOW["flows"]) else ""
    return get(f"{API}/actions/workflows/{workflow}/runs?per_page=10{suffix}", token)["workflow_runs"]


def replaced(run, rows):
    """Cancelled while it waited, because a newer run of the same job on the same branch took its place in the queue."""
    if run["conclusion"] != "cancelled" or not run.get("updated_at"):
        return False
    when = lambda value: datetime.fromisoformat(value.replace("Z", "+00:00"))
    return any(n is not run and n["head_branch"] == run["head_branch"] and n["created_at"] > run["created_at"]
               and abs((when(run["updated_at"]) - when(n["created_at"])).total_seconds()) <= 60 for n in rows)


def _history_issues(steps, total, stale, failed):
    """Optional second marker. Ignore malformed details without losing the base receipt."""
    prefix = "History issues="
    markers = [step["name"][len(prefix):] for step in steps
               if step["conclusion"] == "success" and step["name"].startswith(prefix)]
    if len(markers) != 1 or not re.fullmatch(r"0|[1-9][0-9]{0,5}(?: [a-z_]{1,24}=[1-9][0-9]{0,5}){1,3}", markers[0]):
        return {}
    count, *pairs = markers[0].split()
    affected = int(count)
    if not max(stale, failed) <= affected <= min(total, stale + failed):
        return {}
    allowed = set(PUBLISHERS.values()) | {"other"}
    sources = {}
    for pair in pairs:
        source, number = pair.split("=")
        if source not in allowed or source in sources:
            return {}
        sources[source] = int(number)
    shown = sum(sources.values())
    if shown > affected or (len(sources) < 3 and shown != affected):
        return {}
    return dict(affected=affected, top_sources=sources)


def history_tab(token, expected, now, meta=None, *, witness=None):
    """Read only the date and counts from the last successful main run.

    A failed or missed run is red even when yesterday's stale count was zero.
    Delayed sources are amber and do not exhaust the dispatch allowance.
    """
    workflow = WORKFLOW["history"]
    rows = runs(workflow, token)
    completed = [r for r in rows
                 if r["head_branch"] == "main" and r["status"] == "completed"
                 and r["event"] in ("push", "workflow_dispatch") and r["conclusion"] != "skipped" and not replaced(r, rows)]
    success = next((r for r in completed if r["conclusion"] == "success"), None)
    tab = dict(tab=TAB["history"], branch="history", status="fail", as_of=None, expected=expected.isoformat(),
               rows=None, stale=None, failed=None, repair=workflow)
    if not success:
        return dict(tab, error="No successful History run in recent main runs")

    # No arbitrary run names, URLs or log text flow into the public health file.
    doc = get(f"{API}/actions/runs/{int(success['id'])}/jobs?filter=latest", token)
    pattern = r"History (\d{4}-\d{2}-\d{2}) total=([1-9]\d*) stale=(\d+) failed=(\d+)"
    counts = [(m.groups(), j, s) for j in doc["jobs"] if j["conclusion"] == "success"
              for s in j["steps"] if s["conclusion"] == "success" and (m := re.fullmatch(pattern, s["name"]))]
    if len(counts) != 1:
        return dict(tab, error="History receipt missing or ambiguous", repair=None)
    (as_of, total, stale, failed), job, step = counts[0]
    total, stale, failed = int(total), int(stale), int(failed)
    if max(stale, failed) > total or iso(as_of) > now.astimezone(ZoneInfo("America/New_York")).date():
        return dict(tab, error="History receipt inconsistent", repair=None)
    tab.update(as_of=as_of, rows=total, stale=stale, failed=failed,
               **_history_issues(job["steps"], total, stale, failed))
    coverage.accept(tab, success, job, step, meta, now)
    if completed[0]["conclusion"] != "success":
        return dict(tab, error="Last History run failed")
    if failed == total:
        return dict(tab, error="Every History series failed")
    if witness is not None:
        witness.update(success)  # Private receipt lookup only. Never serialize the run object.
    if iso(as_of) < expected:
        return tab
    return dict(tab, status="warn" if stale or failed else "ok", repair=None)


def repair(tabs, now, token, previous):
    today = now.astimezone(SGT).date().isoformat()
    log = [x for x in (previous or {}).get("repairs", []) if x.get("sgt_date") == today]
    wanted = {t["repair"] for t in tabs if t.get("repair")}
    hyb = next((t for t in tabs if t["branch"] == "hybrid"), None)
    vol = next((t for t in tabs if t["branch"] == "vol"), None)
    # A dispatched Hybrid run does not start Vol (events made with GITHUB_TOKEN start no workflow_run), so Vol is
    # re-run whenever it is older than Hybrid. Only up to the session due: on 2 Jan 2027 Hybrid's
    # gold and silver carried 1 January, a day without an FX session, and Vol was re-run to its daily cap for nothing.
    if (hyb and vol and hyb.get("as_of") and vol.get("as_of")
            and vol["as_of"] < min(hyb["as_of"], hyb.get("expected") or hyb["as_of"])):
        wanted.add("vol.yml")
        vol["repair"] = "vol.yml"
    sgt = now.astimezone(SGT)
    refresh = set()
    if (sgt.hour, sgt.minute) >= REFRESH_SGT:
        refresh = {t["refresh"] for t in tabs if t.get("refresh")} - wanted
        refresh -= {x["workflow"] for x in log if x.get("why") == "refresh" and x.get("result") == "dispatched"}
    done = []
    for wf in sorted(wanted | refresh):
        entry = dict(sgt_date=today, utc=now.isoformat(timespec="seconds"), workflow=wf)
        if wf in refresh:
            entry["why"] = "refresh"
        if sum(x["workflow"] == wf and x.get("result") == "dispatched" for x in log) >= DISPATCH_CAP.get(wf, MAX_DISPATCH):
            entry["result"] = "cap reached"
        else:
            try:
                recent = runs(wf, token)
                busy = [r for r in recent if r["status"] != "completed"
                        or now - datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")) < timedelta(minutes=45)]
                if busy:
                    entry["result"] = f'skipped: run {busy[0]["status"]} since {busy[0]["created_at"]}'
                elif wf == "vol.yml" and (any(x["workflow"] == "hybrid.yml" and x.get("result") == "dispatched"
                                              for x in done)
                                          or any(r["status"] != "completed" for r in runs("hybrid.yml", token))):
                    entry["result"] = "skipped: Hybrid still running"
                else:
                    payload = {"ref": "main"}
                    if wf == WORKFLOW["history"]:
                        payload["inputs"] = {"mode": "append"}
                    status = post(f"{API}/actions/workflows/{wf}/dispatches", token, payload)
                    entry["result"] = "dispatched" if status in (200, 204) else "dispatch refused"
            except Exception as e:  # noqa: BLE001  the health file must still be written
                entry["result"] = f"error: {type(e).__name__}: {str(e)[:120]}"
        done.append(entry)
    return log + done


def failing_runs(token):
    """Data jobs whose latest completed run on main failed."""
    out = []
    for branch, wf in WORKFLOW.items():
        if branch == "flows" and not flows_enabled():
            continue
        try:
            rows = runs(wf, token)
            last = next((r for r in rows if r["status"] == "completed" and r["head_branch"] == "main"
                         and r["conclusion"] != "skipped" and not replaced(r, rows)), None)
        except Exception as e:  # noqa: BLE001
            out.append(f"{wf}: run list unavailable ({type(e).__name__})")
            continue
        if last and last["conclusion"] != "success":
            out.append(f'{wf}: last run {last["conclusion"]} at {last["created_at"]} {last["html_url"]}')
    return out


def check(now, token=None, previous=None, do_repair=False, work=None):
    import tempfile
    expected = expected_session(now)
    day = now.astimezone(SGT).date()
    tabs, snapshots, history_run = [], {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(work or tmp)
        for branch in ("technicals", "hybrid", "vol", "drivers", "countries"):
            try:
                report = remote(branch, root, day)
                if branch == "countries":
                    doc = json.loads((root / "countries" / "countries.json").read_text())
                    tabs.append(countries_tab(doc, report, now, expected))
                else:
                    tabs.append(market_tab(branch, report, expected))
                    try:
                        snapshots[branch] = close_consensus.snapshot(root, branch)
                    except Exception:
                        pass  # Invalid evidence never changes a job's dispatch state.
            except Exception as e:  # noqa: BLE001
                tabs.append(dict(tab=TAB[branch], branch=branch, status="fail", as_of=None, expected=expected.isoformat(),
                                 error=f"Check unavailable ({type(e).__name__})", repair=None))
    for branch, name, fn in (("cftc", "cftc.json", lambda d: cftc_tab(d, now)),
                             ("trend", "labels.json", lambda d: trend_tab(d, expected)),
                             ("alt", "alt.json", lambda d: alt_tab(d, now)),
                             ("asiaflows", "asiaflows.json", lambda d: asiaflows_tab(d, now)),
                             ("nextdays", "nextdays.json", lambda d: nextdays_tab(d, now)),
                             ("flowcal", "flowcal.json", lambda d: flowcal_tab(d, now))):
        try:
            doc = published(f"{RAW}/{branch}-data/{name}")
            if branch == "cftc" and not any(r.get("d") == doc["meta"]["report_date"] for r in doc["rows"]):
                raise ValueError("No rows for the published report")
            tabs.append(fn(doc))
        except Exception as e:  # noqa: BLE001
            tabs.append(dict(tab=TAB[branch], branch=branch, status="fail", as_of=None, expected=None,
                             error=f"Check unavailable ({type(e).__name__})", repair=None))
    meta = None
    for branch, path in (("seasonality", "seasonality-data/meta.json"), ("moves", "seasonality-data/moves.json"),
                         ("analogs", "analogs-data/index.json"), ("technicals-h4", "technicals-h4-data/h4.json"),
                         ("moves-h4", "technicals-h4-data/moves_h4.json")):
        if branch == "moves-h4" and moves_grid_due(now) is None:
            continue
        try:
            doc = published(f"{RAW}/{path}")
            tabs.append(publication_tab(branch, doc, now))
            if branch == "seasonality":
                meta = doc
        except Exception:
            tabs.append(dict(tab=TAB[branch], branch=branch, status="fail", as_of=None, expected=None,
                             error="Publication missing or invalid", repair=None))
    if flows_enabled():
        try:
            tabs.append(flows_tab(published(f"{RAW}/flows-data/flows.json"), now))
        except Exception:  # Never echo raw values, parse errors or publisher text into health-data.
            tabs.append(dict(tab=TAB["flows"], branch="flows", status="fail", as_of=None,
                             expected=flow_run_due(now).isoformat(timespec="minutes"),
                             error="Flows receipt missing or invalid", repair=WORKFLOW["flows"]))
    try:
        tabs.append(history_tab(token, expected, now, meta, witness=history_run))
    except Exception as e:  # noqa: BLE001  keep checking other jobs even during a GitHub API outage
        tabs.append(dict(tab=TAB["history"], branch="history", status="fail", as_of=None, expected=expected.isoformat(),
                         stale=None, failed=None, rows=None, repair=None,
                         error=f"History receipt unavailable ({type(e).__name__})"))
    coverage.remember(tabs[-1], previous, now)
    publish_waiting_seasonality(tabs)
    repairs = repair(tabs, now, token, previous) if do_repair and token else (previous or {}).get("repairs", [])
    jobs = failing_runs(token) if token else []
    try:
        ny17 = close_consensus.check(now, expected, snapshots, history_run, previous, API, token, get)
    except Exception:
        ny17 = {"status": "unavailable"}  # No provider messages or signed URLs in public data.
    worst = "fail" if any(t["status"] == "fail" for t in tabs) or jobs else (
        "warn" if ny17["status"] == "warn" or any(t["status"] == "warn" for t in tabs) else "ok")
    # Every warning gets the Singapore date it was first seen, so the morning email can name only what is new.
    # A fetch that fails one run and works the next must not read as new every morning, so an issue is
    # remembered for 3 days after it was last seen.
    today = day.isoformat()
    seen = {k: v for k, v in (previous or {}).get("seen", {}).items()
            if isinstance(v, dict) and v.get("last", "") >= (day - timedelta(days=3)).isoformat()}
    alerts = [f"NY17: {row['id']} {row['status']}" for row in ny17.get("pairs", ())
              if row["status"] in {"wide", "dates", "stale"}]
    for k in issue_ids(tabs) + alerts:
        seen[k] = dict(first=seen.get(k, {}).get("first", today), last=today)
    return dict(schema=1, checked_utc=now.isoformat(timespec="seconds"),
                checked_sgt=now.astimezone(SGT).strftime("%Y-%m-%d %H:%M"), expected_session=expected.isoformat(),
                status=worst, tabs=tabs, ny17=ny17, failing_jobs=jobs, repairs=repairs, seen=seen,
                monitored=[name for branch, name in TAB.items() if branch != "flows" or flows_enabled()],
                new_today=sorted(k for k, v in seen.items() if v["first"] == today and v["last"] == today))


def line_id(x):
    """Line name before its date: 'Euro area/vacancy_rate last 2025-12-31, ...' -> 'Euro area/vacancy_rate'
    (country names can hold spaces; splitting on the first space turned them into 'Euro', 'New', 'South')."""
    m = re.match(r"(.+?) (?:last )?\d{4}-\d{2}-\d{2}", x)
    return m[1] if m else x.split(" ")[0]


def issue_ids(tabs):
    out = []
    for t in tabs:
        name = t["tab"]
        if t["status"] == "fail":
            out.append(f"{name}: behind (as of {t.get('as_of')}, expected {t.get('expected')}){' ' + t['error'] if t.get('error') else ''}")
        if t.get("branch") == "history" and t["status"] == "warn":
            out.append("History: stale or unavailable series")
        for x in t.get("stale_unexplained", []) + t.get("market_stale_unexplained", []):
            out.append(f"{name}: stale {line_id(x)}")
        for c, lines in (t.get("fetch_failed_by_country") or {}).items():
            out += [f"{name}: {c}/{x.split(':')[0]} fetch failing" for x in lines]
        out += [f"{name}: {line_id(x)} print overdue" for x in t.get("overdue", [])]
        if isinstance(t.get("stale"), list):
            out += [f"{name}: {line_id(x)} behind" for x in t["stale"]]
    return sorted(set(out))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--previous", type=Path)
    cli.add_argument("--follow", action="store_true", help="continue from the published health-data report")
    cli.add_argument("--repair", action="store_true")
    cli.add_argument("--as-of", type=datetime.fromisoformat)
    a = cli.parse_args()
    now = a.as_of or datetime.now(UTC)
    prev = last_report() if a.follow else (
        json.loads(a.previous.read_text()) if a.previous and a.previous.exists() else None)
    result = check(now, os.environ.get("GH_TOKEN"), prev, a.repair)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(result, indent=1) + "\n")
    print(result["checked_sgt"], "SGT expected session", result["expected_session"], "overall", result["status"])
    for t in result["tabs"]:
        print(f'  {t["tab"]:<11} {t["status"]:<5} as of {t.get("as_of")}  {t.get("error", "")}')
    for x in result["repairs"]:
        print("  repair", x["workflow"], x["result"])
    for j in result["failing_jobs"]:
        print("  job", j)


if __name__ == "__main__":
    main()
