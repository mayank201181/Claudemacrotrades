"""G10 positioning and momentum scoreboard for the deep dive (docs/deep_dive.md).

Every currency is scored against the USD (EUR = long euro, JPY = long yen), USD is the dollar itself (DXY row for
CFTC, DX-Y.NYB for price). Each component is turned into a -10..+10 score from its own 3-year percentile
(score = (percentile - 50) / 5), so +10 means the most stretched long of the last three years.

Positioning (CFTC futures and options combined, one report per week: Tuesday until 8 Dec 2026, then the last of the twice-weekly Monday/Wednesday reports, the newest report always last):
  lev   leveraged funds net as % of open interest           (fast money)
  am    asset managers net as % of open interest            (real money)
  nc    legacy non-commercial net as % of open interest     (long history spec)
  chg4  4-week change in (lev + am) net as % of open interest
Momentum (Yahoo daily closes, sign-flipped for USD-base pairs so up = currency up):
  rsi   RSI(14)
  d20   distance from the 20-day mean, in 20-day sd of daily changes
  d100  distance from the 100-day mean, same units
Composite scores are plain averages. Read lines flag the useful mismatches:
  momentum strong with positioning light  -> room to run (trend not crowded)
  momentum strong with positioning heavy  -> exhaustion risk (crowded trend)
  fast money and real money on opposite sides (|lev - am| >= 10) -> who capitulates decides the squeeze

Usage: python3 -I posmom.py <cftc_hist.json> <cftc.json> [out.txt]
Standard library only. Currency closes are 17:00 New York, built by scripts/desk_study/fetch.py (Yahoo's own daily FX
close is a day late, 2 Jan 2027). Percentiles only, never levels.
"""
import importlib.util, json, math, os, sys, time, urllib.parse, urllib.request

CCY = [  # key, yahoo symbol, invert (USD-base pair)
    ("USD", "DX-Y.NYB", False), ("EUR", "EURUSD=X", False), ("JPY", "JPY=X", True), ("GBP", "GBPUSD=X", False),
    ("CHF", "CHF=X", True), ("CAD", "CAD=X", True), ("AUD", "AUDUSD=X", False), ("NZD", "NZDUSD=X", False),
]
CFTC_KEY = {"USD": "DXY"}


def fx_closes(sym, years):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "desk_study", "fetch.py")
    spec = importlib.util.spec_from_file_location("desk_fetch", path)
    F = importlib.util.module_from_spec(spec); spec.loader.exec_module(F)
    rows = F.fx_rows(F.bars(F.pull(sym)), F.bars(F.pull(sym, "730d", "60m")), time.time())
    first = time.strftime("%Y-%m-%d", time.gmtime(time.time() - years * 366 * 86400))
    return [r for r in rows if r[0] >= first]


def yahoo(sym, years=4):
    if sym.endswith("=X"):
        return fx_closes(sym, years)
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(sym)
           + f"?period1={int(time.time()) - years * 366 * 86400}&period2={int(time.time())}&interval=1d")
    err = None
    for _ in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30)
            res = json.load(r)["chart"]["result"][0]
            ts, c = res["timestamp"], res["indicators"]["quote"][0]["close"]
            pts = [(time.strftime("%Y-%m-%d", time.gmtime(t)), v) for t, v in zip(ts, c) if v]
            out = {}
            for d, v in pts:  # one bar per date, weekend bars dropped
                if time.strptime(d, "%Y-%m-%d").tm_wday < 5:
                    out[d] = v
            return sorted(out.items())
        except Exception as e:
            err = e; time.sleep(3)
    raise RuntimeError(f"{sym}: {err}")


def pct_rank(hist, x):
    h = [v for v in hist if v is not None]
    if len(h) < 20 or x is None:
        return None
    return 100.0 * sum(1 for v in h if v <= x) / len(h)


def score(p):
    return None if p is None else max(-10, min(10, round((p - 50) / 5)))


def rsi(closes, n=14):
    out = [None] * len(closes)
    gains = losses = 0.0
    for i in range(1, len(closes)):
        ch = closes[i] - closes[i - 1]
        g, l = max(ch, 0), max(-ch, 0)
        if i <= n:
            gains += g; losses += l
            if i == n:
                gains /= n; losses /= n
                out[i] = 100 - 100 / (1 + gains / losses) if losses else 100
        else:
            gains = (gains * (n - 1) + g) / n; losses = (losses * (n - 1) + l) / n
            out[i] = 100 - 100 / (1 + gains / losses) if losses else 100
    return out


def dev(closes, n):
    out = [None] * len(closes)
    for i in range(max(n, 21), len(closes)):
        m = sum(closes[i - n + 1:i + 1]) / n
        ch = [closes[j] - closes[j - 1] for j in range(i - 19, i + 1)]
        mu = sum(ch) / 20
        sd = math.sqrt(sum((c - mu) ** 2 for c in ch) / 19) or 1e-12
        out[i] = (closes[i] - m) / sd
    return out


def momentum(sym, invert):
    bars = yahoo(sym)
    closes = [(1 / v if invert else v) for _, v in bars]
    last = bars[-1][0]
    win = 756  # about 3 years of sessions
    comp = {}
    for name, series in (("rsi", rsi(closes)), ("d20", dev(closes, 20)), ("d100", dev(closes, 100))):
        comp[name] = score(pct_rank(series[-win:], series[-1]))
        comp[name + "_raw"] = series[-1]
    return last, comp


