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
TAIL = {
    1: "holdout_Brent_rally_narrow_20", 2: "rank_15_holdout", 3: "USDJPY | quiet up | holdout J10",
    4: "10y round / holdout / +20", 5: "annual_holdout", 6: "ES high · holdout",
}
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


def comparison(tested, one, summary, check):
    """Separate six rule results from repeated tests on the selected tail."""
    def pretty(r, key):
        return f"{float(r[key]):.3f}" if r[key] else "—"
    records = []
    by_name = {(r['item'], r['variant']): r for r in tested}
    for i, row in one.items():
        tail = by_name[i, TAIL[i]]
        group = [r for r in tested if r['item'] == i]
        matched = pretty(row, "p_matched")
        if i == 2:
            matched += "¹"
        elif i == 4:
            matched = "8/9 only"
        elif i == 5:
            matched += "²"
        records.append([f"[{LABELS[i][0]}]({LABELS[i][2]})", row["n"], pretty(row, "p_shuffled"),
                        matched, pretty(row, "p_selected"), pretty(row, "q_bh"), tail["n"],
                        pretty(tail, "p_shuffled"), pretty(tail, "q_bh"),
                        f"{sum(r['survive_10pct']=='yes' for r in group)}/{len(group)}",
                        summary[i]['grade']])
    # Sensitivity to the Monte Carlo grid only. No extra draw, signal or hypothesis.
    at = tested.index(one[5])
    probabilities = [float(r["p_shuffled"]) for r in tested]
    hits = round(1001*probabilities[at])-1
    for extra in range(1, 1001-hits):
        probabilities[at] = (hits+extra+1)/1001
        alt_q = adjust(probabilities)[at]
        if alt_q > .10:
            break
    counts = {i: sum(r["survive_10pct"] == "yes" for r in tested if r["item"] == i) for i in one}
    assert list(counts.values()) == [0, 8, 0, 0, 4, 1] and (hits, extra) == (3, 4)
    assert all(by_name[i, TAIL[i]]["survive_10pct"] == "no" for i in one)
    columns = ["Price test", "n", "Shuffle p", "Match p", "Selection p", "BH q", "Tail n",
               "Tail p", "Tail BH q", "All passes / tests", "Grade"]
    text = f"""# What survives a change of sample

**No primary holdout clears pooled BH.** Two full-period results survive. Removing BRL from the EM universe or keeping the 21 December 2026 weights fixed reverses the recent median. In the Bund test, keeping the original 2025 issue cuts that year’s move to 0.715 bp before costs. The first table in [verdicts](../verdicts.md) reports BH on the full-period comparison, alongside the holdout performance.

{table(columns, records)}

¹ EM matching permits dates shifted within a turn. Of the 21 slots, at most 17 can be matched simultaneously after excluding all shared daily returns. [Support by event](i2/support.csv)

² Bund matching reuses December dates. Only four non-overlapping control windows are available for six slots. The 10y full-period match fails for lack of a ninth compatible window. The three-event 10y tail has just one joint matched assignment. Repeating it 1,000 times supplies no additional evidence.

## How to read the tests

- **Direction.** The [event reconstruction](scorecard.csv) shows the most recent 30% by count, rounded up. For items 1–5 require both positive mean and positive median. Item 6 measures the credit needed to cover the realised payoff. Inside a wing is not an option profit.
- **Nulls.** Each full-period one-sided p compares the mean with 1,000 shuffled calendars. Match p conditions on month, weekday and pre-event trend. Selection p takes the largest standardised result in each shuffled draw. Both the matched and selection tests must pass at 10%, subject to support. The individual [methods](README.md) specify how scarce matches, ties and joint dates are handled.
- **Multiplicity.** Apply the 10% Benjamini–Hochberg step-up once to the {len(tested)} testable one-sided shuffle probabilities, including the separate holdout rows. Matching and selection are checks on the same hypotheses. Every measurable comparison has its own [row](tests.csv). The 13 passes comprise eight EM specifications, four Bund specifications and the low-RV ES comparator. They share data and cannot be counted as independent replications.
- **Monte Carlo precision.** Only {hits} of 1,000 Bund shuffles equalled or exceeded the observed mean. If {extra} more had done so, holding every other row fixed, the Bund q would rise from {float(one[5]['q_bh']):.3f} to {alt_q:.3f}. This illustrates the resolution of the mandated draw count. The published result uses the original seed and draws.
- **Grading.** EM clears the nominal full-period p thresholds and the direction test, but concentration, overlapping control dates and missing forward prices preclude A. Bund clears direction and pooled BH only. Brent and US 10y clear direction alone. USDJPY fails direction on the mean, selection and BH. ES is capped at C with no executable credit. [Frozen protocol](design.md)
- **Limits.** D08 used the entire sample to choose these rules. The within-item replay cannot undo selection across 18 topics. Tail p compares the same rule and exit on the selected recent subset, using each item's stated control population. The supplementary Treasury check was added after the first report. A nominal p of 0.001 means zero exceedances in 1,000 draws after rounding with the plus-one correction. It cannot establish a zero chance of a false positive.
"""
    output(CODE / "comparison.md", text, check)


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
        comparison(tested, one, summary, check)
        verdict.append("**22 December 2026 · Singapore. Stand aside on all six.** "
                       "EM re-ranking and Bund cheapening are the two B grades on gross prices. "
                       "The recent median turns negative at today’s EM weights. Last year’s original Bund moved less "
                       "than estimated round-trip costs. None of the six has complete execution evidence.")
        verdict.append(f"**The scan saw the latest 30%.** This is not a clean holdout. "
                       f"At 10% Benjamini–Hochberg, {primary_passes} of six full-period comparisons and "
                       f"{passes} of {len(tested)} tests overall survive. "
                       "**None of the six primary holdouts survives on its own.** "
                       "[Full sample vs holdout](code/comparison.md) · [Recomputed statistics](code/scorecard.csv)")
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
