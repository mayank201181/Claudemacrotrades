"""Asia flows tab: daily and weekly portfolio flows for Korea, Taiwan, Hong Kong, Vietnam, the Philippines, India and Japan, in USD mn, each read against
its own history. Publishes to the asiaflows-data branch (asiaflows.json for the site, asiaflows_state.json as the carry, asiaflows_summary.txt), which
site/asiaflows.js draws.

Run: python -m asiaflows.build --out out [--previous prev.json]
The previous published file is the carry: each run refreshes the latest days and backfills older days in capped
batches. An unreadable carry stops the job before any refresh or publication. A source that fails during
the refresh keeps its carried rows and is listed in errors.

Descriptive only: none of these has been tested here as a trading signal.
"""
import argparse
import bisect
import datetime as dt
import hashlib
import http.client
import json
import math
import pathlib
import sys
import time
import traceback
import urllib.request

import holidays

from . import context as C, sources as S

SGT = dt.timezone(dt.timedelta(hours=8))
PREV_URL = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/asiaflows-data/asiaflows_state.json"
START = dt.date(2024, 1, 2)          # daily history start (Korea, Taiwan, India)
REFRESH_DAYS = 7                      # weekdays re-read every run (late prints, revisions)
CAP = dict(kospi=320, kosdaq=320, twse=70)   # per-day requests per run for backfill
PAUSE = dict(kospi=0.15, kosdaq=0.15, twse=4.0)

