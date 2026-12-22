"""FX in the scanner is on the 17:00 New York session (bug of 9 Dec 2026: 'EURUSD ... 1.0822 (2026-12-07)' was in
effect the Fri 4 Dec close while spot was near 1.087). Synthetic Yahoo answers, no network, standard library only.
Run: python3 -I test_scanner_fx.py            (exit 0 = pass; it fails on the scanner as it was before the fix)

The fake Yahoo serves one EURUSD=X price path two ways, as the real one does: hourly bars, and daily bars whose
open == close == the price at 00:00 London of the bar's date (so a daily bar holds the close of the session BEFORE
its date). The scanner must print the close of the latest completed 17:00 New York session under that session's
New York date, keep the whole 15-year series on that basis, never read the old London-dated cache, and leave a
non-FX series exactly as it was."""
import calendar, csv, datetime as dt, json, math, os, random, sys, tempfile, urllib.parse
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scanner as sc

NY, LDN = ZoneInfo("America/New_York"), ZoneInfo("Europe/London")
fails = []


def check(name, got, want, tol=None):
    ok = (got == want) if tol is None else (got is not None and abs(got - want) <= tol)
    if not ok:
        fails.append(f"{name}: got {got!r}, want {want!r}")


# The label names the side actually held (22 Dec 2026: S&P leveraged funds, net short at the 100th percentile, read CROWDED LONG).
for flag, net, want in ((1, 8002, "CROWDED LONG"), (1, -157561, "LEAST SHORT"), (-1, -79224, "CROWDED SHORT"), (-1, 5188, "LEAST LONG"), (0, 5, "-")):
    check(f"crowd_state({flag}, {net})", sc.crowd_state(flag, net), want)


def utc(y, m, d, hh=0, mm=0):
    return calendar.timegm((y, m, d, hh, mm, 0))


def ny17(d):
    return dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY).timestamp()


# ---- one price path: the 17:00 New York close of every weekday session, 4.5 years up to Tue 8 Dec 2026
LAST = dt.date(2026, 12, 8)
SESS = [LAST - dt.timedelta(days=k) for k in range(1650)][::-1]
SESS = [d for d in SESS if d.weekday() < 5]
rnd = random.Random(7)
CLOSE, px = {}, 1.10
for d in SESS:
    px *= math.exp(rnd.gauss(0, 0.004))
    CLOSE[d] = px
# the last sessions as on the real tape: a slide to 1.0830 on Fri 4 Dec, then 1.0874 and 1.0867
for k, d in enumerate(SESS[-17:-3]):
    CLOSE[d] = 1.1300 - 0.0035 * k
CLOSE[dt.date(2026, 12, 4)], CLOSE[dt.date(2026, 12, 7)], CLOSE[dt.date(2026, 12, 8)] = 1.0830, 1.0874, 1.0867
PREV = {d: SESS[i - 1] for i, d in enumerate(SESS) if i}


def price_at(ts):
    """The path's price at a time: a straight line through the running session, from the previous 17:00 New York
    close (held over the weekend until Sunday 17:00) to this session's close at its own 17:00. So the price at
    00:00 London, two hours into a session, has already drifted 2/24 of that session's move, as on the real tape."""
    d = (dt.datetime.fromtimestamp(ts, NY) + dt.timedelta(hours=7)).date()   # session being traded at ts
    while d not in CLOSE:
        d += dt.timedelta(days=1)
        if d > LAST:
            return CLOSE[LAST] + 0.0003
    p = PREV.get(d)
    if p is None:
        return CLOSE[d]
    left = (ny17(d) - ts) / 86400.0   # share of a day still to go before this session's cut
    return CLOSE[d] + (CLOSE[p] - CLOSE[d]) * min(1.0, max(0.0, left))


