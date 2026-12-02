"""Attach independently reproducible comparisons to the research bibliography."""
from pathlib import Path

import pandas as pd


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    papers = pd.read_csv(root / "prior_research.csv")
    cells = pd.read_csv(root / "audit_cells.csv")
    summary = pd.read_csv(root / "ranking_survival.csv")
    basis = pd.read_csv(root / "basis_summary.csv").set_index(["test", "metric"])
    trunc = pd.read_csv(root / "truncation_summary.csv").set_index("tenor")
    matched = cells.dropna(subset=["wilson_lo", "wilson_hi", "block_lo", "block_hi", "hac_lo", "hac_hi", "n_eff"])
    widths = {
        method: 100 * (matched[f"{method}_hi"] - matched[f"{method}_lo"]).median()
        for method in ("wilson", "block", "hac")
    }
    effects = {}
    effects["overlap"] = (
        f"On {len(matched)} estimable cells, median widths are {widths['wilson']:.2f} pp "
        f"(Wilson), {widths['block']:.2f} pp (fixed-length blocks) and {widths['hac']:.2f} pp (HAC). "
        f"Median effective anchor trials {matched.n_eff.median():.1f}; median nominal hits {matched.anchor_hits.median():.0f}."
    )
    count = lambda column: int(summary[column].sum())
    effects["search"] = (
        f"Among the legacy divergence-card cells, {count('card_bh_pass')}/{count('card_div_tested')} "
        f"pass within-list block-bootstrap BH and {count('card_rankwise_pass')}/{count('card_rankwise_tested')} "
        "beat the same-rank shifted-anchor 95th percentile. Denominators reflect estimability. "
        "The tests have different nulls."
    )
    ranks = cells[cells["new_rank"].notna() & cells["wf_brier_gain"].notna()]
    effects["regime"] = (
        f"Among {len(ranks)} ranked, clock-matched cells, the regime forecast improves the "
        f"walk-forward Brier score for {int((ranks.wf_brier_gain > 0).sum())}; median unrestricted-minus-regime "
        f"Brier loss is {ranks.wf_brier_gain.median():.6f}. Published tail asymmetry alone cannot validate this rule."
    )
    effects["survive"] = (
        f"Of {count('legacy_top10_n')} original top-ten places, {count('legacy_top10_fixed_eligible')} "
        f"are eligible for a fixed matched-clock rank and {count('legacy_top10_still_top10')} remain in its top ten. "
        "The prior work's instruments, sampling or target differ, so its ranks are not comparable."
    )
    sync = basis.loc[("lag_asian_local_session", "joint_hr_delta_pp")]
    effects["clock"] = (
        f"The single-session Asia lag changes joint HR by {sync.median_abs_pp:.3f} pp in median absolute terms "
        f"over {int(sync.cells_estimable)} comparisons. This perturbation does not recover simultaneous prices."
    )
    fwd = basis.loc[("model_forward", "cond_hr_delta_pp")]
    effects["carry"] = (
        f"Across {int(fwd.cells_estimable)} eligible comparisons the modeled forward changes conditional HR "
        f"by {fwd.median_abs_pp:.2f} pp in median absolute terms; the 95th percentile is {fwd.p95_abs_pp:.2f} pp. "
        "A separate published GBP/USD outright check is recorded in quoted_forward_check.csv; the other funding pairs lack this benchmark."
    )
    t = trunc.loc[63]
    effects["trunc"] = (
        f"In a trailing year the median eligible 63-session panel has {int(t.median_matured_starts)} "
        f"matured entries but only {int(t.median_disjoint)} disjoint windows, consistent with the small-effective-history mechanism."
    )
    group = {
        "overlap": ["Lars Peter Hansen", "Whitney K. Newey", "Hans R. Künsch", "Dimitris N. Politis"],
        "trunc": ["Matthew Richardson"],
        "search": ["Halbert White", "Peter R. Hansen", "Campbell R. Harvey", "Yoav Benjamini", "Alex E. Yuan"],
        "regime": ["Sigríður Benediktsdóttir"],
        "survive": ["Arun Ramanathan S", "Philipp Hartmann"],
        "clock": ["Ser-Huang Poon"],
        "carry": ["Claudio Borio"],
    }
    papers["empirical_comparison"] = ""
    for key, leads in group.items():
        papers.loc[papers.authors.str.startswith(tuple(leads)), "empirical_comparison"] = effects[key]
    papers.to_csv(root / "prior_research.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    main()

