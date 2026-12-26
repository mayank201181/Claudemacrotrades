"""Separate retained-state transitions from changes to a published observation."""
from collections import Counter
import hashlib
import json

from rollforward import read, HERE, CACHE
from assemble import read_rows

LATER = "5bac41e2398d0ff3b2ff9db464ad1f5c59deeee9"


def main():
    second = json.loads((HERE/"rollforward.json").read_text())["new_build"]
    old, new = map(read, (second, LATER))
    a,b = ({(r["c"],r["i"]):r for r in doc["rows"]} for doc in (old,new))
    assert a.keys() == b.keys() and len(a) == len(new["rows"])
    assert not any((a[k].get("v"),a[k].get("d")) != (r.get("v"),r.get("d")) for k,r in b.items())
    switched = [k for k in a if a[k]["st"] != b[k]["st"]]
    changes = Counter((a[k]["st"], b[k]["st"]) for k in switched)
    assert set(changes) == {("ok","retained"),("retained","ok")}
    keys = ("policy_rate","rates_curve_policy_rate","real_policy_rate","last_rate_change",
            "overnight_less_policy","overnight_fix","overnight_treps","fx_fix","fx_usd")
    state = {f:b["India",f]["st"] for f in keys}
    assert "backwards" in b["India","policy_rate"]["e"] and state["policy_rate"] == "retained"
    terms = {r["country"]:r for r in read_rows(HERE/"rollforward.csv") if r["indicator"] == "policy_rate"}
    for c,row in terms.items():
        assert (b[c,"policy_rate"].get("pending") or "") == row["pending"]
    gaps = {c:float(x["decision_minus_build_bp"]) for c,x in terms.items() if float(x["decision_minus_build_bp"])}
    file = CACHE/"countries"/("rollforward-"+LATER+".json")
    receipt = dict(earlier=second,build=LATER,fetch_utc=new["fetch_utc"],sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                   same_value_and_date=len(b),state_changes=len(switched),
                   to_retained=dict(sorted(Counter(k[0] for k in switched if b[k]["st"]=="retained").items())),
                   from_retained=dict(sorted(Counter(k[0] for k in switched if a[k]["st"]=="retained").items())),
                   decision_gaps_bp=gaps,india=state,india_policy_rollback_prevented=True)
    print(json.dumps(receipt,indent=2))


if __name__=="__main__":
    main()
