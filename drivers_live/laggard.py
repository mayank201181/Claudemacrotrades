"""Laggard scan (14 Dec 2026, owner's ask): which markets have NOT followed a broad move, and what would arm a catch-up.

Rates: 1Y and 2Y swap/OIS rates from the DTCC public trade tape (CFTC Part 43 cumulative rates reports, the same
source as market pack section J): G10 (SOFR, ESTR, SONIA, TONA, SARON, CORRA, AUD BBSW, NZD BKBM, STIBOR, NIBOR),
Asia (SORA, KRW CD, TAIBOR, CNY repo, THOR, KLIBOR, MIBOR, HIBOR) and EM watch (MXN TIIE ON, ZAR ZARONIA).
FX: 21 USD pairs at the 17:00 New York close (drivers_live.build.yahoo), signed so + = USD up.

For each market and horizon (1w = 5, 1m = 21, 3m = 63 sessions):
  move     own change (bp for rates, % for FX)
  peer     mean change of its peer group, itself excluded (G10 rates, Asia rates, broad USD)
  beta     slope of own weekly changes on the peer's over the last two years
  resid    move - beta x peer; z = resid / its own two-year standard deviation at that horizon
A LAGGARD has |z| >= 1.5 against a peer move that is itself 1 sd or more, with the residual opposite to beta x peer.
The catch-up direction is the peer's direction. The flag is ARMED; the momentum-turn trigger (owner's R85 entry) is a
close beyond the 5-day average or beyond the prior 5-day close range in the catch-up direction. TRIGGERED when the
latest close did that. This is a discretionary flag input, never a gate. Base rates: docs/laggard_scan.md.

Published as derived statistics (changes, betas, z-scores) and the trigger levels only; no rate or price history.
Run: python -m drivers_live.laggard --out out --cache .laggard-cache
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

NOW = datetime.now(timezone.utc)
SGT = ZoneInfo("Asia/Singapore")
DTCC = "https://pddata.dtcc.com/ppd/api/report/cumulative/cftc/CFTC_CUMULATIVE_RATES_{:%Y_%m_%d}.zip"
HIST_DAYS = 760                 # calendar days of DTCC history kept (about two years of sessions)
HORIZONS = (("1w", 5), ("1m", 21), ("3m", 63))
FIT = 504                       # sessions for beta and residual sd
Z_LAG, Z_PEER, Z_NEAR = 1.5, 1.0, 1.0
MIN_PRINTS = 10                 # DTCC prints over the last 5 report days for a rates flag to count
TENORS = (1, 2)

# key: (currency, underlier test, group). Underlier names vary by reporter; tests are on "UPI Underlier Name".
RATES = {
    "USD SOFR": ("USD", re.compile(r"SOFR", re.I), "g10"),
    "EUR ESTR": ("EUR", re.compile(r"EUROSTR|ESTR|€STR", re.I), "g10"),
    "GBP SONIA": ("GBP", re.compile(r"SONIA", re.I), "g10"),
    "JPY TONA": ("JPY", re.compile(r"TONA", re.I), "g10"),
    "CHF SARON": ("CHF", re.compile(r"SARON", re.I), "g10"),
    "CAD CORRA": ("CAD", re.compile(r"CORRA", re.I), "g10"),
    "AUD BBSW": ("AUD", re.compile(r"BBSW|BBR", re.I), "g10"),
    "NZD BKBM": ("NZD", re.compile(r"BKBM|BBR", re.I), "g10"),
    "SEK STIBOR": ("SEK", re.compile(r"STIBOR", re.I), "g10"),
    "NOK NIBOR": ("NOK", re.compile(r"NIBOR", re.I), "g10"),
    "SGD SORA": ("SGD", re.compile(r"SORA", re.I), "asia"),
    "KRW CD": ("KRW", re.compile(r"\bCD\b", re.I), "asia"),
    "TWD TAIBOR": ("TWD", re.compile(r"TAIBOR", re.I), "asia"),
    "CNY repo": ("CNY", re.compile(r"REPO|FR007", re.I), "asia"),
    "THB THOR": ("THB", re.compile(r"THOR", re.I), "asia"),
    "MYR KLIBOR": ("MYR", re.compile(r"KLIBOR", re.I), "asia"),
    "INR MIBOR": ("INR", re.compile(r"MIBOR|MIOIS|FBIL", re.I), "asia"),
    "HKD HIBOR": ("HKD", re.compile(r"HIBOR", re.I), "asia"),
    "MXN TIIE": ("MXN", re.compile(r"TIIE", re.I), "em"),
    "ZAR ZARONIA": ("ZAR", re.compile(r"ZARONIA", re.I), "em"),
}
EXCLUDE = re.compile(r"TERM|FEDERAL FUNDS|CPI|HICP|RPI", re.I)
# Peer basket per group: G10 rates against the other G10; Asia and EM against G10 + Asia (their global factor).
PEERS = {"g10": ("g10",), "asia": ("g10", "asia"), "em": ("g10", "asia")}

# FX: key -> (Yahoo symbol, +1 if the quote rises when USD rises, group)
FX = {
    "EURUSD": ("EURUSD=X", -1, "g10"), "USDJPY": ("JPY=X", 1, "g10"), "GBPUSD": ("GBPUSD=X", -1, "g10"),
    "AUDUSD": ("AUDUSD=X", -1, "g10"), "NZDUSD": ("NZDUSD=X", -1, "g10"), "USDCAD": ("CAD=X", 1, "g10"),
    "USDCHF": ("CHF=X", 1, "g10"), "USDSEK": ("SEK=X", 1, "g10"), "USDNOK": ("NOK=X", 1, "g10"),
    "USDCNH": ("CNH=X", 1, "asia"), "USDKRW": ("KRW=X", 1, "asia"), "USDTWD": ("TWD=X", 1, "asia"),
    "USDSGD": ("SGD=X", 1, "asia"), "USDINR": ("INR=X", 1, "asia"), "USDIDR": ("IDR=X", 1, "asia"),
    "USDMYR": ("MYR=X", 1, "asia"), "USDTHB": ("THB=X", 1, "asia"), "USDPHP": ("PHP=X", 1, "asia"),
    "USDMXN": ("MXN=X", 1, "em"), "USDBRL": ("BRL=X", 1, "em"), "USDZAR": ("ZAR=X", 1, "em"),
}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# ------------------------------------------------------------------ DTCC
def _rate(r):
    for k in ("Fixed rate-Leg 1", "Fixed rate-Leg 2"):
        v = (r.get(k) or "").strip()
        if v:
            try:
                return float(v) * 100
            except ValueError:
                return None
    return None


def parse_day(rows, day):
    """{(key, tenor): [rates]} for new, outright, spot-start, non-package fixed/float trades executed on `day` (UTC)."""
    out = {}
    iso = day.isoformat()
    for r in rows:
        if r.get("Action type") != "NEWT" or r.get("Event type") not in ("TRAD", ""):
            continue
        if any((r.get(k) or "").upper() == "TRUE" for k in ("Package indicator", "Non-standardized term indicator")):
            continue
        prod = r.get("UPI FISN") or r.get("Product name") or ""
        if "Swap" not in prod or "Flt Flt" in prod or "/O " in prod:
            continue
        if any((r.get(k) or "0").strip() not in ("", "0", "0.0") for k in ("Spread-Leg 1", "Spread-Leg 2")):
            continue
        und = r.get("UPI Underlier Name") or r.get("Underlier ID-Leg 2") or ""
        if EXCLUDE.search(und):
            continue
        ccy = r.get("Notional currency-Leg 1") or ""
        key = next((k for k, (c, rx, _) in RATES.items() if c == ccy and rx.search(und)), None)
        if not key or (r.get("Execution Timestamp") or "")[:10] != iso:
            continue
        try:
            eff = date.fromisoformat(r["Effective Date"][:10])
            mat = date.fromisoformat(r["Expiration Date"][:10])
        except (KeyError, ValueError):
            continue
        if not -3 <= (eff - day).days <= 7:
            continue
        ten = next((t for t in TENORS if abs((mat - eff).days - 365.25 * t) <= 8), None)
        rate = _rate(r)
        if ten and rate is not None and -2.0 < rate < 40.0:
            out.setdefault((key, ten), []).append(round(rate, 4))
    return out


def fetch_day(day, get):
    try:
        z = zipfile.ZipFile(io.BytesIO(get(DTCC.format(day), timeout=90, tries=3)))
    except Exception as e:  # noqa: BLE001  (holidays and unpublished days 404)
        return day, None, str(e)[:80]
    with z.open(z.namelist()[0]) as fh:
        rows = csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8", errors="replace"))
        return day, parse_day(rows, day), None


def update_cache(cache_dir, get, workers=6):
    """Prints per (day, key, tenor) in cache_dir/dtcc_1y2y.json; fetches UTC weekdays not yet held."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / "dtcc_1y2y.json"
    held = json.loads(path.read_text()) if path.exists() else {}
    today = NOW.date()
    first = today - timedelta(days=HIST_DAYS)
    want = [first + timedelta(days=i) for i in range((today - first).days)]  # today's file is not final
    # Re-fetch the last 3 days each run: a late full-day file replaces an earlier empty answer.
    want = [d for d in want if d.weekday() < 5 and (d.isoformat() not in held or (today - d).days <= 3)]
    log(f"DTCC: {len(held)} days held, fetching {len(want)}")
    misses = 0
    with ProcessPoolExecutor(workers) as ex:  # parsing a day's CSV is CPU-bound
        for day, got, err in ex.map(partial(fetch_day, get=get), want, chunksize=4):
            if got is None:
                misses += 1
                if (today - day).days > 5:
                    held[day.isoformat()] = {}  # holiday or gap: do not ask again
                continue
            held[day.isoformat()] = {f"{k}|{t}": v for (k, t), v in got.items()}
    held = {d: v for d, v in held.items() if d >= first.isoformat()}
    path.write_text(json.dumps(held, separators=(",", ":"), sort_keys=True))
    log(f"DTCC: {len(held)} days in cache, {misses} not available")
    return held