def hourly(now, days):
    rows, t = [], (int(now) // 3600) * 3600 - days * 86400
    while t <= now:
        wd = dt.datetime.fromtimestamp(t, NY)
        if not (wd.weekday() == 5 or (wd.weekday() == 4 and wd.hour >= 17) or (wd.weekday() == 6 and wd.hour < 17)):
            c = price_at(t + 3599)
            rows.append((t, price_at(t), max(c, price_at(t)) + 0.0002, min(c, price_at(t)) - 0.0002, c))
        t += 3600
    return rows


def daily(now, days):
    rows, d = [], dt.datetime.fromtimestamp(now, LDN).date() - dt.timedelta(days=days)
    end = dt.datetime.fromtimestamp(now, LDN).date()
    while d <= end:
        if d.weekday() < 5 and d >= SESS[1]:
            t = dt.datetime(d.year, d.month, d.day, tzinfo=LDN).timestamp()
            o = price_at(t)
            c = o if d < end else price_at(now)       # only the running day's close moves
            rows.append((int(t), o, o + 0.004, o - 0.004, c))
        d += dt.timedelta(days=1)
    return rows


def spx(now, days):
    """A non-FX series: ^GSPC daily bars stamped 09:30 New York, regular session ended."""
    rows, r2 = [], random.Random(3)
    v = 5000.0
    for d in SESS:
        v *= math.exp(r2.gauss(0.0003, 0.01))
        t = dt.datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY).timestamp()
        if now - days * 86400 <= t <= now:
            rows.append((int(t), v, v * 1.004, v * 0.996, v * 1.001))
    return rows


def chart(rows, tz):
    q = {k: [r[i] for r in rows] for i, k in enumerate(("open", "high", "low", "close"), 1)}
    return json.dumps({"chart": {"result": [{"meta": {"exchangeTimezoneName": tz}, "timestamp": [r[0] for r in rows],
                                            "indicators": {"quote": [q]}}]}}).encode()


CALLS = []


def fake_get(now, hourly_ok=True):
    def get(url, timeout=30, tries=3, headers=None):
        u = urllib.parse.urlparse(url)
        if "finance.yahoo.com" not in u.netloc:
            return b"[]"                                   # CFTC: no data
        sym = urllib.parse.unquote(u.path.rsplit("/", 1)[1])
        q = urllib.parse.parse_qs(u.query)
        rng, iv = q["range"][0], q["interval"][0]
        days = {"15y": 5500, "730d": 730, "3mo": 92}[rng]
        CALLS.append((sym, rng, iv))
        if sym == "^GSPC":
            return chart(spx(now, days), "America/New_York")
        if iv == "60m":
            if not hourly_ok:
                raise OSError("no hourly bars")
            return chart(hourly(now, days), "Europe/London")
        return chart(daily(now, days), "Europe/London")
    return get


def run(now, outdir, hourly_ok=True):
    sc.NOTES.clear()
    del CALLS[:]
    sc.now_ts = lambda: now
    sc.get = fake_get(now, hourly_ok)
    sc.time.sleep = lambda s: None
    sc.ASSETS = [("EURUSD", "EURUSD=X", "px", "FX"), ("SPX", "^GSPC", "px", "Equity")]
    sc.build(outdir, True)
    text = open(os.path.join(outdir, "extremes_latest.md"), encoding="utf-8").read()
    return [ln for ln in text.splitlines() if ln.startswith("EURUSD | ")], text


def cache(outdir, name):
    with open(os.path.join(outdir, "history", name), newline="") as f:
        return [(r["date"], float(r["close"])) for r in csv.DictReader(f)]


def fx_cache(outdir):
    return cache(outdir, "EURUSD.ny17.csv" if os.path.exists(os.path.join(outdir, "history", "EURUSD.ny17.csv")) else "EURUSD.csv")


NOW = utc(2026, 12, 8, 22, 10)   # the 06:10 SGT run of Wed 9 Dec: Tuesday's 17:00 New York passed ten minutes ago
tmp = tempfile.mkdtemp(prefix="scanner_fx_")

# ---- 1. the bug: the 9 Dec line. First build in a folder that holds the OLD London-dated cache.
out = os.path.join(tmp, "a")
os.makedirs(os.path.join(out, "history"))
open(os.path.join(out, "history", "venue_dates_v1"), "w").close()
old_rows = [(dt.datetime.fromtimestamp(r[0], LDN).date().isoformat(), r[4]) for r in daily(NOW, 5500)[:-1]]
with open(os.path.join(out, "history", "EURUSD.csv"), "w", newline="") as f:      # as the old scanner wrote it
    w = csv.writer(f)
    w.writerow(["date", "close", "high", "low"])
    w.writerows([d, f"{c:.6f}", f"{c:.6f}", f"{c:.6f}"] for d, c in old_rows)
