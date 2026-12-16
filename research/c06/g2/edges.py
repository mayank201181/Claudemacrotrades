"""Inject one failure between window and replay assembly. Read no private inputs."""
import json
import sys
from pathlib import Path
from datetime import date, timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from check import get

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from seasonality import core, build

seed = 20261216
end = date.fromisoformat(str(seed))
days = np.arange(np.datetime64(end-timedelta(days=2000)), np.datetime64(end))
days = days[np.is_busday(days)]
noise = np.random.default_rng(seed).integers(-2,3,len(days)).cumsum()
inputs = [(dict(id=i,asset_class="Rates",unit="bp",status="ok"),days,noise) for i in ("PASS","FAIL")]
original = core.backtest


def interrupt_one(s):
    if s.meta["id"] == "FAIL":
        raise RuntimeError("simulated")
    return original(s)


with TemporaryDirectory() as d, patch.object(core, 'backtest', interrupt_one):
    root = Path(d)
    m = build.build(dict(asof=str(days[-1]),series=[r[0] for r in inputs]),inputs,root)
    print(json.dumps(dict(coverage=m['coverage'], referenced=[x["id"] for x in m["series"]],
                         with_replay=list(json.loads((root/"bt.json").read_bytes())),
                         with_upcoming=list(json.loads((root/"upcoming.json").read_bytes())),
                         hashes=len(m.get("sha256",{}))),sort_keys=True))

meta = get("seasonality","meta.json")
assets = meta["series"]
bt = get("seasonality","upcoming.json")
flat = sum(bool(v) and all(z==0 for z in v)
           for s in assets for horizon in bt[s['id']][0] for k in (5,10,20)
           if len(v:=[z for z in horizon[:k] if z is not None]) == k)
print(json.dumps(dict(behind_without_session_flag=sum(s["last"]<meta["asof"] and not s["stale"] for s in assets),
                      positive_stale_field=sum(bool(s['stale']) for s in assets),
                      all_flat_examples=flat,short_analog_arrays=sum(len(v)<5
                      for r in get('seasonality','analogs.json').values() for v in r.values()))))
