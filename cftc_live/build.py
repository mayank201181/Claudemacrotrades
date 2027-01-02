"""CFTC tab: Commitments of Traders positioning, derived statistics only.

Cadence: weekly (Tuesday positions, released Friday) until 8 Dec 2026; from the 14 Dec 2026 report the CFTC publishes
twice a week: Monday positions on Wednesday and Wednesday positions on Friday, 15:30 New York (CFTC press release
Oct 2026, release schedule page). History stays comparable because every statistic is computed on a WEEKLY series:
the last report of each Monday-Sunday week, so a Tuesday before the switch and a Wednesday after it each count once,
and the newest report (a Monday one too) is always the last point. "chg" compares the same weekday, with the
first Mon/Wed vs the old Tuesday retained as raw transition context only. "chg_last" is since the previous
report. Neither a transition nor an adjacent Mon/Wed change enters a weekly score.

Source: CFTC Public Reporting API (Socrata, public domain), futures AND OPTIONS COMBINED reports (options in
delta-equivalent contracts). Owner's words, 2 Jan 2027: "include options always for other products too.. wherever
available.. so that we are not considering only partial positioning data for our signals". Every main figure, rank
and signal uses them:
  TFF   yw9f-hn96  financial futures: dealers, asset managers, leveraged funds
  Legacy jun7-fc8e every market: non-commercial (speculative) and commercial
  Disagg kh3c-gbw2 physical commodities: managed money, producer/merchant, swap dealers
The futures-only reports (gpe5-46if, 6dca-aqww, 72hh-3qpy) give the comparison beside it, g[group].fut, each count
ranked against its own history. g[group].split marks a group long on one count and short on the other.
Market codes follow the CFTC Positioning Monitor (repo mayank201181/Cftcclaude, cftc/config.py).

For each market and trader group: net (long - short), weekly change, net as % of open
interest, percentile of net over the last 1y / 3y / 5y (52 / 156 / 260 reports, today
included; (below + half of ties - 1/2) / (n - 1), so the window high is 100 and the low 0),
z-score of net over the same windows, and a flow z (this week's change over the 3y standard
deviation of weekly changes). Open interest with its weekly change and 3y percentile.

Optional current-release meta.exposures cross-checks against CFTC *_All and adds
matched wedges, Treasury risk and FX notionals (see cftc_live/exposures.py).
Writes out/cftc.json (table) and out/hist.json (5y weekly history for the charts).
Run: python -m cftc_live.build --out out
"""
import argparse
import datetime as dt
import io
import json
import math
import sys
import time

import pandas as pd
import requests

from cftc_live import legs
from cftc_live.schedule import RELEASE_SHIFT, SEMIWEEKLY_FROM, WIN, expected_report, release_utc, week  # noqa: F401

BASE = "https://publicreporting.cftc.gov/resource/"
DS = {"tff": "yw9f-hn96", "legacy": "jun7-fc8e", "disagg": "kh3c-gbw2"}       # futures and options combined
DS_FUT = {"tff": "gpe5-46if", "legacy": "6dca-aqww", "disagg": "72hh-3qpy"}   # futures only, the comparison
DATE, CODE = "report_date_as_yyyy_mm_dd", "cftc_contract_market_code"
SINCE = "2019-06-01"
# schedule constants and release helpers live in cftc_live/schedule.py (stdlib only, used by the health watchdog)