# One entry per series. fx_sign: +1 when a positive number (net buying) supports the local currency (inflow), -1
# when it weighs on it (residents buying abroad). src/key pick the raw field; conv converts it to USD mn.
SERIES = [
    dict(id="kr_foreign_kospi", name="Foreigners in KOSPI", country="Korea", ccy="KRW", src="kospi", key="foreign",
         freq="daily", fx_sign=1, source="KRX + Nextrade via Naver Pay Securities (investor trend)",
         url="https://stock.naver.com/market/stock/kr/trend/trader",
         why="Foreign net buying of Korean listed stocks: the equity leg of USDKRW. Weekly sums matter more than days; "
             "foreigners often hedge part of it, so the FX effect is smaller than the gross."),
    dict(id="kr_foreign_kosdaq", name="Foreigners in KOSDAQ", country="Korea", ccy="KRW", src="kosdaq", key="foreign",
         freq="daily", fx_sign=1, source="KRX + Nextrade via Naver Pay Securities (investor trend)",
         url="https://stock.naver.com/market/stock/kr/trend/trader",
         why="Smaller-cap, more retail-driven market; foreign flow here is noisier and smaller than KOSPI."),
    dict(id="kr_retail_kospi", name="Korean retail in KOSPI", country="Korea", ccy="KRW", src="kospi", key="personal",
         freq="daily", fx_sign=0, source="KRX + Nextrade via Naver Pay Securities (investor trend)",
         url="https://stock.naver.com/market/stock/kr/trend/trader",
         why="Domestic individuals: usually the other side of foreign flow. Not an FX flow itself, but heavy retail "
             "selling of local stocks often goes with buying US stocks (next line)."),
    dict(id="kr_res_us_equity", name="Korean retail buying US stocks", country="Korea", ccy="KRW", src="ksd",
         key="net", freq="daily", fx_sign=-1,
         source="Korea Securities Depository settlements (SEIBro), 50 most-traded US names, via Gorapick",
         url="https://grpick.com/whales/korean-retail",
         why="Net purchases of US stocks and US-listed ETFs settled through Korean brokers: dollars bought against KRW. "
             "Mostly individuals, but institutions that settle through the depository are in it. Dated by settlement, "
             "one weekday after the US trade, so the dollar buying came earlier; money already held in dollars needs no "
             "new KRW sale. US bonds and other countries are not included. To 16 Nov 2026 the line is KSD's total for "
             "all US stocks. From 17 Nov it is the 50 most-traded names, a guide to direction more than size: earlier in "
             "2026 their 20-day sum had a 0.94 correlation with the total and missed it by $0.6bn on average, $2.3bn "
             "at worst. 26 Nov is set so that November matches KSD's published month."),
    dict(id="kr_inst_kospi", name="Korean institutions in KOSPI", country="Korea", ccy="KRW", src="kospi",
         key="institutional", freq="daily", fx_sign=0,
         source="KRX + Nextrade via Naver Pay Securities (investor trend)", url="https://stock.naver.com/market/stock/kr/trend/trader",
         why="Domestic institutions incl. NPS and funds: the rebalancing side; not an FX flow itself."),
    dict(id="tw_foreign", name="Foreigners on the TWSE", country="Taiwan", ccy="TWD", src="twse", key="foreign",
         freq="daily", fx_sign=1, source="TWSE (BFI82U, foreign investors incl. dealers)",
         url="https://www.twse.com.tw/en/trading/foreign/bfi82u.html",
         why="Foreign net buying of Taiwan stocks, dominated by TSMC and AI names: the main daily driver of USDTWD. "
             "Lifer hedging and exporter conversion are not in it."),
    dict(id="hk_southbound", name="Mainland buying of HK stocks (southbound)", country="Hong Kong", ccy="HKD",
         src="hk", key="south", freq="daily", fx_sign=1,
         source="HKEX Stock Connect daily statistics, Shanghai + Shenzhen southbound (via Eastmoney)",
         url="https://www.hkex.com.hk/Mutual-Market/Stock-Connect/Statistics/Historical-Daily?sc_lang=en",
         why="Mainland investors buying Hong Kong stocks: the largest steady buyer of HK equity since 2023, and a "
             "flow of RMB into HKD assets (HKD liquidity, HIBOR). Settles in HKD or RMB, so the FX effect on the peg is "
             "indirect; read it as equity demand. China's northbound net is no longer published (since Aug 2024)."),
    dict(id="vn_foreign", name="Foreigners on HOSE (Vietnam)", country="Vietnam", ccy="VND", src="vn", key="foreign",
         freq="daily", fx_sign=1, source="HOSE foreign trading via VNDirect (matches CafeF daily report)",
         url="https://s.cafef.vn/du-lieu/giao-dich-nha-dau-tu-nuoc-ngoai.chn",
         why="Foreign net buying of Ho Chi Minh City listed stocks (frontier market; index-upgrade flows show up "
             "here). Matters for USDVND alongside the SBV's managed band."),
    dict(id="ph_foreign", name="Foreigners on the PSE (Philippines)", country="Philippines", ccy="PHP", src="ph",
         key="foreign", freq="daily", fx_sign=1,
         source="PSE weekly report, Daily Foreign Transactions (net foreign buying), posted each Friday",
         url="https://www.pse.com.ph/market-report/",
         why="Foreign net buying of Philippine stocks. Daily numbers, but PSE posts them once a week (Friday "
             "evening), so this line is up to a week behind by design. Small market: read the 20- and 60-day sums."),
    dict(id="in_fpi_equity", name="FPI into Indian equity", country="India", ccy="INR", src="nsdl", key="equity",
         freq="daily", fx_sign=1, source="NSDL daily trends in FPI investments (USD as NSDL converts)",
         url="https://www.fpi.nsdl.co.in/web/Reports/Latest.aspx",
         why="Custodian-confirmed trades, dated by the day they were done. NSDL prints them in the next session's report, "
             "so its own date is one session later. Primary market and others include off-exchange activity."),
    dict(id="in_fpi_debt", name="FPI into Indian debt", country="India", ccy="INR", src="nsdl", key="debt",
         freq="daily", fx_sign=1, source="NSDL daily trends in FPI investments (General, VRR, FAR)",
         url="https://www.fpi.nsdl.co.in/web/Reports/Latest.aspx",
         why="Foreign flow into Indian bonds, mostly FAR (index-eligible G-secs): the index-inclusion channel. "
             "Lumpy around index rebalances and coupon dates. Dated by trading day, one session before NSDL's report."),
    dict(id="jp_nonres_equity", name="Foreigners in Japanese stocks", country="Japan", ccy="JPY", src="mof",
         key="nonres_equity", freq="weekly", fx_sign=1,
         source="MOF weekly international transactions in securities (designated major investors)",
         url="https://www.mof.go.jp/english/policy/international_policy/reference/itn_transactions_in_securities/index.htm",
         why="Non-residents' net purchases of Japanese equity and fund shares. Much of it is currency-hedged, so it "
             "is weaker for JPY than the size suggests."),
    dict(id="jp_nonres_bonds", name="Foreigners in Japanese long bonds", country="Japan", ccy="JPY", src="mof",
         key="nonres_bonds", freq="weekly", fx_sign=1,
         source="MOF weekly international transactions in securities (designated major investors)",
         url="https://www.mof.go.jp/english/policy/international_policy/reference/itn_transactions_in_securities/index.htm",
         why="Non-residents' net purchases of JGBs and other long-term Japanese debt; often FX-hedged basis trades."),
    dict(id="jp_res_equity", name="Japanese buying foreign stocks", country="Japan", ccy="JPY", src="mof",
         key="res_equity", freq="weekly", fx_sign=-1,
         source="MOF weekly international transactions in securities (designated major investors)",
         url="https://www.mof.go.jp/english/policy/international_policy/reference/itn_transactions_in_securities/index.htm",
         why="Residents' net purchases of foreign equity and funds: NISA and investment trusts (toshin), mostly "
             "unhedged, so a steady JPY outflow."),
    dict(id="jp_res_bonds", name="Japanese buying foreign long bonds", country="Japan", ccy="JPY", src="mof",
         key="res_bonds", freq="weekly", fx_sign=-1,
         source="MOF weekly international transactions in securities (designated major investors)",
         url="https://www.mof.go.jp/english/policy/international_policy/reference/itn_transactions_in_securities/index.htm",
         why="Residents' net purchases of foreign long-term bonds: lifers, banks and pension funds. Hedge ratios vary "
             "with the FX-hedge cost, so read with USDJPY carry."),
]
# Freshness (Codex P1, 16 Dec): each series is compared with the latest session its publisher should have printed
# by now, not a blanket grace period. venue = exchange calendar (python-holidays financial calendars) plus the days
# this job itself found closed; ready = SGT hour:minute after which that day's print is out.
# Korea is KRX + Nextrade: NXT's after-market runs to 20:00 KST (19:00 SGT), so a day is complete from 19:30 SGT.
VENUE = dict(kospi=("XKRX", (19, 30)), kosdaq=("XKRX", (19, 30)), twse=("XTAI", (16, 30)), nsdl=("XNSE", (21, 0)),
             hk=(("XHKG", "XSHG"), (17, 30)), vn=("XSTC", (17, 0)), ph=("XPHS", (19, 0)),
             ksd=((), (12, 0)))       # KSD settles every weekday; due by noon the day after (our estimate)
PH_START = (2023, 1)                  # PSE weekly reports: ISO year and week of the first one read
PH_CASH_WEEKS = 14                    # refresh published denominators without adding raw amounts to carry
# Exceptional exchange closures outside XTAI (TWSE press releases).
# https://www.twse.com.tw/staticFiles/news/news/tsecnews/8a8216d69ef76943019f46cbd3fd0112.pdf
# https://www.twse.com.tw/staticFiles/news/news/tsecnews/8a8216d6a0fa351b01a16385573a0204.pdf
CASH_CLOSURES = {"twse": {"2026-07-10", "2026-10-23"}}
PH_CAP = 80                           # weekly PDFs read per run for backfill   # southbound trades only when HK and Shanghai are open
BULK_START = "2019-01-02"             # full-history sources fetched whole every run (Hong Kong, Vietnam)
BULK = dict(kospi=lambda since: S.naver_bulk("KOSPI", since), kosdaq=lambda since: S.naver_bulk("KOSDAQ", since),
            hk=S.hk_southbound, vn=S.vn_foreign)