check("old basis in the planted cache: the bar dated Mon 7 Dec holds Friday's close (weekend drift aside)",
      old_rows[-1][0] == "2026-12-07" and abs(old_rows[-1][1] - 1.0830) < 0.0005, True)
old_bytes = open(os.path.join(out, "history", "EURUSD.csv"), "rb").read()
lines, text = run(NOW, out)
rsi = [ln for ln in lines if "| RSI DOWN extreme |" in ln]
check("an EURUSD RSI DOWN line is printed", len(rsi), 1)
if rsi:
    check("line carries the Tue 8 Dec 17:00 New York close and its session date", "| 1.0867 (2026-12-08) |" in rsi[0], True)
    check("no stale tag when the latest completed session is there", "stale" in rsi[0], False)
rows = fx_cache(out)
check("last cached session", rows[-1][0], "2026-12-08")
check("last cached close", rows[-1][1], 1.0867, 1e-6)
check("Mon 7 Dec close", dict(rows).get("2026-12-07"), 1.0874, 1e-6)
check("Fri 4 Dec close", dict(rows).get("2026-12-04"), 1.0830, 1e-6)

# ---- 2. one basis end to end: every cached close is that session's own close, across the hourly/daily join
join = (dt.datetime.fromtimestamp(NOW, NY).date() - dt.timedelta(days=729)).isoformat()
check("history reaches back past the hourly window", rows[0][0] < "2023-01-01", True)
check("rows on both sides of the join", sum(1 for d, _ in rows if d < join) > 300 and sum(1 for d, _ in rows if d > join) > 300, True)
bad = [(d, c) for d, c in rows if abs(c / CLOSE[dt.date.fromisoformat(d)] - 1) > 0.002]
check("closes that are not their own session's close (a London-dated row would be a session off)", bad[:3], [])
check("no weekend-dated session", [d for d, _ in rows if dt.date.fromisoformat(d).weekday() >= 5], [])
check("no session missing or doubled, 25 December and 1 January left out", [d for d, _ in rows],
      [d.isoformat() for d in SESS if d.isoformat() >= rows[0][0] and (d.month, d.day) not in ((1, 1), (12, 25))])
check("the old London-dated cache file is left as it was", open(os.path.join(out, "history", "EURUSD.csv"), "rb").read(), old_bytes)
check("first build: one 730-day hourly and one 15-year daily request for the pair",
      sorted(c for c in CALLS if c[0] == "EURUSD=X"), [("EURUSD=X", "15y", "1d"), ("EURUSD=X", "730d", "60m")])

# ---- 3. the next morning's top-up adds nothing off-basis, and a late run with no new bars prints stale
lines2, _ = run(NOW, out)
check("a second run changes no cached close", fx_cache(out), rows)
check("top-up: one 3-month hourly request", [c for c in CALLS if c[0] == "EURUSD=X"], [("EURUSD=X", "3mo", "60m")])
check("unit: stale by 0", sc.stale_tag("2026-12-08", NOW), "") if hasattr(sc, "stale_tag") else fails.append("stale_tag missing")
if hasattr(sc, "stale_tag"):
    check("unit: before Tuesday's cut Monday is current", sc.stale_tag("2026-12-07", utc(2026, 12, 8, 21, 59)), "")
    check("unit: after Tuesday's cut Monday is stale by 1", sc.stale_tag("2026-12-07", NOW), ", stale by 1 d")
    check("unit: Friday's session seen on Wednesday morning SGT", sc.stale_tag("2026-12-04", NOW), ", stale by 2 d")
    check("unit: Friday's session over the weekend is current", sc.stale_tag("2026-12-04", utc(2026, 12, 6, 12)), "")
    check("unit: summer, 17:00 New York is 21:00 UTC", sc.stale_tag("2026-07-06", utc(2026, 7, 7, 21, 1)), ", stale by 1 d")
    # Christmas and New Year: the last session stays current until the next one has closed (22 Dec 2026)
    for name, sess, when, want in (("Sat 26 Dec morning SGT", "2026-12-24", (2026, 12, 25, 22, 10), ""),
                                   ("Mon 28 Dec morning SGT", "2026-12-24", (2026, 12, 27, 22, 10), ""),
                                   ("Tue 29 Dec morning SGT", "2026-12-24", (2026, 12, 28, 22, 10), ", stale by 1 d"),
                                   ("Sat 2 Jan morning SGT", "2026-12-31", (2027, 1, 1, 22, 10), ""),
                                   ("Tue 5 Jan morning SGT", "2026-12-31", (2027, 1, 4, 22, 10), ", stale by 1 d")):
        check("unit: " + name, sc.stale_tag(sess, utc(*when)), want)