# key, name, CFTC code, asset, group, report ("tff" or "disagg"), side note
MARKETS = [
    ("EUR", "Euro", "099741", "FX", "G10", "tff", "long = long EUR vs USD"),
    ("JPY", "Japanese yen", "097741", "FX", "G10", "tff", "long = long JPY vs USD"),
    ("GBP", "British pound", "096742", "FX", "G10", "tff", "long = long GBP vs USD"),
    ("CHF", "Swiss franc", "092741", "FX", "G10", "tff", "long = long CHF vs USD"),
    ("CAD", "Canadian dollar", "090741", "FX", "G10", "tff", "long = long CAD vs USD"),
    ("AUD", "Australian dollar", "232741", "FX", "G10", "tff", "long = long AUD vs USD"),
    ("NZD", "New Zealand dollar", "112741", "FX", "G10", "tff", "long = long NZD vs USD"),
    ("DXY", "US dollar index (ICE)", "098662", "FX", "G10", "tff", "long = long USD"),
    ("MXN", "Mexican peso", "095741", "FX", "EM", "tff", "long = long MXN vs USD"),
    ("BRL", "Brazilian real", "102741", "FX", "EM", "tff", "long = long BRL vs USD"),
    ("ZAR", "South African rand", "122741", "FX", "EM", "tff", "long = long ZAR vs USD"),
    ("UST2", "2Y T-note", "042601", "Rates", "UST", "tff", "long = long bonds (yields lower)"),
    ("UST5", "5Y T-note", "044601", "Rates", "UST", "tff", "long = long bonds (yields lower)"),
    ("UST10", "10Y T-note", "043602", "Rates", "UST", "tff", "long = long bonds (yields lower)"),
    ("ULTRA10", "Ultra 10Y T-note", "043607", "Rates", "UST", "tff", "long = long bonds (yields lower)"),
    ("BOND", "T-bond", "020601", "Rates", "UST", "tff", "long = long bonds (yields lower)"),
    ("ULTRA", "Ultra T-bond", "020604", "Rates", "UST", "tff", "long = long bonds (yields lower)"),
    ("SOFR3", "3M SOFR", "134741", "Rates", "STIR", "tff", "long = rates lower"),
    ("FF", "30D fed funds", "045601", "Rates", "STIR", "tff", "long = rates lower"),
    ("SPX", "S&P 500 consolidated", "13874+", "Equities", "US", "tff", "E-mini equivalents"),
    ("NDX", "Nasdaq-100 consolidated", "20974+", "Equities", "US", "tff", "E-mini equivalents"),
    ("DJIA", "Dow consolidated", "12460+", "Equities", "US", "tff", "E-mini equivalents"),
    ("RTY", "Russell 2000 E-mini", "239742", "Equities", "US", "tff", ""),
    ("NKY", "Nikkei 225 (USD, CME)", "240741", "Equities", "Asia", "tff", ""),
    ("NKY_JPY", "Nikkei 225 (JPY, CME)", "240743", "Equities", "Asia", "tff", "yen-denominated CME contract"),
    ("MSEM", "MSCI EM (ICE)", "244042", "Equities", "Global", "tff", ""),
    ("MSEAFE", "MSCI EAFE (ICE)", "244041", "Equities", "Global", "tff", ""),
    ("VIX", "VIX futures", "1170E1", "Equities", "Vol", "tff", "long = long vol"),
    ("WTI", "WTI crude (NYMEX)", "067651", "Energy", "Oil", "disagg", ""),
    ("BRENT", "Brent last day (NYMEX)", "06765T", "Energy", "Oil", "disagg", "ICE Brent is not in the CFTC report"),
    ("RBOB", "RBOB gasoline", "111659", "Energy", "Products", "disagg", ""),
    ("ULSD", "NY Harbor ULSD", "022651", "Energy", "Products", "disagg", ""),
    ("NATGAS", "Henry Hub nat gas (NYMEX)", "023651", "Energy", "Gas", "disagg", ""),
    ("GOLD", "Gold", "088691", "Metals", "Precious", "disagg", ""),
    ("SILVER", "Silver", "084691", "Metals", "Precious", "disagg", ""),
    ("PLAT", "Platinum", "076651", "Metals", "Precious", "disagg", ""),
    ("PALL", "Palladium", "075651", "Metals", "Precious", "disagg", ""),
    ("COPPER", "Copper (COMEX)", "085692", "Metals", "Base", "disagg", ""),
]