MOF_READY = (3, (9, 0))               # Thursday 09:00 SGT (08:50 JST + margin) for the week ending the Saturday before
FX_SYM = dict(KRW="KRW=X", TWD="TWD=X", JPY="JPY=X", INR="INR=X", HKD="HKD=X", VND="VND=X", PHP="PHP=X")
GAPS = [
    "Korean buying of foreign bonds and of stocks outside the US: SEIBro has blocked every non-Korean IP address since "
    "about Nov 2026, and the KSD API on data.go.kr needs a service key. US stocks were 95% of the turnover in January to October 2026.",
    "China northbound (foreigners buying A-shares): HKEX stopped publishing daily net buying in Aug 2024; only "
    "turnover is out, so no flow line.",
    "Thailand: SET sells its investor-type data (paid API). Indonesia (IDX) and Malaysia (Bursa) block servers "
    "outside a browser (Cloudflare), including GitHub's.",
]


# ---------------------------------------------------------------- carry and fetch
def now_sgt():
    return dt.datetime.now(SGT)


def ready_passed(src, now):
    hh, mm = VENUE[src][1]
    return (now.hour, now.minute) >= (hh, mm)


def is_session(src, d, closed):
    cals = VENUE[src][0]
    cals = (cals,) if isinstance(cals, str) else cals
    return (d.weekday() < 5 and d.isoformat() not in closed
            and not any(d in holidays.financial_holidays(c, years=d.year) for c in cals))


def expected_asof(src, now, closed):
    """Latest date whose print should be out by now (SGT): a session day of the venue, today only after its ready
    time. MOF: the Saturday ending the week published on the most recent Thursday at or before now."""
    if src == "mof":
        d = now.date()
        while d.weekday() != MOF_READY[0] or (d == now.date() and (now.hour, now.minute) < MOF_READY[1]):
            d -= dt.timedelta(days=1)
        return d - dt.timedelta(days=(d.weekday() - 5) % 7)          # Saturday before that Thursday
    d = now.date() if ready_passed(src, now) else now.date() - dt.timedelta(days=1)
    if src == "ksd":                  # the day before's settlements
        d -= dt.timedelta(days=1)
    if src == "ph":                   # PSE posts the week's days on Friday evening: last session up to that Friday
        while d.weekday() != 4:
            d -= dt.timedelta(days=1)
    while not is_session(src, d, closed):
        d -= dt.timedelta(days=1)
    return d


def next_cash_print(src, expected, closed):
    """First publisher cutoff after the expected trading date, in Singapore."""
    if src == "ph":
        d = expected + dt.timedelta(weeks=1, days=4-expected.weekday())
    else:
        d = expected + dt.timedelta(days=1)
        while not is_session(src, d, closed):
            d += dt.timedelta(days=1)
    if src == "ksd":
        d += dt.timedelta(days=1)
    return dt.datetime.combine(d, dt.time(*VENUE[src][1]), SGT).isoformat()


def next_print(src, now, closed):
    """When this publisher's next print is due (SGT). The watchdog re-runs the job once it passes: GitHub starts the
    four scheduled runs hours late or not at all."""
    if src != "mof":
        return next_cash_print(src, expected_asof(src, now, closed), closed)
    d = now.date()
    while d.weekday() != MOF_READY[0] or (d == now.date() and (now.hour, now.minute) >= MOF_READY[1]):
        d += dt.timedelta(days=1)
    return dt.datetime.combine(d, dt.time(*MOF_READY[1]), SGT).isoformat()


def overdue(src, as_of, expected, closed):
    """Sessions (weeks for MOF) the publisher should have printed after as_of, up to expected."""
    a = dt.date.fromisoformat(as_of)
    if expected <= a:
        return 0
    if src == "mof":
        return (expected - a).days // 7
    n, d = 0, a + dt.timedelta(days=1)
    while d <= expected:
        n += is_session(src, d, closed)
        d += dt.timedelta(days=1)
    return n


def weekdays(a, b):
    d = a
    while d <= b:
        if d.weekday() < 5:
            yield d
        d += dt.timedelta(days=1)


def _parse_previous(body):
    """Reject an empty response or a different JSON file, even on HTTP 200."""
    state = json.loads(body)
    raw = state.get("raw") if isinstance(state, dict) else None
    # These histories are refreshed in batches. Rebuilding from an empty
    # source map could silently discard older sessions on a successful run.
    if not isinstance(raw, dict) or not all(raw.get(src) for src in ("twse", "ph", "nsdl")):
        raise ValueError("Missing incremental history")
    for rows in raw.values():
        if not isinstance(rows, dict) or any(not isinstance(row, dict) for row in rows.values()):
            raise ValueError("Invalid source history")
    if (not isinstance(state.get("closed_days"), dict) or not isinstance(state.get("nsdl_months"), list)
            or not isinstance(state.get("panels"), dict)):
        raise ValueError("Invalid Asia flows carry")
    return state


def load_previous(path):
    """Retry the published carry only. A local replay must use its specified file."""
    attempts = 1 if path is not None else 3
    for attempt in range(attempts):
        try:
            if path is not None:
                return _parse_previous(pathlib.Path(path).read_bytes())
            with urllib.request.urlopen(urllib.request.Request(PREV_URL, headers=S.UA), timeout=60) as r:
                return _parse_previous(r.read())
        except (OSError, http.client.HTTPException, ValueError) as exc:
            reason = type(exc).__name__
            if attempt + 1 == attempts:
                raise RuntimeError(f"Asia flows carry unavailable ({reason}). Publication stopped.") from None
            delay = 2 ** (attempt + 1)
            print(f"Asia flows carry read failed ({reason}). Retrying in {delay}s.", file=sys.stderr)
            time.sleep(delay)


