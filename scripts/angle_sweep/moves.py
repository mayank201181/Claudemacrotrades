"""Unexplained-moves check for the morning angle sweep (owner's ask, 17 Dec 2026).

Step 1  python3 -I moves.py rank --closes <closes_latest.txt> --out moves.json
        Ranks the last session's moves by size against each market's own recent volatility (z = 1-day change /
        standard deviation of the previous 60 daily changes). Rows come from the desk's closes snapshot (the one set
        of closes) plus the angle tickers below (bank equities, memory and AI names, credit ETFs), fetched from Yahoo.
        Writes moves.json and prints the coverage SQL to run against the desk database.
        Optional --attention-out FILE in the repository exports comparisons without any coverage or quotes.
Step 2  run the printed SQL (Supabase, project macro-state-db) and save its JSON rows to coverage.json
Step 3  python3 -I moves.py report --moves moves.json --coverage coverage.json
        Prints the BIGGEST MOVES table: each big move is ON DESK (a Takeaways edition, Grok console, digest feed or
        intraday top list named the market or its alias in the last 30 hours) or OFF DESK (nobody did). OFF DESK moves
        are the blind spots the sweep must explain; FEEDS ONLY (a digest feed or the Grok console named it, no Takeaways
        edition did) counts as a blind spot too.

Facts only: no views. Standard library only; Yahoo needs the plain "Mozilla/5.0" user agent (marketpack.py note).
"""
import argparse, concurrent.futures, datetime as dt, json, math, re, sys, time, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0"}
SGT = dt.timezone(dt.timedelta(hours=8))
WINDOW = 60          # prior daily changes used for the volatility estimate
Z_BIG = 1.5          # |z| at or above this is a big move
MAX_ROWS = 15        # big moves listed (largest |z| first)
MIN_ROWS = 6         # always list at least this many, even below Z_BIG

# Angle tickers not in the closes snapshot: label, Yahoo symbol, what it stands for (angle id)
EXTRA = [
    ("KBWB", "KBWB", "US large banks ETF (A04)"), ("KRE", "KRE", "US regional banks ETF (A04)"),
    ("XLF", "XLF", "US financials ETF (A04)"),
    ("HYG", "HYG", "US high-yield credit ETF (A07)"), ("LQD", "LQD", "US investment-grade credit ETF (A07)"),
    ("BKLN", "BKLN", "US leveraged loans ETF (A07)"),
    ("MU", "MU", "Micron (A01)"), ("SAMSUNG", "005930.KS", "Samsung Electronics (A01)"),
    ("SKHYNIX", "000660.KS", "SK hynix (A01)"), ("SNDK", "SNDK", "Sandisk (A01)"),
    ("TSMC", "2330.TW", "TSMC (A06)"), ("NVDA", "NVDA", "Nvidia (A02)"), ("AVGO", "AVGO", "Broadcom (A02)"),
    ("ORCL", "ORCL", "Oracle (A02/A07/A08)"), ("CRWV", "CRWV", "CoreWeave (A02/A07)"),
    ("MSFT", "MSFT", "Microsoft (A08)"), ("GOOGL", "GOOGL", "Alphabet (A08)"), ("AMZN", "AMZN", "Amazon (A08)"),
    ("META", "META", "Meta (A08)"), ("SMH", "SMH", "Semiconductor ETF (A06)"),
    ("IWM", "IWM", "US small caps ETF (A03/A04)"), ("XHB", "XHB", "US homebuilders ETF (A03)"),
    ("TLT", "TLT", "US long Treasuries ETF (A03)"), ("VNQ", "VNQ", "US REITs ETF (A03/A04)"),
]

