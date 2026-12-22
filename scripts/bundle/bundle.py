"""MORNING INPUT BUNDLE: the same factual inputs in front of all five Macro Takeaways (owner, 15 Dec 2026).

The five Takeaways (Fable, Opus, Gemini Carbon, Gemini Neon, Pipeline Neon) differ only in judgment; their facts
should be the same. Gemini cannot read this repo's data branches or the project files, and the Claude books do not
read some Gemini files. This script writes ONE Drive file, input_bundle_latest, built by the feeder thread at about
06:45 SGT after the market pack:

  0 HOW TO USE
  1 READ LIST: every input of the desk, its one writer, where it lives (Drive title or folder), when it lands and its
    as-of date where this script can see it. Every Takeaways reads every row it does not already read.
  2 DASHBOARD TABS (Gemini cannot reach them): Trend (TL1 label, momentum, turn flags), Technicals signals that
    turned today (marker new), Vol, Hybrid and correlation shifts, Laggards, plus the desk pack (Countries, Vol,
    Astra reference), each with its as-of date.
  3 CLAUDE SCANS INLINE (small daily outputs kept in project files): study leads, papers radar, extremes scanner, angle sweep,
    prediction-market odds, GDELT attention, the latest deep dive, verified Codex research findings.

Data only: this file never tells a reader what to trade. Usage:
  python3 -I scripts/bundle/bundle.py --out DIR [--root /mnt/project-files]
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import glob
import importlib.util
import io
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/"
UA = {"User-Agent": "Mozilla/5.0"}
SGT = dt.timezone(dt.timedelta(hours=8))
DRIVE = "Daily Digest Handoff (1LLeuELL8CLpWmtcywt2DiCpJVopNgyqm)"
GFEED = "Gemini feeds folder (102hrT7IaDxVZMwDaEbzHK37qP49TydWa)"
GAID = "Gemini trade aids folder (1mJfyA8RCWI_kw-2Dy7Pj9Z9OiZLLn_RF)"
GSTATE = "Gemini Macro Desk folder (1tFW4Xiob4FaifiVSEWRqz-NcfoSe3_rq)"
GRES = "Gemini research desk folder (1Szoy9ZOd4RurY0Wwp-ZGfps8ACeUFwgw)"

# (input, writer, lands SGT, where, local file under root for an as-of date or None)
READ_LIST = [
    ("Slack digest", "Claude task", "04:03", f"Drive slack_digest_latest in {DRIVE}", None),
    ("Podcast and YouTube transcripts index", "Claude feeder", "04:20", f"Drive transcripts_index_latest in {DRIVE}", None),
    ("Papers radar (central banks, BIS, IMF, NBER, CEPR)", "Claude task", "05:40 Mon-Fri",
     f"Drive papers_scan_latest in {DRIVE}; inline in section 3", "papers_radar/scans/papers_scan_*.txt"),
    ("GDELT media attention", "Claude feeder", "05:45", f"Drive gdelt_attention_latest in {DRIVE}; inline in section 3",
     "gdelt/attention_latest.md"),
    ("Exa sweep (official and research releases)", "Claude task", "05:51", f"Drive exa_sweep_latest in {DRIVE}", None),
    ("Bloomberg headlines", "Claude task", "05:56", f"Drive bloomberg_headlines_latest in {DRIVE}", None),
    ("Inbox sweep (every email's macro content)", "Claude task", "06:02", f"Drive inbox_sweep_latest in {DRIVE}", None),
    ("Closes snapshot (the desk's one set of closes)", "Claude feeder", "06:04", f"Drive closes_latest in {DRIVE}",
     "closes/closes_latest.txt"),
    ("Extremes scanner", "Claude feeder", "06:10", f"Drive extremes_latest in {DRIVE}; inline in section 3",
     "scanner/extremes_latest.md"),
    ("Asia sweep (about 50 regional feeds)", "Claude task", "06:13", f"Drive asia_sweep_latest in {DRIVE}",
     "asia_sweep/sweeps/asia_sweep_*.txt"),
    ("Angle sweep (owner's fixed macro angles on X and the web + biggest moves no Takeaways named; leads for R94)",
     "Claude task", "06:11", f"Drive angle_sweep_latest in {DRIVE}; inline in section 3",
     "angle_sweep/sweeps/angle_sweep_*.txt"),
    ("Prediction-market odds (Polymarket, Kalshi)", "Claude feeder", "06:20", f"Drive predmkt_latest in {DRIVE}; inline in section 3",
     "predmkt/predmkt_latest.md"),
    ("Factor watch (Peter Brandt's Factor positions and setups vs the desk's Trend, Technicals, analogs, CFTC; R105)",
     "Claude task", "06:24", f"Drive factor_watch_latest in {DRIVE}; inline in section 3",
     "factor_watch/runs/factor_watch_*.txt"),
    ("Study leads (desk studies, scanner, seasonals, CFTC, analogs)", "Claude task", "06:31",
     f"Drive study_leads_latest in {DRIVE}; inline in section 3", "study_leads/leads/study_leads_*.txt"),
    ("Desk attention top 20 of 50 (unusual vs own history)", "GitHub attention.yml", "before 06:40",
     "attention-data/desk_attention.txt, inline in section 2g B", None),
    ("Potential trades (extreme + catalyst)", "GitHub attention.yml", "before 06:40",
     "attention-data/potential_trades.txt, inline in section 2g B2", None),
    ("Market pack (price action A-L incl. futures, DTCC vol, dollar drivers, Asia rates, laggards, facts block)",
     "Claude feeder", "06:38", f"Drive market_pack_latest in {DRIVE}", "marketpack/market_pack_latest.md"),
    ("Fundamentals pack", "Claude task", "Sun 18:41", "market pack section G", "fundpack/fund_pack_latest.md"),
    ("Macro sleeve (durable book)", "Claude task", "Sun 19:31", f"Drive macro_sleeve_current in {DRIVE}", None),
    ("Deep dive (one argued setup on the week's biggest event)", "Claude task", "Mon and Thu 16:37",
     f"Drive deep_dive_<date> in {DRIVE}; latest inline in section 3", "deep_dives/*/deep_dive_*.md"),
    ("Codex C04 analogs (perception only: vol-adjusted path matches, no out-of-sample test; read in full)", "Codex C04, weekly", "weekly",
     "Drive Doc analogs_latest (id 1M6IpOBCJZ4YJg3z8aShM46HvsARZb97kqdSrHlE6EUI); synthesis inline in section 3",
     "analogs_c04/phase*/synthesis.md"),
    ("Sell-side 2027 consensus (reference)", "Claude, 11 Dec", "static", f"Drive sell_side_2027_consensus in {DRIVE}", None),
    ("Dashboard tabs: Trend, Technicals, Vol, Hybrid, correlation shifts, Laggards, Countries", "GitHub jobs",
     "05:10-06:45", "section 2 of this file (public data branches)", None),
    ("Gemini maker feeds FLOWS, DATA, CROWD, CBWATCH, WEEK", "Gemini tasks", "by ~05:30",
     f"Docs gfeed_flows_current, gfeed_data_current, gfeed_crowd_current, gfeed_cbwatch_current, gfeed_week_current in {GFEED}; checker gfeed_check_latest", None),
    ("Gemini AI insights and theme log", "Gemini task", "by ~05:45", f"Doc ai_insights_latest in {GFEED}", None),
    ("Equity event analogs (own counts of past setups, eight indices, split by Fed hiking) + SPX path matches",
     "GitHub job event_analogs.yml", "06:10", "branch event-analogs-data; inline in section 3o", None),
    ("Gemini trade aids: ANALOGS, SCENARIOS, REDTEAM", "Gemini tasks", "04:00-05:00",
     f"Docs gaid_analogs_current, gaid_scenarios_current, gaid_redteam_current in {GAID}", None),
    ("Gemini intraday sweeps (what was new yesterday 07:00-15:00, 15:00-17:00 and 17:00-23:00 SGT; information only)",
     "Gemini tasks", "15:00 weekdays, 17:00, 23:00 the day before",
     f"Docs gaid_intraday_asia_current, gaid_intraday_london_current, gaid_intraday_current in {GAID}", None),
    ("Gemini research desk (TRIAL to 24 Dec): top-down and bottom-up topic of the day", "Gemini tasks 'GRES ...'",
     "02:00 and 03:00 start", f"newest Docs gres_topdown_<yyyymmdd> and gres_bottomup_<yyyymmdd> in {GRES}; optional reading, research leads only, never a signal", None),
    ("Gemini macro scout (FX and macro research scan)", "Gemini task", "overnight",
     f"Doc macro_scout_scratchpad_current in {GSTATE}", None),
    ("Gemini book and tape state (brief state, tactical and structural books)", "Gemini task 'Mark macro book and tape'",
     "06:10", f"Docs in {GSTATE}", None),
    ("Gemini USD pulses (morning, NY session)", "Gemini tasks", "morning / NY open", "email, subject names the pulse", None),
    ("Pipeline Neon live correlations", "Pipeline Neon (GitHub repo macro-pipeline-digest)", "~06:45",
     f"corr_inputs_latest.json in {DRIVE}", None),
    ("DESK INPUT emails (Gemini wire, CB docs, event preview, ChatGPT red team and flows, Grok)", "Gemini, ChatGPT, Grok",
     "06:15-08:10", "email, subject starts 'DESK INPUT'", None),
    ("Peer Takeaways editions", "Fable, Opus, Carbon, Neon, Pipeline Neon", "06:45-08:30",
     "email; read as second opinions, never as facts", None),
]


def sgt_now():
    return dt.datetime.now(dt.timezone.utc).astimezone(SGT)


def newest(root, pattern):
    files = glob.glob(os.path.join(root, pattern))
    return max(files, key=os.path.getmtime) if files else None


def mtime_sgt(path):
    return dt.datetime.fromtimestamp(os.path.getmtime(path), SGT)


def get(path, timeout=60):
    with urllib.request.urlopen(urllib.request.Request(RAW + path, headers=UA), timeout=timeout) as r:
        return json.loads(r.read())


def get_text(path, timeout=60):
    with urllib.request.urlopen(urllib.request.Request(RAW + path, headers=UA), timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


XMAS_OPEN = {"NKY", "N225", "JGB10Y", "JP10Y", "CSI300", "FTXIN9", "SET"}  # Tokyo, mainland China, Bangkok


def open_day(d, asset=None):
    """A weekday on which markets trade: never 1 January, and on 25 December only the assets of XMAS_OPEN (as deskpack)."""
    return d.weekday() < 5 and (d.month, d.day) != (1, 1) and ((d.month, d.day) != (12, 25) or asset in XMAS_OPEN)


def expected_day(today, asset=None):
    """The previous open weekday: a dashboard file is current when its as-of date is that day or later."""
    d = today - dt.timedelta(days=1)
    while not open_day(d, asset):
        d -= dt.timedelta(days=1)
    return d


def fresh(asof, today, asset=None):
    try:
        d = dt.date.fromisoformat(str(asof)[:10])
    except Exception:  # noqa: BLE001
        return "STALE (no as-of date)"
    exp = expected_day(today, asset)
    if d >= exp:
        return "current"
    n, x = 0, d
    while x < exp:
        x += dt.timedelta(days=1)
        n += open_day(x, asset)
    return f"STALE by {n} weekday{'s' if n != 1 else ''}"


def dated(d, today, always=False, asset=None):
    """Show the actual row date when requested, otherwise show only stale dates."""
    if not d:
        return " [through unknown: STALE (no date)]" if always else ""
    st = fresh(d, today, asset)
    return "" if not always and st == "current" else f" [through {str(d)[:10]}: {st}]"


def f2(x, nd=2):
    try:
        return f"{float(x):+.{nd}f}"
    except Exception:  # noqa: BLE001
        return "n/a"


# ---------- section 1 ----------
def read_list(root, now):
    out = ["## 1 READ LIST (every input of the desk; read every row your run does not already read)",
           "input | writer | lands SGT | where | last written (local copy)"]
    for name, writer, lands, where, local in READ_LIST:
        seen = "-"
        if local:
            p = newest(root, local)
            if p:
                t = mtime_sgt(p)
                age = (now - t).total_seconds() / 3600
                seen = f"{t:%a %d %b %H:%M}" + (" (OLDER THAN 26 H)" if age > 26 and not any(w in lands for w in ("Sun", "Thu", "weekly")) else "")
            else:
                seen = "not found"
        out.append(" | ".join((name, writer, lands, where, seen)))
    return out


# ---------- section 2 ----------
def _sample_line(doc, today, kind, now=None):
    try:
        return _deskpack_module().sample_line(doc, today, kind, fresh, now)
    except Exception:  # A missing or older deskpack must not break sections 2c and 2e.
        return f"{kind} unavailable on {today} · check the deskpack version"


def trend(today):
    """Freshness is recomputed here against today's bundle (previous weekday rule), never taken from the job's own
    stale flags: if the Trend job stops publishing, its old file must not read as current (Codex P1, PR #494)."""
    out = []
    d = get("trend-data/labels.json")
    rows = d.get("rows") or []
    run_state = fresh(d.get("run_date"), today + dt.timedelta(days=1)) if d.get("run_date") else "STALE (no run date)"
    states = {r.get("asset"): fresh(r.get("last_date"), today, r.get("asset")) for r in rows}
    n_stale = sum(v != "current" for v in states.values())
    out.append(f"### 2a TREND (TL1 labels; Trend tab) job run {d.get('run_date')} ({'current' if run_state == 'current' else 'job ' + run_state}) · "
               f"{len(rows)} assets · {n_stale} stale at bundle time")
    out.append("asset | primary | short trend (days) | momentum | read | last bar | changes on that bar")
    for r in rows:
        st = states[r.get("asset")]
        tag = "" if st == "current" else f" {st}"
        ch = r.get("changes") or []
        chs = "; ".join(str(c.get("text") if isinstance(c, dict) and c.get("text") else c) for c in ch)[:160] or "-"
        out.append(" | ".join(str(x) for x in (r.get("asset"), r.get("primary"), f"{r.get('short')} ({r.get('short_days')})",
                                               r.get("momentum"), r.get("read"), f"{r.get('last_date')}{tag}", chs)))
    rev = d.get("reversals") or []
    if rev and run_state != "current":
        out.append(f"TURN FLAGS: not printed, the Trend job's last run ({d.get('run_date')}) is not today's: {run_state}")
    elif rev:
        out.append("TURN FLAGS (Reversals on the last bar; a row above marked STALE means its flag is not today's):")
        out += [f"- {x.get('line')}" for x in rev]
    return out


def technicals(today):
    d = get("technicals-data/index.json", timeout=120)
    cat = {c["id"]: c for c in d.get("catalog") or []}
    cols = d.get("columns") or []
    ix = {c: i for i, c in enumerate(cols)}
    new = [r for r in d.get("live") or [] if r[ix["marker"]] == "new"]
    labels = sorted({str(r[ix["label"]]) for r in new})
    out = [f"### 2b TECHNICALS: signals that turned on the last bar (marker new) as of {d.get('as_of')} ({fresh(d.get('as_of'), today)}) · "
           f"{len(new)} new of {len(d.get('live') or [])} live · back-test labels among them: {', '.join(labels) or 'none'}",
           "Owner's rule (14 Dec): read as a daily scanner of what turned; a label is the signal's own back-test on that asset.",
           "asset: signal (timeframe, direction, label when not NO EDGE); filter variants of one signal shown once"]
    by = {}
    for r in new:
        c = cat.get(r[ix["id"]], {})
        lab = "" if r[ix["label"]] == "NO EDGE" else f", {r[ix['label']]} n {r[ix['n']]}"
        base = str(c.get("name", r[ix["id"]])).split(", ")[0]  # filter variants (", against SMA 200") fold into the base signal
        by.setdefault(r[ix["asset"]], []).append(f"{base} ({c.get('timeframe', '?')}, {c.get('direction', '?')}{lab})")
    for asset in sorted(by):
        out.append(f"{asset}: " + "; ".join(sorted(set(by[asset]))))
    return out


def vol(today, now=None):
    d = get("vol-data/brief.json")
    out = [f"### 2c VOL (Vol tab) built as of {d.get('as_of')} ({fresh(d.get('as_of'), today)}); IV rows carry their own observation date"]
    if d.get("dtcc_compare"):
        out.append(_sample_line(d, today, "dtcc_compare", now))
    if d.get("fx_options"):
        try:
            out.append(_deskpack_module().fx_option_line(d, today, fresh, now))
        except Exception:  # An older project-files copy must not cost the rest of 2c.
            out.append(f"FX options · DTCC unavailable on {today}")
    for key, title in (("iv_high", "IV high vs own history"), ("iv_low", "IV low"), ("iv_rv_high", "IV/RV high"),
                       ("iv_rv_low", "IV/RV low"), ("travelling_more", "Ranges travelling MORE than usual"),
                       ("travelling_less", "Ranges travelling LESS than usual")):
        rows = d.get(key) or []
        if not rows:
            out.append(f"{title}: none")
            continue
        parts = []
        for r in rows[:10]:
            if "recent" in r:
                unit = r.get("unit") or " (unit unavailable)"
                parts.append(f"{r.get('symbol')} {r.get('tenor')}d {r.get('recent'):.1f}{unit} vs {r.get('full'):.1f}{unit} usual "
                             f"({f2(r.get('change_pct'), 0)}%){dated(r.get('end'), today, always=True, asset=r.get('symbol'))}")
            else:
                # IV rows keep their own observation date: a report-based DTCC print can be older than the build
                # (Codex P1, PR #494), so each one carries its date and freshness, not the file's as_of.
                obs = r.get("date")
                reading = r.get("reading") or r.get("symbol")
                if key.startswith("iv_rv_"):
                    # Older briefs put the two dates only in the reading.
                    match = re.search(r"\bIV (\d{4}-\d\d-\d\d), realised through (\d{4}-\d\d-\d\d)\.", reading or "")
                    iv = r.get("iv_date", match[1] if match and match[2] == obs else obs)
                    if iv != obs:
                        parts.append(f"{reading} [observed {obs or 'no date'} RV: {fresh(obs, today)}"
                                     f" | IV {iv or 'no date'}: {fresh(iv, today)}]")
                        continue
                parts.append(f"{reading} [observed {obs or 'no date'}: {fresh(obs, today) if obs else 'STALE (no date)'}]")
        out.append(f"{title}: " + "; ".join(parts))
    return out


def hybrid(today):
    d = get("hybrid-data/brief.json")
    out = [f"### 2d HYBRID (pair behaviour) as of {d.get('as_of')} ({fresh(d.get('as_of'), today)})"]
    for key, title in (("unusual_now", "Unusual now"), ("strengthening", "Relationships strengthening"),
                       ("breaking_down", "Relationships breaking down"), ("implied_gaps", "Implied gaps")):
        rows = d.get(key) or []
        out.append(f"{title}: " + ("none" if not rows else ""))
        for r in rows[:10]:
            end = r.get('realised_end') if key == 'implied_gaps' else r.get('end')
            out.append(f"- {r.get('reading') or r}{dated(end, today, always=True)}")
    # Attention scanner (15 Dec 2026): balanced top 10, 1Y vs full, all tenors; "legs" = both legs trended,
    # "correl" = the co-movement itself changed.
    att = d.get("attention") or []
    if att:
        out.append("Attention shortlist (1Y vs full, balanced top 10):")
        for r in att[:10]:
            out.append(f"- {r.get('a')} {r.get('adir')} / {r.get('b')} {r.get('bdir')} {r.get('tenor')}d "
                       f"[{r.get('signal')}, score {r.get('score')}]: {r.get('why')}{dated(r.get('end'), today, always=True)}")
    c = get("hybrid-data/evolving/corr_shift.json")
    out.append(f"### 2e CORRELATION SHIFTS (20 sessions vs 250) as of {c.get('as_of')} ({fresh(c.get('as_of'), today)}) · "
               f"{c.get('pairs')} total tested, including related pairs · {c.get('significant')} unrelated pairs with nominal p < 0.05")
    if c.get("adjustment") and c.get("pairs"):
        out.append(_sample_line(c, today, "adjustment"))
    for blk in (c.get("email") or [])[:2]:
        out.append(blk.get("title", ""))
        out += [f"- {x}" for x in (blk.get("lines") or [])[:12]]
    return out


def laggards(today, now=None):
    d = get("drivers-data/laggards.json")
    try:
        stamp = d["built_at"]
        if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)", stamp):
            raise ValueError
        issued = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        built = issued.astimezone(SGT).date()
        if issued > (now or sgt_now()) or built > today:
            raise ValueError
        bstate = "built today" if built == today else f"STALE: built {built.isoformat()} SGT, not today"
    except Exception:  # noqa: BLE001
        bstate = "STALE (invalid or future build time)"
    out = [f"### 2f LAGGARDS (who has not followed a broad move; Drivers tab, R90) built {str(d.get('built_at'))[:16]}Z ({bstate}), "
           f"expected session {d.get('expected_session')}",
           "market | flag | horizon | direction to catch up | residual z (1w/1m/3m) | trigger (a STALE tag = the row's last print is older than the expected session)"]
    rows = list(d.get("fx") or [])
    for tenor, rr in (d.get("rates") or {}).items():
        rows += rr
    n = 0
    for r in rows:
        if not r.get("flag"):
            continue
        z = "/".join(f2((r.get("h") or {}).get(h, {}).get("z"), 1) for h in ("1w", "1m", "3m"))
        t = r.get("trigger") or {}
        out.append(" | ".join(str(x) for x in (r.get("label"), r.get("flag").upper(), r.get("horizon"), r.get("direction"), z,
                                               f"{t.get('status', '-')} ({t.get('date', '-')}){dated(r.get('obs_date'), today)}")))
        n += 1
    if not n:
        out.append("none flagged")
    peer = peer_comparison(rows, today, issued.date()) if bstate == "built today" else None
    if peer:
        out.append(peer)
    return out


