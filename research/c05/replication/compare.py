"""Compare the independent oracle with actual prefix releases and one public snapshot.

See README.md. No credentials, downloads or raw levels in these outputs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

from oracle import Reference, weekly
from technicals import data, indicator_publish, indicators, publish

ROOT = Path(__file__).resolve().parents[3]
LABEL = {-1: "bear", 1: "bull", 0: "neutral"}
SEED = 20261215
DAYS = 60


def load(file):
    return json.loads(file.read_bytes())


def dump(file, result):
    file.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


class Diff:
    """Compare nullable values at published precision, separately counting missingness."""
    def __init__(self):
        self.rows = {}
        self.where = ""

    def add(self, key, want, got):
        row = self.rows.setdefault(key, [0, 0, 0, 0, None, ""])
        row[0] += 1
        observed = want is not None and got is not None
        row[1] += int(observed)
        row[2] += int((want is None) != (got is None))
        if want != got:
            row[3] += 1
            if not row[5]:
                row[5] = self.where
        if observed and type(want) in (int, float):
            row[4] = max(row[4] or 0, abs(want - got))

    def counts(self):
        return sum(v[0] for v in self.rows.values()), sum(v[3] for v in self.rows.values())


@lru_cache(maxsize=2)
def catalogue(tf):
    """Independent expansion of the frozen A49 table. Preserve direction ordering."""
    entries = {}
    for line in (ROOT/"technicals/definitions.md").read_text().splitlines():
        if not line.startswith("| ") or line.startswith("| id "):
            continue
        key, _, family, frames, kind, side, _ = map(str.strip, line.strip("|").split("|"))
        if tf not in frames:
            continue
        parents = [key, key+"__vol"] if family == "tsmom" else [key]
        for parent in parents:
            codes = [parent] + [f"{parent}__atr{n}" for n in range(1, 4)]
            if family in ("bar", "oscillator"):
                codes.extend(f"{parent}__{s}_{f}" for s in ("with", "against") for f in ("sma", "ts"))
            for code in codes:
                entries[code] = kind, side
    base = 0 if tf == "D" else len(catalogue("D"))
    result = []
    for code, (kind, side) in sorted(entries.items()):
        for label, sign in (("LONG", 1), ("SHORT", -1)):
            if side == "BOTH" or side == label:
                result.append((base+len(result), code, kind, sign, label.lower()))
    return result


def format_text(study, v, direction, flags, ages, duration):
    """Interpret published labels independently of the on-disk format helper."""
    key, unit = study["id"], study["unit"]
    if direction is None and v is None and not flags:
        return "Insufficient completed bars."
    interval = f"{duration} bar" + ("" if duration == 1 else "s")
    if key == "rsi":
        region = {"bull":"above 70", "bear":"below 30", "neutral":"in 30–70"}[direction]
        return f"RSI 14 at {v:.1f}, {region} for {interval}."
    events = ", ".join(study["flags"][f]["label"] for f in flags)
    if key in {"outside", "reversal"}:
        return (events or "No reversal on this bar") + "."
    value = "Normalized reading unavailable"
    if v is not None:
        fmt = "+.0f" if unit in {"Count", "Direction", "Pattern"} else ".2f"
        value = f"{unit} {v:{fmt}}"
    if events:
        return f"{value}. {events}."
    if key == "bollinger":
        start, end = ages[-2:]
        if start is not None and (end is None or end > start):
            return f"{value}. Bandwidth squeeze for {1+start} bars."
    end = f"{direction.title()} for {interval}" if direction else "State unavailable"
    return f"{value}. {end}."


def reference_cards(ref, studies, i):
    cards = {}
    for study in studies:
        key = study["id"]
        values, directions, event_map = ref.studies[key]
        assert set(event_map) == set(study["flags"])
        v = round(float(values[i]), 6) if abs(values[i]) <= 1e6 else None
        direction = LABEL.get(directions[i])
        duration = None
        if direction:
            duration = int(np.argmax(np.r_[directions[i::-1] != directions[i], True]))
        ages = []
        flags = []
        for flag in study["flags"]:
            hits = np.flatnonzero(event_map[flag][:i+1])
            age = int(i - hits[-1]) if len(hits) else None
            ages.append(age)
            if age == 0:
                flags.append(flag)
        text = format_text(study, v, direction, flags, ages, duration)
        cards[key] = [v, direction, flags, ages, text, duration]
    return cards


def votes(cards, studies):
    """Vote by family, preserving conflicting directional evidence."""
    supporting = defaultdict(list)
    families = {s["id"]:s["family"] for s in studies}
    available = 0
    for s in studies:
        key = s["id"]
        value, state, flags, ages = cards[key][:4]
        available += int(value is not None or state is not None or bool(flags))
        live = {state} | {s["flags"][f]["side"] for f in flags}
        for side in ("bull", "bear"):
            if side in live:
                supporting[side].append(key)
        # Default fresh includes the previous bar unless opposed on the latest bar.
        age = 0 if flags else np.inf
        for details, elapsed in zip(s["flags"].values(), ages):
            opposite = {"bull":"bear", "bear":"bull"}.get(details["side"], "-")
            if elapsed is not None and opposite not in live:
                age = min(age, elapsed)
        for n, name in enumerate(("fresh1", "fresh", "fresh3"), start=1):
            if age < n:
                supporting[name].append(key)
    counts = {s: len({families[k] for k in supporting[s]})
              for s in ("bull", "bear", "fresh", "fresh1", "fresh3")}
    return dict(counts, net=counts["bull"]-counts["bear"], available=available,
                **{s+"_studies": supporting[s] for s in ("bull", "bear", "fresh")})


def check_cards(diff, studies, wanted, actual, tally):
    for s in studies:
        k = s["id"]
        prefix = "A51."+k+"."
        a, b = wanted[k], actual[k]
        for pos, field in enumerate(("reading", "state", "flags", "ages", "text", "duration")):
            if field == "ages":
                for flag, x, y in zip(s["flags"], a[pos], b[pos], strict=True):
                    diff.add(prefix+"age."+flag, x, y)
                    diff.add(prefix+"flag."+flag, flag in a[2], flag in b[2])
            else:
                diff.add(prefix+field, a[pos], b[pos])
    for key, value in votes(wanted, studies).items():
        diff.add("confluence."+key, value, tally[key])


def check_legacy(diff, ref, signals, i, shard, live, markers):
    for k, values in ref.panel.items():
        x = float(values[i])
        got = shard["state"][ref.tf][k]
        if k in {"rsi14", "adx14"}:
            zone = None
            if np.isfinite(x):
                zone = ("Above 25" if x > 25 else "At or below 25") if k == "adx14" else (
                    "Below 30" if x < 30 else "Above 70" if x > 70 else "30–70")
            diff.add("A49."+k+".band", zone, got.split(" (")[0] if got else None)
            value = round(x, 2) if zone else None
            got = float(got.split("(")[1][:-1]) if got else None
        elif not np.isfinite(x):
            value = None
        elif k.startswith("above"):
            value = {1:"Above", -1:"Below", 0:"At average"}[x]
        elif k in ("tsmom12", "adx_dir", "macd"):
            value = {1:"Positive", -1:"Negative", 0:"Neutral"}[x]
        elif k in ("nr4", "nr7", "inside"):
            value = "Yes" if x else "No"
        else:
            value = round(x, 2 if k.endswith("_pct") else 3)
        diff.add("A49."+k, value, got)
    available_risk = ref.atr20[i] > 0
    for n, code, kind, sign, _ in catalogue(ref.tf):
        expected = signals[code]
        row = shard["rows"][n]
        active = bool(expected[i] == sign) if live and np.isfinite(expected[i]) else None
        age = marker = None
        if active:
            age = 0 if kind == "event" else int(np.argmax(np.r_[expected[i::-1] != sign, True]))-1
        if markers and active is not None and i > 0 and np.isfinite(expected[i-1]):
            if bool(expected[i-1] == sign) != active:
                marker = "new" if active else "ended"
        diff.add("A49.signal.live", active, row[1])
        diff.add("A49.signal.bars", age, row[2])
        diff.add("A49.signal.marker", marker, row[-1])
        diff.add("A49.signal.stop", 1 if available_risk else None, row[-3])
        diff.add("A49.signal.target", 2 if available_risk else None, row[-2])


def run_asset(arguments):
    source, snapshot, tmp, steps, index_meta, meta = arguments
    asset = meta["id"]
    path = source / f"{asset}.csv"
    stamp = tmp / f"{asset}.json"
    if stamp.exists():
        return asset, "cached"
    if not path.is_file():
        return asset, "source unavailable"
    bars = pd.read_csv(path, index_col="date", parse_dates=["date"])
    if len(bars) < steps or not meta["daily"]:
        return asset, "insufficient daily history"
    bars = bars.loc[:meta["daily"], ["open","high","low","close"]]
    bars.attrs.update(asset=asset, asset_class="ETF" if asset == "TLT" else meta["group"])
    report = {"id":asset, "sha256":sha(path), "group":meta["group"], "frames":{}}
    sheet = load(snapshot / "indicators.json")
    studies = sheet["studies"]
    prior = load(snapshot / "assets" / f"{asset}.json")
    cards = load(snapshot / "indicator-assets" / f"{asset}.json")["rows"]
    frames = {"D":bars}
    if meta["weekly"]:
        expected = weekly(bars, meta["weekly"])
        actual = data.weekly_bars(bars, meta["weekly"])
        report["calendar"] = {"observed":len(actual), "reference":len(expected),
                              "date_mismatches":len(actual.index.symmetric_difference(expected.index)),
                              "value_mismatches":int((~np.isclose(expected, actual.reindex(expected.index),
                                                                 equal_nan=True, rtol=0, atol=0)).sum())}
        # Formula parity always uses the same observations. Calendar differences are separate.
        actual.attrs.update(bars.attrs)
        frames["W"] = actual
    public_catalog, production = publish.signal_catalog()
    for tf, frame in frames.items():
        if frame.empty:
            continue
        field = "daily" if tf == "D" else "weekly"
        status = "status" if tf == "D" else "weeklyStatus"
        assert len(public_catalog) == len(catalogue("D")) + len(catalogue("W"))
        ref = Reference(frame, tf)
        signed = {code:ref.signal(code) for _,code,_,_,_ in catalogue(tf)}
        diff, branch = Diff(), Diff()
        first = max(0, len(frame)-steps)
        for i in range(first, len(frame)):
            # Run the actual release code on each prefix. Weekly releases are simulated
            # on their Friday label. No look-ahead and no market or branch writes.
            end = str(frame.index[i].date())
            diff.where = f"{asset}@{end}"
            expected = reference_cards(ref, studies, i)
            prefix = frame.iloc[:i+1]
            latest = indicators.latest(prefix, tf)
            raw = {s["id"]:{tf:indicator_publish.pack_cell(s, latest[s["id"]])} for s in studies}
            actual = {k:v[tf] for k,v in raw.items()}
            check_cards(diff, studies, expected, actual, indicator_publish.confluence(raw, tf))
            info = dict(asset=asset, asset_class=meta["group"], status="fresh", reason="",
                        expected=end, last=end, last_week=end if tf == "W" else "")
            _, shard, _, _ = publish.generate_shard(source, info, production, {}, end,
                                                    frames={"D":None, "W":None} | {tf:prefix})
            check_legacy(diff, ref, signed, i, shard, True, True)
        if end == meta[field]:
            branch.where = diff.where
            check_cards(branch, studies, expected, {k:v[tf] for k,v in cards.items()}, sheet["confluence"][tf][asset])
            if index_meta[field] == end:
                live = index_meta[status] == "fresh"
                check_legacy(branch, ref, signed, i, prior, live, tf == "D" or index_meta["daily"] <= end)
        report["frames"][tf] = dict(first=str(frame.index[first].date()), last=end, bars=len(frame),
                                    cuts=len(frame)-first, replay=diff.rows, snapshot=branch.rows)
    file = stamp.with_suffix(".tmp")
    dump(file, report)
    file.replace(stamp)
    return asset, {tf:sum(v[3] for v in f["replay"].values()) for tf, f in report["frames"].items()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("snapshot", type=Path)
    p.add_argument("bars", type=Path)
    p.add_argument("temp", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--steps", type=int, default=DAYS)
    p.add_argument("--assets", nargs="+")
    args = p.parse_args()
    source, snapshot, temp = args.bars, args.snapshot, args.temp
    if temp.resolve().is_relative_to(ROOT):
        p.error("Use a scratch directory outside Git")
    temp.mkdir(parents=True, exist_ok=True)
    index, sheet = load(snapshot / "index.json"), load(snapshot / "indicators.json")
    receipt = {"snapshot":index["build_id"], "indicators":sheet["build_id"], "steps":args.steps,
               "files": {f.name:sha(f) for f in (Path(__file__), Path(__file__).with_name("oracle.py"),
                 *(ROOT/"technicals"/n for n in ("publish.py","signals.py","indicators.py","data.py","indicator_publish.py")))}}
    fingerprint = temp/"_receipt.json"
    if fingerprint.exists() and receipt != load(fingerprint):
        p.error("Input or code version differs. Use an empty scratch directory.")
    dump(fingerprint, receipt)
    originals = {a["id"]:a for a in index["assets"]}
    roster = {a["id"]:a for a in sheet["assets"]}
    order = np.random.default_rng(SEED).permutation(list(roster)).tolist()
    # Cover each of the six groups at the start of the run, then every available asset.
    if not args.assets:
        by_group = defaultdict(list)
        for asset in order:
            by_group[roster[asset]["group"]].append(asset)
        order = [group[i] for i in range(len(order)) for group in by_group.values() if len(group) > i]
    jobs = [(source,snapshot,temp,args.steps,originals[k],roster[k]) for k in (args.assets or order)]
    with Pool(args.workers) as pool:
        for num, (asset, result) in enumerate(pool.imap_unordered(run_asset, jobs), start=1):
            print(num, asset, result, flush=True)


if __name__ == "__main__":
    main()