# Words that count as the desk having talked about a market. Postgres regex, case-insensitive, whole words.
ALIASES = {
    "DXY": "DXY|dollar index|broad dollar|US dollar", "EURUSD": "EURUSD|EUR/USD|euro", "USDJPY": "USDJPY|USD/JPY|yen|JPY",
    "GBPUSD": "GBPUSD|GBP/USD|sterling|cable|pound", "AUDUSD": "AUDUSD|AUD/USD|aussie|AUD",
    "NZDUSD": "NZDUSD|NZD/USD|kiwi|NZD", "USDCAD": "USDCAD|USD/CAD|loonie|CAD", "USDCHF": "USDCHF|USD/CHF|franc|CHF",
    "EURJPY": "EURJPY|EUR/JPY", "AUDJPY": "AUDJPY|AUD/JPY", "USDCNH": "USDCNH|USD/CNH|yuan|renminbi|CNH|CNY",
    "USDKRW": "USDKRW|USD/KRW|won|KRW", "USDTWD": "USDTWD|USD/TWD|Taiwan dollar|TWD",
    "USDINR": "USDINR|USD/INR|rupee|INR", "USDSGD": "USDSGD|USD/SGD|SGD|S\\$NEER",
    "USDIDR": "USDIDR|USD/IDR|rupiah|IDR", "USDPHP": "USDPHP|USD/PHP|peso|PHP", "USDTHB": "USDTHB|USD/THB|baht|THB",
    "USDMYR": "USDMYR|USD/MYR|ringgit|MYR", "USDBRL": "USDBRL|USD/BRL|real|BRL", "USDMXN": "USDMXN|USD/MXN|MXN",
    "USDZAR": "USDZAR|USD/ZAR|rand|ZAR",
    "UST5Y": "5Y|5-year|fives|UST5Y", "UST10Y": "10Y|10-year|tens|UST10Y", "UST30Y": "30Y|30-year|long bond|UST30Y",
    "UST2 fut": "2Y|2-year|twos|front end", "UST10 fut": "10Y|10-year|TY futures",
    "Brent": "Brent|crude|oil", "WTI": "WTI|crude|oil", "HenryHub": "Henry Hub|natural gas|natgas|US gas",
    "TTF": "TTF|European gas|EU gas", "HeatOil": "heating oil|diesel|distillate", "Gold": "gold|XAU",
    "Silver": "silver|XAG", "Copper": "copper", "SPX": "SPX|S&P|S&P 500|ES", "NDX": "NDX|Nasdaq|NQ",
    "RUT": "RUT|Russell|small caps", "SOX": "SOX|semis|semiconductors|chip stocks", "SX5E": "SX5E|Euro Stoxx|Stoxx",
    "DAX": "DAX", "N225": "Nikkei|N225|NKY", "KOSPI": "KOSPI|Korean stocks|Korea equities",
    "TAIEX": "TAIEX|Taiwan stocks|Taiwan equities|TWSE", "HSI": "HSI|Hang Seng", "HSCEI": "HSCEI|H-shares|China Enterprises",
    "CSI300": "CSI 300|CSI300|China A-shares|Shanghai", "NIFTY": "Nifty|Sensex|Indian equities",
    "ASX200": "ASX|ASX200|Australian equities", "STI": "STI|Straits Times Index", "IBOV": "Ibovespa|IBOV",
    "MEXBOL": "MEXBOL|IPC|Mexican equities", "JSE ALSI": "JSE|ALSI", "VIX": "VIX|implied vol|vol spike",
    "VIX3M": "VIX3M|VIX term", "VXN": "VXN", "MOVE": "MOVE index|MOVE|rates vol", "OVX": "OVX|oil vol",
    "GVZ": "GVZ|gold vol", "BTC": "bitcoin|BTC|crypto",
    "KBWB": "KBWB|bank stocks|banks|bank index|bank shares|lenders", "KRE": "KRE|regional banks|regional lenders",
    "XLF": "XLF|financials", "HYG": "HYG|high yield|high-yield|junk|HY spreads|HY credit",
    "LQD": "LQD|investment grade|IG spreads|IG credit", "BKLN": "BKLN|leveraged loans|private credit|BDC",
    "MU": "Micron|MU", "SAMSUNG": "Samsung", "SKHYNIX": "SK hynix|hynix", "SNDK": "Sandisk|NAND",
    "TSMC": "TSMC|TSM|Taiwan Semi", "NVDA": "Nvidia|NVDA", "AVGO": "Broadcom|AVGO", "ORCL": "Oracle|ORCL",
    "CRWV": "CoreWeave|CRWV", "MSFT": "Microsoft|MSFT", "GOOGL": "Alphabet|Google|GOOGL", "AMZN": "Amazon|AMZN|AWS",
    "META": "Meta|Facebook", "SMH": "SMH|semis|semiconductors", "IWM": "IWM|Russell|small caps",
    "XHB": "XHB|homebuilders|housing stocks", "TLT": "TLT|long bond|long end", "VNQ": "VNQ|REITs|real estate",
}