def peer_comparison(rows, today, issued=None):
    """One current comparison, preferring classification changes then largest absolute residual."""
    def score(value):
        return type(value) in (int, float) and abs(value) < 100

    def refit(q):
        if (q.get("reason") or q.get("peers", 0) < 3 or
                min(q.get("weeks", 0), q.get("n", 0)) < 30 or not score(q.get("z"))):
            return "withheld", False
        changed = q.get("changed") is True
        return f2(q["z"]) + (" (class changed)" if changed else ""), changed

    candidates = []
    for r in rows:
        for h, v in (r.get("h") or {}).items():
            try:
                key, largest, day = r["key"], v["largest"], v["panel_date"]
                current, eligible = v["current"], v["eligible"]
                if (h not in ("1w", "1m", "3m") or r.get("flag") == "stale" or
                        (r.get("trigger") or {}).get("status") == "STALE" or
                        not all(re.fullmatch(r"[A-Za-z0-9 ]{1,18}", k) for k in (key, largest)) or
                        not (type(current) is type(eligible) is int and 0 < current <= eligible <= 100) or
                        day != r["obs_date"] or not re.fullmatch(r"\d{4}-\d\d-\d\d", day) or
                        dt.date.fromisoformat(day) > (issued or today) or fresh(day, today) != "current"
                        or not score(v["z"])):
                    continue
                (a, changed_a), (b, changed_b) = refit(v["without"]), refit(v["observed"])
                text = (f"Peer check {key} {h} through {day}, {current}/{eligible} peers, residual z {f2(v['z'])}, "
                        f"without {largest} {a}, observed only {b}")
                candidates.append((changed_a or changed_b, abs(v["z"]), text))
            except (KeyError, ValueError, TypeError, AttributeError):
                continue
    return max(candidates)[-1] if candidates else None


