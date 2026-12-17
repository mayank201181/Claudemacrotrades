"""Create offline browser fixtures from complete public editions and audit them.

    python -m research.c13.check_editions PUBLIC EDITIONS

Both paths must be outside git. PUBLIC has one directory per tab as in C11.
Use the full editions here, including chart files omitted by the monthly job.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
from unittest.mock import patch

from analogs import publish
from attention import desk, forward
from attention.hybrid import normalized
from attention.score import write_report
from cftc_live import attention as cftc
from countries import market_history
from hybrid import audit_output as pairs
from scripts.deskpack import deskpack
from scripts.trendlabels import ta_summary
from technicals import attention as tech, audit
from .aggregate import EDITION, SOURCES
from .model import external


def prepare(public, output):
    public, output = external(public), external(output)
    if output.is_relative_to(public):
        raise ValueError("Choose a separate new directory for browser fixtures")
    output.mkdir(parents=True, exist_ok=False)
    for tab in SOURCES:
        if tab == "attention":
            continue
        folder = output / tab
        shutil.copytree(public / tab, folder, ignore=shutil.ignore_patterns(".git"))
        file = folder / EDITION.get(tab, "attention.json")
        doc = json.loads(file.read_bytes())
        for row in doc["rows"] + doc.get("related_rows", []):
            if tab.startswith("technicals"):
                row["x"]["direction"] = tech._direction(row)
            item = normalized(row) if tab == "hybrid" else row
            row["fwd"] = forward.lookup(item, as_of=doc["as_of"])
            if not row["fwd"]:
                raise ValueError(f"Unmapped row in {tab}")
        write_report(file, doc)
        if tab == "cftc":
            rebuilt = cftc.build(json.loads((folder / "cftc.json").read_bytes()),
                                 json.loads((folder / "hist.json").read_bytes()))
            if rebuilt != doc:
                raise ValueError("CFTC historical replay and native publication differ")
        elif tab == "countries":
            market_history.audit(folder)
        elif tab == "trend":
            ta_summary.guard(doc)
        elif tab == "analogs":
            index = json.loads((folder / "index.json").read_bytes())
            index["attention"] = sha256(file.read_bytes()).hexdigest()
            del index["build_id"]
            index["build_id"] = sha256(publish.encode(index)).hexdigest()[:24]
            (folder / "index.json").write_bytes(publish.encode(index))
        elif tab.startswith("technicals"):
            source = "h4.json" if tab.endswith("-h4") else "indicators.json"
            tech.audit(doc, json.loads((folder / source).read_bytes()))
        print(tab, file.stat().st_size, "bytes", flush=True)

    # The stand-alone scanner/moves inputs have no separate public branch.
    original = json.loads((public / "attention" / EDITION["attention"]).read_bytes())
    now = desk._time(original["built_at"])
    docs = desk.collect(output)
    with patch.dict(os.environ, ATTENTION_REPLAY="1"):
        without = desk.build(docs, now)
    combined = desk.build(docs, now)
    stripped = [{k: v for k, v in r.items() if k != "fwd"} for r in combined["rows"]]
    if stripped != without["rows"] or not all(r.get("fwd") for r in combined["rows"]):
        raise ValueError("Desk ranking or forward coverage changed")
    text = desk.render(combined)
    with patch.object(deskpack, "get", return_value=text):
        heading, *items = deskpack.attention_section(now).splitlines()
    if "INPUT ONLY" not in heading or items != text.splitlines()[1:]:
        raise ValueError("Desk pack dropped or changed the ranked text")
    write_report(output / "attention" / EDITION["attention"], combined)
    (output / "attention" / "desk_attention.txt").write_text(text, encoding="utf-8")
    print("Desk", len(combined["rows"]), "rows,", len(text), "characters,",
          text.count("5d after similar"), "comparisons", flush=True)
    for tab, check in (("technicals", audit.audit_output), ("hybrid", pairs.audit_output),
                       ("analogs", publish.verify)):
        check(output / tab)
        print("Verified", tab, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public", type=Path)
    parser.add_argument("editions", type=Path)
    args = parser.parse_args()
    with patch.object(forward, "load_table", return_value=forward._decode(forward.LOCAL.read_bytes())):
        prepare(args.public, args.editions)
