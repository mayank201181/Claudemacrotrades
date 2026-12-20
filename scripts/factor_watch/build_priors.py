#!/usr/bin/env python3
"""Factor watch: base rates (R79 pattern priors) from the 13 Dec 2026 Brandt study's private trade table.

Input: project files brandt_study/data/trades_enriched.csv (private, never in this repo). Output: a small TSV
kind<TAB>key<TAB>n<TAB>win_pct<TAB>avg_R<TAB>med_R, kinds wclass (weekly pattern), dclass (daily pattern), asset.
Curated winner-only lists are left out, as in the study. Run once after the study changes.
Usage: python3 -I build_priors.py --trades trades_enriched.csv --out priors.tsv
"""
import argparse, csv, statistics


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rows = [r for r in csv.DictReader(open(a.trades, encoding="utf-8")) if r.get("curated") != "True"]
    out = []
    for kind in ("wclass", "dclass", "asset"):
        groups = {}
        for r in rows:
            try:
                R = float(r["R_final"])
            except (TypeError, ValueError):
                continue
            groups.setdefault(r.get(kind) or "unlabelled", []).append(R)
        for key, Rs in sorted(groups.items()):
            if len(Rs) < 5:
                continue
            win = 100.0 * sum(1 for x in Rs if x > 0) / len(Rs)
            out.append((kind, key, len(Rs), round(win), round(sum(Rs) / len(Rs), 2), round(statistics.median(Rs), 2)))
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("kind\tkey\tn\twin_pct\tavg_R\tmed_R\n")
        for t in out:
            f.write("\t".join(str(x) for x in t) + "\n")
    print(f"{len(out)} priors written to {a.out}")


if __name__ == "__main__":
    main()
