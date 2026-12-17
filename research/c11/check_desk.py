"""Read-only end-to-end receipt. See desk.md. Never read private feeds or emit levels."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import io
import json
from pathlib import Path
from unittest.mock import patch

from attention import desk
from scripts.bundle import bundle
from scripts.deskpack import deskpack


def check(root, out):
    """Replay a derived edition at its recorded cutoff. Keep all other network reads offline."""
    actual = json.loads((out / "desk_attention.json").read_bytes())
    text = (out / "desk_attention.txt").read_text(encoding="utf-8")
    cut = datetime.fromisoformat(actual["built_at"])
    docs = desk.collect(root)
    assert desk.build(docs, cut) == actual
    assert len(text) <= desk.BUDGET and text == desk.render(actual)
    def local(path, *a, **kw):
        if path == deskpack.ATTENTION_PATH:
            return text
        raise OSError("Offline check")

    with patch.object(deskpack, "get", local), \
            patch.object(deskpack, "open", lambda *a, **k: io.StringIO(), create=True), \
            patch.object(bundle, "_deskpack_module", lambda: deskpack):
        lines = text.splitlines()[1:]
        assert deskpack.attention_section(cut).splitlines()[1:] == lines
        assert "STALE" in deskpack.attention_section(cut + timedelta(hours=30, seconds=1))
        body = "\n".join(bundle.deskpack(cut))
        assert body.count("B DESK ATTENTION") == 1 and all(body.count(line) == 1 for line in lines)

    # Independent selection order. Form one Technicals list from the two clocks,
    # group all fresh flags, then iterate by best score within each instrument.
    pool, technical = [], []
    for source in desk.SOURCES:
        meta = actual["sources"][source]
        print(source, meta["state"], meta.get("as_of"), meta.get("eligible", 0), "current")
        if meta["state"] == "ok":
            rows = desk._source(source, docs[source], cut)[0]
            (technical if source.startswith("technicals") else pool).extend(rows)
    seen = set()
    for item in sorted(technical, key=lambda r: (-r["score"], r["id"], r["label"], r["signal"])):
        if item["id"] not in seen and len(seen) < 10:
            pool.append(item)
            seen.add(item["id"])
    groups = defaultdict(list)
    for row in pool:
        groups[desk.canonical(row["x"]["instrument"])].append(row)

    def key(r):
        return -r["score"], r["tab"], r["id"], r["label"]

    counts, winners = Counter(), []
    for group in sorted(groups.values(), key=lambda candidates: min(map(key, candidates))):
        best = min(group, key=key)
        tab = best["tab"]
        if counts[tab] < 4:
            others = sorted({r["tab"] for r in group} - {tab})
            counts[tab] += 1
            winners.append(dict(best, also_flagged_by=others))
    assert winners[:10] == actual["rows"]
    assert len(winners[:10]) == actual["count"] == len(lines)
    print(cut.isoformat(), len(lines), "rows in both readers,", len(text), "characters")


def overlap(root, cftc):
    """Recompute every flagged COT group from a matching public scanner cache and CFTC release."""
    from attention.feeds import extremes
    from cftc_live.attention import _candidate
    from scripts.scanner import scanner

    samples = {}
    alerts = scanner.cftc_scan(scanner.cftc_fetch_cached(str(root / "scanner")), {}, samples)
    table = json.loads((cftc / "cftc.json").read_bytes())
    hist = json.loads((cftc / "hist.json").read_bytes())
    doc = desk.read("scanner", root=root)
    now = datetime.fromisoformat(doc["built_at"])
    contracts = {m["code"]: m for m in table["rows"]}
    count = 0
    for alert, spec in zip(alerts, scanner.CFTC):
        if not alert.get("flag"):
            continue
        market = contracts.get(spec[2])
        if not market or market["d"] != alert["asof"] or alert["label"] != spec[0]:
            continue
        key = {"asset_mgr": "am", "lev_money": "lev", "m_money": "mm"}[spec[3]]
        native = _candidate(market, hist[market["key"]], key, market["g"][key],
                            doc["as_of"], table["meta"]["expected_report"])
        if not native:
            continue
        scan, = extremes([], [alert], samples, now)["rows"]
        for field in ("pctl", "z", "score", "chg_1w_sd", "chg_1m_sd", "obs_date", "stale"):
            assert native[field] == scan[field], (market["key"], key, field)
        for field in ("n", "week_from", "month_from", "z_plain", "significance", "magnitude", "depth", "rarity"):
            assert native["x"][field] == scan["x"][field], (market["key"], key, field)
        count += 1
    print(table["meta"]["report_date"], count, "overlapping groups matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--cftc", type=Path, help="public CFTC checkout for optional matching-cache audit")
    args = parser.parse_args()
    check(args.root, args.out)
    if args.cftc:
        overlap(args.root, args.cftc)
