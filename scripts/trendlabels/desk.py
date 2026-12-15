"""Trend job entry point. Only explicit derived output paths can be published."""
import argparse
import json
from pathlib import Path

from . import ta_sources, ta_summary, trendlabels as tl


def publish_labels(out, labels):
    pub = tl.public_view(labels)
    if any(k in r for r in pub["rows"] for k in tl.PRICE_FIELDS) or any(
            "c" in h for r in pub["rows"] for h in r["history"]):
        raise ValueError("Private field in TL1")
    (out / "labels.json").write_text(json.dumps(pub, allow_nan=False, separators=(",", ":")) + "\n")
    (out / "report.txt").write_text(tl.table(pub) + "\n\n" + tl.reversal_block(pub) + "\n")


def publish(out, panel):
    summary = ta_summary.build(panel)
    digest = ta_summary.text(summary)
    ta_summary.write(out, panel, summary, digest)
    publish_labels(out, panel.labels)
    print("TA summary", len(summary["rows"]), "rows,", len(digest.encode()), "bytes of text")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if any(a.resolve().is_relative_to(b.resolve()) for a, b in [(args.root, args.out), (args.out, args.root)]):
        parser.error("Public output and working data must be separate")
    bars = {}
    doc = tl.build(bars_by_id=bars, live=True)
    if doc["n_rows"] < 30:
        raise RuntimeError("Insufficient TL1 coverage")
    args.out.mkdir(parents=True, exist_ok=True)
    try:
        as_of = doc["generated_utc"]
        inputs = ta_sources.overlays(as_of)
        current = {r["asset"] for r in doc["rows"] if not r["stale"]}
        data = ta_sources.histories(args.root, as_of, current)
        panel = ta_summary.Panel.from_inputs(doc, bars, data, inputs)
        publish(args.out, panel)
    except Exception as exc:  # never withhold TL1 (live rules read labels.json) for a summary fault
        for name in ("ta_summary.json", "ta_summary.txt"):
            (args.out / name).unlink(missing_ok=True)
        publish_labels(args.out, doc)
        print("TA summary skipped:", type(exc).__name__)  # type only: messages may carry values


if __name__ == "__main__":
    main()
