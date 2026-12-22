"""Publish D08b. Run from anywhere. No network or changes to input data.

The item scripts emit a section.md with links relative to verdicts.md.
We publish that text at the original relative link from the frozen rule so
that rules.md can stay byte-identical to D08, then use the note offline.
"""
import argparse
import csv
import datetime as dt
import io
import json
import math
from pathlib import Path
import re

CODE = Path(__file__).resolve().parent
ROOT = CODE.parent
REPO = "https://github.com/mayank201181/Claudemacrotrades"
SCAN = "590753c4ef3c796014085b8ae2d3c936c4069d47"
FREEZE = "7ee3a1668e652eeac7ec3bcd4e01f65bdaf26834"
PRIOR = "bb1e1c20518b8e860d4dcef3f056bc9679353a78"
SCAN_ROOT = f"{REPO}/blob/{SCAN}/research/d08"
LABELS = {
    1: ("Brent M2", 4, "t05_audit.md"),
    2: ("EM carry", 1, "t18_carry.md"),
    3: ("USDJPY", 2, "t10_states.md"),
    4: ("US 10y", 3, "t16_states.md"),
    5: ("Bund vs swap", 6, "t09_evidence.md"),
    6: ("ES wings", 5, "t14_measurement.md"),
}
DIGEST = ("topic", "headline", "n", "caveat", "assets", "as_of", "grade")
COLS = ("variant", "role", "n", "p_shuffled", "p_matched", "p_selected")
LOCAL = re.compile(r"(\]\()(?!https?://|#)([^)]+)(\))")


def adjust(pvals):
    """Benjamini–Hochberg step-up adjusted p, with tied p-values sharing q."""
    order = sorted(range(len(pvals)), key=pvals.__getitem__)
    result, ceiling = [None] * len(pvals), 1.0
    for rank in range(len(order), 0, -1):
        i = order[rank-1]
        ceiling = min(ceiling, pvals[i] * len(order) / rank)
        result[i] = ceiling
    return result


def read_family(items):
    ledger, tested, one = [], [], {}
    for item in items:
        unique = set()
        directory = CODE / f"i{item}"
        with (directory / "variants.csv").open(encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream):
                entry = {"item": item, **{col: row[col] for col in COLS}}
                name, role = row["variant"], row["role"]
                assert name and name not in unique, (item, name)
                unique.add(name)
                assert role in {"primary", "test", "diagnostic", "unavailable"}, (item, name, role)
                if role == "primary":
                    assert item not in one
                    one[item] = entry
                for col in COLS[-3:]:
                    if row[col]:
                        p = float(row[col])
                        assert 0 < p <= 1 and math.isfinite(p), (name, col)
                if row["p_shuffled"]:
                    assert role in {"primary", "test"} and float(row["n"]) > 0, (item, name)
                    tested.append(entry)
                entry.update(bh_rank="", q_bh="", survive_10pct="", detailed_file=f"i{item}/variants.csv")
                ledger.append(entry)
        assert item in one
    if len(items) == 6:
        family = sorted(tested, key=lambda r: float(r["p_shuffled"]))
        qs = adjust([float(r["p_shuffled"]) for r in family])
        for rank, (row, q) in enumerate(zip(family, qs), 1):
            row.update(bh_rank=rank, q_bh=f"{q:.12g}", survive_10pct="yes" if q <= 0.10 else "no")
    return ledger, tested, one


def table(headers, values):
    def line(row):
        cells = [str(cell).replace("|", r"\|").replace("\n", " ") for cell in row]
        assert len(cells) == len(headers)
        return "| " + " | ".join(cells) + " |"
    return "\n".join([line(headers), line(["---"] * len(headers)), *(line(r) for r in values)])


def qualify(i):
    obj = json.loads((CODE / f"i{i}/summary.json").read_text(encoding="utf8"))
    assert obj["grade"] in ("A", "B", "C", "D") and isinstance(obj["n"], int)
    assert isinstance(obj["assets"], list) and all(isinstance(x, str) for x in obj["assets"])
    assert dt.date.fromisoformat(obj["as_of"]) <= dt.date(2026, 12, 21)
    if i == 6:
        assert obj["grade"] in ("C", "D")
    return obj