def _median(xs):
    xs = sorted(xs)
    n = len(xs)
    return None if not n else xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def rate_series(held, key, tenor, pool=3, min_n=3):
    """Daily level: median of the day's prints when 3+, else of the last `pool` report days pooled (thin markets).
    Prints more than 25 bp from the raw median are dropped (old trades, off-market). Returns levels and each day's
    own print count."""
    days = sorted(held)
    lv, nn = {}, {}
    for i, d in enumerate(days):
        today = xs = held[d].get(f"{key}|{tenor}", [])
        own = len(today)  # the day's own prints: the liquidity count (a pooled sample would count a print up to 3 times)
        if len(xs) < min_n:
            xs = [x for dd in days[max(0, i - pool + 1): i + 1] for x in held[dd].get(f"{key}|{tenor}", [])]
            if not today:
                continue  # a day with no print of its own carries no new level
        if len(xs) < min_n:
            continue
        m = _median(xs)
        xs = [x for x in xs if abs(x - m) <= 0.25]
        # A pooled median made exclusively of prior prints is a carried
        # level, even if there was an off-market trade today.
        if len(xs) >= min_n and any(abs(x - m) <= 0.25 for x in today):
            lv[date.fromisoformat(d)] = _median(xs)
            nn[date.fromisoformat(d)] = own
    return pd.Series(lv, dtype="float64").sort_index(), pd.Series(nn, dtype="float64").sort_index()


