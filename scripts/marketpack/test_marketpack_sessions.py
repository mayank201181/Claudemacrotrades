"""Checks section A's session construction in marketpack.py (audit of 9 Dec 2026) on synthetic Yahoo rows:
a trailing null bar with the close only in the quote (the two-session '1d' of 8 and 9 Dec), a missing last bar,
a null interior bar, a forming bar, a placeholder plus live row, a futures roll, the 17:00 New York FX cut,
stale labelling and the self-check. Standard library only, no network. Run: python3 -I test_marketpack_sessions.py
OLD_1D below is the construction the pack used until 9 Dec; each bug case asserts that it gives the wrong number
and that the new code gives the right one."""
import calendar, datetime as dt, math, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import marketpack as mp

fails = []


def check(name, got, want, tol=None):
    ok = (got == want) if tol is None else (got is not None and got == got and abs(got - want) <= tol)
    if not ok:
        fails.append(f"{name}: got {got!r}, want {want!r}")


def utc(y, m, d, hh=0, mm=0):
    return calendar.timegm((y, m, d, hh, mm, 0))


def old_1d(raw, last_px):
    """The pack's construction until 9 Dec 2026: drop null closes, overwrite the last close with the quote."""
    closes = [r[4] for r in raw if r[4] is not None]
    closes[-1] = last_px
    return (closes[-1] / closes[-2] - 1) * 100


def weekdays(end, n):
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= dt.timedelta(days=1)
    return out[::-1]


# TAIEX around 8 Dec 2026 (exchange closes): bars are stamped 01:00 UTC = 09:00 Taipei
DAYS = weekdays(dt.date(2026, 12, 8), 45)
CLOSE = {d: 40000.0 + 10 * i for i, d in enumerate(DAYS)}
CLOSE[dt.date(2026, 12, 4)], CLOSE[dt.date(2026, 12, 7)], CLOSE[dt.date(2026, 12, 8)] = 40963.46, 38886.28, 38976.81
TPE = {"exchangeTimezoneName": "Asia/Taipei"}


def bar(d, c, hh=1):
    return (utc(d.year, d.month, d.day, hh), c, c, c, c, 1000) if c is not None else (utc(d.year, d.month, d.day, hh), None, None, None, None, 0)


def d1(dates, rows):
    return (rows[-1][4] / rows[-2][4] - 1) * 100


NOW = utc(2026, 12, 8, 22, 38)  # the build: 06:38 SGT on 9 Dec, Taipei shut since 05:30 UTC
META = dict(TPE, regularMarketPrice=38976.81, regularMarketTime=utc(2026, 12, 8, 5, 33),
            currentTradingPeriod={"regular": {"start": utc(2026, 12, 9, 1), "end": utc(2026, 12, 9, 5, 30)}})
TRUE = (38976.81 / 38886.28 - 1) * 100   # +0.23%
WRONG = (38976.81 / 40963.46 - 1) * 100  # -4.85%, what the 9 Dec pack printed

# 1. the last session's bar is a null placeholder; its close is only in the quote
raw = [bar(d, CLOSE[d]) for d in DAYS[:-1]] + [bar(DAYS[-1], None)]
check("1 old construction reproduces the printed -4.85%", old_1d(raw, 38976.81), WRONG, 1e-6)
dates, rows, info = mp.session_bars(META, raw, NOW)
check("1 last two sessions", dates[-2:], [dt.date(2026, 12, 7), dt.date(2026, 12, 8)])
check("1 1d is 8 Dec vs 7 Dec", d1(dates, rows), TRUE, 1e-6)
check("1 quote appended as its own session", info["appended"], True)
check("1 no gap reported for a trailing null", info["gaps"], [])
st = mp.price_stats("px", rows, None)
check("1 price_stats 1d", st["d1"], TRUE, 1e-6)

# 2. the last session has no row at all
raw = [bar(d, CLOSE[d]) for d in DAYS[:-1]]
check("2 old construction is wrong", old_1d(raw, 38976.81), WRONG, 1e-6)
dates, rows, info = mp.session_bars(META, raw, NOW)
check("2 1d is 8 Dec vs 7 Dec", d1(dates, rows), TRUE, 1e-6)

# 3. a null INTERIOR bar (7 Dec): never skipped silently
raw = [bar(d, None if d == dt.date(2026, 12, 7) else CLOSE[d]) for d in DAYS]
check("3 old construction prints the two-session move as 1d", old_1d(raw, 38976.81), WRONG, 1e-6)
dates, rows, info = mp.session_bars(META, raw, NOW)
check("3 gap reported", info["gaps"], [dt.date(2026, 12, 7)])
st = mp.price_stats("px", rows, None)
mp.mask_gaps(st, dates, info["gaps"])
check("3 1d prints n/a", st["d1"] != st["d1"], True)
check("3 the move is labelled with its true start date", "since 2026-12-04" in st["flags"][0], True)
# an old holiday null and a weekend null are not gaps
raw = [bar(d, None if d == DAYS[3] else CLOSE[d]) for d in DAYS] + [bar(dt.date(2026, 12, 6), None)]
check("3 old or weekend nulls ignored", mp.session_bars(META, sorted(raw), NOW)[2]["gaps"], [])

