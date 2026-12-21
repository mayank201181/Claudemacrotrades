"""Plot the observed scores against the complete null scan in selection/draws.csv.gz."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "selection"
NAVY, TEAL, TEXT = "#142F49", "#006F67", "#425D70"
GREY, PALE, GOLD = "#657D8C", "#DCE7EC", "#9A5D0B"


def main():
    draws = pd.read_csv(DATA / "draws.csv.gz")
    null = draws.loc[draws["mode"].eq("wild_july") & draws.draw.gt(0), "top1"]
    exact = pd.read_csv(DATA / "exact_fixed.csv").set_index("name").unadjusted_p
    stats = pd.read_csv(DATA / "summary.csv")
    stats = stats[stats["mode"].eq("wild_july")].set_index(["name", "benchmark"])
    topics = pd.read_csv(DATA / "topics.csv")
    plain, = topics[topics["mode"].eq("wild_july") & topics.topic.eq(11)].itertuples()
    n = len(null)
    p50, p95 = np.quantile(null, [.5, .95])
    g = stats.loc[("Gold", "scan_best")]
    assert plain.winner == 11975 and n == 1000

    fig = plt.figure(figsize=(12, 5.3), facecolor="white")
    def note(x, y, value, size=10, color=TEXT, weight="normal", align="left"):
        fig.text(x, y, value, fontsize=size, color=color, fontweight=weight, ha=align, va="center")
    note(.035, .93, "Gold through January scores higher without the yield filter", 17, NAVY, "bold")
    note(.035, .858, f"Across {n:,} simulated D07 scans, {int(plain.scan_above+plain.scan_ties)} winners "
         f"matched or beat plain gold and {int(g.above+g.ties)} matched or beat filtered gold.", 11)
    left, width = .218, .426
    xlo = 1.60
    xhi = max(3.7, np.ceil(10 * null.max()) / 10)
    lefts = [left + width * (t-xlo)/(xhi-xlo) for t in (p50, p95)]
    note(.035, .685, "Best score", 11, NAVY, "bold")
    note(.035, .637, "under the null", 10, TEXT)
    hist = fig.add_axes([left, .592, width, .143])
    bins = np.arange(xlo, xhi + .05, .05)
    hist.hist(null, bins=bins, color="#ADC6D3", edgecolor="white", lw=.5)
    hist.set_xlim(xlo, xhi)
    hist.axis("off")
    for x, y, v in zip((p50, p95), lefts, ("Median", "95th")):
        hist.axvline(x, color=GREY, lw=1.2, ls=(0, (2, 1)))
        note(y + (-.015 if v == "Median" else .015), .765, f"{v}  {x:.2f}", 9, GREY, "bold", "center")

    columns = [.72, .821, .926]
    note(.821, .744, "Upper-tail probability", 11, NAVY, "bold", "center")
    for col, text in zip(columns, ("Fixed", "Ten", "All")):
        note(col, .651, text, 10.5, NAVY, "bold", "center")
    dot = fig.add_axes([left, .222, width, .37])
    dot.set_xlim(xlo, xhi)
    dot.set_ylim(-.5, 3.5)
    dot.set_yticks([])
    for s in dot.spines.values():
        s.set_visible(False)
    dot.xaxis.set_major_locator(mticker.MultipleLocator(.4))
    dot.tick_params(axis="x", length=0, colors=GREY, labelsize=9)
    dot.axvspan(p50, p95, color="#F2F6F7", zorder=-3)
    for t in [p50, p95]:
        dot.axvline(t, color=GREY, lw=1, ls=(0, (2, 2)), zorder=-1)
    for i, (key, title, color) in enumerate([
        ("EURGBP", "Short EURGBP", NAVY), ("KOSPI", "Long KOSPI", NAVY),
        ("Gold", "Gold, yields up", GOLD), (None, "Gold, all years", TEAL)
    ]):
        y = .222 + .37*(3.5-i)/4
        if key is not None:
            row = stats.loc[(key, "scan_best")]
            score, cases = row.score, int(row.n)
            vals = (f"{exact[key]:.5f}" if exact[key] < .001 else f"{exact[key]:.3f}",
                    f"{stats.at[(key, 'ten_primary'), 'p']:.3f}", f"{row.p:.3f}")
        else:
            score = plain.score
            cases = int(pd.read_csv(DATA / "winners.csv").set_index("topic").at[11, "n"])
            vals = (f"{exact['Gold_plain']:.5f}", "—", f"{plain.scan_p:.3f}")
        note(.035, y, title, 11, color, "bold")
        note(.201, y, f"{cases}", 10, GREY, "normal", "right")
        dot.plot([xlo, xhi], [3-i, 3-i], lw=.85, color=PALE, zorder=0)
        dot.scatter([score], [3-i], s=65, c=color, edgecolors="white", linewidths=.9, zorder=2)
        dot.text(score+.061, 3-i, f"{score:.2f}", va="center", color=color, fontsize=10, weight="bold",
                 bbox=dict(boxstyle="square,pad=.1", fc="white", ec="none"))
        for col, value in zip(columns, vals):
            note(col, y, value, 11.5, color if col == columns[-1] else TEXT,
                 "bold" if col == columns[-1] else "normal", "center")
    note(.201, .641, "n", 10, GREY, "bold", "right")
    note(.035, .109, "Fixed uses every possible sign assignment for that direction. Ten searches one rule per "
         "headline. All searches every eligible D07 comparison.", 9)
    note(.035, .064, "D07 gross moves through 18 Dec 2026, synthetic EURGBP and one sign per "
         "July–June block. Gold enters at the last close before 22 Dec.", 9)
    fig.savefig(ROOT / "charts/selection.png", dpi=165, metadata={"Software": "D07c"})
    plt.close(fig)


if __name__ == "__main__":
    main()