def per_day(name, raw, done, today, fetch):
    """Fill raw[date] for weekdays START..today: the last REFRESH_DAYS weekdays every run, then the newest missing
    days first, up to CAP[name] requests. done holds dates already known to be non-trading days."""
    # Codex P1 (16 Dec): today's session is read only after its publication cutoff. Before it, Naver/TWSE can hold
    # intraday partial flows, which must not enter completed-day figures; a partial row carried by mistake is dropped.
    if today == now_sgt().date() and not ready_passed(name, now_sgt()):
        raw.pop(today.isoformat(), None)
        today -= dt.timedelta(days=1)
    days = list(weekdays(START, today))
    recent = days[-REFRESH_DAYS:]
    missing = [d for d in reversed(days[:-REFRESH_DAYS]) if d.isoformat() not in raw and d.isoformat() not in done]
    # Recheck the trading-scope notes of legacy rows without starving the existing backfill.
    checks = [d for d in reversed(days[:-REFRESH_DAYS]) if name == "twse" and
              (today - d).days <= 400 and d.isoformat() in raw and not raw[d.isoformat()].get("_scope")][:16]
    todo = recent + checks + missing[:max(0, CAP[name] - len(recent) - len(checks))]
    n_ok, n_err = 0, 0
    empty = []
    for d in todo:
        if name == "twse" and d.isoformat() in raw:
            # A failed refresh or withdrawn row must not inherit yesterday's match.
            raw[d.isoformat()].pop("_scope", None)
        try:
            v = fetch(d)
        except Exception as e:  # noqa: BLE001
            n_err += 1
            print(f"{name} {d}: {type(e).__name__}: {str(e)[:120]}", file=sys.stderr)
            if n_err >= 8 and n_ok == 0:
                raise RuntimeError(f"{name}: {n_err} failures in a row") from e
            if "security page" in str(e):         # TWSE firewall: stop for this run, carry what we have
                break
            time.sleep(PAUSE[name] * 4)
            continue
        if v is None:
            empty.append(d)
        else:
            raw[d.isoformat()] = v
            done.discard(d.isoformat())
        n_ok += 1
        time.sleep(PAUSE[name])
    if n_ok == 0 and n_err:
        raise RuntimeError(f"{name}: every request failed this run ({n_err})")
    # Keep the same closure rule as the bulk feeds. At the leading edge an
    # expected but unpublished session must still count as BEHIND.
    through = max(raw, default="")
    for d in empty:
        key = d.isoformat()
        if key not in raw and (key < through or not is_session(name, d, set())):
            done.add(key)
        else:
            done.discard(key)
    return sum(d.isoformat() not in raw and d.isoformat() not in done for d in missing)


def nsdl_fill(raw, today, months_done):
    """India: the archive returns a whole month per request, so backfill every missing month at once; refresh the
    current and previous month and the Latest page every run."""
    months = []
    m = dt.date(START.year, START.month, 1)
    while m <= today:
        months.append(m)
        m = dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    legacy = {d[:7]: str(row.get("nsdl_recheck", "")) for d, row in raw.items() if row.get("nsdl_v2") is not True}
    revisit = []
    for m in reversed(months):
        key = m.strftime("%Y-%m")
        recent = m >= dt.date(today.year, today.month, 1) - dt.timedelta(days=31)
        last = min(today, dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1) - dt.timedelta(days=1))
        if key in months_done and not recent:
            if key in legacy:
                revisit.append(last)
            continue
        got = {d: v for d, v in S.nsdl_month(last).items() if d[:7] == key and d <= str(last)}
        raw.update(got)
        if got and not recent:
            months_done.add(key)
        time.sleep(1.0)
    raw.update({d: v for d, v in S.nsdl_latest().items() if d <= str(today)})
    # Older carries may include the mutual-funds subtotal in debt. Re-read
    # bounded batches after refreshing today's inputs. Never infer the split.
    # A month with withdrawn dates must not monopolise every later batch.
    for last in sorted(revisit, key=lambda d: legacy[str(d)[:7]])[:4]:
        try:
            time.sleep(1)
            got = S.nsdl_month(last, recheck=True)
            raw.update({d: v for d, v in got.items() if d[:7] == str(last)[:7] and d <= str(last)})
            for d, row in raw.items():
                if d[:7] == str(last)[:7] and row.get("nsdl_v2") is not True:
                    row["nsdl_recheck"] = str(today)
        except Exception as exc:
            print(f"NSDL archive recheck deferred ({type(exc).__name__})", file=sys.stderr)
            break


def ph_fill(raw, done, today):
    """Read the current report, the last PH_CASH_WEEKS and missing weeks newest first up to the existing cap.
    done["ph_weeks"] holds weeks already read. A posted week's holidays go into done["ph"]."""
    weeks, d = [], dt.date.fromisocalendar(*PH_START, 1)
    while d <= today:
        weeks.append(d.isocalendar()[:2])
        d += dt.timedelta(days=7)
    have = done.setdefault("ph_weeks", set())
    recent = weeks[-2:]
    refresh = weeks[-(PH_CASH_WEEKS+1):-2]
    todo = recent + [w for w in reversed(weeks[:-2]) if w in refresh or f"{w[0]}-W{w[1]:02d}" not in have][:PH_CAP]
    n_ok = n_err = 0
    for wy, wk in todo:
        try:
            got = S.pse_week(wy, wk)
        except Exception as e:  # noqa: BLE001
            n_err += 1
            print(f"ph {wy}-W{wk}: {type(e).__name__}: {str(e)[:120]}", file=sys.stderr)
            continue
        n_ok += 1
        if got is None:
            continue                               # not posted (yet, or ever): the freshness check says so
        rows, closed = got
        raw.update(rows)
        c = done.setdefault("ph", set())
        c |= closed
        c -= set(rows)
        if (wy, wk) not in recent:
            have.add(f"{wy}-W{wk:02d}")
        time.sleep(0.3)
    if n_ok == 0 and n_err:
        raise RuntimeError(f"ph: every request failed this run ({n_err})")
    return max(0, sum(1 for w in weeks[:-2] if f"{w[0]}-W{w[1]:02d}" not in have))