# 4. a trailing forming bar (market open): moves come from completed sessions only
now4 = utc(2026, 12, 9, 3)
meta4 = dict(TPE, regularMarketPrice=38700.0, regularMarketTime=now4 - 60,
             currentTradingPeriod={"regular": {"start": utc(2026, 12, 9, 1), "end": utc(2026, 12, 9, 5, 30)}})
raw = [bar(d, CLOSE[d]) for d in DAYS] + [bar(dt.date(2026, 12, 9), 38700.0)]
check("4 old construction measures the live price", old_1d(raw, 38700.0), (38700.0 / 38976.81 - 1) * 100, 1e-6)
dates, rows, info = mp.session_bars(meta4, raw, now4)
check("4 forming bar taken out", (dates[-1], info["forming"][0]), (dt.date(2026, 12, 8), dt.date(2026, 12, 9)))
check("4 1d is the last completed session", d1(dates, rows), TRUE, 1e-6)
dates, rows, info = mp.session_bars(meta4, raw, utc(2026, 12, 9, 6))  # after the close the same bar counts
check("4 completed after the close", dates[-1], dt.date(2026, 12, 9))

# 5. a null placeholder plus a live row on the same session date (Sydney after the close) merge into one session
SYD = {"exchangeTimezoneName": "Australia/Sydney", "regularMarketPrice": 9084.4, "regularMarketTime": utc(2026, 12, 9, 6, 14),
       "currentTradingPeriod": {"regular": {"start": utc(2026, 12, 8, 23), "end": utc(2026, 12, 9, 5)}}}
raw = [(utc(2026, 12, 6, 23), 1, 1, 1, 9142.1, 0), (utc(2026, 12, 7, 23), 1, 1, 1, 9135.8, 0)]
raw = [(utc(2026, 10, 1, 23) + 86400 * i, 9000.0, 9000.0, 9000.0, 9000.0, 0) for i in range(5)] + raw
raw += [(utc(2026, 12, 8, 23), 9135.8, None, None, None, 0), (utc(2026, 12, 9, 6, 14), 9135.8, 9140.0, 9080.0, 9084.4, 0)]
dates, rows, info = mp.session_bars(SYD, raw, utc(2026, 12, 9, 12))
check("5 dates", dates[-3:], [dt.date(2026, 12, 7), dt.date(2026, 12, 8), dt.date(2026, 12, 9)])
check("5 1d", d1(dates, rows), (9084.4 / 9135.8 - 1) * 100, 1e-9)

# 6. FX: hourly bars cut at 17:00 New York (22:00 UTC in winter); Sunday evening belongs to Monday
hr, t, px = [], utc(2026, 11, 1, 22), 1.0800
while t < utc(2026, 12, 9, 12):
    ny = dt.datetime.fromtimestamp(t, mp.NY)
    closed = (ny.weekday() == 4 and ny.hour >= 17) or ny.weekday() == 5 or (ny.weekday() == 6 and ny.hour < 17)
    if not closed:
        px = round(px + 0.0001, 4)
        hr.append((t, px, px, px, px, 0))
    t += 3600
at = {r[0]: r[4] for r in hr}
dates, rows, live = mp.fx_ny_sessions(hr, utc(2026, 12, 9, 12))
check("6 last completed session", dates[-1], dt.date(2026, 12, 8))
check("6 its close is the bar ending 17:00 NY", rows[-1][4], at[utc(2026, 12, 8, 21)])
check("6 previous close", rows[-2][4], at[utc(2026, 12, 7, 21)])
check("6 Friday close then Monday (no weekend session)", dates[-3:-1], [dt.date(2026, 12, 4), dt.date(2026, 12, 7)])
check("6 Monday opens with Sunday evening", rows[-2][1], at[utc(2026, 12, 6, 22)])
check("6 forming session kept apart", live[0], dt.date(2026, 12, 9))
check("6 at 17:38 NY the session just ended is complete", mp.fx_ny_sessions(hr, utc(2026, 12, 8, 22, 38))[0][-1], dt.date(2026, 12, 8))
check("6 at 16:59 NY it is not", mp.fx_ny_sessions(hr, utc(2026, 12, 8, 21, 59))[0][-1], dt.date(2026, 12, 7))
# the daily-bar fallback: session D's close is the open of the bar after D
dd = [(utc(2026, 12, 7), 1.0820, 1.09, 1.08, 1.0821, 0), (utc(2026, 12, 8), 1.0873, 1.09, 1.08, 1.0871, 0), (utc(2026, 12, 9), 1.0868, 1.09, 1.08, 1.0873, 0)]
fd, fr = mp.fx_london_shift(dd)
check("6 fallback shift", [(d.isoformat(), r[4]) for d, r in zip(fd, fr)], [("2026-12-07", 1.0873), ("2026-12-08", 1.0868)])