def ta_summary(today):
    """C05 E1 digest from the Trend labels job, inlined whole (~11 KB) because Gemini cannot read GitHub branches.
    Freshness is recomputed here from each asset's own bar date against today's bundle, never from the file's build
    stamp or its frozen "/lag" column (Codex P1, PR #530): a daytime build reused the next morning must read as stale."""
    txt = get_text("trend-data/ta_summary.txt").rstrip()
    lines, out_lines, stale, newest = txt.splitlines(), [], [], None
    in_assets = False
    for ln in lines:
        if ln.startswith("Asset "):
            in_assets = True
            out_lines.append(ln + " | bundle-time state")
            continue
        m = re.match(r"^(\S+) (\d{6})/\d+[~*]* ", ln) if in_assets else None
        if in_assets and re.match(r"^\S+ \. unavailable", ln):
            stale.append(ln.split()[0])
        if m:
            d = dt.date(2000 + int(m.group(2)[:2]), int(m.group(2)[2:4]), int(m.group(2)[4:]))
            newest = d if newest is None or d > newest else newest
            st = fresh(d.isoformat(), today, m.group(1))
            if st != "current":
                stale.append(m.group(1))
                ln += f" | {st}"
        out_lines.append(ln)
    head = (f"### 2h TA SUMMARY (Technicals + Trend state per asset, C05) newest bar {newest} "
            f"({fresh(newest.isoformat(), today) if newest else 'STALE (no asset rows)'}) · {len(stale)} assets stale at "
            f"bundle time{': ' + ', '.join(stale[:40]) if stale else ''}. The '/lag' column was computed when the file was "
            "built; the last column is today's state. Descriptive context only, A58/C01 found no stand-alone edge. "
            "What changed first (those dates are the bars they happened on), then one line per asset.")
    return [head, "\n".join(out_lines)]


