"""Optional point-in-time cross-checks. Never imported by data or return calculations."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import requests

PATHS = {"countries":"countries-data/countries.json",
         "technical":"technicals-data/indicator-assets/DE10Y.json",
         "indicator_index":"technicals-data/indicators.json"}
URL = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/"


def crosscheck(root, mode):
    root.mkdir(parents=True, exist_ok=True)
    for key, path in PATHS.items():
        dst = root / (key + ".json")
        if mode=="fetch" and not dst.exists():
            r = requests.get(URL+path, timeout=30)
            print(key, r.status_code)
            if r.status_code!=200:
                continue
            data = r.json()
            dst.write_bytes(r.content)
            meta = dict(url=URL+path, retrieved=datetime.now(timezone.utc).isoformat(),
                        sha256=sha256(r.content).hexdigest())
            (root / (key+".meta")).write_text(json.dumps(meta))
        if dst.exists():
            data = json.loads(dst.read_bytes())
            print(key, list(data)[:12] if isinstance(data,dict) else type(data))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--mode",choices=["fetch","replay"],required=True)
    crosscheck(**vars(p.parse_args()))

def status_evidence(root, cutoff, rates):
    """Report availability only. An older reading cannot fill a missing observation."""
    import pandas as pd

    if not root:
        return {}
    response = {}
    for name in PATHS:
        path = root / (name + ".json")
        if path.exists():
            receipt = json.loads((root / (name + ".meta")).read_text())
            assert receipt["url"] == URL+PATHS[name] and receipt["sha256"] == sha256(path.read_bytes()).hexdigest()
            response[name] = json.loads(path.read_bytes())
    notes = {}
    if "technical" in response and "indicator_index" in response:
        idx = response["indicator_index"]
        if idx["build_id"] == response["technical"]["build_id"] and pd.Timestamp(idx["snapshot_utc"])<=cutoff:
            de = next(a for a in idx["assets"] if a["id"]=="DE10Y")
            if de["status"]=="stale":
                notes["DE10Y"] = f"technicals-data stale as of {de['daily']}, excluded"
    if "countries" in response and pd.Timestamp(response["countries"]["fetch_utc"])<=cutoff:
        pending = rates.get("NZD")
        rows = [r for r in response["countries"]["rows"]
                if r["c"]=="New Zealand" and r["i"]=="policy_rate"]
        if rows and pending is not None and pending.iloc[-1].quality=="pending_official":
            when = pending.iloc[-1].available_utc
            if pd.Timestamp(rows[0]["d"],tz="UTC") < when:
                notes["NZD"] = f"countries-data as of {rows[0]['d']} predates pending decision, excluded"
    return notes
