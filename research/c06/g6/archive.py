"""DXY public checkpoint and Friday overlay from the two pinned archives cited in flows/methods.md."""
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen


BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent))
from snapshot import get

methods = Path("flows/methods.md").read_text()
def load(name):
    link = re.search(r"\["+name+r"\]\(([^)]+)\)",methods)[1]
    raw = link.replace("github.com/", "raw.githubusercontent.com/").replace("/blob/","/")
    with urlopen(Request(raw, headers={"User-Agent":"MacroDesk/C06"}),timeout=45) as f:
        return f.read()

def main():
    flow = get("flows","flows.json")
    old = json.loads(load("public Drivers receipt"))
    target = next(t for t in old["targets"] if t["key"]=="DXY")
    for label in ["Market archive","Second Yahoo archive"]:
        raw = load(label)
        assert hashlib.sha256(raw).hexdigest() in methods
        f = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
        idx = next(i for i,name in enumerate(f[0]) if name.lower()=="close")
        close = {r[0][:10]:float(r[idx]) for r in f if r and re.match(r"^\d{4}-\d\d-\d\d",r[0]) and r[idx]}
        valid = [close[d] for d in sorted(close) if d<=target["last_date"]]
        compared = [abs(100*(valid[-1]/valid[-n-1]-1)-target["moves"][key])<.000501
                    for key,n in (("1d",1),("1w",5),("1m",21),("3m",63))]
        print(label, target["last_date"], "DXY horizon matches",sum(compared),"/",len(compared))
        pairs = [(close[r["date"]],r["dxy"]) for r in flow["weekly"] if r["date"] in close and r["dxy"] is not None]
        ul, vl = pairs[0]
        print("DXY Friday rebasing matches",sum(abs(a/ul - b/vl)<1e-7 for a,b in pairs),"/",len(pairs))
        assert all(compared)

if __name__=="__main__":
    main()
