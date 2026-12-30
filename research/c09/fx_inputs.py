"""Replay the pinned C08 FX inputs without running its event or scoring code.

Run with the repository's macro environment and the C08, C01 and analogs-data
git objects available locally. Use --fetch for a fresh external cache or
--replay for the retained capture. Both require --work outside the checkout.
An updated public feed is admissible only if the complete dated close and
supplemental-hour mask still have the original SHA-256. A rolling hourly
history eventually requires the original private capture to replay.

fx_sources.csv contains hashes and coverage only. The raw-set digest covers
a sorted JSON list of [URL, uncompressed SHA-256] pairs, including requests
used to validate an instrument. This can differ between retrievals even
when C08's close digest is unchanged. Daily dates are hashed as ISO strings
with LF terminators.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
C08 = "8846f188b0bd13b90871bacee41f002330182bb3"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stage(work: Path):
    """Load C08 at an isolated path so its default cache stays outside Git."""
    if REPO in (work, *work.parents):
        raise ValueError("Choose a private working directory outside this checkout")
    if not __debug__:
        raise RuntimeError("C08 input validation requires Python assertions")
    root = work / "fx/research/c08"
    root.mkdir(parents=True, exist_ok=True)
    for name in ("fx_data.py", "revisions.json", "fx_coverage.csv"):
        data = subprocess.check_output(["git", "show", f"{C08}:research/c08/{name}"], cwd=REPO)
        path = root / name
        if not path.exists():
            path.write_bytes(data)
        if path.read_bytes() != data:
            raise ValueError(f"Wrong pinned C08 file {name}")
    spec = importlib.util.spec_from_file_location("c08_fx", root / "fx_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.REPO = REPO
    sys.path.insert(0, str(REPO))
    return module


def raw_pairs(fx, symbol: str, venue: str):
    """Uncompressed original payload hashes. No prices leave the private cache."""
    if symbol == "DXY":
        meta = json.loads((fx.ROOT / "markets/DXY.json").read_text())
        return [(meta["url"], meta["sha256"])]
    if venue == "C04 rebased 17 NY":
        return [(fx.published_url(symbol), sha(fx.git_bytes(fx.C04, f"assets/{symbol}.json")))]
    raw = (fx.OTHER if symbol in fx.CONTEXT else fx.ROOT) / "raw"
    receipts = [json.loads(path.read_text()) for path in raw.glob(f"*/{symbol}/*.meta")]
    if not receipts:
        raise ValueError(f"No captured hourly requests for {symbol}")
    return sorted((m["url"], m["body_sha256"]) for m in receipts)


def rebuild(fx):
    """Use C08's hourly guards, 17:00 New York clock and exchange-index reader."""
    ref = pd.read_csv(fx.HERE / "fx_coverage.csv", index_col="instrument",
                      parse_dates=["first", "last"])
    full, extra, _, _ = fx.build_inputs()
    _, _, hourly = fx.c01()
    other, checks = fx.other_hourly()
    other_audit = {row["instrument"]: row for row in checks}
    panel, receipts = {}, []
    for symbol, target in ref.iterrows():
        checked_hours = 0
        if symbol in full:
            # DXY's original file ended one day before the overall C08 cut.
            # Discard any later print in an updated response, even if complete.
            strict = full[symbol].close.loc[target["first"]:target["last"]]
            added = extra[symbol].loc[target["first"]:target["last"]]
            audit = fx.ledger_entry(symbol, strict, added, "", {})
            x = pd.concat([strict, added]).sort_index()
            if symbol != "DXY":
                # Check every retained spot close against the observed local
                # 16:00–17:00 hour, beyond C01's sampled full-session audit.
                checked_hours = fx.validate_closes(hourly, fx.ROOT, symbol, x)
        elif symbol in other_audit:
            audit = other_audit[symbol]
            x = other.get(symbol)
            checked_hours = audit["context_checked"]
        else:
            if target.venue != "C04 rebased 17 NY":
                raise ValueError(f"Missing C08 source for {symbol}")
            x = fx.published(symbol)
            audit = fx.ledger_entry(symbol, x, x.iloc[:0], "", {})
        for key in ("sha256", "n", "strict_n", "close_only_n", "adjacent_pairs"):
            if audit[key] != target[key]:
                raise ValueError(f"{symbol} {key} differs from C08. Use the original capture")
        included = target.role in {"turn", "local context"}
        dates_sha = ""
        if included:
            if (x is None or len(x) != target.n or not x.index.is_unique
                    or not x.index.is_monotonic_increasing or (x.index.weekday >= 5).any()
                    or x.index.min() != target["first"] or x.index.max() != target["last"]):
                raise ValueError(f"Incomplete close calendar for {symbol}")
            panel[symbol] = x
            dates_sha = sha(x.index.strftime("%Y-%m-%d\n").str.cat().encode())
        raw = raw_pairs(fx, symbol, target.venue)
        if target.source not in dict(raw) or len(raw) != len(dict(raw)):
            raise ValueError(f"Missing or duplicate source receipt for {symbol}")
        receipts.append(dict(instrument=symbol, role=target.role, included=int(included),
                             venue=target.venue, clock="exchange close" if symbol == "DXY" else "17:00 New York",
                             first=target["first"].date(), last=target["last"].date(), age_days=target.stale_days,
                             raw_closing_hours_checked=checked_hours,
                             n=audit["n"], strict_n=audit["strict_n"], close_only_n=audit["close_only_n"],
                             close_and_flag_sha256=audit["sha256"], dates_sha256=dates_sha, raw_files=len(raw),
                             raw_set_sha256=sha(json.dumps(raw, separators=(",", ":")).encode()),
                             source=target.source))
    if set(fx.PAIR) - panel.keys():
        raise ValueError("Missing a C08 turn instrument")
    return pd.DataFrame(panel).sort_index().rename_axis("date"), pd.DataFrame(receipts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fetch", action="store_true")
    mode.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    work = args.work.resolve()
    fx = stage(work)
    if args.fetch:
        fx.capture()
    panel, sources = rebuild(fx)
    directory = work / "inputs"
    directory.mkdir(parents=True, exist_ok=True)
    pending = directory / "fx.pending"
    panel.to_csv(pending, lineterminator="\n")
    restored = pd.read_csv(pending, index_col="date", parse_dates=["date"], float_precision="round_trip")
    pd.testing.assert_frame_equal(restored, panel, check_exact=True)
    sources.to_csv(work / "fx/fx_sources.csv", index=False, lineterminator="\n")
    pending.replace(directory / "fx.csv")
    print(f"Verified {len(sources)} C08 hashes. Retained {len(panel.columns)} FX series.")


if __name__ == "__main__":
    main()