# 7. stale labelling: previous weekday, or the latest 17:00 New York that has passed
tok = mp.ZoneInfo("Asia/Tokyo")
check("7 Wednesday morning expects Tuesday", mp.expected_session(utc(2026, 12, 8, 22, 38), tok), dt.date(2026, 12, 8))
check("7 Monday morning expects Friday", mp.expected_session(utc(2026, 12, 6, 22, 38), tok), dt.date(2026, 12, 4))
check("7 NY clock after 17:00", mp.expected_session(utc(2026, 12, 8, 22, 38), mp.NY, True), dt.date(2026, 12, 8))
check("7 NY clock before 17:00", mp.expected_session(utc(2026, 12, 8, 21, 0), mp.NY, True), dt.date(2026, 12, 7))
check("7 NY clock on Sunday", mp.expected_session(utc(2026, 12, 6, 23, 0), mp.NY, True), dt.date(2026, 12, 4))
check("7 after today's close the row must show today", mp.expected_session(utc(2026, 12, 8, 22, 38), mp.NY, False, utc(2026, 12, 8, 21)), dt.date(2026, 12, 8))
check("7 before today's close it must show the previous weekday", mp.expected_session(utc(2026, 12, 8, 20), mp.NY, False, utc(2026, 12, 8, 21)), dt.date(2026, 12, 7))
check("7 weekdays between Fri and Tue", mp.weekdays_between(dt.date(2026, 12, 4), dt.date(2026, 12, 8)), 2)
check("7 one weekday", mp.weekdays_between(dt.date(2026, 12, 7), dt.date(2026, 12, 8)), 1)

# 8. rows through a_series with a made-up chart: stale flag, unchanged yield bar, futures roll
CHART = {}
mp.yahoo_chart = lambda sym, rng="1y", interval="1d", raw=False: CHART[(sym, interval)]
NYM = {"exchangeTimezoneName": "America/New_York"}
old = [bar(d, CLOSE[d], 14) for d in DAYS[:-3]]  # last bar 3 Dec, three weekdays behind the 8 Dec the row should show
CHART[("^OLD", "1d")] = (dict(NYM, regularMarketPrice=CLOSE[DAYS[-4]], regularMarketTime=utc(2026, 12, 3, 21)), old)
s = mp.a_series("OLD", "^OLD", "px", NOW)
check("8 stale by N d", s["flags"][0].startswith("stale by 2 d (last bar 2026-12-03"), True)
# (expected session for a New York venue at 17:38 on 8 Dec is the previous weekday, 7 Dec: 4 Dec and 7 Dec are missing)
yl = [(utc(d.year, d.month, d.day, 13, 20), 5.0, 5.0, 5.0, 5.0 + 0.001 * i, 0) for i, d in enumerate(DAYS)]
yl[-1] = yl[-1][:4] + (yl[-2][4], 0)
CHART[("^Y", "1d")] = (dict(NYM, regularMarketPrice=yl[-1][4], regularMarketTime=utc(2026, 12, 8, 20)), yl)
s = mp.a_series("Y", "^Y", "yld", NOW)
check("8 unchanged yield bar flagged", "UNCHANGED BAR, check" in s["flags"], True)
check("8 fresh row has no stale flag", any(f.startswith("stale") for f in s["flags"]), False)
# roll week: the continuous series' bars are the expiring contract, its quote is the next one
front = {d: 101.90 + 0.001 * i for i, d in enumerate(DAYS)}
nxt = {d: v - 0.15 for d, v in front.items()}
nxt[DAYS[-1]] = nxt[DAYS[-2]] - 0.07
cont = [bar(d, front[d], 5) for d in DAYS[:-1]] + [bar(DAYS[-1], None, 5)]
mq = dict(NYM, regularMarketPrice=nxt[DAYS[-1]], regularMarketTime=utc(2026, 12, 8, 21, 59))
CHART[("ZT=F", "1d")] = (mq, cont)
CHART[("ZTH27.CBT", "1d")] = (mq, [bar(d, nxt[d], 5) for d in DAYS])
true_roll = (nxt[DAYS[-1]] / nxt[DAYS[-2]] - 1) * 100
check("8 old construction mixes contracts", abs(old_1d(cont, nxt[DAYS[-1]]) - true_roll) > 0.1, True)
mp.FUT_Q["q"] = {"ZTZ26.CBT": {"symbol": "ZTZ26.CBT", "openInterest": 900}, "ZTH27.CBT": {"symbol": "ZTH27.CBT", "openInterest": 3900000}}
mp.candidates = lambda root, suf, mo, k=3: [f"{root}Z26.{suf}", f"{root}H27.{suf}"]
s = mp.a_series("UST2 fut", "ZT=F", "px", NOW)
check("8 explicit contract in the label", s["name"], "UST2 fut (ZTH27)")
check("8 1d on one contract", d1(s["dates"], s["rows"]), true_roll, 1e-9)
mp.FUT_Q["q"] = None  # quotes refused: the continuous series, flagged, bars only
CHART[("ZT=F", "1d")] = (mq, [bar(d, front[d], 5) for d in DAYS])
s = mp.a_series("UST2 fut", "ZT=F", "px", NOW)
check("8 unknown contract is flagged", any("contract not identified" in f for f in s["flags"]), True)
check("8 bars only, quote not mixed in", d1(s["dates"], s["rows"]), (front[DAYS[-1]] / front[DAYS[-2]] - 1) * 100, 1e-9)

