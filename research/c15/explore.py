"""Build explorer.html offline from the small, derived C15 result tables."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

KEY = ("series", "cut", "test")
HORIZONS = (2, 5, 10)
FIELDS = KEY + tuple("""
    cell sample cohort tab metric signal direction role unit band family label stub
    mode condition comparable consistent date_read without parent assessment both_halves dates20
    draws beats beats5 null_consistent null_as_strong mean5 up5 down5 hit_pct5 mfe5 mae5
    unknown_n5 all_median5 all_n5
""".split()) + tuple(
    field + str(h) for h in HORIZONS for field in (
        "n", "dates", "median", "date_median", "first_n", "first_median", "second_n",
        "second_median", "without_n", "without_dates", "without_median", "base_n",
        "base_q25_h", "base_median", "base_q75_h"
    )
)
DIAGNOSTICS = ("entry_first", "second_start", "entry_last", "path_set", "markets", "top_year",
               "year_n", "state_read", "state_med5", "state_q25_h5", "state_q75_h5")
PANEL = ("scope", "sample", "cohort")
STATS = PANEL + ("cells", "observed", "expected", "draws", "draws_at_least_observed")
NOMINAL = "worth a look"


def read(path, fields=KEY):
    with path.open(encoding="utf-8", newline="") as file:
        rows = {}
        source = csv.DictReader(file)
        names = source.fieldnames or ()
        required = fields + (("mode",) if fields == PANEL else ())
        if not set(required).issubset(names) or len(set(names)) != len(names):
            raise ValueError(f"Missing keys or duplicate headers in {path.name}")
        for row in source:
            if None in row or None in row.values():
                raise ValueError(f"Malformed {path.name} at line {source.line_num}")
            if fields == PANEL and row["mode"] != "all_modes":
                continue
            key = tuple(row[f] for f in fields)
            if key in rows:
                raise ValueError(f"{path.name} has duplicate {key}")
            rows[key] = row
    return rows


def pack(root):
    """Only ship selected summary columns. Cross-check the joins and panel counts."""
    results = read(root / "consistent.csv")
    diagnostic = read(root / "diagnostics.csv")
    phase = read(root / "phase.csv")
    panels = read(root / "nominal_chance.csv", PANEL)
    for sample in ("period", "regime"):
        if ("comparable", sample, "extreme") not in panels:
            raise ValueError(f"Missing native {sample} panel")
    flags = Counter()
    counts = Counter()
    rows = []
    for key, item in results.items():
        row = {f: item[f] for f in FIELDS}
        if (row["consistent"] not in ("continuation", "reversal") or int(row["draws"]) != 500 or
                not 0 <= int(row["beats"]) <= 500 or not 0 <= int(row["beats5"]) <= 500):
            raise ValueError(f"Unexpected read or shuffle count for {key}")
        for field in ("dates20", "both_halves", "comparable"):
            if row[field] not in ("True", "False"):
                raise ValueError(f"Invalid {field} for {key}")
            row[field] = row[field] == "True"
        if row["dates20"] != all(int(row[f"dates{h}"]) >= 20 for h in HORIZONS):
            raise ValueError(f"Inconsistent date count for {key}")
        nominal = row["dates20"] and row["both_halves"] and int(row["beats"]) > 475
        if row["assessment"] != (NOMINAL if nominal else "chance level"):
            raise ValueError(f"Inconsistent assessment for {key}")
        for scope in (("positive", "comparable") if row["comparable"] else ("positive",)):
            panel = (scope, row["sample"], row["cohort"])
            if panel not in panels:
                raise ValueError(f"Missing count for {panel}")
            flags[panel] += int(nominal)
            counts[panel] += 1
        if nominal:
            for source, fields in ((diagnostic, DIAGNOSTICS), (phase, ("phase_pct",))):
                check = source.get(key)
                if check is None or any(check[f] != item[f] for f in ("n5", "dates5", "label", "family")):
                    raise ValueError(f"Missing or inconsistent follow-up for {key}")
                row.update({f: check[f] for f in fields})
        rows.append(row)
    if not rows or len(phase) != sum(row["assessment"] == NOMINAL for row in rows):
        raise ValueError("Unexpected number of labels")
    for key, panel in panels.items():
        if (flags[key] != int(panel["observed"]) or int(panel["cells"]) < counts[key] or
                int(panel["draws"]) != 500 or not 0 <= int(panel["draws_at_least_observed"]) <= 500):
            raise ValueError(f"Nominal count mismatch for {key}")
    return {"rows": rows, "panels": [{f: p[f] for f in STATS} for p in panels.values()]}


def build(root):
    template = Path(__file__).with_name("reader.html").read_text(encoding="utf-8")
    if template.count("/*RESULTS*/") != 1:
        raise ValueError("Expected exactly one results placeholder")
    data = json.dumps(pack(root), ensure_ascii=False, separators=(",", ":"))
    page = template.replace("/*RESULTS*/", data.replace("<", r"\u003c"))
    (root / "explorer.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="Directory containing consistent.csv")
    build(parser.parse_args().results)