def fetch_all(prev, today):
    raw = {k: dict(v) for k, v in (prev.get("raw") or {}).items()}
    # Only the new NSDL pull may supply route splits.
    raw["nsdl"] = {d: {k: v for k, v in row.items() if k not in ("_equity", "_debt")}
                   for d, row in raw.get("nsdl", {}).items()}
    for d in prev.get("twse_proof", {}):
        if d in raw.get("twse", {}):
            raw["twse"][d] = dict(raw["twse"][d], _scope=True)
    done = {k: set(v) for k, v in (prev.get("closed_days") or {}).items()}
    nsdl_months = set(prev.get("nsdl_months") or [])
    errors, backlog = {}, {}
    for name, fn in (("twse", S.twse_day),):
        r, c = raw.setdefault(name, {}), done.setdefault(name, set())
        try:
            backlog[name] = per_day(name, r, c, today, fn)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            errors[name] = f"{type(e).__name__}: {str(e)[:160]}"
    for name, fn in BULK.items():
        try:
            got = fn(BULK_START)
            r = raw.setdefault(name, {})
            r.update(got)
            if today == now_sgt().date() and not ready_passed(name, now_sgt()):
                r.pop(today.isoformat(), None)            # never a partial session (Codex P1)
            # Closure evidence (Codex P1): a weekday the source lists no record for at all, inside the fetched range,
            # is a closed day (holidays, typhoons, Connect closures). A listed day with a null or partial value is
            # kept with None and counts as a missing session.
            c = done.setdefault(name, set())
            c -= set(r)
            last = max(r)
            for d in weekdays(dt.date.fromisoformat(BULK_START), dt.date.fromisoformat(last)):
                if d.isoformat() not in r:
                    c.add(d.isoformat())
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            errors[name] = f"{type(e).__name__}: {str(e)[:160]}"
    try:
        backlog["ph"] = ph_fill(raw.setdefault("ph", {}), done, today)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        errors["ph"] = f"{type(e).__name__}: {str(e)[:160]}"
    try:
        through = min(today, expected_asof("nsdl", now_sgt(), set()))
        nsdl_fill(raw.setdefault("nsdl", {}), through, nsdl_months)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        errors["nsdl"] = f"{type(e).__name__}: {str(e)[:160]}"
    try:
        raw["mof"] = S.mof_weekly()
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        errors["mof"] = f"{type(e).__name__}: {str(e)[:160]}"
    try:
        S.ksd_us(raw.setdefault("ksd", {}), today - dt.timedelta(days=1))
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        errors["ksd"] = f"{type(e).__name__}: {str(e)[:160]}"
    try:
        S.bok_households(raw.setdefault("bok", {}), today)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        errors["bok"] = f"{type(e).__name__}: {str(e)[:160]}"
    fx = {}
    for ccy, sym in FX_SYM.items():
        try:
            fx[ccy] = S.yahoo_fx(sym)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            errors[f"fx_{ccy}"] = f"{type(e).__name__}: {str(e)[:160]}"
            fx[ccy] = {}  # Never convert a new flow with a failed feed.
    return raw, {k: sorted(v) for k, v in done.items()}, sorted(nsdl_months), fx, errors, backlog


# ---------------------------------------------------------------- statistics
USD_SRC = ("nsdl", "ksd")               # publishers that give USD mn
FX_MAX_AGE = 5                         # calendar days between a flow date and the FX close used to convert it


def fx_date(fx, day):
    """Date of the completed FX observation, capped at FX_MAX_AGE calendar days."""
    keys = fx.get("_keys")
    if keys is None:
        keys = fx["_keys"] = sorted(k for k in fx if not k.startswith("_"))
    i = bisect.bisect_right(keys, day) - 1
    if i < 0 or (dt.date.fromisoformat(day) - dt.date.fromisoformat(keys[i])).days > FX_MAX_AGE:
        return None
    return keys[i]


def fx_at(fx, day):
    """No conversion if the last available close is too old."""
    stamp = fx_date(fx, day)
    return fx[stamp] if stamp else None


def to_usd(spec, raw, fx):
    """USD mn by date, sorted."""
    rows = raw.get(spec["src"]) or {}
    out = []
    for d in sorted(rows):
        if spec["src"] == "nsdl" and spec["key"] == "debt" and rows[d].get("nsdl_v2") is not True:
            continue
        v = rows[d].get(spec["key"]) if isinstance(rows[d], dict) else None
        if v is None:
            continue
        if spec["src"] in USD_SRC:
            usd = v                                   # already USD mn
        else:
            rate = fx_at(fx.get(spec["ccy"]) or {}, d)
            if not rate:
                continue
            if spec["src"] in ("kospi", "kosdaq", "mof"):
                usd = v * 100.0 / rate                # 100m local units -> USD mn
            elif spec["src"] == "hk":
                usd = v / rate                        # HKD mn -> USD mn
            elif spec["src"] == "ph":
                usd = v / rate / 1000.0               # PHP thousand -> USD mn
            else:
                usd = v / rate / 1e6                  # TWD, VND -> USD mn
        out.append((d, round(usd, 2)))
    return out