# quotes refused, but yesterday's pick is on file: one contract on both sides of the move, as on 22 Dec 2026 for Brent
import tempfile  # noqa: E402
refused, mp.fut_quotes = mp.fut_quotes, lambda: None
real_now, mp.NOW = mp.NOW, dt.datetime(2026, 12, 8, 22, 38, tzinfo=dt.timezone.utc)
with tempfile.TemporaryDirectory() as tmp:
    mp.OI_HISTORY = os.path.join(tmp, "oi_history.csv")
    for day, want in (("2026-12-08", "UST2 fut (ZTH27)"), ("2026-11-20", "UST2 fut")):  # a pick over a week old is not used
        mp.FUT_STORED.clear()
        with open(mp.OI_HISTORY, "w") as f:
            f.write(f"date,symbol,oi\n2026-12-01,ZTZ26.CBT,4500000\n{day},ZTZ26.CBT,900\n{day},ZTH27.CBT,3900000\n"
                    if day > "2026-12-01" else f"date,symbol,oi\n{day},ZTH27.CBT,3900000\n")
        s = mp.a_series("UST2 fut", "ZT=F", "px", NOW)
        check(f"8 stored pick of {day}", s["name"], want)
        check(f"8 stored pick of {day} is flagged", any("last stored open interest" in f for f in s["flags"]), "(" in want)
        if "(" in want:
            check("8 1d on the stored contract", d1(s["dates"], s["rows"]), true_roll, 1e-9)
# a rebuild after midnight New York: the live contracts carry the new day, only an expiring one still has the old date
mp.NOW = dt.datetime(2026, 12, 9, 11, 50, tzinfo=dt.timezone.utc)
quote = lambda sym, oi, *when: {"symbol": sym, "openInterest": oi, "regularMarketPrice": 101.0, "regularMarketTime": utc(*when)}
mp.fut_quotes = lambda: {"ZTZ26.CBT": quote("ZTZ26.CBT", 900, 2026, 12, 8, 21), "ZTH27.CBT": quote("ZTH27.CBT", 3900000, 2026, 12, 9, 11, 40)}
check("8 afternoon rebuild keeps the most-held contract", mp.fut_contract("ZT"), "ZTH27.CBT")
mp.fut_quotes, mp.NOW, mp.OI_HISTORY = refused, real_now, ""
mp.FUT_STORED.clear()

# Yahoo's dollar index day runs to 23:59 New York: at 06:38 SGT the finished session is the last bar, not the one before
dx = dict(NYM, regularMarketPrice=99.99, regularMarketTime=utc(2026, 12, 8, 22, 28),
          currentTradingPeriod={"regular": {"start": utc(2026, 12, 8, 5), "end": utc(2026, 12, 9, 4, 59)}})
CHART[("DX-Y.NYB", "1d")] = (dx, [bar(d, 100 + 0.1 * i, 5) for i, d in enumerate(DAYS)])
s = mp.a_series("DXY", "DX-Y.NYB", "px", NOW)
check("8 dollar index shows the session that has just closed", s["dates"][-1], dt.date(2026, 12, 8))
check("8 dollar index row is not called stale", any(f.startswith("stale") for f in s["flags"]), False)

# a move across two unidentified contracts is not printed (Brent -1.43% on 22 Dec 2026 when the February contract rose)
assets, series, mp.ASSETS = mp.ASSETS, mp.a_series, [("TTF", "TTF=F", "px")]
CHART[("TTF=F", "1d")] = (dict(NYM, regularMarketPrice=66.4, regularMarketTime=utc(2026, 12, 8, 21, 59)), [bar(d, CLOSE[d], 5) for d in DAYS])
mp.A_CHECK.clear()
row, ok = mp.section_a()
mp.ASSETS = assets
check("8 blended row prints no move", [x.split(" [")[0] for x in row[2].split(" | ")[3:6]], ["1d n/a%", "1w n/a%", "1m n/a%"])
check("8 blended row says what to cite", "cite a settlement with its source" in row[2], True)
check("8 blended row is not self-checked", mp.A_CHECK, [])

# 9. self-check: a row whose 1d disagrees with the independent fetch is reported; an agreeing one is not
five = [bar(d, CLOSE[d]) for d in DAYS[-5:]]
mp.A_CHECK[:] = [("TAIEX", "px", "^TWII", "day", DAYS[-1], DAYS[-2], WRONG), ("TAIEX ok", "px", "^TWII", "day", DAYS[-1], DAYS[-2], TRUE)]
lines, n = mp.self_check(fetch=lambda sym, rng, interval, raw: (META, five), now_ts=NOW)
check("9 rows checked", n, 2)
check("9 one failure", len(lines), 1)
check("9 failure names the row", lines[0].startswith("SELF-CHECK FAIL TAIEX: 1d -4.85% in the row, +0.23%"), True)
# the second fetch in the bug state (last bar null, close in the quote) still recomputes the right move
lines, n = mp.self_check(fetch=lambda sym, rng, interval, raw: (META, five[:-1] + [bar(DAYS[-1], None)]), now_ts=NOW)
check("9 same verdict from a fetch with a null last bar", len(lines), 1)

# 10. exchange holidays (22 Dec 2026): every row has a calendar, and the table is the one the live functions use
check("10 only the 24-hour market has no calendar", [n for n, sym, _ in mp.ASSETS if not sym.endswith("=X") and n not in mp.CAL], ["BTC"])
check("10 every calendar has a list", set(mp.CAL.values()) - set(mp.HOLS), set())
check("10 weekdays inside the covered span only", [(k, d) for k, v in mp.HOLS.items() for d in v
      if not dt.date(2026, 11, 1) <= dt.datetime.strptime(d, "%y%m%d").date() <= mp.HOLS_END or dt.datetime.strptime(d, "%y%m%d").weekday() > 4], [])
