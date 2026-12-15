"""Run Technicals acquisition on a copy of public baseline inputs. Save dates and diagnostic counts only."""

from __future__ import annotations

import argparse
import json
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from technicals import daily, data, feeds, fx_tail, publish


def main(a):
    seed = a.seed_cache
    root = a.working_copy
    if root.resolve().is_relative_to(seed.resolve()) or root.resolve().is_relative_to(Path.cwd().resolve()):
        raise ValueError("Use a separate transient work directory")
    if not root.exists():
        shutil.copytree(seed, root)
    manifest = seed / "coverage.csv"
    before = pd.read_csv(manifest if manifest.is_file() else seed / "acquired.csv", keep_default_na=False).set_index(
        "asset"
    )
    groups = feeds.assets()
    ids = sorted(s for s in before.index if groups[s][0].startswith("FX") or s in feeds.FUTURES)
    if a.subset:
        ids = [s for s in ids if s in a.subset]
    now = pd.Timestamp(datetime.now(UTC))
    started = time.monotonic()
    if not a.replay:
        rows = data.run(root, now, "refresh", symbols=ids)
        data.atomic_csv(pd.DataFrame(rows), root / "coverage.csv")
    else:
        rows = data.run(root, now, "replay", symbols=ids)
        data.atomic_csv(pd.DataFrame(rows), root / "coverage.csv")
    fx_tail.complete(rows, root, now)
    timings = {"acquire_seconds": round(time.monotonic() - started, 2)}
    if a.retry:
        receipt = daily.retry_late(rows, root, now, 6)
        timings["retry"] = receipt
    details = []
    counts = {}
    for r in rows:
        symbol = r["asset"]
        clock = dict(
            asset=symbol,
            previous=before.loc[symbol, "state_last"],
            current=r["state_last"],
            expected=r["expected"],
            status=r["status"],
            group=r["asset_class"],
        )
        details.append(clock)
    for group in sorted(set(x["group"] for x in details)):
        subset = [x for x in details if x["group"] == group]
        counts[group] = dict(
            n=len(subset),
            before=sum(x["previous"] == x["expected"] for x in subset),
            after=sum(x["current"] == x["expected"] for x in subset),
        )
    if a.out:
        result = publish.publish(
            root,
            a.out,
            Path("technicals/base_rates.csv"),
            str(now.date()),
            now.isoformat(),
            expected_assets=set(ids),
        )
        timings["audited"] = result["assets"]
    print(json.dumps(dict(as_of=now.isoformat(), timings=timings, counts=counts, rows=details), indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("seed_cache", type=Path)
    p.add_argument("working_copy", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--subset", nargs="+")
    p.add_argument("--replay", action="store_true")
    p.add_argument("--retry", action="store_true")
    main(p.parse_args())
