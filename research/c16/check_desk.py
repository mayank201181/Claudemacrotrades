"""Check the same public replay through the desk, deskpack B and bundle.

python -m research.c16.check_desk --root PUBLIC --vol OUT/YYYY-MM-DD

PUBLIC contains dated public data branch checkouts as for attention.desk
--root, plus attention/forward_table.json. Use the latest day from spot.py.
Never mix a later batch of other tabs with an expired replay.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
from unittest.mock import patch

from attention import desk, forward
from scripts.bundle import bundle
from scripts.deskpack import deskpack


def check(root, vol):
    docs = desk.collect(root)
    docs["vol"] = json.loads((vol / "attention.json").read_bytes())
    now = max(datetime.fromisoformat(d["built_at"]) for d in docs.values() if d and d.get("built_at"))
    table = forward._decode((root / "attention/forward_table.json").read_bytes())
    with patch.object(forward, "load_table", return_value=table):
        doc = desk.build(docs, now)
    text = desk.render(doc)
    print(text.splitlines()[0])
    print("Vol", doc["sources"]["vol"])
    assert doc["sources"]["vol"]["eligible"] > 0 and not doc["sources"]["vol"]["invalid"]
    assert all("fwd" not in r for r in doc["rows"] if r["tab"] == "vol")

    def offline(path, **kwargs):
        if path == deskpack.ATTENTION_PATH:
            return text
        raise OSError("Offline check")

    with patch.object(deskpack, "get", side_effect=offline), patch.object(bundle, "_deskpack_module", return_value=deskpack):
        section = deskpack.attention_section(now)
        assert section.startswith("B DESK ATTENTION") and section.splitlines()[1:] == text.splitlines()[1:]
        assert section in "\n".join(bundle.deskpack(now))
    matches = [line for line in section.splitlines()[1:] if " Vol · " in line or
               "Vol" in line.partition("also flagged by ")[2]]
    assert matches, "No Vol instrument reached the digest"
    print("Matching rows in desk text, deskpack B and bundle", *matches, sep="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--vol", type=Path, required=True)
    args = parser.parse_args()
    check(args.root, args.vol)