with open(os.path.join(HERE, "../../supabase/functions/_shared/closures.ts")) as f:
    edge = {k: {d for d in v.split() if d >= "261101"} for k, v in re.findall(r"(\w+): '([0-9 ]+)'", f.read())}
venues = dict(US="XNYS", UST="XSIF", EU="XECB", DE="XETR", JP="XJPX", KR="XKRX", TW="XTAI", HK="XHKG", CN="XSHG", IN="XNSE", AU="XASX")
# closures.ts still lacks six days of 2027 (State Council notice of 5 Nov 2026, NSE circular CMTR/78111): shrink this when it is regenerated
lacks = {"CN": {"270211", "270212", "270505", "271006", "271007"}, "IN": {"270419"}}
for k, v in venues.items():
    check(f"10 {k} closes on the days closures.ts has", mp.HOLS[k] ^ edge[v], lacks.get(k, set()))

# 11. the mornings of 25 December to 5 January: each row shows its market's last session, says why, and is not called stale
VENUE = {  # label: symbol, time zone, open and close on the venue's clock
    "SPX": ("^GSPC", "America/New_York", 9.5, 16), "DAX": ("^GDAXI", "Europe/Berlin", 9, 17.5), "N225": ("^N225", "Asia/Tokyo", 9, 15.5),
    "KOSPI": ("^KS11", "Asia/Seoul", 9, 15.5), "CSI300": ("000300.SS", "Asia/Shanghai", 9.5, 15), "ASX200": ("^AXJO", "Australia/Sydney", 10, 16)}
SHUT = {"SPX": "1225 0101 0118", "DAX": "1224 1225 1231 0101", "N225": "1231 0101 0111", "KOSPI": "1225 1231 0101", "CSI300": "0101", "ASX200": "1225 1228 0101"}


def holiday_row(label, now, missing=()):
    """The section A row built at `now` from a bar on every day the venue was open, less the days in `missing`."""
    sym, tz, start, end = VENUE[label]
    at = lambda d, h: dt.datetime(d.year, d.month, d.day, int(h), int(h % 1 * 60), tzinfo=mp.ZoneInfo(tz)).timestamp()
    days = [d for d in weekdays(dt.date(2027, 1, 20), 60) if f"{d:%m%d}" not in SHUT[label] and at(d, end) <= now and str(d) not in missing]
    today = dt.datetime.fromtimestamp(now, mp.ZoneInfo(tz)).date()
    meta = {"exchangeTimezoneName": tz, "regularMarketPrice": 100.0 + len(days), "regularMarketTime": at(days[-1], end),
            "currentTradingPeriod": {"regular": {"start": at(today, start), "end": at(today, end)}}}
    CHART[(sym, "1d")] = (meta, [(at(d, start), *[101.0 + i] * 4, 1000) for i, d in enumerate(days)])
    s = mp.a_series(label, sym, "px", now)
    return str(s["dates"][-1]), s["flags"]


LAST, SPAN = "market closed {}: last session {}", "1d vs {} (closed {})"
for y, m, d, rows_ in (  # morning in Singapore: label, session shown, first flag
        (2026, 12, 25, (("SPX", "2026-12-24", None), ("N225", "2026-12-24", None), ("DAX", "2026-12-23", LAST.format("2026-12-24", "2026-12-23")))),
        (2026, 12, 26, (("SPX", "2026-12-24", LAST.format("2026-12-25", "2026-12-24")), ("KOSPI", "2026-12-24", LAST.format("2026-12-25", "2026-12-24")),
                        ("DAX", "2026-12-23", LAST.format("2026-12-24 to 2026-12-25", "2026-12-23")), ("N225", "2026-12-25", None), ("CSI300", "2026-12-25", None))),
        (2026, 12, 28, (("SPX", "2026-12-24", LAST.format("2026-12-25", "2026-12-24")), ("ASX200", "2026-12-24", LAST.format("2026-12-25", "2026-12-24")),
                        ("N225", "2026-12-25", None))),
        (2026, 12, 29, (("SPX", "2026-12-28", SPAN.format("2026-12-24", "2026-12-25")), ("KOSPI", "2026-12-28", SPAN.format("2026-12-24", "2026-12-25")),
                        ("DAX", "2026-12-28", SPAN.format("2026-12-23", "2026-12-24 to 2026-12-25")), ("N225", "2026-12-28", None),
                        ("ASX200", "2026-12-24", LAST.format("2026-12-25 to 2026-12-28", "2026-12-24")))),
        (2027, 1, 1, (("SPX", "2026-12-31", None), ("N225", "2026-12-30", LAST.format("2026-12-31", "2026-12-30")), ("CSI300", "2026-12-31", None))),
        (2027, 1, 4, (("SPX", "2026-12-31", LAST.format("2027-01-01", "2026-12-31")), ("CSI300", "2026-12-31", LAST.format("2027-01-01", "2026-12-31")),
                      ("KOSPI", "2026-12-30", LAST.format("2026-12-31 to 2027-01-01", "2026-12-30")))),
        (2027, 1, 5, (("SPX", "2027-01-04", SPAN.format("2026-12-31", "2027-01-01")), ("N225", "2027-01-04", SPAN.format("2026-12-30", "2026-12-31 to 2027-01-01"))))):
    build = dt.datetime(y, m, d, 6, 38, tzinfo=mp.SGT).timestamp()
    for label, session, flag in rows_:
        got = holiday_row(label, build)
        check(f"11 {label} on {y}-{m:02}-{d:02}", (got[0], (got[1] or [None])[0]), (session, flag))