# group key -> (report, long column, short column, label)
GROUPS = {
    "lev": ("tff", "lev_money_positions_long", "lev_money_positions_short", "Leveraged funds"),
    "am": ("tff", "asset_mgr_positions_long", "asset_mgr_positions_short", "Asset managers"),
    "dealer": ("tff", "dealer_positions_long_all", "dealer_positions_short_all", "Dealers"),
    "mm": ("disagg", "m_money_positions_long_all", "m_money_positions_short_all", "Managed money"),
    "pm": ("disagg", "prod_merc_positions_long", "prod_merc_positions_short", "Producers / merchants"),
    "sd": ("disagg", "swap_positions_long_all", "swap__positions_short_all", "Swap dealers"),
    "nc": ("legacy", "noncomm_positions_long_all", "noncomm_positions_short_all", "Non-commercial (legacy spec)"),
    "cm": ("legacy", "comm_positions_long_all", "comm_positions_short_all", "Commercial (legacy)"),
}

# Socrata field spellings are literal (including "postions" and the double underscore).
# Spreading is reported separately, never added to either outright leg.
SPREAD = {"lev": "lev_money_positions_spread", "am": "asset_mgr_positions_spread",
          "dealer": "dealer_positions_spread_all", "nc": "noncomm_postions_spread_all",
          "mm": "m_money_positions_spread", "sd": "swap__positions_spread_all"}

S = requests.Session()
S.headers["User-Agent"] = "macro-desk-cftc-tab/1.0"


def get_csv(ds, params, tries=6):
    for i in range(tries):
        try:
            r = S.get(BASE + ds + ".csv", params=params, timeout=180)
            if r.status_code == 200:
                return pd.read_csv(io.StringIO(r.text), dtype={CODE: str}, low_memory=False)
            print(f"{ds} -> {r.status_code} {r.text[:200]}", file=sys.stderr)
        except requests.RequestException as e:
            print(f"{ds} failed: {e}", file=sys.stderr)
        time.sleep(min(60, 2 ** i))
    raise RuntimeError(f"CFTC API failed for {ds}")


def fetch(report, codes, sets=None):
    cols = {DATE, CODE, "open_interest_all"}
    for k, g in GROUPS.items():
        if g[0] == report:
            cols |= {g[1], g[2]}
            if k in SPREAD:
                cols.add(SPREAD[k])
    where = f"{CODE} in({','.join(repr(c) for c in sorted(codes))}) AND {DATE} >= '{SINCE}T00:00:00.000'"
    frames, off = [], 0
    while True:
        df = get_csv((sets or DS)[report], {"$select": ",".join(sorted(cols)), "$where": where,
                                  "$order": f"{DATE},{CODE}", "$limit": 50000, "$offset": off})
        frames.append(df)
        if len(df) < 50000:
            break
        off += 50000
    out = pd.concat(frames, ignore_index=True)
    out[DATE] = pd.to_datetime(out[DATE]).dt.strftime("%Y-%m-%d")
    missing = cols - set(out.columns)
    if missing:
        raise RuntimeError(f"{report}: columns missing from the API: {sorted(missing)}")
    return out


def pct_rank(w):
    """Percentile of the last value in its window, 0-100."""
    n = len(w)
    if n < 2:
        return None
    x = w[-1]
    below = sum(1 for v in w if v < x)
    ties = sum(1 for v in w if v == x)
    return round(100 * (below + 0.5 * ties - 0.5) / (n - 1), 1)


def zscore(w):
    n = len(w)
    if n < 10:
        return None
    m = sum(w) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in w) / (n - 1))
    return None if sd == 0 else round((w[-1] - m) / sd, 2)


def stats(series):
    """series: list of floats, oldest first, last = latest report."""
    out = {}
    for k, n in WIN.items():
        w = series[-n:]
        ok = len(w) >= int(0.8 * n)
        out["p" + k] = pct_rank(w) if ok else None
        out["z" + k] = zscore(w) if ok else None
    return out


