"""Desk study data pull: Yahoo chart API daily closes for the universe in universe.csv, from 2000.

Usage: python3 -I fetch.py <universe.csv> <out_dir>
Writes <out_dir>/<name>.csv (date,close) and <out_dir>/_meta.csv (name,sym,cls,unit,first,last,n,pulled_utc).
Yahoo answers 429 to any User-Agent fuller than "Mozilla/5.0". Continuous futures (=F) are not roll-adjusted.
Currencies (=X): since about 2010 Yahoo's daily bar is a snapshot at 00:00 London, so its "close" is really the close of
the session before. Checked 2 Jan 2027 against Interactive Brokers (EURUSD, 2026): raw 21bp off the same day's close at
the median, this file's series 3bp. So fx_rows() builds 17:00 New York closes: hourly bars for the last two years; the
next bar's open from 2010 to there (a Friday then carries the weekend gap); the bar's own close before 2010.
"""
import csv, datetime as dt, importlib.util, json, os, sys, time, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

FX_SHIFT_FROM = "2010-01-01"  # before this the daily bar still held its own day's close (EURUSD v DXY, by year)

def scanner():
    """scripts/scanner/scanner.py, for its tested 17:00 New York functions; fails loudly if the folder moved."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scanner", "scanner.py")
    spec = importlib.util.spec_from_file_location("scanner", path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def bars(res):
    q = res["indicators"]["quote"][0]
    return list(zip(res.get("timestamp") or [], q["open"], q["high"], q["low"], q["close"]))

def fx_rows(daily, hourly, now, S=None):
    """Yahoo daily and hourly bars of one =X symbol -> [(date, 17:00 New York close)]."""
    S = S or scanner()
    sess = [(r[0], r[1]) for r in S.fx_ny_sessions(hourly, now)[1:]]  # the first hourly session is partial
    if len(sess) < S.FX_HOURLY_MIN:
        raise RuntimeError(f"only {len(sess)} hourly sessions")
    own = {}
    for t, o, h, l, c in daily:
        d = dt.datetime.fromtimestamp(t, S.LDN).date()
        if c and c == c and S.fx_open(d) and d.isoformat() < FX_SHIFT_FROM:
            own[d.isoformat()] = c
    # Yahoo has a few garbage opens (USDTWD Sep 2013, AUDUSD Oct 2022): an open 4% off the bars on both sides is dropped
    ok = [r for r in daily if r[1] and r[4] and r[1] == r[1] and r[4] == r[4]]
    off = lambda a, b: abs(a / b - 1) > 0.04
    bad = {dt.datetime.fromtimestamp(a[0], S.LDN).date().isoformat() for a, b in zip(ok, ok[1:])
           if off(b[1], a[4]) and off(b[1], b[4])}
    day = list(own.items()) + [(r[0], r[1]) for r in S.fx_london_shift(daily)
                               if r[0] >= FX_SHIFT_FROM and r[0] not in bad]
    return [r for r in sorted(day) if r[0] < sess[0][0]] + sess

def pull(sym, span=None, interval="1d"):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(sym)
           + (f"?range={span}" if span else f"?period1=946684800&period2={int(time.time())}") + f"&interval={interval}")
    err = None
    for _ in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30)
            return json.load(r)["chart"]["result"][0]
        except Exception as e:  # retry on 429/timeouts
            err = e; time.sleep(3)
    raise RuntimeError(f"{sym}: {err}")

def save(out, row, pts, meta):
    with open(f"{out}/{row['name']}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "close"]); w.writerows(pts)
    meta.append([row["name"], row["yahoo"], row["cls"], row["unit"], pts[0][0], pts[-1][0], len(pts),
                 time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())])

def main(universe, out):
    meta, S = [], scanner()
    for row in csv.DictReader(open(universe)):
        try:
            res = pull(row["yahoo"])
        except Exception as e:
            print("FAIL", row["name"], e); continue
        ts, c = res.get("timestamp") or [], res["indicators"]["quote"][0]["close"]
        if len(ts) < 50:
            print("FAIL", row["name"], "short history"); continue
        if row["yahoo"].endswith("=X"):
            try:
                pts = fx_rows(bars(res), bars(pull(row["yahoo"], "730d", "60m")), time.time(), S)
            except Exception as e:  # never fall back to the raw closes: they are a day late
                print("FAIL", row["name"], "17:00 New York closes:", e); continue
            save(out, row, pts, meta); time.sleep(0.4); continue
        # the exchange's own clock for each date: today's gmtoffset puts a summer midnight bar (futures, DXY) a day early
        z = ZoneInfo(res["meta"]["exchangeTimezoneName"])
        day = lambda t: dt.datetime.fromtimestamp(t, z).strftime("%Y-%m-%d")
        save(out, row, [(day(t), v) for t, v in zip(ts, c) if v is not None], meta)
        time.sleep(0.4)
    with open(f"{out}/_meta.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["name", "sym", "cls", "unit", "first", "last", "n", "pulled_utc"]); w.writerows(meta)
    print("fetched", len(meta))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