got = holiday_row("SPX", utc(2026, 12, 29, 22, 38), ("2026-12-28", "2026-12-29"))
check("11 days Yahoo lacks are still stale", got, ("2026-12-24", ["stale by 2 d (last bar 2026-12-24; holiday or late data)"]))

# futures: 24 December's contract serves until the 28th, and a Globex quote on a US holiday is a live price, never a session
FUT = [d for d in weekdays(dt.date(2027, 1, 20), 60) if f"{d:%m%d}" not in SHUT["SPX"]]


def holiday_future(now, quoted):
    mp.NOW = dt.datetime.fromtimestamp(now, dt.timezone.utc)
    mp.FUT_Q["q"] = {f"ZT{c}.CBT": quote(f"ZT{c}.CBT", oi, *quoted) for c, oi in (("Z26", 900), ("H27", 3900000))}
    meta = dict(NYM, regularMarketPrice=101.0, regularMarketTime=utc(*quoted))
    CHART[("ZTH27.CBT", "1d")] = (meta, [bar(d, 100 + 0.01 * i, 5) for i, d in enumerate(FUT) if utc(d.year, d.month, d.day, 22) <= now])
    # intraday: to 17:00 New York, to 13:45 on Christmas Eve and on 18 January, which Globex trades without a settlement. When no
    # trading follows on the same evening Yahoo writes the settlement (here 90) over the last bar. Christmas Eve's bars stop early, at 95
    for name, step, start in (("60m", 3600, FUT[0]), ("5m", 300, dt.date(2026, 12, 1))):
        CHART[("ZTH27.CBT", name)] = (meta, rows := [])
        for i, d in enumerate(FUT + [dt.date(2027, 1, 18)]):
            ends = utc(d.year, d.month, d.day, 19 if f"{d:%m%d}" in ("1224", "0118") else 22)
            for t in range(utc(d.year, d.month, d.day, 0), ends, step) if d >= start and ends <= now else ():
                rows.append((t, *[90 if t + step == ends and (d.weekday() == 4 or f"{d:%m%d}" == "1224") else 95 if f"{d:%m%d}" == "1224" else 100 + 0.01 * i] * 4, 5))
    return mp.a_series("UST2 fut", "ZT=F", "px", now)


mp.fut_quotes = lambda: mp.FUT_Q["q"]
EARLY = "2026-12-24 closed early: its close is the day's last quote or settlement, not a 17:00 price"
for now, quoted, session, flags in (
        (utc(2026, 12, 24, 22, 4), (2026, 12, 24, 18), "2026-12-24", [EARLY]),
        (utc(2026, 12, 25, 22, 38), (2026, 12, 24, 18), "2026-12-24", [LAST.format("2026-12-25", "2026-12-24"), EARLY]),
        (utc(2026, 12, 27, 22, 38), (2026, 12, 24, 18), "2026-12-24", [LAST.format("2026-12-25", "2026-12-24"), EARLY]),
        (utc(2026, 12, 28, 22, 38), (2026, 12, 28, 21, 59), "2026-12-28", [EARLY, SPAN.format("2026-12-24", "2026-12-25")]),
        (utc(2027, 1, 18, 22, 38), (2027, 1, 18, 18), "2027-01-15", [LAST.format("2027-01-18", "2027-01-15")])):
    s = holiday_future(now, quoted)
    check(f"11 future quoted {quoted}", (s["name"], str(s["dates"][-1]), s["flags"]), ("UST2 fut (ZTH27)", session, flags))
    check(f"11 future quoted {quoted}: 17:00 New York on both days", s["basis"], "fut5")
    check(f"11 future quoted {quoted}: no settlement in either close", [round(x[4], 6) for x in s["rows"][-2:]],
          [round(100 + 0.01 * FUT.index(d), 6) for d in s["dates"][-2:]])
    mp.A_CHECK[:] = [("UST2 fut", "px", "ZTH27.CBT", s["basis"], s["dates"][-1], s["dates"][-2], d1(s["dates"], s["rows"]))]
    check(f"11 future quoted {quoted}: the self-check agrees", mp.self_check(now_ts=now), ([], 1))
check("11 the holiday quote is shown as live", s["live"], (101.0, utc(2027, 1, 18, 18)))
mp.NOW = dt.datetime(2026, 12, 28, 22, 38, tzinfo=dt.timezone.utc)
check("11 a contract last quoted on the 24th is late once the 28th has closed",
      mp._pick_contract({"A": quote("A", 9, 2026, 12, 24, 18)}, ["A"]), (None, "stale by 1 d (last quote 2026-12-24 NY)"))