def weekly_idx(dates):
    """Positions of the last report in each Monday-Sunday week (dates ISO, sorted). The newest report is always last."""
    keep, wk = [], None
    for i, d in enumerate(dates):
        w = dt.date.fromisoformat(d).isocalendar()[:2]
        if keep and w == wk:
            keep[-1] = i
        else:
            keep.append(i)
        wk = w
    return keep


def report_spans(dates, windows=WIN):
    """Observed counts and elapsed calendar weeks when nominal report windows are sparse."""
    if not dates:
        return {}
    def monday(d):
        day = dt.date.fromisoformat(d)
        return day - dt.timedelta(days=day.weekday())
    end = monday(dates[-1])
    spans = {}
    for k, n in windows.items():
        w = dates[-n:]
        weeks = 1 + (end - monday(w[0])).days // 7
        if weeks != len(w) or len(w) < n:
            spans[k] = {"reports": len(w), "weeks": weeks}
    return spans


def week_ago(dates):
    """Same weekday from week two onward. Keep the initial raw Tuesday comparison."""
    last = dt.date.fromisoformat(dates[-1])
    if last >= SEMIWEEKLY_FROM + dt.timedelta(weeks=1):
        target = (last - dt.timedelta(weeks=1)).isoformat()
        return next((i for i in range(len(dates)-2, -1, -1) if dates[i] == target), None)
    best = None
    for i in range(len(dates) - 2, -1, -1):
        gap = (last - dt.date.fromisoformat(dates[i])).days
        if gap > 10:
            break
        if gap >= 4 and (best is None or abs(gap - 7) < abs(best[1] - 7)):
            best = (i, gap)
    return best[0] if best else None


def counts(values):
    return [int(v) if pd.notna(v) and math.isfinite(v) and v >= 0 and int(v) == v else None
            for v in values]


def checked(df):
    """A page overlap is harmless. Conflicting revisions have no reliable precedence."""
    df = df.drop_duplicates()
    if df.duplicated([CODE, DATE]).any():
        raise ValueError("conflicting COT reports for the same contract and date")
    return df


def eligible_oi(primary, own, longs, shorts, spreads):
    # Compare original denominators before casting legacy output fields to integers.
    return [a if a and a == b and l is not None and s is not None and sp is not None
            and max(l, s) + sp <= a else None
            for a, b, l, s, sp in zip(primary, own, longs, shorts, spreads or [0]*len(primary))]


def decompose(dates, wi, wa, oi, longs, shorts, spreads):
    """Two baselines. Explain the numerator at old OI, then revalue today's net at new OI."""
    def valid(i):
        return i is not None and oi[i] and longs[i] is not None and shorts[i] is not None

    if not valid(-1):
        return {}
    # Keep the same weekday in the historical sample after the switch.
    weekly = []
    dow = dt.date.fromisoformat(dates[-1]).weekday()
    old = {i for i in wi if dates[i] < legs.START}
    for i in range(len(dates)-2, -1, -1):
        if week(dates[-1]) - week(dates[i]) > 156:
            break
        if i not in old and (dates[i] < legs.START or dt.date.fromisoformat(dates[i]).weekday() != dow):
            continue
        # A bounded slice suffices since there is at most one report per date.
        start = max(0, i - 10)
        j = week_ago(dates[start:i+1])
        if j is not None:
            j += start
            if valid(i) and valid(j) and legs.matched(dates[i], dates[j]):
                weekly.append((longs[i] - longs[j], shorts[i] - shorts[j]))
    out = {"n": len(weekly)}
    for label, j in (("last", len(dates)-2 if len(dates) > 1 else None), ("week", wa)):
        if not valid(j):
            continue
        dl, ds = longs[-1] - longs[j], shorts[-1] - shorts[j]
        contribution = 100 * (dl - ds) / oi[j]
        denominator = 100 * (longs[-1] - shorts[-1]) * (1/oi[-1] - 1/oi[j])
        rank = len(weekly) >= 125 and legs.matched(dates[-1], dates[j])
        out[label] = {
            "from": dates[j], "long": dl, "short": ds, "oi": oi[-1] - oi[j],
            "spread": (spreads[-1] - spreads[j] if spreads and
                       spreads[-1] is not None and spreads[j] is not None else None),
            "net_pp": round(contribution + denominator, 4), "legs_pp": round(contribution, 4),
            "oi_pp": round(denominator, 4),
            "long_p": pct_rank([l for l, _ in weekly] + [dl]) if rank else None,
            "short_p": pct_rank([s for _, s in weekly] + [ds]) if rank else None,
        }
    return out


