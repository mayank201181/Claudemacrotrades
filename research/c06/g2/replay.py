"""Run this against both pinned and corrected code after check.py; public Treasury, no History."""
import json
from decimal import Decimal
from pathlib import Path
import sys
from datetime import date
from check import inputs, get, walk

sys.path.insert(0, str(Path(sys.argv[1] if len(sys.argv)>1 else ".").resolve()))
from seasonality.core import Series, backtest

m = get("seasonality","meta.json")
published = get("seasonality","bt.json")
raw, hashes = inputs(date.fromisoformat(m["asof"]))
counts = {"settings":0, "different_vs_published":0, "representation_sensitive":0, "disagree_with_independent":0}
for tenor in (1,2,3,5,7,10,20,30):
    sid = f"CRV_US_GOV_{tenor}Y"
    key = f"{tenor} Yr"
    rows = [(day, r[key]) for day,r in sorted(raw.items()) if r.get(key,'').strip() not in ('','N/A')]
    def result(unit, conv):
        s = Series({"id":sid,"unit":unit,"asset_class":"Rates"},[d for d,v in rows],[conv(v) for d,v in rows])
        return backtest(s)
    pct = result("%",float)
    exact = result("bp",lambda v:int(Decimal(v)*100))
    ref = list(zip(*[(d, int(Decimal(v)*1000)) for d,v in rows]))
    checks = [walk(ref,m,l,h,k,t) for l in m["lookbacks"] for h in m["horizons"]
              for k in m["hits"] for t in m["meds"]]
    assert len(checks)*3 == len(pct) == len(exact) == len(published[sid])
    for j in range(0,len(exact),3):
        counts['settings'] += 1
        counts['different_vs_published'] += pct[j:j+3] != published[sid][j:j+3]
        counts['representation_sensitive'] += pct[j:j+3] != exact[j:j+3]
        counts['disagree_with_independent'] += pct[j:j+3] != checks[j//3]
print(json.dumps(counts,sort_keys=True))