# ---- 4. no hourly bars at all: shifted daily bars, New York dated, one session behind and labelled so
out_b = os.path.join(tmp, "b")
lines_b, text_b = run(NOW, out_b, hourly_ok=False)
rows_b = fx_cache(out_b)
check("daily-only: the last session is Mon 7 Dec (its close is the open of Tuesday's bar)", rows_b[-1][0], "2026-12-07")
check("daily-only: Mon 7 Dec close", rows_b[-1][1], 1.0874, 0.0005)
check("daily-only: Fri 4 Dec close", dict(rows_b).get("2026-12-04"), 1.0830, 0.0005)
check("daily-only: every printed EURUSD line says stale by 1 d", bool(lines_b) and all("(2026-12-07, stale by 1 d)" in ln for ln in lines_b), True)
check("daily-only: the build notes say so", "EURUSD: no hourly bars" in text_b, True)

# ---- 5. the non-FX series is untouched: same cache as the old construction (venue date, bar close)
want_spx = [(dt.datetime.fromtimestamp(r[0], NY).date().isoformat(), round(r[4], 6)) for r in spx(NOW, 5500)]
check("SPX cache", [(d, round(c, 6)) for d, c in cache(out, "SPX.csv")], want_spx)
check("no stale tag on a non-FX line", [ln for ln in text.splitlines() if ln.startswith("SPX | ") and "stale" in ln], [])

# ---- 6. unit: the 17:00 New York cut, Sunday evening belongs to Monday, the running session is left out
if hasattr(sc, "fx_ny_sessions"):
    hr = [(utc(2026, 12, 4, 20), 1, 1.2, 0.9, 1.10), (utc(2026, 12, 4, 21), 1, 1.1, 1.0, 1.0830),      # Fri 15:00, 16:00 NY
          (utc(2026, 12, 6, 22), 1, 1.3, 1.0, 1.0822), (utc(2026, 12, 7, 21), 1, 1.1, 0.8, 1.0874),    # Sun 17:00, Mon 16:00 NY
          (utc(2026, 12, 7, 22), 1, 1.1, 1.0, 1.0871), (utc(2026, 12, 8, 21), 1, 1.1, 1.0, 1.0867),    # Mon 17:00, Tue 16:00 NY
          (utc(2026, 12, 8, 22), 1, 1.1, 1.0, 1.0868)]                                                 # Tue 17:00 NY: Wednesday
    check("cut", sc.fx_ny_sessions(hr, NOW), [("2026-12-04", 1.0830, 1.2, 0.9), ("2026-12-07", 1.0874, 1.3, 0.8),
                                              ("2026-12-08", 1.0867, 1.1, 1.0)])
    check("the session still trading is left out", sc.fx_ny_sessions(hr, utc(2026, 12, 8, 21, 59))[-1][0], "2026-12-07")
    xm = [(utc(2026, 12, 24, 21), 1, 1.1, 1.0, 1.0901), (utc(2026, 12, 25, 12), 1, 1.1, 1.0, 1.0950),    # Thu 16:00 NY, Christmas
          (utc(2026, 12, 27, 23), 1, 1.1, 1.0, 1.0910), (utc(2026, 12, 28, 21), 1, 1.1, 1.0, 1.0920)]    # Sun 18:00 NY, Mon 16:00 NY
    check("a quote on 25 December makes no session", [r[:2] for r in sc.fx_ny_sessions(xm, utc(2026, 12, 28, 22, 10))],
          [("2026-12-24", 1.0901), ("2026-12-28", 1.0920)])
else:
    fails.append("fx_ny_sessions missing")

if fails:
    print("FAIL")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("ok: test_scanner_fx.py, all checks passed")
