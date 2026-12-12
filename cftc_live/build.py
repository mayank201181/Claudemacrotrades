"""CFTC tab: weekly Commitments of Traders positioning, derived statistics only.

Source: CFTC Public Reporting API (Socrata, public domain), futures-only reports:
  TFF   gpe5-46if  financial futures: dealers, asset managers, leveraged funds
  Legacy 6dca-aqww every market: non-commercial (speculative) and commercial
  Disagg 72hh-3qpy physical commodities: managed money, producer/merchant, swap dealers
Market codes follow the CFTC Positioning Monitor (repo mayank201181/Cftcclaude, cftc/config.py).

For each market and trader group: net (long - short), weekly change, net as % of open
interest, percentile of net over the last 1y / 3y / 5y (52 / 156 / 260 reports, today
included; (below + half of ties - 1/2) / (n - 1), so the window high is 100 and the low 0),
z-score of net over the same windows, and a flow z (this week's change over the 3y standard
deviation of weekly changes). Open interest with its weekly change and 3y percentile.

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

BASE = "https://publicreporting.cftc.gov/resource/"
DS = {"tff": "gpe5-46if", "legacy": "6dca-aqww", "disagg": "72hh-3qpy"}
DATE, CODE = "report_date_as_yyyy_mm_dd", "cftc_contract_market_code"
SINCE = "2019-06-01"
WIN = {"1y": 52, "3y": 156, "5y": 260}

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


def fetch(report, codes):
    cols = {DATE, CODE, "open_interest_all"}
    for g in GROUPS.values():
        if g[0] == report:
            cols |= {g[1], g[2]}
    where = f"{CODE} in({','.join(repr(c) for c in sorted(codes))}) AND {DATE} >= '{SINCE}T00:00:00.000'"
    frames, off = [], 0
    while True:
        df = get_csv(DS[report], {"$select": ",".join(sorted(cols)), "$where": where,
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
    x = w[-1]
    n = len(w)
    if n < 2:
        return None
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


def expected_report(now):
    """Tuesday positions date that should be out by now: released Friday 15:30 ET (20:30 UTC in
    winter). Holiday delays are not modelled here; the page gives three days' grace."""
    now = now.astimezone(dt.timezone.utc)
    d = now.date()
    for back in range(0, 14):
        tue = d - dt.timedelta(days=back)
        if tue.weekday() != 1:
            continue
        rel = dt.datetime.combine(tue + dt.timedelta(days=3), dt.time(20, 30), dt.timezone.utc)
        if rel <= now:
            return tue.isoformat(), rel.isoformat()
    return None, None


def build(out_dir):
    now = dt.datetime.now(dt.timezone.utc)
    by_report = {"tff": set(), "legacy": set(), "disagg": set()}
    for m in MARKETS:
        by_report[m[5]].add(m[2])
        by_report["legacy"].add(m[2])
    data = {r: fetch(r, codes) for r, codes in by_report.items()}

    rows, hist, latest_all = [], {}, []
    for key, name, code, asset, grp, report, note in MARKETS:
        frames = {}
        for r in ("legacy", report):
            df = data[r][data[r][CODE] == code].drop_duplicates(DATE).set_index(DATE).sort_index()
            frames[r] = df
        base = frames[report]
        if base.empty:
            print(f"WARNING {key} {code}: no rows", file=sys.stderr)
            continue
        dates = list(base.index)
        latest_all.append(dates[-1])
        oi = [float(v) for v in base["open_interest_all"].fillna(0)]
        g_keys = (["lev", "am", "dealer"] if report == "tff" else ["mm", "pm", "sd"]) + ["nc", "cm"]
        groups, h = {}, {"d": dates[-260:], "oi": [int(v) for v in oi[-260:]]}
        for gk in g_keys:
            rep, lc, sc, _ = GROUPS[gk]
            df = frames[rep].reindex(dates)
            lng = df[lc].astype(float)
            sht = df[sc].astype(float)
            net = (lng - sht)
            if net.dropna().empty:
                continue
            s = [float(v) for v in net.dropna()]
            chg = [b - a for a, b in zip(s[:-1], s[1:])]
            last_oi = oi[-1] or None
            g = {
                "net": int(net.iloc[-1]) if pd.notna(net.iloc[-1]) else None,
                "chg": int(net.iloc[-1] - net.iloc[-2]) if len(net) > 1 and pd.notna(net.iloc[-2]) and pd.notna(net.iloc[-1]) else None,
                "long": int(lng.iloc[-1]) if pd.notna(lng.iloc[-1]) else None,
                "short": int(sht.iloc[-1]) if pd.notna(sht.iloc[-1]) else None,
                "poi": round(100 * float(net.iloc[-1]) / last_oi, 1) if last_oi and pd.notna(net.iloc[-1]) else None,
            }
            g.update(stats(s))
            w = chg[-156:]
            g["fz"] = zscore(w) if len(w) >= 100 else None
            pois = [100 * float(a) / b for a, b in zip(net, oi) if pd.notna(a) and b]
            g["poi_p3y"] = pct_rank(pois[-156:]) if len(pois) >= 125 else None
            groups[gk] = g
            h[gk] = [None if pd.isna(v) else int(v) for v in net.iloc[-260:]]
        rows.append({
            "key": key, "name": name, "code": code, "asset": asset, "grp": grp, "report": report, "note": note,
            "d": dates[-1], "prev": dates[-2] if len(dates) > 1 else None,
            "oi": int(oi[-1]), "oi_chg": int(oi[-1] - oi[-2]) if len(oi) > 1 else None,
            "oi_p1y": pct_rank(oi[-52:]), "oi_p3y": pct_rank(oi[-156:]) if len(oi) >= 125 else None,
            "oi_p5y": pct_rank(oi[-260:]) if len(oi) >= 208 else None,
            "g": groups, "spark": h.get("lev" if report == "tff" else "mm", [])[-52:],
        })
        hist[key] = h

    report_date = max(latest_all)
    exp, rel = expected_report(now)
    meta = {
        "generated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "report_date": report_date,
        "expected_report": exp, "expected_release_utc": rel,
        "lagging": sorted(r["key"] for r in rows if r["d"] < report_date),
        "groups": {k: v[3] for k, v in GROUPS.items()},
        "source": "CFTC Public Reporting API, futures only (TFF gpe5-46if, Legacy 6dca-aqww, Disaggregated 72hh-3qpy)",
        "windows": WIN,
    }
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