def get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise last


def daily(sym):
    """-> list of (date, close) of completed daily bars, oldest first."""
    path = f"/v8/finance/chart/{urllib.parse.quote(sym)}?range=6mo&interval=1d&includePrePost=false"
    try:
        j = json.loads(get("https://query1.finance.yahoo.com" + path))
    except Exception:  # noqa: BLE001
        j = json.loads(get("https://query2.finance.yahoo.com" + path))
    res = j["chart"]["result"][0]
    tz = dt.timezone(dt.timedelta(seconds=res["meta"].get("gmtoffset", 0)))
    out = []
    for t, c in zip(res.get("timestamp", []), res["indicators"]["quote"][0]["close"]):
        if c is not None:
            out.append((dt.datetime.fromtimestamp(t, tz).date().isoformat(), float(c)))
    # a run fired while the market is open must not treat the forming bar as a close
    reg = (res["meta"].get("currentTradingPeriod") or {}).get("regular") or {}
    now = time.time()
    if out and reg.get("start", 0) <= now < reg.get("end", 0):
        today = dt.datetime.fromtimestamp(now, tz).date().isoformat()
        if out[-1][0] == today:
            out.pop()
    expected = expected_session(reg, tz, now)
    # Yahoo's 6-month daily series can lag a session (null close on the newest bar); the quote block then still
    # carries that session's final price, which closes the gap. Anything older stays stale for the caller.
    meta = res["meta"]
    mt, mp = meta.get("regularMarketTime"), meta.get("regularMarketPrice")
    in_session = reg.get("start", 0) <= now < reg.get("end", 0)
    if out and mt and mp and not in_session and out[-1][0] < expected:
        if dt.datetime.fromtimestamp(mt, tz).date().isoformat() == expected:
            out.append((expected, float(mp)))
    return out, expected


def expected_session(reg, tz, now):
    """Latest completed weekday session for this exchange: today once its regular session has ended, else the
    previous weekday. Exchange holidays make a row look stale; it is then left out and named, never ranked."""
    d = dt.datetime.fromtimestamp(now, tz).date()
    if not (reg.get("end") and now >= reg["end"] and d.weekday() < 5):
        d -= dt.timedelta(days=1)
        while d.weekday() >= 5:
            d -= dt.timedelta(days=1)
    return d.isoformat()


def sd(xs):
    if len(xs) < 20:
        return float("nan")
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def changes(bars, yld):
    return [((b[1] - a[1]) * 100 if yld else (b[1] / a[1] - 1) * 100) for a, b in zip(bars, bars[1:]) if a[1]]


def closes_rows(path):
    line = next(l for l in open(path, encoding="utf-8") if l.startswith('{"built"'))
    j = json.loads(line)
    rows = []
    for r in j["rows"]:
        notes = (r.get("notes") or "").upper()
        if r.get("chg_1d") is None:
            continue
        citable = r.get("check") == "agree" and not any(k in notes for k in ("PROXY", "WEEKEND", "STALE"))
        sym = (r.get("source") or "").replace("Yahoo Finance ", "").strip()
        rows.append({"label": r["label"], "sym": sym, "yld": r.get("unit") == "bp", "chg": float(r["chg_1d"]),
                     "session": r.get("session"), "src": "closes_latest", "what": "", "citable": citable})
    return j.get("built", ""), rows