def joint_ranks(h, calendar, end):
    """Use the same 156 weekly closes for all three taxonomies. No fallback to an earlier release."""
    keys = ("lev", "am", "nc")
    window = [calendar.get(i) for i in range(end-155, end+1)]
    dates = [d for d in window if d and all(d in h.get(k, {}) for k in keys)]
    out = {"n": len(dates), "missing": 156-len(dates), "d": window[-1]}
    if len(dates) == 156:
        # Compute spread before rounding, and roll the whole reference window back for Δ4w.
        ranks = {}
        for k in keys:
            values = [h[k][d] for d in dates]
            ranks[k] = 100 * sum((v < values[-1]) + 0.5*(v == values[-1]) for v in values[:-1]) / 155
        out["p"] = {k: round(v, 1) for k, v in ranks.items()}
        out["gap"] = round(max(ranks.values()) - min(ranks.values()), 4)
    return out


def compare_markets(rows, history, report_date):
    from statistics import median
    end = week(report_date)
    calendar = {week(d): d for d in sorted({d for h in history.values() for d in h["dates"]})}
    for r in rows:
        if r["report"] != "tff":
            continue
        h = history[r["key"]]
        now, prev = (joint_ranks(h, calendar, i) for i in (end, end-4))
        now.update(prev_d=prev["d"], prev_n=prev["n"])
        if "gap" in now and "gap" in prev:
            now["chg4"] = round(now["gap"] - prev["gap"], 4)
        r["joint"] = now

    # Same exact dates and same category (leveraged funds). Never sum or splice contract counts.
    keys = ("NKY", "NKY_JPY")
    dates = [calendar[i] for i in range(end-155, end+1) if i in calendar]
    pair = {"d": report_date, "contracts": {}}
    common = set(dates)
    for key in keys:
        h = history.get(key, {})
        own = [d for d in h.get("dates", []) if end-155 <= week(d) <= end]
        obs = [d for d in own if d in h.get("lev", {})]
        common.intersection_update(obs)
        pair["contracts"][key] = {
            "d": max(h.get("dates", []), default=None),
            "reports": len(own), "n": len(obs),
            "covered": len(obs) >= 125 and report_date in obs,
        }
    common = sorted(common)
    pair.update(n=len(common), last=common[-1] if common else None)
    for key, c in pair["contracts"].items():
        if not common:
            continue
        h = history[key]
        oi = [h["oi"][d] for d in common]
        c.update(oi=oi[-1], median_oi=median(oi))
        if len(common) >= 125 and all(x["covered"] for x in pair["contracts"].values()):
            c.update(oi_p=pct_rank(oi), lev_p=pct_rank([h["lev"][d] for d in common]))
    return pair


