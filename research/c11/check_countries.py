"""Verify a Countries strip from one edition, without printing source observations.

python -m countries.attention_scan --root DAY --out CHECK/attention.json
python -m research.c11.check_countries --edition DAY --attention CHECK/attention.json

For a public checkout after the history archive step, an optional second check
adds exact public ECB, OECD and RBA vintages. Coverage can shrink as releases
change. No access to the archive is needed. Only the derived report persists.

python -m research.c11.check_countries --edition DAY --replay-public CHECK/extended.json
Append --receipts DIR to run offline from fetch_all's public <sha256>.body files.
"""
import argparse
from collections import Counter
import csv
from datetime import date, timedelta
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import re
import shutil
from statistics import mean, median, stdev
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from attention.score import write_report
from countries import fetch_all as feeds
from countries.attention_scan import build
from countries.comparisons import valid
from countries.fetch_all import metrics, shift_months
from countries.market_history import histories, slug

PUBLISHERS = {"data-api.ecb.europa.eu", "sdmx.oecd.org", "www.rba.gov.au"}


def vintage(body, expected, end):
    """Accept only a byte-for-byte match to the published evidence hash."""
    if body and sha256(body).hexdigest() == expected:
        return body
    # For append-only SDMX files the publisher may have added a later date.
    # Retain original line endings. Even one historical revision must fail.
    if b"TIME_PERIOD" not in body[:4096]:
        return
    try:
        header, *lines = body.splitlines(keepends=True)
        period = next(csv.reader([header.decode()])).index("TIME_PERIOD")
        prior = header + b"".join(line for line in lines if next(csv.reader([line.decode()]))[period] <= end)
    except (ValueError, IndexError, csv.Error):
        return
    if sha256(prior).hexdigest() == expected:
        return prior


def matches(points, note):
    """Also reconcile the parser and transforms against this exact snapshot."""
    if not points or not note or note.get("state") != "ok":
        return False
    actual = metrics(points, note)
    fields = ("observation_date", "value", "n_10y", "comparison_date",
              "three_month_change", "three_month_direction")
    return (all(note.get(k) == actual.get(k) for k in fields)
            and all(note.get("percentile", {}).get(y) == actual.get("percentile", {}).get(y)
                    for y in ("1", "2", "5", "10")))


def direct(rows, wanted, cutoff, receipts):
    # URLs and parser names come from the checked-in source map only.
    specs = {}
    for spec in rows:
        key = spec["country"], spec["indicator"]
        note = wanted.get(key)
        url = urlsplit(spec["url"])
        if (note and url.scheme == "https" and url.hostname in PUBLISHERS and spec["method"] == "GET"
                and not spec["discover"] and not spec["discover_second"] and not spec.get("splice_into")
                and note.get("source_url") == spec["url"] and not note.get("publisher", {}).get("used")
                and note.get("module") == spec["module"] in {"market_more", "markets"}
                and note.get("frequency") == spec["frequency"] and note["state"] == "ok"
                and re.fullmatch("[0-9a-f]{64}", note.get("evidence_sha256") or "")):
            specs[key] = spec
    if receipts is None:
        fetched = feeds.get_batches([feeds.spec(r) for r in specs.values()], workers=4, raw=None)
    points = {}
    for key, spec in specs.items():
        note = wanted[key]
        digest = note["evidence_sha256"]
        if receipts is not None:
            path = receipts / (digest + ".body")
            if not path.is_file():
                continue
            body = path.read_bytes()
        else:
            body, meta = fetched[feeds.spec(spec)]
            if meta.get("http") != 200:
                continue
        payload = vintage(body, digest, note["observation_date"])
        if not payload:
            continue
        params = {**spec, "indicator": spec.get("parser_indicator") or key[1]}
        data = {}
        for day, value in import_module(spec["module"]).parse(payload, params):
            stamp = date.fromisoformat(str(day)).isoformat()
            if stamp <= cutoff and valid(value):
                if stamp in data and data[stamp] != value:
                    raise ValueError("Conflicting observations")
                data[stamp] = value
        series, unit = feeds.derive.apply(sorted(data.items()), spec)
        if unit == note["unit"] and matches(series, note):
            points[key] = series
    return points


