"""Trend job entry point. Only explicit derived output paths can be published."""
import argparse
import json
from pathlib import Path

from . import divergence, ratio_rows, ta_sources, ta_summary, trendlabels as tl


def add_ratios(panel, *, read=ratio_rows._download):
    """Compute once, before public_view removes the native rows."""
    panel.ratios = ratio_rows.add_ratios(panel.labels, panel.frames, panel.classes, panel.as_of, read=read)
    for symbol, info in panel.ratios.items():
        if info["last_bar_date"]:
            panel.origins[symbol] = "ratio" if symbol != "VIX" else "technicals"


def add_drivers(panel, extra=None):
    """The optional SOX series is transient and never enters the public universe."""
    panel.drivers = extra if extra is not None else divergence.extra_driver_frames(panel.as_of, panel.frames)


def publish(out, panel):
    summary = ta_summary.build(panel)
    digest = ta_summary.text(summary)
    ta_summary.write(out, panel, summary, digest)
    pub = tl.public_view(panel.labels)
    if any(k in r for r in pub["rows"] for k in tl.PRICE_FIELDS) or any(
            "c" in h for r in pub["rows"] for h in r["history"]):
        raise ValueError("Private field in TL1")
    (out / "labels.json").write_text(json.dumps(pub, allow_nan=False, separators=(",", ":")) + "\n")
    (out / "report.txt").write_text(tl.table(pub) + "\n\n" + tl.reversal_block(pub) + "\n")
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
    as_of = doc["generated_utc"]
    inputs = ta_sources.overlays(as_of)
    current = {r["asset"] for r in doc["rows"] if not r["stale"]}
    data = ta_sources.histories(args.root, as_of, current)
    panel = ta_summary.Panel.from_inputs(doc, bars, data, inputs)
    add_ratios(panel)
    add_drivers(panel)
    publish(args.out, panel)


if __name__ == "__main__":
    main()