# 22 December 2026, silver: Yahoo's daily row of the 21st is the settlement, the newest one a trade (and in the evening the
# next session's), so 1d mixed the two. Both closes are the 17:00 New York prices, and the self-check follows them.
now = utc(2026, 12, 22, 22, 4)
holiday_future(now, (2026, 12, 22, 21, 59))
px = {dt.date(2026, 12, 21): (42.285, 42.306), dt.date(2026, 12, 22): (41.76, 41.735)}
day_of = lambda t: dt.datetime.fromtimestamp(t, mp.NY).date()
meta, daily = CHART[("ZTH27.CBT", "1d")]
CHART[("ZTH27.CBT", "1d")] = (meta, [(b[0], *[px[day_of(b[0])][1]] * 4, 5) if day_of(b[0]) in px else b for b in daily])
CHART[("ZTH27.CBT", "5m")] = (meta, [(b[0], *[px[day_of(b[0])][0]] * 4, 5) if day_of(b[0]) in px and b[0] >= utc(2026, 12, day_of(b[0]).day, 21)
                                     else b for b in CHART[("ZTH27.CBT", "5m")][1]])
s = mp.a_series("UST2 fut", "ZT=F", "px", now)
move = (41.76 / 42.285 - 1) * 100
check("12 1d from 17:00 to 17:00", (str(s["dates"][-1]), round(d1(s["dates"], s["rows"]), 6)), ("2026-12-22", round(move, 6)))
mp.A_CHECK[:] = [("UST2 fut", "px", "ZTH27.CBT", s["basis"], s["dates"][-1], s["dates"][-2], move)]
check("12 the self-check measures the same", mp.self_check(now_ts=now), ([], 1))
full = CHART[("ZTH27.CBT", "5m")]  # the 21st is missing from the intraday bars: no one-day move, and it says why
CHART[("ZTH27.CBT", "5m")] = (meta, [b for b in full[1] if day_of(b[0] + 7 * 3600) != dt.date(2026, 12, 21)])
assets, mp.ASSETS = mp.ASSETS, [("UST2 fut", "ZT=F", "px")]
mp.A_CHECK.clear()
row = mp.section_a()[0][2]
check("12 a missing session leaves no 1d", (" | 1d n/a% [n/a] | " in row, "1d n/a: -" in row or "1d n/a: +" in row, "BAR GAP 2026-12-21" in row), (True, True, True))
check("12 and the self-check does not agree with it", mp.self_check(now_ts=now)[0][0].startswith("SELF-CHECK FAIL UST2 fut"), True)
mp.ASSETS = assets
CHART[("ZTH27.CBT", "5m")] = full
minutes, CHART[("ZTH27.CBT", "5m")] = CHART[("ZTH27.CBT", "5m")], (meta, [])
s = mp.a_series("UST2 fut", "ZT=F", "px", now)
check("12 without intraday bars the row says so", (s["basis"], s["flags"]), ("fut", ["daily bars (no intraday ones): 1d can run from a settlement to a last trade"]))
CHART[("ZTH27.CBT", "5m")] = (meta, [b for b in minutes[1] if b[0] < utc(2026, 12, 22, 17)])
check("12 nor does an intraday series that stopped at noon count", mp.a_series("UST2 fut", "ZT=F", "px", now)["basis"], "fut")
mp.A_CHECK.clear()
mp.fut_quotes, mp.NOW, mp.FUT_Q["q"] = refused, real_now, None

# FX: the thin quotes of 25 December and 1 January are no session, whatever year it is
hr = [(t, 1.09, 1.09, 1.09, 1.09, 0) for t in range(utc(2026, 12, 21, 22), utc(2026, 12, 29, 22), 3600)
      if not utc(2026, 12, 25, 22) <= t < utc(2026, 12, 27, 22)]
check("11 FX sessions around Christmas", [str(d) for d in mp.fx_ny_sessions(hr, utc(2026, 12, 28, 22, 38))[0]][-4:],
      ["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-28"])
check("11 FX on Saturday 26 December expects the 24th", mp.expected_session(utc(2026, 12, 25, 22, 38), mp.NY, True, cal="FX"), dt.date(2026, 12, 24))
dd = [(utc(2025, 12, d), 1.0 + d / 1000, 1.1, 1.0, 1.0, 0) for d in (24, 25, 26, 29)]
check("11 daily fallback skips 25 December", [str(d) for d in mp.fx_london_shift(dd)[0]], ["2025-12-24", "2025-12-26"])

# a printed value on a closing day: dropped in the US (VIX repeats on Thanksgiving), kept elsewhere (India's Diwali evening)
week = [dt.date(2026, 11, d) for d in (23, 24, 25, 26, 27)]
ny_meta = dict(NYM, regularMarketPrice=20.0, regularMarketTime=utc(2026, 11, 27, 18))
check("11 VIX on Thanksgiving is no session", dt.date(2026, 11, 26) in mp.session_bars(ny_meta, [bar(d, 20.0, 14) for d in week], utc(2026, 11, 28), cal="US")[0], False)
week = [dt.date(2026, 11, d) for d in (6, 9, 10, 11)]
in_meta = {"exchangeTimezoneName": "Asia/Kolkata", "regularMarketPrice": 20.0, "regularMarketTime": utc(2026, 11, 11, 10)}
check("11 the Diwali session is kept", mp.session_bars(in_meta, [bar(d, 20.0, 4) for d in week], utc(2026, 11, 12), cal="IN")[0], week)
check("11 a null bar on a closing day is no gap", mp.session_bars(in_meta, [bar(d, None if d.day == 10 else 20.0, 4) for d in week], utc(2026, 11, 12), cal="IN")[2]["gaps"], [])