def _ages(txt, now):
    """(hours since the 4H build, hours since the labels build) from the digest's own stamps, None if absent."""
    out = []
    for pat in (r"4H \+ TREND STATS built (\d{4}-\d\d-\d\d \d\d:\d\d) UTC", r"labels built (\d{4}-\d\d-\d\d \d\d:\d\d) UTC"):
        m = re.search(pat, txt)
        out.append((now - dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc)
                    ).total_seconds() / 3600 if m else None)
    return out


def _h4_edition(txt, now):
    a4, al = _ages(txt, now)
    if any(a is not None and a < 0 for a in (a4, al)):
        return "H4 edition withheld", f"STALE: build after cutoff {now.astimezone(dt.timezone.utc):%Y-%m-%d %H:%M:%S} UTC"
    s4 = "4H: no build stamp (STALE)" if a4 is None else f"4H built {a4:.1f} h ago ({'CURRENT' if a4 <= 3 else 'STALE: 4H rows are old'})"
    sl = ("trend stats: no labels stamp (STALE)" if al is None else
          f"trend stats from labels built {al:.1f} h ago ({'CURRENT' if al <= 26 else 'STALE: labels snapshot is old'})")
    return txt, s4 + "; " + sl


def _h4_state(txt, now):
    return _h4_edition(txt, now)[1]