def positioning(hist, rows, key):
    h = hist.get(CFTC_KEY.get(key, key))
    row = next((r for r in rows if r["key"] == CFTC_KEY.get(key, key)), None)
    if not h or not row:
        return None, {}
    oi = h["oi"]
    def poi(g):
        return [(n / o * 100) if (n is not None and o) else None for n, o in zip(h.get(g) or [], oi)]
    comp = {}
    for g in ("lev", "am", "nc"):
        s = poi(g)[-156:]
        comp[g] = score(pct_rank(s, s[-1])) if s else None
        comp[g + "_raw"] = s[-1] if s else None
    both = [(a + b) if (a is not None and b is not None) else None for a, b in zip(poi("lev"), poi("am"))]
    ch4 = [(both[i] - both[i - 4]) if (both[i] is not None and both[i - 4] is not None) else None
           for i in range(4, len(both))][-156:]
    comp["chg4"] = score(pct_rank(ch4, ch4[-1])) if ch4 else None
    comp["chg4_raw"] = ch4[-1] if ch4 else None
    return h["d"][-1], comp


def avg(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


def main(hist_path, cftc_path, out_path=None):
    hist = json.load(open(hist_path))
    cftc = json.load(open(cftc_path))
    rows = cftc["rows"]
    lines, table = [], []
    for key, sym, inv in CCY:
        cdate, p = positioning(hist, rows, key)
        try:
            pdate, m = momentum(sym, inv)
        except Exception as e:
            pdate, m = None, {}
            lines.append(f"{key}: price pull failed ({e})")
        pos = avg([p.get("lev"), p.get("am"), p.get("nc"), p.get("chg4")])
        mom = avg([m.get("rsi"), m.get("d20"), m.get("d100")])
        table.append((key, pos, mom, p, m, cdate, pdate))
    # USD positioning: the DXY futures contract is small, so the dollar's score is minus the average of the seven
    # currencies' component scores (the aggregate dollar position), with the DXY contract itself shown in the read.
    others = [t for t in table if t[0] != "USD"]
    usd = table[0]
    dxy_p = dict(usd[3])
    agg = {}
    for c in ("lev", "am", "nc", "chg4"):
        v = avg([t[3].get(c) for t in others])
        agg[c] = None if v is None else int(round(-v))
        agg[c + "_raw"] = dxy_p.get(c + "_raw")
    agg_date = min((t[5] for t in others if t[5]), default=None)
    table[0] = ("USD", avg([agg[c] for c in ("lev", "am", "nc", "chg4")]), usd[2], agg, usd[4], agg_date, usd[6])
    lines.append("USD positioning = minus the average of the seven currencies' scores; DXY futures and options alone: "
                 + (", ".join(f"{c} {dxy_p.get(c):+d}" for c in ("lev", "am", "nc", "chg4") if dxy_p.get(c) is not None)
                    or "missing"))
    fmt = lambda v: "  ." if v is None else f"{v:+4.0f}" if isinstance(v, int) else f"{v:+5.1f}"
    import datetime as _dt
    today = _dt.date.today()
    cdates = [t[5] for t in table if t[5]]
    pdates = [t[6] for t in table if t[6]]
    c_new, p_new = (max(cdates) if cdates else None), (max(pdates) if pdates else None)
    def stale(d, newest, kind):
        if not d:
            return f"{kind} missing"
        lag = (_dt.date.fromisoformat(newest) - _dt.date.fromisoformat(d)).days if newest else 0
        return f"{kind} stale by {lag} days ({d})" if lag > 0 else ""
    out = ["G10 POSITIONING AND MOMENTUM (scores -10..+10 vs own 3y history; currency vs USD, USD = aggregate)",
           f"CFTC newest {c_new} (position date) · prices newest {p_new} (Yahoo daily, percentiles only) · run {today}",
           "ccy   POS   lev   am   nc  chg4 |  MOM  rsi  d20 d100 | read"]
    if c_new and (today - _dt.date.fromisoformat(c_new)).days > 10:
        out.insert(2, f"WARNING: newest CFTC data {c_new} is {(today - _dt.date.fromisoformat(c_new)).days} days old")
    for key, pos, mom, p, m, cd, pd in table:
        read = [x for x in (stale(cd, c_new, "CFTC"), stale(pd, p_new, "price")) if x]
        if mom is not None and pos is not None:
            if abs(mom) >= 6 and abs(pos) <= 3:
                read.append("momentum without positioning: room to run")
            elif abs(mom) >= 6 and pos * mom > 0 and abs(pos) >= 5:
                read.append("crowded trend: exhaustion risk")
            elif abs(pos) >= 6 and mom * pos < 0:
                read.append("positioned against momentum: squeeze fuel")
        if p.get("lev") is not None and p.get("am") is not None and abs(p["lev"] - p["am"]) >= 10:
            read.append(f"fast vs real money split (lev {p['lev']:+d}, am {p['am']:+d})")
        out.append(f"{key:4} {fmt(pos)} {fmt(p.get('lev'))} {fmt(p.get('am'))} {fmt(p.get('nc'))} {fmt(p.get('chg4'))} |"
                   f" {fmt(mom)} {fmt(m.get('rsi'))} {fmt(m.get('d20'))} {fmt(m.get('d100'))} | {'; '.join(read) or '-'}")
    f1 = lambda v, d=1: "n/a" if v is None else f"{v:.{d}f}"
    out.append("Raw (USD = DXY contract): " + " · ".join(
        f"{k} lev {f1(p.get('lev_raw'))}%OI am {f1(p.get('am_raw'))}%OI RSI {f1(m.get('rsi_raw'), 0)}"
        for k, _, _, p, m, _, _ in table))
    out += lines
    text = "\n".join(out)
    print(text)
    if out_path:
        open(out_path, "w").write(text + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:4])