# the Treasury curve and the yield tables count each market's own days
at = lambda *a: dt.datetime(*a, tzinfo=dt.timezone.utc)
for now, want in ((at(2026, 12, 25, 22, 38), "2026-12-24"), (at(2026, 12, 27, 22, 38), "2026-12-24"), (at(2026, 12, 28, 22, 38), "2026-12-24"),
                  (at(2026, 12, 28, 23, 30), "2026-12-28"), (at(2027, 1, 3, 22, 38), "2026-12-31")):
    check(f"11 curve expected at {now}", str(mp.k_expected_ust(now)), want)
check("11 curve of the 24th is current on the 28th", mp.k_stale(dt.date(2026, 12, 24), dt.date(2026, 12, 24)), "")
check("11 curve of the 23rd is one day late", mp.k_stale(dt.date(2026, 12, 23), dt.date(2026, 12, 28)).startswith("STALE by 2 d"), True)
mp.NOW = at(2026, 12, 27, 22, 38)
check("11 yields on Monday 28 December", [mp._r_overdue("2026-12-24", "US"), mp._r_overdue("2026-12-23", "DE"), mp._r_overdue("2026-12-24", "JP"),
                                         mp._r_overdue("2026-12-23", "US"), mp._r_overdue("2026-12-24", "CA")], [0, 0, 1, 1, 0])
# Tuesday 12 January 2027: Tokyo was shut on Monday, so Friday's yield is current and Thursday's is late; after Golden
# Week, 30 April is the last session on the morning of 6 May
mp.NOW = at(2027, 1, 11, 22, 38)
check("11 JGB rows on 12 January", [mp._gov_stale(d, "JP") for d in ("2027-01-07", "2027-01-08")], [True, False])
mp.NOW = at(2027, 5, 5, 22, 38)
check("11 JGB rows on 6 May", [mp._gov_stale(d, "JP") for d in ("2027-04-28", "2027-04-30")], [True, False])
mp.NOW = real_now

# 22 Dec 2026: Yahoo left that day's close blank for most indices, so 1w spanned six sessions. The close is filled from the
# previous close or the day's last 5-minute price; one that cannot be confirmed stays a gap.
days = weekdays(dt.date(2026, 12, 23), 45)
level = {d: 100.0 + i for i, d in enumerate(days)}
blank, last = days[-2], days[-1]
now = utc(2026, 12, 23, 22, 38)


def index_day(previous, blanks=(blank,), end=20, shown=last):
    """An index in New York with blank daily closes; `end` is the UTC hour of the blank day's last 5-minute bar."""
    meta = dict(NYM, regularMarketPrice=level[last], regularMarketTime=utc(2026, 12, 23, 21), previousClose=previous)
    CHART[("^GSPC", "1d")] = (meta, [bar(d, None if d in blanks or d > shown else level[d], 14) for d in days])
    CHART[("^GSPC", "5m")] = (meta, [bar(d, level[d] * 1.001, h) for d in days[-20:] for h in (15, end if d == blank else 20)])
    s = mp.a_series("SPX", "^GSPC", "px", now)
    st = mp.price_stats("px", s["rows"], None)
    mp.mask_gaps(st, s["dates"], s["gaps"])
    return s, st


pct = lambda a, b: round((a / b - 1) * 100, 6)
for name, args in (("in the middle of the file", {}), ("under a close that is only in the quote", dict(shown=days[-3]))):
    s, st = index_day(level[blank], **args)
    check(f"13 blank {name}: 1d and 1w", (round(st["d1"], 6), round(st["w1"], 6), s["gaps"]),
          (pct(level[last], level[blank]), pct(level[last], level[days[-6]]), []))
    check(f"13 blank {name}: the source is named", [x for x in s["flags"] if "filled" in x],
          ["2026-12-22 close filled from Yahoo's previous close (blank in Yahoo's daily file)"])
for name, old in (("days old", level[days[-4]]), ("missing", None), ("a repeat of an earlier close", level[days[-3]])):
    s, st = index_day(old)
    check(f"13 previous close {name}: the 5-minute price is used", round(st["d1"], 6), pct(level[last], level[blank] * 1.001))
s, st = index_day(level[days[-3]], blanks=(days[-3], blank))
check("13 two blanks, both filled", (s["gaps"], round(st["w1"], 6)), ([], pct(level[last], level[days[-6]])))
s, st = index_day(level[blank], end=17)
check("13 a day whose bars stop at noon stays a gap", (s["gaps"], st["d1"] != st["d1"]), ([blank], True))
index_day(level[blank])
assets, mp.ASSETS, mp.NOW = mp.ASSETS, [("SPX", "^GSPC", "px")], dt.datetime(2026, 12, 23, 22, 38, tzinfo=dt.timezone.utc)
mp.A_CHECK.clear()
row = mp.section_a()[0][2]
check("13 the row prints the one-day move", f"1d {mp.fmt(pct(level[last], level[blank]))}%" in row, True)
check("13 the self-check has the same blank, so it neither agrees nor fails", mp.self_check(now_ts=now), ([], 0))
mp.A_CHECK.clear()
mp.FILLED.clear()
mp.ASSETS, mp.NOW = assets, real_now

print("FAILED: " + "; ".join(fails) if fails else "test_marketpack_sessions: all checks passed")
sys.exit(1 if fails else 0)
