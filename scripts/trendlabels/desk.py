"""Trend job entry point. Only explicit derived output paths can be published."""
import argparse
import json
from pathlib import Path

import pandas as pd

from . import divergence, ratio_rows, state_context, ta_sources, ta_summary, trendlabels as tl


def add_ratios(panel, *, read=ratio_rows._download):
    """Compute once, before public_view removes the native rows."""
    panel.ratios = ratio_rows.add_ratios(panel.labels, panel.frames, panel.classes, panel.as_of, read=read)
    for symbol, info in panel.ratios.items():
        if info["last_bar_date"]:
            panel.origins[symbol] = "ratio" if symbol != "VIX" else "technicals"


def add_drivers(panel, extra=None):
    """The optional SOX series is transient and never enters the public universe."""
    panel.drivers = extra if extra is not None else divergence.extra_driver_frames(panel.as_of, panel.frames)


def add_context(panel, summary):
    # Reuse the full unrounded states. A bp round trip of a yield can
    # move a strict TL1 comparison across a band or a tercile boundary.
    frames = panel.frames.copy()
    for asset, bars in panel.native.items():
        frame = pd.DataFrame(bars, columns=["date", "close", "high", "low"])
        frame.index = pd.to_datetime(frame.pop("date"))
        frames[asset] = frame.astype(float)
    behind = {r["asset"]: r["sessions_behind"] for r in summary["rows"]}
    data = state_context.build_context(frames, panel.classes, panel.as_of,
                                       sessions_behind=behind, states=panel.states)
    name = "ta_context.json"
    panel.companions[name] = data
    summary["context"] = dict(file=name, **{key: data[key] for key in
                                             ("as_of", "definitions_sha256", "label", "verdict")})


def publish_labels(out, labels):
    pub = tl.public_view(labels)
    if any(k in r for r in pub["rows"] for k in tl.PRICE_FIELDS) or any(
            "c" in h for r in pub["rows"] for h in r["history"]):
        raise ValueError("Private field in TL1")
    (out / "labels.json").write_text(json.dumps(pub, allow_nan=False, separators=(",", ":")) + "\n")
    (out / "report.txt").write_text(tl.table(pub) + "\n\n" + tl.reversal_block(pub) + "\n")


def publish(out, panel):
    summary = ta_summary.build(panel)
    add_context(panel, summary)
    digest = ta_summary.text(summary)
    ta_summary.write(out, panel, summary, digest)
    publish_labels(out, panel.labels)
    print("TA summary", len(summary["rows"]), "rows,", len(digest.encode()), "bytes of text")
    return summary


def publish_attention(out, labels, bars, panel, summary=None):
    path = out / "attention.json"
    try:
        from attention.score import write_report
        from .attention_strip import build
        doc = build(labels, bars, panel)
        if summary is not None:
            try:
                from .squeeze import reversals
                events = reversals(panel, summary)
                ta_summary.guard(events)
                doc["reversals"] = events
            except Exception as exc:  # Keep C11 independent of this optional input.
                print("Trend reversal check skipped:", type(exc).__name__)
        write_report(path, doc)
    except Exception as exc:
        path.unlink(missing_ok=True)
        print("Trend attention skipped:", type(exc).__name__)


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
    panel = summary = None
    try:
        as_of = doc["generated_utc"]
        inputs = ta_sources.overlays(as_of)
        current = {r["asset"] for r in doc["rows"] if not r["stale"]}
        data = ta_sources.histories(args.root, as_of, current)
        panel = ta_summary.Panel.from_inputs(doc, bars, data, inputs)
        add_ratios(panel)
        add_drivers(panel)
        summary = publish(args.out, panel)
    except Exception as exc:  # never withhold TL1 (live rules read labels.json) for a summary fault
        for name in ("ta_summary.json", "ta_summary.txt", "ta_context.json"):
            (args.out / name).unlink(missing_ok=True)
        publish_labels(args.out, doc)
        print("TA summary skipped:", type(exc).__name__)  # type only: messages may carry values
    publish_attention(args.out, doc, bars, panel, summary)


if __name__ == "__main__":
    main()