def futures_only(frame, rep_keys, dates, wi, wa):
    """The same statistics from the futures-only report on the same dates. Never fills a gap in the main count."""
    lc, sc = rep_keys
    if frame is None or frame.empty:
        return None, None
    df = frame.reindex(dates)
    net_all = df[lc].astype(float) - df[sc].astype(float)
    nl = net_all.iloc[-1]
    oi = df["open_interest_all"]
    net = net_all.iloc[wi]
    weekly = [None if pd.isna(v) else int(v) for v in net.iloc[-260:]]
    if pd.isna(nl):
        return None, weekly
    prior = net_all.iloc[wa] if wa is not None else None
    g = {"net": int(nl), "chg": int(nl - prior) if prior is not None and pd.notna(prior) else None,
         "poi": round(100 * float(nl) / float(oi.iloc[-1]), 1) if pd.notna(oi.iloc[-1]) and oi.iloc[-1] else None}
    ranks = stats([float(v) for v in net.dropna()])
    g.update({k: ranks[k] for k in ("p1y", "p3y", "p5y", "z3y")})
    return g, weekly


def build(out_dir):
    now = dt.datetime.now(dt.timezone.utc)
    by_report = {"tff": set(), "legacy": set(), "disagg": set()}
    for m in MARKETS:
        by_report[m[5]].add(m[2])
        by_report["legacy"].add(m[2])
    data = {r: checked(fetch(r, codes)) for r, codes in by_report.items()}
    fut_data = {}
    for r, codes in by_report.items():
        try:  # the comparison can never block the main count
            fut_data[r] = checked(fetch(r, codes, DS_FUT))
        except (RuntimeError, ValueError) as exc:
            print(f"futures-only {r} unavailable ({type(exc).__name__})", file=sys.stderr)

    rows, hist, latest_all, history = [], {}, [], {}
    for key, name, code, asset, grp, report, note in MARKETS:
        frames = {}
        for r in ("legacy", report):
            df = data[r][data[r][CODE] == code].set_index(DATE).sort_index()
            frames[r] = df
        fut_frames = {r: d[d[CODE] == code].set_index(DATE).sort_index() for r, d in fut_data.items()}
        base = frames[report]
        if base.empty:
            print(f"WARNING {key} {code}: no rows", file=sys.stderr)
            continue
        dates = list(base.index)
        latest_all.append(dates[-1])
        wi = weekly_idx(dates)          # weekly series: last report of each week, newest report last
        wa = week_ago(dates)            # report about one week back, for the one-week change
        wdates = [dates[i] for i in wi]
        oi_all = [int(v) if pd.notna(v) else None for v in base["open_interest_all"]]
        primary = counts(base["open_interest_all"])
        oi = [oi_all[i] for i in wi]
        oi_present = [v for v in oi if v is not None] if oi[-1] is not None else []

        def oi_diff(j):
            return oi_all[-1] - oi_all[j] if j is not None and oi_all[-1] is not None and oi_all[j] is not None else None

        g_keys = (["lev", "am", "dealer"] if report == "tff" else ["mm", "pm", "sd"]) + ["nc", "cm"]
        groups, h = {}, {"d": wdates[-260:], "oi": oi[-260:]}
        matched = history[key] = {"dates": wdates, "oi": dict(zip(wdates, oi))}
        for gk in g_keys:
            rep, lc, sc, _ = GROUPS[gk]
            df = frames[rep].reindex(dates)
            lng = df[lc].astype(float)
            sht = df[sc].astype(float)
            net_all = (lng - sht)
            if net_all.dropna().empty:
                continue
            net = net_all.iloc[wi]
            s = [float(v) for v in net.dropna()]
            raw = net_all.tolist()
            alternate = legs.replaced(dates, raw, wi)
            if alternate:
                h.setdefault("same_weekday", {})[gk] = alternate
            last_oi = oi[-1] or None
            nl = net_all.iloc[-1]

            def diff(j):
                return int(nl - net_all.iloc[j]) if j is not None and pd.notna(nl) and pd.notna(net_all.iloc[j]) else None
            g = {
                "net": int(nl) if pd.notna(nl) else None,
                "chg": diff(wa),
                "chg_last": diff(len(dates) - 2 if len(dates) > 1 else None),
                "long": int(lng.iloc[-1]) if pd.notna(lng.iloc[-1]) else None,
                "short": int(sht.iloc[-1]) if pd.notna(sht.iloc[-1]) else None,
                "poi": round(100 * float(nl) / last_oi, 1) if last_oi and pd.notna(nl) else None,
            }
            # A lagging release can leave Legacy one report behind TFF/Disaggregated.
            # Keep the historical series, but never pass the previous rank off as current.
            g.update(stats(s if pd.notna(nl) else []))
            valid_dates = list(net.dropna().index)
            g["spans"] = report_spans(valid_dates)
            # Keep the existing inclusive Flow z, but compare only true weekly
            # pairs. Never subtract across missing weeks or the cadence switch.
            window = WIN["3y"]
            slots = legs.week_slots(dates, raw, window + 1)
            # The one deliberate break costs one pair and is not a data outage.
            expected_pairs = window - 1 if len(slots) > window + 1 else window
            w = legs.deltas(slots, 1)
            g["flow_n"] = len(w)
            g["fz"] = None
            if len(w) >= 100 and g["chg"] is not None and slots[-2] is not None:
                m = sum(w) / len(w)
                sd = math.sqrt(sum((v - m) ** 2 for v in w) / (len(w) - 1))
                g["fz"] = round((g["chg"] - m) / sd, 2) if sd else None
            # 156 changes need 157 levels. A gap at the extra observation
            # can make flow sparse without affecting the net percentile.
            if g["fz"] is not None:
                flow = report_spans(valid_dates, {"3y": WIN["3y"] + 1})
                if flow:
                    g["flow_span"] = flow["3y"]
                elif len(w) < expected_pairs:
                    # A missing Monday need not leave a gap in the weekly chart.
                    g["flow_span"] = {"reports": sum(v is not None for v in slots), "weeks": window + 1}
            pois = [(d, 100 * float(a) / b) for d, a, b in zip(wdates, net, oi) if pd.notna(a) and b]
            g["poi_p3y"] = None
            if g["poi"] is not None and len(pois) >= 125:
                poi_dates, values = zip(*pois[-156:])
                g["poi_p3y"] = pct_rank(values)
                ratio = report_spans(poi_dates, {"3y": WIN["3y"]})
                if ratio and ratio["3y"] != g["spans"].get("3y"):
                    g["poi_span"] = ratio["3y"]
            # A missing release or conflicting Legacy denominator cannot explain a TFF change.
            own_oi = counts(df["open_interest_all"])
            ls, ss = counts(lng), counts(sht)
            spread = counts(df[SPREAD[gk]]) if SPREAD.get(gk) in df else []
            clean = eligible_oi(primary, own_oi, ls, ss, spread)
            g["attribution"] = decompose(dates, wi, wa, clean, ls, ss, spread)
            if gk in ("lev", "am", "nc"):
                matched[gk] = {dates[i]: (ls[i] - ss[i]) / clean[i] for i in wi
                               if clean[i] and ls[i] is not None and ss[i] is not None}
            fut, fut_week = futures_only(fut_frames.get(rep), (lc, sc), dates, wi, wa)
            if fut:
                g["fut"] = fut
                g["split"] = g["net"] is not None and g["net"] * fut["net"] < 0
            if fut_week:
                h.setdefault("fut", {})[gk] = fut_week
            groups[gk] = g
            h[gk] = [None if pd.isna(v) else int(v) for v in net.iloc[-260:]]
        rows.append({
            "key": key, "name": name, "code": code, "asset": asset, "grp": grp, "report": report, "note": note,
            "d": dates[-1], "prev": dates[-2] if len(dates) > 1 else None,
            "wk_ago": dates[wa] if wa is not None else None,
            "flow_leg": legs.label(dates[-1]),
            "oi": oi_all[-1], "oi_chg": oi_diff(wa), "oi_chg_last": oi_diff(-2 if len(oi_all) > 1 else None),
            "oi_p1y": pct_rank(oi_present[-52:]), "oi_p3y": pct_rank(oi_present[-156:]) if len(oi_present) >= 125 else None,
            "oi_p5y": pct_rank(oi_present[-260:]) if len(oi_present) >= 208 else None,
            "spans": report_spans(wdates),
            "g": groups, "spark": h.get("lev" if report == "tff" else "mm", [])[-52:],
        })
        if oi_present and len(oi_present) < len(wdates):
            coverage = report_spans([d for d, v in zip(wdates, oi) if v is not None])
            if coverage and coverage != rows[-1]["spans"]:
                rows[-1]["oi_spans"] = coverage
        hist[key] = h

    report_date = max(latest_all)
    exp, rel = expected_report(now)
    upcoming = [release_utc(dt.date.fromisoformat(report_date) + dt.timedelta(days=i)) for i in range(1, 15)]
    next_release = min((t for t in upcoming if t), default=None)
    meta = {
        "nikkei": compare_markets(rows, history, report_date),
        "next_release_utc": next_release.isoformat() if next_release else None,
        "generated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "report_date": report_date,
        "expected_report": exp, "expected_release_utc": rel,
        "lagging": sorted(r["key"] for r in rows if r["d"] < report_date),
        "missing": sorted({m[0] for m in MARKETS} - set(hist)),
        "groups": {k: v[3] for k, v in GROUPS.items()},
        "source": "CFTC Public Reporting API, futures and options combined (TFF yw9f-hn96, Legacy jun7-fc8e, "
                  "Disaggregated kh3c-gbw2); futures only beside it (gpe5-46if, 6dca-aqww, 72hh-3qpy)",
        "basis": "combined", "fut_missing": sorted(set(DS_FUT) - set(fut_data)),
        "windows": WIN,
        "cadence": "semiweekly" if report_date >= SEMIWEEKLY_FROM.isoformat() else "weekly",
        "schedule": ("Monday positions released Wednesday, Wednesday positions released Friday, 15:30 New York "
                     "(Tuesday positions released Friday until 8 Dec 2026)"),
        "series": "statistics and charts use one report per week (the last of each Monday-Sunday week); "
                  "chg = one-week change (first Mon/Wed vs Tue for context only), chg_last = previous report; "
                  "Flow z and alerts compare like weekdays and omit changes across the switch",
    }
    # Preserve the existing fields even if an unscheduled edition arrives.
    # New comparisons require a release known at generation time.
    pos = dt.date.fromisoformat(report_date)
    release = release_utc(pos)
    if not exp or report_date > exp or (pos >= SEMIWEEKLY_FROM and (not release or release > now)):
        meta.pop("nikkei")
        for row in rows:
            if "joint" in row:
                row["joint"] = {}
            for g in row["g"].values():
                g["attribution"] = {}
    elif report_date == exp and release and release <= now and next_release and now < next_release:
        # A supplemental source can never block the publication.
        try:
            from .exposures import exposures
            extra = exposures(fut_data, rows, GROUPS, SPREAD, report_date, now, data)
            if extra:
                meta["exposures"] = extra
        except Exception as exc:
            print(f"COT exposures withheld ({type(exc).__name__})", file=sys.stderr)
    import os
    os.makedirs(out_dir, exist_ok=True)
    with open(f"{out_dir}/cftc.json", "w") as f:
        json.dump({"meta": meta, "rows": rows}, f, separators=(",", ":"))
    with open(f"{out_dir}/hist.json", "w") as f:
        json.dump(hist, f, separators=(",", ":"))
    print(f"report {report_date}, expected {exp}, {len(rows)} markets, lagging {meta['lagging']}")
    if len(rows) < len(MARKETS) - 3:
        raise SystemExit("too many markets missing")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    build(ap.parse_args().out)