# ------------------------------------------------------------------ analysis
def panel(levels, kind, with_raw=False):
    """Business-day panel of levels; rates carried forward up to 2 days (thin tape), FX 1 day, for the change
    windows only. With with_raw, also the unfilled panel (real observations) for dates and triggers."""
    raw = pd.DataFrame(levels).sort_index()
    raw.index = pd.to_datetime(raw.index)
    raw = raw.asfreq("B")
    df = raw.ffill(limit=2 if kind == "bp" else 1)
    return (df, raw) if with_raw else df


def changes(df, h, kind, sign=None):
    if kind == "bp":
        return (df - df.shift(h)) * 100.0
    ch = np.log(df / df.shift(h)) * 100.0
    if sign is not None:
        ch = ch * pd.Series({c: sign[c] for c in ch.columns})
    return ch


def residual_stats(history):
    """Comparable residual dispersion over the desk window, ending at the caller's chosen cutoff."""
    window = history.tail(FIT)
    return int(window.count()), float(window.mean()), float(window.std())


def classification(z, peer_z, expected, residual, carried=False):
    if carried or abs(peer_z) < Z_PEER or not expected:
        return ""
    opposite = np.sign(residual) != np.sign(expected)
    if abs(z) >= Z_LAG:
        return "laggard" if opposite else "leader"
    return "near" if opposite and abs(z) >= Z_NEAR else ""