def align(spec, rows, closed, nsdl_dates=()):
    """Codex P1 (16 Dec): put each series on its publisher's session calendar from its first to its last row, with
    None where a session is missing (a failed request, a failed FX conversion), so rolling windows never treat the
    remaining rows as consecutive. NSDL uses the trading days it reported, including unverified rows. Returns
    (rows, n_missing)."""
    if not rows:
        return rows, 0
    have = dict(rows)
    if spec["src"] == "nsdl":
        # Preserve a missing subtotal or an unchecked legacy report as a
        # gap. A rolling window or YTD cannot jump over an affected date.
        days = sorted(d for d in set(nsdl_dates) | set(have) if d <= rows[-1][0])
        return [(d, have.get(d)) for d in days], len(days) - len(have)
    a, b = dt.date.fromisoformat(rows[0][0]), dt.date.fromisoformat(rows[-1][0])
    if spec["src"] == "mof":
        # The MOF weekly file includes the Saturday straddling New Year.
        exp = [(a + dt.timedelta(weeks=i)).isoformat() for i in range((b - a).days // 7 + 1)]
    else:
        exp = [d.isoformat() for d in weekdays(a, b) if is_session(spec["src"], d, closed)]
    days = sorted(set(exp) | set(have))
    out = [(d, have.get(d)) for d in days]
    return out, sum(1 for _, v in out if v is None)


def pct_rank(vals, x):
    if not vals:
        return None
    below = sum(1 for v in vals if v < x)
    equal = sum(1 for v in vals if v == x)
    return round(100.0 * (below + 0.5 * equal) / len(vals), 1)


def rolling(vals, n):
    """Sum of the last n sessions; None when the window is short or holds a missing session."""
    out = []
    for i in range(len(vals)):
        w = vals[i - n + 1:i + 1] if i >= n - 1 else None
        out.append(round(sum(w), 2) if w is not None and None not in w else None)
    return out


# Extra rolling sums the chart can show, in sessions or weeks. 3 months is the table's long window.
CHART_SUMS = dict(daily=dict(s5=5, s10=10, m3=60, m6=120, y1=250), weekly=dict(s10=2, m3=13, m6=26, y1=52))


def running_ytd(d, v):
    """Cumulative sum from each 1 January. None from a missing session to the year end, and for a year the history
    does not cover from its first days."""
    out, year, total = [], None, None
    for day, x in zip(d, v):
        if day[:4] != year:
            year = day[:4]
            total = 0.0 if out or day <= f"{year}-01-10" else None
        total = None if total is None or x is None else total + x
        out.append(None if total is None else round(total, 1))
    return out


def stats(spec, rows, fx, today, closed=frozenset()):
    if not rows:
        return None
    d = [r[0] for r in rows]
    v = [r[1] for r in rows]
    short, mid, long_ = (5, 20, 60) if spec["freq"] == "daily" else (1, 4, 13)
    r_short, r_mid, r_long = rolling(v, short), rolling(v, mid), rolling(v, long_)
    shorts = [x for x in r_short if x is not None]
    mids = [x for x in r_mid if x is not None]
    longs = [x for x in r_long if x is not None]
    last = d[-1]
    y = int(last[:4])
    # YTD only when the history reaches the year's first week (not during the first backfill runs).
    def total(sel):
        xs = [x for dd, x in rows if sel(dd)]
        if not xs or None in xs:
            return None
        # align() fills interior gaps only. If the first observation is in
        # this YTD, check for any earlier session missing from the prefix.
        if sel(d[0]) and spec["src"] != "nsdl":
            first = dt.date.fromisoformat(d[0])
            start = first.replace(month=1, day=1)
            if spec["src"] == "mof":
                if first > start + dt.timedelta(days=(5 - start.weekday()) % 7):
                    return None
            elif any(is_session(spec["src"], day, closed) for day in weekdays(start, first - dt.timedelta(days=1))):
                return None
        return round(sum(xs), 1)
    ytd = total(lambda dd: dd[:4] == str(y)) if d[0] <= f"{y}-01-10" else None
    cut = f"{y - 1}{last[4:]}"
    ytd_prev = total(lambda dd: dd[:4] == str(y - 1) and dd <= cut) if d[0] <= f"{y - 1}-01-15" else None
    streak = 0
    sign = (v[-1] > 0) - (v[-1] < 0)
    for x in reversed(v):
        if x is not None and sign and ((x > 0) - (x < 0)) == sign:
            streak += 1
        else:
            break
    fxc = start = None
    f = fx.get(spec["ccy"]) or {}
    end = fx_date(f, last) if f else None
    if len(d) > mid and f:
        start = fx_date(f, d[-mid - 1])
        a, b = f.get(start), f.get(end)
        if a and b:
            fxc = round((b / a - 1) * 100, 2)          # % change in local per USD: + = local currency weaker
    n_hist = min(len(d), 260 if spec["freq"] == "daily" else 156)
    sums = {k: rolling(v, n)[-n_hist:] for k, n in CHART_SUMS[spec["freq"]].items()}
    sums["ytd"] = running_ytd(d, v)[-n_hist:]
    return dict(
        as_of=last, last=v[-1], sum_short=r_short[-1], sum_mid=r_mid[-1], sum_long=r_long[-1],
        n_short=short, n_mid=mid, n_long=long_,
        pct_short=pct_rank(shorts, r_short[-1]) if r_short[-1] is not None else None,
        pct_mid=pct_rank(mids, r_mid[-1]) if r_mid[-1] is not None else None,
        pct_long=pct_rank(longs, r_long[-1]) if r_long[-1] is not None else None,
        pct_last=pct_rank([x for x in v if x is not None], v[-1]), hist_start=next(day for day, x in rows if x is not None),
        n_obs=sum(1 for x in v if x is not None), ytd=ytd, ytd_prev=ytd_prev,
        streak=streak * sign, fx_chg_mid=fxc,
        fx_window_start=start, fx_window_end=end,
        fx_conversion_date=end if spec["src"] not in USD_SRC else None,
        hist=dict(d=d[-n_hist:], v=v[-n_hist:], mid=r_mid[-n_hist:], sums=sums),
    )


def fmt_usd(x):
    if x is None:
        return "n/a"
    if 0 < abs(x) < 1:
        return f"{x:+.2f}m"
    return f"{x / 1000:+.2f}bn" if abs(x) >= 1000 else f"{x:+.0f}m"


def ordinal(p):
    if p is None:
        return "n/a"
    n = int(round(p))
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def read(spec, st):
    unit = "days" if spec["freq"] == "daily" else "weeks"
    s = (f"{fmt_usd(st['sum_mid'])} over {st['n_mid']} {unit} ({ordinal(st['pct_mid'])} pct since "
         f"{st['hist_start'][:7]}), {fmt_usd(st['sum_long'])} over {st['n_long']} ({ordinal(st['pct_long'])} pct); "
         f"latest {fmt_usd(st['last'])} ({ordinal(st['pct_last'])} pct)")
    if st["streak"] and abs(st["streak"]) >= 3:
        s += f", {abs(st['streak'])} {unit} of {'buying' if st['streak'] > 0 else 'selling'} in a row"
    if st["ytd"] is not None:
        s += (f". YTD {fmt_usd(st['ytd'])} vs {fmt_usd(st['ytd_prev'])} same point last year"
              if st["ytd_prev"] is not None else ". No comparison, prior YTD unavailable")
    if st.get("fx_conversion_date") and st["fx_conversion_date"] != st["as_of"]:
        s += f". Latest USD conversion uses the {st['fx_conversion_date']} FX close"
    if st["fx_chg_mid"] is not None and spec["fx_sign"]:
        c = st["fx_chg_mid"]
        s += f". USD/{spec['ccy']} {c:+.2f}% from {st['fx_window_start']} to {st['fx_window_end']}"
        if c and st["sum_mid"]:
            agree = st["sum_mid"] * spec["fx_sign"] * c < 0
            s += " (flow and currency agree)" if agree else " (currency moved against the flow)"
    return s


def bok_check(rows):
    """One sentence: the newest months of the Bank of Korea line, ranked against every month since 2007."""
    if not rows:
        return ""
    months = sorted(rows)
    v = [rows[m]["hh"] for m in months]
    prev = f" after {fmt_usd(v[-2])} in {months[-2]}" if len(v) > 1 else ""
    return (f". Bank of Korea check, households and firms buying foreign stocks: {fmt_usd(v[-1])} in {months[-1]}{prev} "
            f"({ordinal(pct_rank(v, v[-1]))} pct of months since {months[0][:4]})")


def _prior_panel(prev, spec, raw, closed):
    """Permit an aggregate carry only if all source observations and closures
    through its endpoint still match. Newer trades remain unconverted."""
    item = (prev.get("panels") or {}).get(spec["id"])
    if not item:
        return None
    src, end = spec["src"], item["stats"]["as_of"]
    def inputs(rows, dates):
        return ({k:v for k,v in rows.get(src, {}).items() if k <= end},
                {k for k in dates.get(src, []) if k <= end})
    prior = inputs(prev.get("raw", {}), prev.get("closed_days", {}))
    return item if end in prior[0] and prior == inputs(raw, closed) else None


def collect_cash(raw, today, proofs=None):
    """Extract temporary local turnover before comparing or writing the public carry."""
    cash = {src: {d: row.pop("_cash") for d, row in raw.get(src, {}).items() if "_cash" in row}
            for src in ("kospi", "kosdaq", "ph")}
    tw = raw.get("twse", {})
    checked = sorted(d for d, row in tw.items() if row.pop("_scope", False))
    floors = {d: row.pop("_floor", None) for d, row in tw.items()}
    if proofs is None:
        proofs = {}
    prior = proofs.copy()
    proofs.clear()
    cash["twse"] = {}
    months = {d[:7]: d for d in checked if d <= str(today)}
    for month in sorted(months, reverse=True)[:13]:
        time.sleep(PAUSE["twse"])
        try:
            cash["twse"].update(S.twse_cash(dt.date.fromisoformat(months[month])))
        except Exception as e:  # a refused denominator never interrupts the USD panels
            print(f"TWSE turnover {month} unavailable ({type(e).__name__})", file=sys.stderr)
            break
    # Keep dates from either feed, including a market print without a BFI82U
    # report. Revalidate gross foreign purchases AND sales, or an exact prior
    # match of this dated net and cash total. Never archive the turnover.
    for d in checked:
        value = cash["twse"].get(d)
        if value is None or not math.isfinite(value) or value <= 0:
            if d in prior and floors[d] is None:
                proofs[d] = prior[d]
            continue
        key = hashlib.sha256(f"{d}/{tw[d]['foreign']}/{value}".encode()).hexdigest()
        if (floors[d] is not None and floors[d] <= value) or (floors[d] is None and prior.get(d) == key):
            proofs[d] = key
    cash["twse"] = {d: v if d in proofs else None for d, v in cash["twse"].items()}
    return cash, sorted(proofs)


def cash_share(src, days, raw, cash):
    """Ratio of sums on complete local sessions. No dollar conversion or cross-regime windows."""
    if src in ("twse", "ph"):
        groups = [("TWSE" if src == "twse" else "PSE", days)]
    else:
        groups = [("KRX", [d for d in days if d < S.NXT_START]),
                  ("KRX + NXT", [d for d in days if d >= S.NXT_START])]
    out = []
    for venue, dates in groups:
        if not dates:
            continue
        pairs = []
        for d in dates:
            net, total = raw.get(d, {}).get("foreign"), cash.get(d)
            valid = (net is not None and total is not None and math.isfinite(net)
                     and math.isfinite(total) and total > 0 and abs(net) <= total)
            pairs.append((net, total) if valid else None)
        windows = []
        for n in (1, 5, 20, 60):
            sample, latest = [], None
            for i in range(n, len(dates) + 1):
                w = pairs[i-n:i]
                if None in w:
                    continue
                ratio = sum(a for a, _ in w) / sum(b for _, b in w)
                sample.append(ratio)
                if i == len(dates):
                    latest = ratio
            ranked = len(sample) > 1 and latest is not None
            windows.append(dict(days=n, start=dates[-n] if len(dates) >= n else None,
                                valid=len(sample), possible=max(0, len(dates) - n + 1),
                                share=round(latest, 8) if ranked else None,
                                pct=pct_rank(sample, latest) if ranked else None))
        out.append(dict(venue=venue, first=dates[0], end=dates[-1], windows=windows))
    return out


def cash_days(src, rows, cash):
    """A missing report is not proof of a market holiday. Check the official calendar too."""
    start, end = (dt.date.fromisoformat(rows[i][0]) for i in (0, -1))
    if src == "twse":
        start = max(start, end - dt.timedelta(days=365))
    if src == "ph":
        start = max(start, end - dt.timedelta(weeks=PH_CASH_WEEKS-1, days=end.weekday()))
    holidays_ = holidays.financial_holidays(VENUE[src][0], years=range(start.year, end.year + 1))
    days = {str(d) for d in weekdays(start, end) if d not in holidays_}
    days -= CASH_CLOSURES.get(src, set())
    prints = {d for d, x in rows if x is not None} | cash.keys()
    return sorted(days | {d for d in prints if str(start) <= d <= str(end)})


def build(prev, today=None, *, load_context=None):
    now = now_sgt().astimezone(dt.timezone.utc)
    if today is None and load_context is None:
        load_context = C.download  # dated replays must inject their own publisher snapshots
    today = today or now.astimezone(SGT).date()
    raw, closed, months, fx, errors, backlog = fetch_all(prev, today)
    cutoff = min(now, dt.datetime.combine(today, dt.time.max, SGT))
    context = {}
    if any(s["id"] in C.PANELS for s in SERIES):
        context = C.collect(cutoff, raw.get("nsdl", {}), errors, CASH_CLOSURES["twse"], load_context)
    proofs = dict(prev.get("twse_proof", {}))
    cash, checked = collect_cash(raw, today, proofs)
    if "twse" in closed:
        closed["twse"] = sorted(set(closed["twse"]) - cash["twse"].keys())
    panels, derived = [], {}
    for spec in SERIES:
        meta = {k: spec[k] for k in ("id", "name", "country", "ccy", "freq", "fx_sign", "source", "url", "why")}
        meta["next_print_at"] = next_print(spec["src"], now.astimezone(SGT), set(closed.get(spec["src"], [])))
        if spec["id"] in context:
            meta["context"] = context[spec["id"]]
        failed_fx = errors.get(f"fx_{spec['ccy']}")
        needs_fx = spec["src"] not in USD_SRC
        err = "; ".join(e for e in (errors.get(spec["src"]), failed_fx) if e) or None
        prior = _prior_panel(prev, spec, raw, closed) if failed_fx and needs_fx else None
        if prior:
            st, n_miss, recent = prior["stats"], prior["missing"], prior["recent"]
            err += f"; FX unavailable, carried panel through {st['as_of']}"
        else:
            amounts = to_usd(spec, raw, fx)
            if spec["src"] == "nsdl":
                through = min(today, expected_asof("nsdl", now.astimezone(SGT), set()))
                amounts = [(C.trade_day(d), v) for d, v in amounts if d <= str(through)]
                if spec["key"] == "debt":
                    unverified = sum(row.get("nsdl_v2") is not True for row in raw.get("nsdl", {}).values())
                    if unverified:
                        gap = f"NSDL debt recheck pending for {unverified} reports. Excluded from comparisons."
                        err = f"{err}. {gap}" if err else gap
            rows, n_miss = align(spec, amounts, set(closed.get(spec["src"], [])), map(C.trade_day, raw.get("nsdl", {})))
            recent = sum(1 for _, x in rows[-(60 if spec["freq"] == "daily" else 13):] if x is None)
            st = stats(spec, rows, fx, today, closed=set(closed.get(spec["src"], [])))
        if recent:                     # a hole inside the longest window: the headline numbers are affected
            gap = (f"{recent} session{'s' if recent > 1 else ''} missing in the latest window; sums, percentiles and "
                   f"YTD over them are withheld")
            err = f"{err}; {gap}" if err else gap
        if not st:
            panels.append(dict(meta, error=err or "no data yet"))
            continue
        if needs_fx:
            derived[spec["id"]] = dict(stats=st, missing=n_miss, recent=recent)
        exp = expected_asof(spec["src"], now.astimezone(SGT), set(closed.get(spec["src"], [])))
        if spec["src"] == "nsdl":
            exp = dt.date.fromisoformat(C.trade_day(str(exp)))
        late = overdue(spec["src"], st["as_of"], exp, set(closed.get(spec["src"], [])))
        src = spec["src"]
        closures = CASH_CLOSURES.get(src, set())
        if (spec["key"] == "foreign" and src in cash and not prior
                and st["as_of"] == exp.isoformat() and exp == expected_asof(src, now.astimezone(SGT), closures)):
            dates = cash_days(src, rows, cash[src])
            meta["cash_share"] = cash_share(src, dates, raw[src], cash[src])
            meta["cash_expires_at"] = next_cash_print(src, exp, closures)
        unit = "week" if spec["freq"] == "weekly" else "session"
        panels.append(dict(meta, **st, expected=exp.isoformat(), overdue=late,
                           state="current" if not late else f"BEHIND by {late} {unit}{'s' if late > 1 else ''} (expected {exp.isoformat()})",
                           read=read(spec, st) + (bok_check(raw.get("bok")) if src == "ksd" else ""), warning=err, backlog=backlog.get(spec["src"]) or 0,
                           missing=n_miss))          # all holes since the series starts (older ones only thin the percentiles)
    doc = dict(built_at=now.isoformat(timespec="seconds"), today_sgt=today.isoformat(), series=panels,
               errors=sorted(errors), error_text=errors, gaps=GAPS, backlog=backlog)
    # The public carry can retain the same derived panel as the tab. Keep the
    # legacy map empty so no raw vendor prices leave the build.
    for row in raw.get("nsdl", {}).values():
        row.pop("_equity", None)
        row.pop("_debt", None)
    state = dict(built_at=doc["built_at"], raw=raw, closed_days=closed, nsdl_months=months, fx={}, panels=derived,
                 twse_verified=checked, twse_proof=proofs)
    lines = [f"ASIA FLOWS {now:%Y-%m-%dT%H:%MZ} (built {today.isoformat()} SGT) | USD mn | id | name | as of | state | "
             "read. Descriptive only, no tested edge. Positive = net buying."]
    for p in panels:
        head = f"{p['id']} | {p['name']} | as of {p.get('as_of', 'n/a')} | "
        warn = f" | WARNING this run: {p['warning']}" if p.get("warning") else ""
        lines.append(head + (f"UNAVAILABLE ({p['error']})" if p.get("error") else f"{p['state']} | {p['read']}{warn}"))
    lines += [f"GAP: {g}" for g in GAPS]
    return doc, state, "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--previous", default=None, help="path of a previous asiaflows_state.json (default: the published one)")
    a = ap.parse_args()
    try:
        previous = load_previous(a.previous)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 1
    doc, state, txt = build(previous)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "asiaflows.json").write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    (out / "asiaflows_state.json").write_text(json.dumps(state, separators=(",", ":")) + "\n")
    (out / "asiaflows_summary.txt").write_text(txt)
    print(txt)
    ok = [p for p in doc["series"] if not p.get("error")]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
