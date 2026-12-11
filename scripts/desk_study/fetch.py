"""Desk study data pull: Yahoo chart API daily closes for the universe in universe.csv, from 2000.

Usage: python3 -I fetch.py <universe.csv> <out_dir>
Writes <out_dir>/<name>.csv (date,close) and <out_dir>/_meta.csv (name,sym,cls,unit,first,last,n,pulled_utc).
Yahoo answers 429 to any User-Agent fuller than "Mozilla/5.0". Yahoo daily FX bars are not 17:00 New York closes:
for today's FX levels use the scanner's NY17 series. Continuous futures (=F) are not roll-adjusted.
"""
import csv, json, sys, time, urllib.parse, urllib.request

def pull(sym):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(sym)
           + f"?period1=946684800&period2={int(time.time())}&interval=1d")
    err = None
    for _ in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30)
            return json.load(r)["chart"]["result"][0]
        except Exception as e:  # retry on 429/timeouts
            err = e; time.sleep(3)
    raise RuntimeError(f"{sym}: {err}")

def main(universe, out):
    meta = []
    for row in csv.DictReader(open(universe)):
        try:
            res = pull(row["yahoo"])
        except Exception as e:
            print("FAIL", row["name"], e); continue
        ts, c = res.get("timestamp") or [], res["indicators"]["quote"][0]["close"]
        if len(ts) < 50:
            print("FAIL", row["name"], "short history"); continue
        g = res["meta"].get("gmtoffset", 0)
        day = lambda t: time.strftime("%Y-%m-%d", time.gmtime(t + g))
        with open(f"{out}/{row['name']}.csv", "w", newline="") as f:
            w = csv.writer(f); w.writerow(["date", "close"])
            for t, v in zip(ts, c):
                if v is not None: w.writerow([day(t), v])
        meta.append([row["name"], row["yahoo"], row["cls"], row["unit"], day(ts[0]), day(ts[-1]), len(ts),
                     time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())])
        time.sleep(0.4)
    with open(f"{out}/_meta.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["name", "sym", "cls", "unit", "first", "last", "n", "pulled_utc"]); w.writerows(meta)
    print("fetched", len(meta))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