def normalized(ch):
    scale = ch.std()
    return ch.div(scale.where(scale > 0)).replace([np.inf, -np.inf], np.nan)


def refit(weeks, moves, col, peers, flag):
    """Re-estimate both beta and dispersion. A peer needs both endpoints on each included date."""
    def basket(panel):
        cells = panel[peers]
        return cells.mean(axis=1).where(cells.count(axis=1) >= 3)

    x, y = basket(weeks), weeks[col]
    p, m = basket(moves), moves[col]
    paired = x.notna() & y.notna()
    valid = p.notna() & m.notna()
    out = dict(weeks=int(paired.sum()), n=int(valid.sum()), peers=int(moves[peers].iloc[-1].count()))
    if not valid.iloc[-1]:
        return dict(out, reason="missing own endpoint" if pd.isna(m.iloc[-1]) else "under 3 peers")
    if out["weeks"] < 30 or out["n"] < 30:
        return dict(out, reason="under 30 paired weeks or moves")
    # The omit-one check must not silently remove a second thin contributor.
    # Weekly beta uses paired rows, but basket dispersion uses all valid peer moves.
    for key in peers:
        if (min(weeks[key].count(), moves[key].count()) < 30 and
                (weeks.loc[paired, key].notna().any() or moves.loc[p.notna(), key].notna().any())):
            return dict(out, reason=f"under 30 weeks or moves for {key}")
    if not x[paired].var() > 0 or not p.std() > 0:
        return dict(out, reason="flat basket")
    beta = float(np.clip(y[paired].cov(x[paired]) / x[paired].var(), 0, 3))
    residual = m - beta * p
    if not residual.std() > 0:
        return dict(out, reason="flat residual")
    z = residual.iloc[-1] / residual.std()
    state = classification(z, p.iloc[-1] / p.std(), beta * p.iloc[-1], residual.iloc[-1])
    return dict(out, z=rnd(z), flag=state, changed=state != flag)


def sensitivity(col, peers, weeks, moves, observed_weeks, observed_moves, flag, carried):
    live = moves[peers].iloc[-1].dropna()
    largest = live.abs().idxmax()
    others = [k for k in peers if k != largest]
    # A full basket can hide a constituent scaled on just two direct moves.
    # Require independent support for both of each observed peer's volatilities.
    direct = [k for k in peers if min(observed_weeks[k].count(), observed_moves[k].count()) >= 30]
    return dict(eligible=int(moves[peers].notna().any().sum()), current=len(live), largest=largest,
                without=dict(reason="own mark carried") if carried else refit(weeks, moves, col, others, flag),
                observed=refit(observed_weeks, observed_moves, col, direct, flag))


