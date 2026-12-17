"""Separate Alt release compatibility sample after #611. No raw values in the receipt."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import snapshot

ALT = "9742687756e78a780244b64f7981a57579996d8b"
SEED = 20261216


def check():
    pinned = snapshot.get("alt", "alt.json")
    snapshot.CACHE = snapshot.CACHE / "compatibility" / ALT
    snapshot.REFS["alt"] = ALT
    path = snapshot.download("alt", "alt.json")
    snapshot.download("asiaflows", "asiaflows.json")
    payload = json.loads(path.read_bytes())
    current = {p["id"]:p for p in payload["series"]}
    before = {p["id"]:p for p in pinned["series"]}
    assert len(current) == len(payload["series"])
    added = sorted(current.keys() - before.keys())
    receipt = dict(public_revision=ALT, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        built_at=payload["built_at"], count=len(current), common=len(before.keys() & current.keys()),
        missing_from_new=sorted(before.keys() - current.keys()),
        missing_tags=sorted(p["id"] for p in current.values() if not p.get("touches")),
        kinds=dict(Counter(p["kind"] for p in current.values())),
        added=[dict(id=k,kind=current[k]["kind"],unit=current[k].get("unit"),as_of=current[k].get("as_of"),
                    failed=bool(current[k].get("error"))) for k in added])
    print(json.dumps(receipt, indent=2))


if __name__=="__main__":
    check()