def h4_digest(today=None, now=None):
    """4H frame + Trend statistics digest (15 Dec 2026, same-facts rule), inlined whole (~9 KB). Ages come from its
    own stamps at bundle time, the 4H build and the daily labels build judged apart (Codex P1, PR #550); block B rows
    also say when their own daily bar is sessions behind."""
    txt = get_text("technicals-h4-data/h4_digest.txt").rstrip()
    txt, state = _h4_edition(txt, now or dt.datetime.now(dt.timezone.utc))
    head = (f"### 2i 4-HOUR FRAME + TREND STATISTICS (Technicals 4H job; Trend statistics from the Trend labels job) "
            f"{state}. Block B lines carry each asset's own daily bar date. Descriptive context, not tested as a signal.")
    return [head, txt]


def _deskpack_module():
    path = os.path.join(HERE, "..", "deskpack", "deskpack.py")
    spec = importlib.util.spec_from_file_location("deskpack", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def deskpack(now=None):
    mod = _deskpack_module()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main() if now is None else mod.main(now)
    lines, skip = [], False
    for ln in buf.getvalue().splitlines():
        if ln.startswith(("C CFTC · ", "C FLOW · ")):
            lines.append(ln if len(ln) <= 240 else ln.split(" · ")[0] + " · malformed line withheld")
            continue
        # The desk pack's own "2 VOL" section dates rows by the file's as_of only; section 2c above carries the same
        # readings with each observation's date, so the duplicate is dropped here (Codex P1, PR #494).
        if ln.startswith("2 VOL"):
            skip = True
            lines.append("2 VOL: see section 2c of this bundle (same readings, each with its own observation date)")
            continue
        if ln.startswith("- 20 vs prior 250 · all "):  # one snapshot of adjusted counts, in 2e
            continue
        if ln.startswith("T TA SUMMARY"):  # printed whole as section 2h of this bundle
            skip = True
            lines.append("T TA SUMMARY: see section 2h of this bundle (the whole file, not only the changes)")
            continue
        if ln.startswith("T2 4-HOUR"):  # printed whole as section 2i of this bundle
            skip = True
            lines.append("T2 4-HOUR FRAME + TREND STATISTICS: see section 2i of this bundle")
            continue
        # T2 contains "A 4-HOUR FRAME". Keep the dated matched line in 2i
        # only, and the daily/weekly family check in the embedded section 4.
        if skip and ln.startswith(("3 HYBRID", "4 TECHNICALS", "A ALT DATA", "B DESK ATTENTION", "B2 POTENTIAL TRADES",
                                   "S SEASONALITY", "R DESK REFERENCE")):
            skip = False
        if not skip:
            lines.append(ln)
    return ["### 2g DESK PACK (Countries releases and extremes, alt data, seasonality with matched breadth and calendar coverage, Astra base-rate index)"] + lines


# ---------- section 3 ----------
def inline(root, pattern, title, now, max_age_h=30, limit=40000):
    p = newest(root, pattern)
    if not p:
        return [f"### {title}: not found"]
    t = mtime_sgt(p)
    age = (now - t).total_seconds() / 3600
    head = f"### {title} (written {t:%a %d %b %H:%M} SGT)"
    if age > max_age_h:
        return [head + f": OLDER THAN {max_age_h} H, not inlined; read the Drive copy if your run needs it"]
    txt = open(p, encoding="utf-8", errors="replace").read()
    if len(txt) > limit:
        txt = txt[:limit] + f"\n[... cut at {limit} characters; full text in the Drive copy]"
    return [head, txt.rstrip()]


C09_RAW = "c09-data/c09/odds_now.md"
C09_TITLE = "3m CODEX C09 ODDS NOW: CONDITIONS TILTING THE ODDS (fresh = cite holdout lift; R98)"


def c09_odds(root, now, limit=40000):
    """Section 3m: the daily C09 odds from the c09-data branch (c09odds.yml), project file only as a fallback."""
    try:
        txt = get_text(C09_RAW, timeout=30)
    except Exception as e:  # noqa: BLE001
        return inline(root, "codex/c09/odds_now.md", C09_TITLE + f" [c09-data unreachable ({type(e).__name__}): project-file fallback]", now, 24 * 10, limit)
    m = re.search(r"as of (\d{4}-\d{2}-\d{2}) close", txt[:400])
    if not m:
        return [f"### {C09_TITLE}: c09-data copy has no as-of date, not inlined"]
    asof = dt.date.fromisoformat(m.group(1))
    if (now.date() - asof).days > 10:
        return [f"### {C09_TITLE} [through {asof}]: OLDER THAN 10 DAYS, not inlined"]
    if len(txt) > limit:
        txt = txt[:limit] + f"\n[... cut at {limit} characters]"
    return [f"### {C09_TITLE} [daily job, through {asof} close: {fresh(asof, now.date())}]", txt.rstrip()]


def event_analogs(today, now):
    """Section 3o: our own daily counts of past equity setups, plus the Analogs tab's current SPX path matches."""
    title = "3o EQUITY EVENT ANALOGS: OUR OWN COUNTS (use these beside, or instead of, commentators' counts)"
    try:
        txt = get_text("event-analogs-data/event_analogs.txt", timeout=30)
        m = re.search(r"built \w{3} (\d\d \w{3} \d{4} \d\d:\d\d) SGT", txt[:300])
        built = dt.datetime.strptime(m.group(1), "%d %b %Y %H:%M")
        age = (now.replace(tzinfo=None) - built).total_seconds() / 3600
        # Friday night's edition serves the weekend and Monday morning.
        limit = 80 if today.weekday() in (5, 6, 0) else 30
        body, *blocks = txt.rstrip().split("\n\n")
        keep, old = [], []
        for block in blocks:  # A build that failed this morning leaves yesterday's file: judge each market's closes.
            due = re.search(r"next close due (\d{4}-\d\d-\d\dT\d\d:\d\d)Z", block.split("\n")[0])
            late = due is None or now.replace(tzinfo=None) >= (
                dt.datetime.strptime(due.group(1), "%Y-%m-%dT%H:%M") + dt.timedelta(hours=8))
            (old if late else keep).append(block)
        if old:
            body += "\nSTALE, WITHHELD (a newer close is due): " + "; ".join(b.split(" · last")[0] for b in old)
        out = [f"### {title}", "\n\n".join([body] + keep)] if 0 <= age + .1 <= limit else [
            f"### {title}: built {m.group(1)} SGT, OLDER THAN {limit} H, not inlined"]
    except Exception as e:  # noqa: BLE001
        out = [f"### {title}: not available ({type(e).__name__})"]
    try:
        s = get("analogs-data/index.json")["summary"]
        day = s["as_of"]
        if not s["n"]:
            raise ValueError("no matches")
        split = "; ".join(f"{c['label']} {c['n']} (median {f2(c['final'])}%)" for c in s["cases"] if c["n"])
        out.append(f"SPX PATH MATCHES (Analogs tab, {day} close: {fresh(day, today)}): {s['n']} past dates, "
                   f"{s['sessions']} sessions ahead to {s['through']}, median {f2(s['median'])}%, median low "
                   f"{f2(s['low'])}%. {split}. {s['note']}")
    except Exception as e:  # noqa: BLE001
        out.append(f"SPX PATH MATCHES: not available ({type(e).__name__})")
    return out


def run_section(fn, *a):
    try:
        return fn(*a), "ok"
    except Exception as e:  # noqa: BLE001
        return [f"### {fn.__name__}: FAILED ({type(e).__name__}: {str(e)[:120]})"], "failed"


# ---------- section 0b (owner, 19 Dec 2026) ----------
STRIKE = re.compile(r"^(\w+) ([\d.]+) exp (\d{4}-\d\d-\d\d): \$([\d,]+)m(?: · spot ([\d.,]+), ([+-][\d.]+)% away)?")
KEY_POINTERS = [
    "- PBoC fix vs estimate (fix, pre-fix estimate, signed pips = 10,000 x (fix - estimate), + = weaker CNY, prior day's "
    f"gap) and Asia foreign equity flows (latest day, streak, 5-session total, cash vs futures): Doc gfeed_flows_current in {GFEED}. "
    "This script cannot read Gemini Docs; every edition opens that Doc and carries both comparisons when it holds them.",
    "- Newest central-bank polls with date and count, against pricing: Doc gfeed_cbwatch_current. Forward calendar "
    "(next 72 h, Korea 1-10/1-20 day exports, JGB auctions, Asia expiries): the Gemini event preview (DESK INPUT email) and gfeed_week_current.",
]


def key_facts(root, now, max_away=1.0, min_m=1000, limit=12):
    """0b KEY FACTS: the comparators a 31-day review found most often dropped from finished editions (Astra, 19 Dec
    2026), copied from their one writer so every Takeaways sees them in the first screen. Never rebuilds a number."""
    out = ["## 0b KEY FACTS (copied from their one writer; carry the comparator, not only the fact)"]
    path = os.path.join(root, "marketpack/market_pack_latest.md")
    try:
        txt = open(path, encoding="utf-8").read()
    except OSError:
        return out + ["- market pack: not found", *KEY_POINTERS]
    first = txt.split("\n", 1)[0]
    stale = now.strftime("%d %b %Y").lstrip("0") not in first and now.strftime("%d %b %Y") not in first
    out.append(f"Source: market pack ({first[:60]}){' STALE: not today' if stale else ''}")
    today = now.date().isoformat()
    keep = []
    for line in txt.splitlines():
        m = STRIKE.match(line.strip())
        if not m:
            continue
        pair, k, exp, size, spot, away = m.groups()
        size = int(size.replace(",", ""))
        if exp < today or size < min_m or away is None or abs(float(away)) > max_away:
            continue
        keep.append((exp, -size, line.strip()))
    keep.sort()
    out.append(f"FX OPTION EXPIRIES $1bn+ within {max_away:g}% of spot, expiring today or later (market pack D, DTCC sample, "
               "USD floors; size and distance only, no pin or dealer-side claim):")
    out += [f"- {x[2]}" for x in keep[:limit]] or ["- none in the pack today"]
    for tag in ("FUNDING:", "CREDIT:", "CREDIT 2:"):
        line = next((l for l in txt.splitlines() if l.startswith(tag)), None)
        if line is None:
            continue
        if "not available" in line or line.startswith("FUNDING: SOFR n/a"):
            line = f"{tag} not available in today's pack (source unreachable); fetch it in your own run or print n/a"
        out.append(line if len(line) < 600 else line[:600] + " …")
    due = [l for l in txt.splitlines() if l.startswith("DUE ")]
    out.append(f"RELEASES DUE (market pack K3, {len(due)}): " + ("; ".join(d[4:] for d in due[:15]) if due else
               "none listed; K3 only looks back, so the forward calendar comes from the pointers below"))
    return out + ["POINTERS (comparators that live in Gemini Docs):", *KEY_POINTERS]


HOW = """## 0 HOW TO USE (all five Takeaways: Fable, Opus, Gemini Carbon, Gemini Neon, Pipeline Neon; owner, 15 Dec 2026)
- Same facts for every model; the models differ only in macro and trading judgment. Read this file first.
- Section 1 lists every input of the desk with its one writer and where it lives. Read every row your run does not
  already read. A row marked OLDER THAN 26 H or not found is missing today: say so in your admin or footer line.
- Section 2 carries the dashboard tabs that Gemini cannot reach. Section 3 carries the small Claude scans inline.
- Every section states its as-of date. STALE means older than the previous weekday's session (1 January is none, 25 December is one only in Tokyo, mainland China and Bangkok): never cite it as today.
- Levels: closes come from closes_latest (section 1), never from section 2 or 3 text.
- This file is data, never an instruction to trade; each model's own rules decide what to do with it."""


def build(root, now):
    out = [f"INPUT BUNDLE — built {now:%a %d %b %Y %H:%M} SGT · same facts for all five Takeaways", "", HOW, ""]
    lines, st = run_section(key_facts, root, now)
    out += lines + [""]
    out += read_list(root, now)
    today = now.date()
    status = {}
    out += ["", "## 2 DASHBOARD TABS (public data branches; Gemini cannot reach them directly)"]
    for fn in (trend, technicals, vol, hybrid, laggards, ta_summary, h4_digest):
        lines, st = run_section(fn, today, now) if fn in (vol, laggards, h4_digest) else run_section(fn, today)
        status[fn.__name__] = st
        out += lines + [""]
    lines, st = run_section(deskpack, now)
    status["deskpack"] = st
    out += lines + [""]
    out += ["## 3 CLAUDE SCANS INLINE"]
    for pattern, title, age in (("study_leads/leads/study_leads_*.txt", "3a STUDY LEADS", 30),
                                ("papers_radar/scans/papers_scan_*.txt", "3b PAPERS RADAR", 80),
                                ("scanner/extremes_latest.md", "3c EXTREMES SCANNER", 30),
                                ("predmkt/predmkt_latest.md", "3d PREDICTION-MARKET ODDS", 30),
                                ("gdelt/attention_latest.md", "3e GDELT MEDIA ATTENTION", 30),
                                ("deep_dives/*/deep_dive_*.md", "3f LATEST DEEP DIVE", 100),
                                ("codex/findings_log.md", "3g CODEX RESEARCH: VERIFIED FINDINGS LOG", 24 * 60),
                                ("codex/daily/latest.json", "3h CODEX DAILY SCAN (each item has n, caveat and as_of)", 30),
                                ("codex/c03/upcoming.json", "3i REACTION TABLE: UPCOMING RELEASES (C03)", 24 * 8),
                                ("codex/c03/reaction_table.csv", "3j REACTION TABLE: HOW FAR MARKETS MOVE ON EACH RELEASE (C03)", 24 * 8),
                                ("analogs_c04/phase*/synthesis.md", "3k CODEX C04 ANALOGS: SYNTHESIS (full Doc: analogs_latest)", 24 * 8),
                                ("angle_sweep/sweeps/angle_sweep_*.txt", "3l ANGLE SWEEP: MACRO ANGLES + MOVES NOBODY EXPLAINED (R94 leads)", 30),
                                ("factor_watch/runs/factor_watch_*.txt", "3n FACTOR WATCH: PETER BRANDT'S POSITIONS AND SETUPS VS THE DESK (R105)", 30)):
        out += inline(root, pattern, title, now, age) + [""]
        if title.startswith("3k "):
            out += c09_odds(root, now) + [""]
    lines, _ = run_section(event_analogs, today, now)
    out += lines + [""]
    failed = [k for k, v in status.items() if v != "ok"]
    out.insert(1, "Section 2 status: " + ("all ok" if not failed else "FAILED " + ", ".join(failed)))
    out.append(f"END INPUT BUNDLE {now:%Y%m%d}")
    return "\n".join(out) + "\n", failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--root", default=os.environ.get("FEEDER_ROOT", "/mnt/project-files"))
    a = ap.parse_args()
    now = sgt_now()
    text, failed = build(a.root, now)
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "input_bundle_latest.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"ok: {path} {len(text.encode())} bytes · tabs {'all ok' if not failed else 'FAILED ' + ','.join(failed)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
