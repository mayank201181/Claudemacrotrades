"""Public cross-tab comparisons and static Positioning metadata. No SQL is executed."""
import csv
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from snapshot import get

cot = get("cftc","cftc.json")
rows = {r["key"]:r for r in cot["rows"]}
trend = get("trend","ta_summary.json")
checks = Counter()
for row in trend["rows"]:
    c = row.get("cftc")
    if not c:
        continue
    key = c["contract"]
    payload = rows[key]
    symbol = row.get("symbol") or row.get("asset")
    cat = "mm" if payload["asset"] in {"Energy","Metals"} else "lev"
    z = payload["g"][cat]["z3y"]
    flip = symbol.startswith("UST") or (len(symbol)==6 and symbol.startswith("USD"))
    checks["mapped"] += 1
    checks["date"] += int(c["report_date"]==payload["d"])
    checks["category"] += int(c["group"]==cat)
    checks["net z"] += int(c["net_z3y"]==z)
    checks["quote z"] += int(c["quote_z3y"]==(-z if flip else z))
    if symbol in {"NKY","UST30Y"}:
        print("Trend proxy",symbol,key,cat,"quote sign reversed",flip)
print("Trend exact comparisons",dict(checks))
print("CFTC",cot["meta"]["windows"],"midrank with endpoints, latest included")
fx = get("drivers","drivers.json")["dollar"]["cftc"]
print("Drivers seven-contract USD basket dates",{k:v["as_of"] for k,v in fx.items()})
pack = Path("scripts/marketpack/marketpack.py").read_text()
print("market pack cap", re.findall(r"for _, v in wk\]\[-([0-9]+):",pack), "including latest")
source = Path("supabase/migrations/009_positioning.sql").read_text()
meta = source.split(") v(series_id",1)[0]
spec = [next(csv.reader([line.strip()[1:].split(")",1)[0]],quotechar="'",skipinitialspace=True))
        for line in meta.splitlines() if line.startswith("  ('") and "'CFTC:" in line]
families = Counter()
for item in spec:
    code, market = item[:2]
    if "COT_NET_PCT_OI" in code:
        family = "Legacy non-commercial %OI"
    elif "TFF" in code:
        family = "TFF funds" if "LEV_" in code else "TFF asset managers"
    else:
        family = "Disaggregated managed money"
    families[family] += 1
print("Positioning CFTC labels",len(spec),dict(families),"SPX/Nasdaq described as e-mini, code unverified")
for marker in ["distinct on (x.series_id, x.as_of)", "lag(o.v, m.k4)", "w.d > l.d - interval '3 years'",
               "pct >= 0.9", "sa.n_all >= m.nmin_all", "biggest inflow", "most long '"]:
    print("static match",marker,source[:source.index(marker)].count("\n")+1)
# Counterexample for the observation-lag query, allowing repeated vintages per position date.
anchor = date.fromisoformat(cot["meta"]["report_date"])
monday = anchor + timedelta(days=7-anchor.weekday())
dates = [anchor-timedelta(weeks=i) for i in range(5,-1,-1)] + [monday+timedelta(days=i) for i in (0,2,7,9,14)]
observations = [(d,i) for i,d in enumerate(dates)] + [(dates[-1],len(dates))]
daily = sorted(dict(observations))
weekly = list({d.isocalendar()[:2]:d for d in daily}.values())
print("synthetic vintages",len(observations),"latest per date",len(daily),"latest per ISO week",len(weekly))
print("four-report lag (days)",(daily[-1]-daily[-5]).days,"four-week lag (days)",(weekly[-1]-weekly[-5]).days)