def rank(a):
    built, rows = closes_rows(a.closes)
    attention_out = getattr(a, "attention_out", None)
    samples = {}
    try:
        age_h = (dt.datetime.now(SGT) - dt.datetime.fromisoformat(built)).total_seconds() / 3600
    except Exception:  # noqa: BLE001
        age_h = None
    if age_h is None or age_h > 20:  # the 06:04 feeder failed: yesterday's moves are not the last session
        for r in rows:
            r["citable"] = False
            r["stale"] = f"closes_latest built {built[:16] or 'unknown'}"
    for label, sym, what in EXTRA:
        rows.append({"label": label, "sym": sym, "yld": False, "chg": None, "session": None, "src": "yahoo",
                     "what": what, "citable": True})

    def work(r):
        try:
            bars, expected = daily(r["sym"])
            if r["chg"] is None:  # angle ticker: last completed bar vs the one before
                if len(bars) < 2:
                    raise ValueError("no bars")
                if bars[-1][0] < expected:  # Yahoo is missing the latest session: never rank an old move
                    r["citable"] = False
                    r["stale"] = f"last bar {bars[-1][0]}, expected {expected}"
                r["chg"] = (bars[-1][1] / bars[-2][1] - 1) * 100
                r["session"] = bars[-1][0]
                r["close"] = bars[-1][1]
                prior = bars[:-1]
                hist = changes(prior, False)
            else:  # closes row: volatility from bars before the row's session
                # an exchange-traded row (not FX, whose 17:00 New York day Yahoo's periods do not describe) whose
                # session is older than its exchange's latest completed session is stale, never ranked
                if not r["sym"].endswith("=X") and (r["session"] or "") < expected:
                    r["citable"] = False
                    r["stale"] = f"session {r['session']}, expected {expected}"
                prior = [b for b in bars if b[0] < (r["session"] or "9999")]
                hist = changes(prior, r["yld"])
            if attention_out:
                dates = [y[0] for x, y in zip(prior, prior[1:]) if x[1]]
                samples[r["label"]] = list(zip(dates[-WINDOW:], hist[-WINDOW:]))
            s = sd(hist[-WINDOW:])
            r["sd"] = s
            r["z"] = r["chg"] / s if s and not math.isnan(s) else None
        except Exception as e:  # noqa: BLE001
            r["err"] = f"{type(e).__name__}: {str(e)[:80]}"
            r["z"] = None
        return r

    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        rows = list(ex.map(work, rows))
    ok = [r for r in rows if r.get("z") is not None and r["citable"]]
    ok.sort(key=lambda r: -abs(r["z"]))
    big = [r for r in ok if abs(r["z"]) >= Z_BIG][:MAX_ROWS]
    if len(big) < MIN_ROWS:
        big = ok[:MIN_ROWS]
    out = {"built": dt.datetime.now(SGT).isoformat(timespec="minutes"), "closes_built": built, "z_big": Z_BIG,
           "window": WINDOW, "big": big, "n_rows": len(rows), "n_ranked": len(ok),
           "errors": [f"{r['label']} ({r['sym']}): {r['err']}" for r in rows if r.get("err")],
           "not_citable": [r["label"] + (f" (STALE: {r['stale']})" if r.get("stale") else "") for r in rows if not r["citable"]]}
    json.dump(out, open(a.out, "w"), indent=1)
    if attention_out:
        if not __package__:
            from pathlib import Path
            sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from attention.feeds import moves
        from attention.score import write_report
        write_report(attention_out, moves(big, samples, dt.datetime.now(SGT), built, Z_BIG))
    print(coverage_sql(big))
    return 0