def analyse(df, kind, groups, sign=None, asof=None, raw=None, observed=None):
    """Per market: moves, peer moves, betas, residual z per horizon, flag, catch-up direction (+1 = level/USD up)."""
    asof = asof if asof is not None else df.index[-1]
    hist = df.loc[:asof]
    wk = changes(hist.iloc[::-1].iloc[::5].iloc[::-1], 1, kind, sign)  # non-overlapping 5-session changes
    # Strip pooling, carry and proxy history for the second refit only.
    if observed is not None:
        clean = observed.reindex_like(hist)
        clean_wk = changes(clean.iloc[::-1].iloc[::5].iloc[::-1], 1, kind, sign)
        weeks, clean_weeks = [normalized(v.tail(FIT // 5 + 1)) for v in (wk, clean_wk)]
        panels = {h: [normalized(changes(v, h, kind, sign).tail(FIT))
                      for v in (hist, clean)] for _, h in HORIZONS}
    rows = {}
    for col in df.columns:
        peers = [c for c in df.columns if c != col and groups[c] in PEERS[groups[col]]]
        if len(peers) < 3:
            continue
        # Vol-adjusted (owner, 15 Dec): every market's moves are put in units of its own realised sd over the fit
        # window before anything is compared, so a calm market (USDSGD, JPY TONA) is judged against how far IT
        # usually moves, and high-vol peers (ZAR, BRL, MXN) do not dominate the basket.
        w = wk[[col] + peers].tail(FIT // 5 + 1)
        w = w / w.std()
        pw = w[peers].mean(axis=1, skipna=True)
        ok = w[col].notna() & pw.notna()
        if ok.sum() < 30 or pw[ok].var() == 0:
            continue
        beta = float(np.clip(np.cov(w[col][ok], pw[ok])[0, 1] / pw[ok].var(), 0.0, 3.0))  # own sd per basket unit
        out = {"beta": beta, "h": {}}
        for name, h in HORIZONS:
            ch = changes(hist[[col] + peers], h, kind, sign).tail(FIT)
            sd = ch.std()
            if not (sd[col] > 0):
                continue
            zc = ch / sd                                   # each market's move in its own sd at this horizon
            peer = zc[peers].mean(axis=1, skipna=True)     # vol-adjusted peer basket
            res = zc[col] - beta * peer
            _, _, sd_r = residual_stats(res)
            sd_p = peer.std()
            last = ch.index[-1]
            if not (np.isfinite(ch[col].iloc[-1]) and np.isfinite(peer.iloc[-1]) and sd_r > 0 and sd_p > 0):
                continue
            mv, pvz, rvz = float(ch[col].iloc[-1]), float(peer.iloc[-1]), float(res.iloc[-1])
            pv = float(ch[peers].iloc[-1].mean(skipna=True))  # plain peer average, for display only
            exp_ = beta * pvz * float(sd[col])                # expected move in the market's own units
            rv = mv - exp_
            z, pz = rvz / sd_r, pvz / sd_p
            obs = (raw if raw is not None else df)[col].loc[:asof].last_valid_index()
            carried = int(len(df.loc[obs:asof].index) - 1) if obs is not None else 0
            flag = classification(z, pz, exp_, rv, carried)
            out["h"][name] = {"move": mv, "peer": pv, "expected": exp_, "resid": rv, "z": z, "peer_z": pz, "own_sd": float(sd[col]),
                              "flag": flag,
                              # the market's own last observation, not the panel date: a level carried forward
                              # over a missing session keeps its real date so the stale label shows
                              "date": (obs or last).date().isoformat(), "carried_sessions": carried}
            if observed is not None:
                primary, strict = panels[h]
                out["h"][name].update(sensitivity(col, peers, weeks, primary, clean_weeks, strict, flag, carried),
                                      panel_date=str(last.date()))
        rows[col] = out
    return rows


def trigger(series, up):
    """Momentum-turn trigger on the quoted level, close basis. up=True: catch-up needs the level to rise."""
    s = series.dropna()
    if len(s) < 6:  # five prior closes and today's close
        return None
    last, prev = float(s.iloc[-1]), float(s.iloc[-2])
    ma5, ma5_prev = float(s.iloc[-5:].mean()), float(s.iloc[-6:-1].mean())
    rng = s.iloc[-6:-1]
    hi5, lo5 = float(rng.max()), float(rng.min())
    if up:
        crossed = (last > ma5 and prev <= ma5_prev) or last > hi5
        beyond = last > ma5
    else:
        crossed = (last < ma5 and prev >= ma5_prev) or last < lo5
        beyond = last < ma5
    return {"last": last, "ma5": ma5, "prior5_high": hi5, "prior5_low": lo5, "date": s.index[-1].date().isoformat(),
            "status": "TRIGGERED" if crossed else "ARMED", "beyond_ma5": beyond,
            "rule": ("close above " if up else "close below ") + "MA5 or the prior 5-day " + ("high" if up else "low")}


def pick(row):
    """The strongest qualifying horizon (largest |z| among laggard horizons)."""
    hs = [(k, v) for k, v in row["h"].items() if v["flag"] == "laggard"]
    return max(hs, key=lambda kv: abs(kv[1]["z"])) if hs else None


def rnd(x, p=2):
    return None if x is None or not np.isfinite(x) else round(float(x), p)


MAX_OVERDUE = 1  # sessions a row's own observation may trail the last completed session (one holiday of slack)


def expected_session(now=None):
    """Last completed weekday session before the build's UTC date (today's DTCC file and close are not final)."""
    d = (now or NOW).date() - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def overdue_sessions(obs_iso, now=None):
    """Weekday sessions between a row's own observation date and the expected completed session (0 = current)."""
    return max(0, int(np.busday_count(date.fromisoformat(obs_iso), expected_session(now))))


def rows_out(res, df, kind, sign, labels, counts=None, raw=None, now=None):
    out = []
    for col, row in res.items():
        best = pick(row)
        h = {k: {kk: (rnd(vv, 2) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in row["h"].items()}
        rec = {"key": col, "label": labels.get(col, col), "beta": rnd(row["beta"], 2), "h": h, "flag": "", "horizon": None,
               "direction": None, "trigger": None}
        if counts is not None and col in counts:
            rec["prints_5d"] = int(counts[col])
        if best:
            k, v = best
            usd_or_level_up = v["expected"] > 0
            if kind == "bp":
                rec["direction"] = "pay" if usd_or_level_up else "receive"
                up = usd_or_level_up
            else:
                rec["direction"] = "USD up" if usd_or_level_up else "USD down"
                up = usd_or_level_up == (sign[col] > 0)
            rec.update(flag="laggard", horizon=k)
            tr = trigger((raw if raw is not None else df)[col], up)  # real closes only, never a carried level
            if tr:
                rec["trigger"] = {kk: (rnd(vv, 4 if kind != "bp" else 3) if isinstance(vv, float) else vv) for kk, vv in tr.items()}
        elif any(v["flag"] == "leader" for v in row["h"].values()):
            rec["flag"] = "leader"
        elif any(v["flag"] == "near" for v in row["h"].values()):
            k, v = max(((k, v) for k, v in row["h"].items() if v["flag"] == "near"), key=lambda kv: abs(kv[1]["z"]))
            rec.update(flag="near", horizon=k)
        if rec["flag"] == "laggard" and rec.get("prints_5d", MIN_PRINTS) < MIN_PRINTS:
            rec["flag"] = "thin"  # a thin tape's last median is partly noise, which reverts by itself (base-rate study)
        obs = max((v.get("date") for v in row["h"].values() if v.get("date")), default=None)
        if not obs and raw is not None:
            last = raw[col].last_valid_index()
            if last is not None:
                obs = last.date().isoformat()
        if obs:
            rec["obs_date"] = obs
            rec["overdue_sessions"] = overdue_sessions(obs, now)
            if rec["flag"] and rec["overdue_sessions"] > MAX_OVERDUE:
                # the market's own data stopped: an old flag is not actionable however fresh the build is
                rec["stale_flag"], rec["flag"] = rec["flag"], "stale"
                if rec["trigger"]:
                    rec["trigger"]["status"] = "STALE"
        out.append(rec)
    order = {"laggard": 0, "thin": 1, "near": 2, "leader": 3, "stale": 4, "": 5}
    out.sort(key=lambda r: (order[r["flag"]], -max((abs(v["z"] or 0) for v in r["h"].values()), default=0)))
    return out


def missing_windows(raw, rows):
    """Distinguish no test from no flag, including exclusions before the beta fit."""
    by_key = {r["key"]: r["h"] for r in rows}
    gaps = []
    for key in raw:
        missing = [h for h, _ in HORIZONS if h not in by_key.get(key, {})]
        if missing:
            last = raw[key].last_valid_index()
            stamp = last.date().isoformat() if last is not None else "unavailable"
            gaps.append(f"{key}: no {', '.join(missing)} comparison (last {stamp})")
    return gaps


def build(out_dir, cache_dir):
    from .build import FX_NATIVE_FROM, get, yahoo  # shared fetchers and the 17:00 New York FX close
    doc = {"schema": 1, "built_at": NOW.isoformat(timespec="seconds"), "expected_session": expected_session().isoformat(), "horizons": [k for k, _ in HORIZONS],
           "thresholds": {"z": Z_LAG, "near_z": Z_NEAR, "peer_z": Z_PEER, "min_prints_5d": MIN_PRINTS, "max_overdue_sessions": MAX_OVERDUE}, "rates": {}, "fx": [], "failures": [], "notes": []}
    # Rates
    try:
        held = update_cache(cache_dir, get)
        groups = {f"{k} {t}Y": RATES[k][2] for k in RATES for t in TENORS}
        for t in TENORS:
            lv, cnt, direct = {}, {}, {}
            for k in RATES:
                s, n = rate_series(held, k, t)
                if len(s) >= 120 and (NOW.date() - s.index[-1]).days <= 7:
                    lv[f"{k} {t}Y"] = s
                    # rate_series pools only when fewer than three own trades
                    # exist. An accepted >=3-print day is always unpooled.
                    direct[f"{k} {t}Y"] = s.where(n >= 3)
                    last5 = sorted(held)[-5:]  # the last five report days, own prints only
                    cnt[f"{k} {t}Y"] = sum(len(held[d].get(f"{k}|{t}", [])) for d in last5)
                else:
                    doc["failures"].append(f"{k} {t}Y: thin or stale DTCC history")
            df, raw = panel(lv, "bp", with_raw=True)
            clean = pd.DataFrame(direct)
            clean.index = pd.to_datetime(clean.index)
            res = analyse(df, "bp", groups, raw=raw, observed=clean)
            doc["rates"][f"{t}Y"] = rows_out(res, df, "bp", None, {}, cnt, raw)
            doc["failures"].extend(missing_windows(raw, doc["rates"][f"{t}Y"]))
    except Exception as e:  # noqa: BLE001
        log("rates failed", repr(e))
        doc["failures"].append(f"rates: {type(e).__name__}")
    # FX
    try:
        lv, sign, groups, direct = {}, {}, {}, {}
        for k, (sym, sg, g) in FX.items():
            try:
                s = yahoo(sym)
                # Exclude next-open proxies and any onshore CNH splice.
                direct[k] = s.loc[FX_NATIVE_FROM:]
                if k == "USDCNH" and len(s) < FIT:
                    # Yahoo's CNH=X history here starts June 2026; earlier sessions come from USDCNY (CNY=X),
                    # level-matched at the join, for the beta and residual sd only (the trigger uses CNH closes).
                    cny = yahoo("CNY=X")
                    j = s.index[0]
                    if j in cny.index:
                        s = pd.concat([cny[cny.index < j] * (s.iloc[0] / cny[j]), s]).sort_index()
                        doc["notes"].append("USDCNH before " + j.isoformat() + " is USDCNY, level-matched")
                s = s[s.index >= (NOW.date() - timedelta(days=HIST_DAYS + 120))]
                lv[k], sign[k], groups[k] = s, sg, g
            except Exception as e:  # noqa: BLE001
                doc["failures"].append(f"{k}: {type(e).__name__}")
        df, raw = panel(lv, "%", with_raw=True)
        clean = pd.DataFrame(direct)
        clean.index = pd.to_datetime(clean.index)
        res = analyse(df, "%", {k: "g10" for k in groups}, sign, raw=raw, observed=clean)
        doc["fx"] = rows_out(res, df, "%", sign, {}, None, raw)
        doc["failures"].extend(missing_windows(raw, doc["fx"]))
        for r in doc["fx"]:
            r["group"] = groups[r["key"]]
    except Exception as e:  # noqa: BLE001
        log("fx failed", repr(e))
        doc["failures"].append(f"fx: {type(e).__name__}")
    # The workflow has restored the prior file. Do not overwrite it on
    # a failed scan and only then signal failure to the caller.
    if not any(r["h"] for rows in [doc["fx"], *doc["rates"].values()] for r in rows):
        raise ValueError("No usable laggard comparisons")
    audit(doc)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "laggards.json").write_text(json.dumps(doc, separators=(",", ":"), allow_nan=False))
    return doc


def audit(doc):
    """Public-branch guard: derived fields only, no series. Every list is short and every number finite."""
    def walk(x, depth=0):
        assert depth < 8, "laggards.json nested too deep"
        if isinstance(x, dict):
            for v in x.values():
                walk(v, depth + 1)
        elif isinstance(x, list):
            assert len(x) <= 80, "laggards.json list too long (no series may be published)"
            for v in x:
                walk(v, depth + 1)
        elif isinstance(x, float):
            assert math.isfinite(x), "non-finite number"
    walk(doc)
    for batch in [doc.get("fx", []), *doc.get("rates", {}).values()]:
        for row in batch:
            for v in row.get("h", {}).values():
                if not ("without" in v or "observed" in v):
                    continue
                assert all(not isinstance(x, (dict, list)) for k, x in v.items() if k not in ("without", "observed"))
                assert 0 < v["current"] <= v["eligible"] < 80
                assert isinstance(v["largest"], str) and v["largest"] != row["key"] and v["date"] <= v["panel_date"]
                for q in (v["without"], v["observed"]):
                    samples = {"n", "peers", "weeks"}
                    assert all(type(q[k]) is int and q[k] >= 0 for k in samples.intersection(q))
                    if "reason" in q:
                        assert set(q) <= samples | {"reason"} and isinstance(q["reason"], str)
                    else:
                        assert set(q) == samples | {"z", "flag", "changed"}
                        assert type(q["z"]) in (int, float) and q["flag"] in ("", "near", "leader", "laggard")
                        assert type(q["changed"]) is bool
                        assert q["peers"] >= 3 and min(q["weeks"], q["n"]) >= 30
                        assert q["changed"] == (q["flag"] != v["flag"])
    assert len(json.dumps(doc)) < 300_000, "laggards.json too large"


def lines(doc, limit=6):
    """Plain lines for the market pack and the Takeaways (also used by the pack's section L)."""
    L = []
    for t, rows in sorted(doc.get("rates", {}).items()):
        for r in rows:
            if r["flag"] != "laggard":
                continue
            v, tr = r["h"][r["horizon"]], r["trigger"] or {}
            L.append(f"RATES {r['key']} ({r['horizon']}): moved {v['move']:+.0f}bp vs peers {v['peer']:+.0f}bp "
                     f"(beta {r['beta']}, expected {v['expected']:+.0f}bp, residual z {v['z']:+.1f}); catch-up = "
                     f"{r['direction']}; {tr.get('status', 'no trigger data')} — trigger {tr.get('rule', '')} "
                     f"(MA5 {tr.get('ma5')}, prior 5d {tr.get('prior5_low')}-{tr.get('prior5_high')}, last {tr.get('last')} "
                     f"on {tr.get('date')}); prints 5d {r.get('prints_5d', 'n/a')}")
    for r in doc.get("fx", []):
        if r["flag"] != "laggard":
            continue
        v, tr = r["h"][r["horizon"]], r["trigger"] or {}
        L.append(f"FX {r['key']} ({r['horizon']}): USD-side move {v['move']:+.2f}% vs broad USD {v['peer']:+.2f}% "
                 f"(beta {r['beta']}, expected {v['expected']:+.2f}%, residual z {v['z']:+.1f}); catch-up = "
                 f"{r['direction']}; {tr.get('status', 'no trigger data')} — trigger {tr.get('rule', '')} "
                 f"(MA5 {tr.get('ma5')}, prior 5d {tr.get('prior5_low')}-{tr.get('prior5_high')}, last {tr.get('last')} on {tr.get('date')})")
    return L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--cache", default=".laggard-cache")
    a = ap.parse_args()
    doc = build(a.out, Path(a.cache))
    print("\n".join(lines(doc)) or "no laggard flags")


if __name__ == "__main__":
    main()
