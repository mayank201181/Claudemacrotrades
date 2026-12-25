"""Event-level distribution, with direct and proxy transfers clearly separated."""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INK, MUTED, GRID = "#112c42", "#506477", "#dce4e8"
UP, DOWN = "#00766d", "#b64732"
LABELS = {
    "DE": ("Germany", "Long EURUSD"),
    "EA": ("Euro area", "Long EURUSD"),
    "JP": ("Japan", "Short USDJPY"),
    "US_AUD": ("US · against AUD", "Short AUDUSD"),
    "US_CAD": ("US · against CAD", "Long USDCAD"),
    "AU_prior": ("Australia · prior quarter", "Long AUDUSD"),
    "CA_prior": ("Canada · prior quarter", "Short USDCAD"),
    "CA_month": ("Canada · monthly advance", "Short USDCAD"),
}


def offsets(xs):
    """Separate near-identical returns vertically, never move a return horizontally."""
    placed = []
    for x in xs:
        for rank in (0, -1, 1, -2, 2, -3, 3):
            if all(abs(x - old) >= .055 or y != rank for old, y in placed):
                placed.append((x, rank))
                break
        else:
            raise ValueError("Too many simultaneous marks")
    return [y * .158 for x, y in placed]


def chart():
    e = pd.read_csv(ROOT / "g10" / "events.csv.gz")
    held = e[e["sample"].eq("holdout") & e.revision_pp.gt(0)]
    direct = held[held.market.isin(["EA", "DE", "JP"])]
    assert len(direct) == 20 and direct.net.gt(0).sum() == 8
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "font.size": 10})
    fig = plt.figure(figsize=(13.1, 9.3), dpi=150, facecolor="white")
    fig.text(.037, .947, "D07c    /    STERLING     •     21 DEC 2026", size=9, weight="bold", color=UP)
    fig.text(.035, .882, "German, euro-area and Japanese upgrades paid 8 of 20 times", size=19, weight="bold")
    fig.text(.037, .832, "Buy the currency of the upgrading economy from +30 minutes to 17:00 New York. Each dot is a held trade, net of 1.2 pips.", size=11, color=MUTED)
    ax = fig.add_axes([.286, .15, .427, .58])
    ax.set_ylim(9.57, -.59)
    ax.set_xlim(-1.22, 1.22)
    ax.set_xticks([-1., -.5, 0, .5, 1.], ["−1.0%", "−0.5%", "0", "+0.5%", "+1.0%"])
    ax.set_yticks([])
    ax.tick_params(length=0, pad=7, labelsize=10, colors=MUTED)
    ax.spines[:].set_visible(False)
    ax.grid(axis="x", color=GRID, lw=.8)
    ax.axvline(0, color=INK, lw=1.)
    for x, label in [(.037, "QUARTERLY REVISIONS"), (.286, "NET RETURN"), (.771, "WINS"), (.858, "MEAN"), (.963, "EX BEST")]:
        fig.text(x, .753, label, weight="bold", size=9, color=MUTED, ha="left" if x < .7 else "right")
    for y, title in [(3, "US THIRD ESTIMATE"), (6, "RELATED RELEASES")]:
        base = fig.transFigure.inverted().transform(ax.transData.transform((0, y)))[1]
        fig.text(.037, base - .006, title, weight="bold", size=9, color=MUTED)
        fig.add_artist(plt.Line2D([.037, .964], [base + .024] * 2, transform=fig.transFigure, color=GRID, lw=.8))
    for i, (market, (label, position)) in enumerate(LABELS.items()):
        xs = held.loc[held.market.eq(market), "net"].sort_values().to_numpy()
        y = i + int(i >= 3) + int(i >= 5)
        base = fig.transFigure.inverted().transform(ax.transData.transform((0, y)))[1]
        fig.text(.037, base + .005, label, weight="bold", size=11)
        fig.text(.037, base - .016, position, size=9.6, color=MUTED)
        ax.plot([min(xs), max(xs)], [y, y], color="#bfccd2", lw=1.6, zorder=2)
        ax.scatter(xs, [y + j for j in offsets(xs)], c=[UP if x > 0 else DOWN for x in xs],
                   edgecolors="white", linewidth=.9, s=65, zorder=3)
        mean = xs.mean()
        trimmed = (xs.sum() - xs.max()) / (len(xs) - 1)
        fig.text(.771, base, f"{sum(xs > 0)}/{len(xs)}", size=11, ha="right", va="center")
        for x, number in [(.858, mean), (.963, trimmed)]:
            word = f"{number:+.3f}%".replace("-", "−")
            fig.text(x, base, word, size=11, color=UP if number > 0 else DOWN,
                     ha="right", va="center", weight="bold")
    fig.text(.037, .073, "Germany turns negative without its best observation. Both US trades win and lose on the same dates.", weight="bold", size=9.8)
    fig.text(.037, .036, "OANDA M1 and archived calendars, 2008–26. Hold out the last 30% of upgrades per row, rounded up. Prior-quarter changes accompany a new GDP print.", size=9.2, color=MUTED)
    fig.savefig(ROOT / "charts" / "g10.png", facecolor="white", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    chart()