def coverage_sql(big):
    vals = []
    for r in big:
        rx = ALIASES.get(r["label"], re.escape(r["label"]))
        rx = "\\m(" + rx + ")\\M"
        vals.append("('" + r["label"].replace("'", "''") + "', '" + rx.replace("'", "''") + "')")
    return ("with corpus as (\n"
            "  select 'takeaways:' || model as src, concat_ws(' ', sixty::text, themes::text, sections::text, trade_block) as t\n"
            "    from dash.digests where sent_at > now() - interval '30 hours'\n"
            "  union all\n"
            "  select family || ':' || source, concat_ws(' ', subject, intro, sections::text, stances)\n"
            "    from dash.feeds where sent_at > now() - interval '30 hours'),\n"
            "m(label, rx) as (values " + ", ".join(vals) + ")\n"
            "select m.label, count(c.src) filter (where c.t ~* m.rx) as n,\n"
            "       string_agg(distinct c.src, ', ') filter (where c.t ~* m.rx) as srcs,\n"
            "       (select count(*) from corpus) as corpus_docs\n"
            "  from m cross join corpus c group by m.label;")


def fmt_chg(r):
    return f"{r['chg']:+.1f}bp" if r["yld"] else f"{r['chg']:+.2f}%"


def report(a):
    m = json.load(open(a.moves))
    cov = {}
    docs = None
    if a.coverage:
        raw = json.load(open(a.coverage))
        if isinstance(raw, dict):
            raw = raw.get("rows") or raw.get("result") or []
        for c in raw:
            cov[c["label"]] = c
            docs = c.get("corpus_docs", docs)
    lines = [f"## BIGGEST MOVES OF THE LAST SESSION (z = 1-day change / sd of the previous {m['window']} daily changes; "
             f"big = |z| >= {m['z_big']}; closes from closes_latest built {m['closes_built'][:16]}, angle tickers from Yahoo)",
             f"Coverage = did any desk text of the last 30 h (Takeaways editions, Grok console and crowding, digest feeds, "
             f"intraday top lists; {docs if docs is not None else '?'} documents) name the market or its alias.",
             "label | session | 1d | z | what | coverage | status"]
    off = []
    for r in m["big"]:
        c = cov.get(r["label"])
        if c is None:
            cv, st = "not checked", "UNCHECKED"
        elif "takeaways:" in (c.get("srcs") or ""):
            cv, st = f"{c['n']} docs: {c.get('srcs')}", "ON DESK"
        elif (c.get("n") or 0) > 0:
            cv, st = f"{c['n']} docs: {c.get('srcs')}", "FEEDS ONLY"
            off.append(r)
        else:
            cv, st = "none", "OFF DESK"
            off.append(r)
        lines.append(f"{r['label']} | {r['session']} | {fmt_chg(r)} | {r['z']:+.1f} | {r.get('what') or '-'} | {cv} | {st}")
    lines.append("OFF DESK or FEEDS ONLY (no Takeaways edition named it: blind spots for the sweep): " + (", ".join(f"{r['label']} {fmt_chg(r)} (z {r['z']:+.1f})" for r in off) or "none"))
    if m["errors"]:
        lines.append("Fetch errors: " + "; ".join(m["errors"]))
    if m["not_citable"]:
        lines.append("Left out (not citable in closes_latest, or STALE): " + ", ".join(m["not_citable"]))
    print("\n".join(lines))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("rank")
    p.add_argument("--closes", default="/mnt/project-files/closes/closes_latest.txt")
    p.add_argument("--out", default="moves.json")
    p.add_argument("--attention-out", metavar="FILE", help="Optional public comparison JSON (repository copy)")
    p = sub.add_parser("report")
    p.add_argument("--moves", default="moves.json")
    p.add_argument("--coverage")
    a = ap.parse_args()
    return rank(a) if a.cmd == "rank" else report(a)


if __name__ == "__main__":
    sys.exit(main())
