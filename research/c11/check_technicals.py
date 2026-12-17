"""Public cold spot check, outside the checkout. Native archives may later be revised.

python -m research.c11.check_technicals WORK --acquire --bonds --out DAILY
python -m technicals.h4 --out HOURLY --attention
python -m research.c11.check_technicals WORK --h4 HOURLY

Use an empty WORK. Daily covers public FX, Yahoo, ECB, Treasury slopes and
official sovereign fallbacks. No sealed history, paid feeds or DTCC backfill.
"""
import argparse
import csv
import json
from pathlib import Path

import pandas as pd

from technicals import attention, audit, comparisons, data, feeds, fx_tail, h4, publish, sovereign_tail


def acquire(root):
    now = pd.Timestamp.now(tz="UTC")
    assets = [s for s, (group, _) in feeds.assets().items()
              if (s in feeds.YAHOO or group.startswith("FX") or s in feeds.SLOPES or s in feeds.ECB_CURVE)
              and s not in {"USDHKD", "USDTRY", "MOVE"}]
    root.mkdir(parents=True, exist_ok=True)
    (root / "cutoff.txt").write_text(now.isoformat())
    rows = data.run(root, now, "refresh", symbols=sorted(assets))
    fx_tail.complete(rows, root, now)
    data.atomic_csv(pd.DataFrame(rows), root / "coverage.csv")
    print(pd.DataFrame(rows).groupby(["asset_class", "status"]).size().to_string())


def daily(root, now, out):
    publish.publish(root, out, Path("technicals/base_rates.csv"), str(now.date()), now.isoformat())
    tracker = attention.Scanner()
    checked = comparisons.build(root, out, scanner=tracker)
    (out / "ta_comparisons.json").write_bytes(publish.encoded(checked))
    tracker.publish(out, json.loads((out / "indicators.json").read_bytes()))
    audit.audit_output(out)
    doc = json.loads((out / "attention.json").read_bytes())
    for row in doc["rows"]:
        x = row["x"]
        ranks = checked["rows"][row["id"]][x["frame"]]["ranks"]
        assert x["tails"] == sum(p is not None and (p <= 2 or p >= 98) for p, _ in ranks.values())
        if row["signal"].startswith("EXTREME"):
            p, n = ranks[x["study"]]
            assert abs(p-row["pctl"]) <= .0051 and n == x["n"]
    print(doc["built_at"], "D/W comparisons checked", len(doc["rows"]), "of", doc["count"], "flags")


def verify_h4(folder):
    doc = json.loads((folder / "attention.json").read_bytes())
    attention.audit(doc, json.loads((folder / "h4.json").read_bytes()))
    row = next(r for r in doc["rows"] if r["signal"].startswith("EXTREME"))
    sym = h4.ticker(row["id"])
    bars = h4.four_hour(h4.hourly(sym)[0], pd.Timestamp(doc["built_at"]), fx=sym.endswith("=X"))
    assert bars.index[-1].isoformat() == row["x"]["bar_end_utc"]
    tape = {}
    h4.h4_readings(bars, keep=tape)
    times = bars.index.tz_convert("America/New_York")
    values = tape[row["x"]["study"]].reading[times.hour == times.hour[-1]]
    prior, value = values.iloc[-505:-1].dropna(), values.iat[-1]
    pc = 100 * ((prior < value).sum() + .5 * (prior == value).sum()) / len(prior)
    assert len(prior) == row["x"]["n"] and abs(pc - row["pctl"]) <= .0051
    print(doc["built_at"], row["label"], "4H matched", len(prior), "previous grid slots")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--acquire", action="store_true")
    parser.add_argument("--bonds", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--h4", type=Path)
    args = parser.parse_args()
    if any(p and p.resolve().is_relative_to(Path(__file__).resolve().parents[2])
           for p in (args.root, args.out, args.h4)):
        parser.error("Use storage outside the checkout")
    if args.acquire:
        acquire(args.root)
    if args.bonds or args.out:
        cut = pd.Timestamp((args.root / "cutoff.txt").read_text())
        if args.bonds:
            with (args.root / "coverage.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            rows += [data.get(s, args.root, cut, "replay")[0] for s in sorted(
                sovereign_tail.FALLBACK - {r["asset"] for r in rows})]
            sovereign_tail.complete(rows, args.root, cut)
            sovereign_tail.verify_par_spreads(rows, args.root)
        if args.out:
            daily(args.root, cut, args.out)
    if args.h4:
        verify_h4(args.h4)