def note(i, check):
    """Keep the links in rules.md functional. Preserve a direct link to the original scan."""
    _, rule, original = LABELS[i]
    dest, fragment = CODE / original, CODE / f"i{i}/section.md"
    link = (f"[D08 scan evidence]({SCAN_ROOT}/code/{original}) · [Frozen rule {rule}](../rules.md) · "
            f"[All verdicts](../verdicts.md) · [Variant register](i{i}/variants.csv)\n\n")
    if fragment.exists():
        text = fragment.read_text().strip() + "\n"
        body = LOCAL.sub(lambda m: m[1] + "../" + m[2] + m[3], text)
        output(dest, link + body, check)
    else:
        body = dest.read_text()
        assert body.startswith(link), dest
        text = LOCAL.sub(lambda m: m[1] + m[2].removeprefix("../") + m[3], body[len(link):])
    assert text.startswith(f"## {i}") and f"(charts/i{i}.png)" in text
    assert "sources wanted" in text.lower() and (ROOT / f"charts/i{i}.png").exists()
    return text.strip()


def output(path, text, check):
    if check:
        if path.read_text(encoding="utf-8") != text:
            raise ValueError(f"Stale output {path}")
    else:
        path.write_text(text, encoding="utf-8")


def build(items, check=False):
    items = sorted(set(items))
    assert items and set(items) <= set(LABELS)
    complete = len(items) == 6
    ledger, tested, one = read_family(items)
    summary = {i: qualify(i) for i in items}
    bodies = [note(i, check) for i in items]
    rows, digest = [], []
    for i, obj in summary.items():
        primary = one[i]
        assert int(float(primary["n"])) == obj["n"], (i, obj["n"], primary["n"])
        bh = "Pending"
        if complete:
            bh = (f"{primary['survive_10pct'].title()} · q {float(primary['q_bh']):.3f}"
                  if primary["q_bh"] else "Unmeasured")
        rows.append([f"[{i}. {LABELS[i][0]}](code/{LABELS[i][2]})", f"**{obj['grade']}**",
                     obj["holdout"], obj["null_rank"], bh, obj["state"], obj["pm"]])
        digest.append({k: obj[k] for k in DIGEST})
    headings = ["Item", "Grade", "Holdout result", "Null rank", "BH survive", "Today’s state", "PM read"]
    verdict = [table(headings, rows)]
    if complete:
        passes = sum(r["survive_10pct"] == "yes" for r in tested)
        primary_passes = sum(r["survive_10pct"] == "yes" for r in one.values())
        verdict.append(f"**22 December 2026 · Singapore.** The original scan saw the full sample. "
                       f"The latest 30% is not a clean holdout. {primary_passes} of six primary comparisons "
                       f"and {passes} of {len(tested)} tests overall clear the pooled 10% Benjamini–Hochberg threshold. "
                       "Grades apply to the measurements shown. Missing executable legs preclude a net claim.")
    else:
        verdict.append(f"**Interim · 22 December 2026.** {len(items)} of six reviews complete. "
                       "Grades are provisional until the pooled test includes all six. The original scan saw "
                       "the latest 30%, so this is not a clean holdout.")
    verdict.append("**Reading the table.** Holdout figures use the latest events by date. Null rank is the share of "
                   "1,000 full-period date shuffles beaten in the intended direction. Selection p repeats the choice "
                   "of best standardised variant within each item. The original 18-topic search was broader. "
                   "All current indications use completed closes through 21 December unless dated earlier.")
    verdict.append(f"[Prior research](prior_research.csv) · [Rules frozen before testing]({REPO}/commit/{FREEZE}) · "
                   "[Trade clocks and positioning](stands_out.md) · [Test plan](code/design.md) · "
                   "[All variants and BH](code/tests.csv) · [Reproduction](code/README.md)")
    verdict.extend(bodies)
    csv_file = io.StringIO()
    writer = csv.DictWriter(csv_file, fieldnames=ledger[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(ledger)
    output(CODE / "tests.csv", csv_file.getvalue(), check)
    output(ROOT / "codex_research.json", json.dumps(digest, indent=2, ensure_ascii=False, allow_nan=False) + "\n", check)
    output(ROOT / "verdicts.md", "\n\n".join(verdict) + "\n", check)
    print(f"{items} · {len(tested)} tests of {len(ledger)} rows · pooled BH {'complete' if complete else 'pending'}")
    return one


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--items", nargs="+", default=list(LABELS), type=int)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    build(args.items, args.check)