def replay(root, out, receipts=None):
    doc = json.loads((root / "countries.json").read_bytes())
    snapshot = json.loads((root / "snapshot.json").read_bytes())["series"]
    manifest = doc["privateHistory"]
    wanted = {(r["c"], r["i"]): snapshot[r["c"] + "/" + r["i"]] for r in doc["rows"]
              if r["pcts"] and r["i"] in manifest.get(slug(r["c"]), {}).get("keys", ())}
    public = {path.stem: data for path, data in histories(root)}
    rows = feeds.read_map()
    verified = direct(rows, wanted, doc["as_of"], receipts)
    coverage = Counter(urlsplit(wanted[key]["source_url"]).hostname for key in verified)
    # Recompute only from confirmed legs, including public policy-rate histories.
    inputs = dict(verified)
    countries = sorted({c for c, _ in verified})
    for c in countries:
        record = public[slug(c)].get("policy_rate")
        note = snapshot.get(c + "/policy_rate")
        if record and matches(record["p"], note) and record["u"] == note["unit"]:
            inputs[c, "policy_rate"] = record["p"]
    mapping = {(r["country"], r["indicator"]): r for r in rows}
    derived = feeds.derive.derive(inputs, countries, {}, money_rows=mapping)
    for key, series in derived.items():
        if key[1] in {"curve_2s10s", "overnight_less_policy", "y2_less_policy"} and matches(series, wanted.get(key)):
            verified[key] = series
            coverage["derived"] += 1
    print("Verified", len(verified), "of", len(wanted), "additional histories", dict(coverage))
    for (c, i), points in verified.items():
        note = wanted[c, i]
        start = shift_months(date.fromisoformat(note["observation_date"]), -240).isoformat()
        public[slug(c)][i] = dict(u=note["unit"], f=note["frequency"], p=[p for p in points if p[0] > start])
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for name in ("snapshot.json", "countries.json"):
            shutil.copyfile(root / name, stage / name)
        (stage / "hist").mkdir()
        for name, data in public.items():
            (stage / "hist" / (name + ".json")).write_text(json.dumps(data, allow_nan=False))
        report = build(stage)
        write_report(stage / "attention.json", report)
        check(stage, stage / "attention.json")
        write_report(out, report)


def check(root, output):
    doc = json.loads((root / "countries.json").read_bytes())
    rows = {(r["c"], r["i"]): r for r in doc["rows"]}
    scan = json.loads(output.read_bytes())
    assert scan["as_of"] == doc["as_of"] and scan["built_at"] == doc["fetch_utc"]
    assert len({r["id"] for r in scan["rows"]}) == len(scan["rows"]) == min(10, scan["count"])
    print(doc["fetch_utc"], scan["count"], "flagged")
    for alert in scan["rows"]:
        x = alert["x"]
        r = rows[x["country"], x["indicator"]]
        assert alert["obs_date"] == r["d"] <= scan["as_of"]
        file = root / "hist" / (slug(r["c"]) + ".json")
        points = json.loads(file.read_bytes())[r["i"]]["p"]
        assert points[-1][0] == r["d"]
        cutoff = shift_months(date.fromisoformat(r["d"]), -12 * x["years"]).isoformat()
        series = []
        for i, (stamp, value) in enumerate(points):
            if stamp <= cutoff:
                continue
            if x["metric"] == "change_3m":
                # Independent replay with the tab's production calculator.
                # Only ~3 months of each prefix are needed to reproduce this move.
                first = (date.fromisoformat(stamp) - timedelta(days=130)).isoformat()
                history = [(d, v) for d, v in points[max(i-130, 0):i+1] if d >= first]
                move = metrics(history, dict(country=r["c"], indicator=r["i"], frequency=r["f"]))
                value = move["three_month_change"]
                if stamp == r["d"]:
                    assert x["comparison_date"] == move["comparison_date"]
            if value is not None:
                series.append(value)
        now = series.pop()
        n = len(series)
        assert n == x["n"]
        pc = 100 * sum((v < now) + .5 * (v == now) for v in series) / n
        assert abs(alert["pctl"] - pc) < .00501
        center = median(series)
        mad = median(abs(v - center) for v in series)
        if alert["z"] is not None:
            assert abs(alert["z"] - (now - center) / (1.4826 * mad)) < .00051
        if x["z_plain"] is not None:
            assert abs(x["z_plain"] - (now - mean(series)) / stdev(series)) < .00051
        inputs = ("magnitude", "significance", "rarity", "depth")
        assert abs(alert["score"] - sum(k * x[name] for k, name in zip((35, 30, 20, 15), inputs))) <= .056
        print(alert["obs_date"], alert["label"], alert["score"], alert["pctl"], alert["reason"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--attention", type=Path)
    mode.add_argument("--replay-public", type=Path, metavar="OUTPUT")
    parser.add_argument("--receipts", type=Path)
    args = parser.parse_args()
    if args.replay_public:
        if args.replay_public.resolve().is_relative_to(args.edition.resolve()):
            parser.error("Choose a separate output directory for the replay")
        replay(args.edition, args.replay_public, args.receipts)
    elif args.receipts:
        parser.error("--receipts requires --replay-public")
    else:
        check(args.edition, args.attention or args.edition / "attention.json")
