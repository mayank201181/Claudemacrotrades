"""Paired local-yield and FX response ranges for topic 7."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter

from common import fmt

NAVY = "#142D48"
TEAL = "#007971"
AMBER = "#B75D09"
MUTED = "#456077"


def chart(path, samples):
    fig = plt.figure(figsize=(13.6, 7.25), dpi=120, facecolor="white")
    n = len(samples["INR"])
    higher = int(samples["INR"].d5_bp.gt(0).sum())
    fig.text(.044, .918, f"India’s 2y yield rebounded in {higher} of {n} cases after five sessions",
             weight="bold", color=NAVY, size=21)
    fig.text(.045, .855, "From the signal close to +5 and +20 local yield observations. "
             "Positive FX means the local currency gained against USD.", size=12.2, color=MUTED)
    fig.text(.045, .787, "●   Positive median", color=TEAL, weight="bold", size=11.5)
    fig.text(.201, .787, "●   Negative median", color=AMBER, weight="bold", size=11.5)
    fig.text(.363, .787, "━   Middle 50% of changes", color=MUTED, size=11.5)
    fig.text(.956, .787, "Counts exclude missing endpoints   ·   Windows overlap",
             color=MUTED, ha="right", size=11.5)

    left, bottom, height = .044, .218, .458
    row = height / 6
    for i in (0, 2):
        fig.add_artist(Rectangle((left - .009, bottom + i * 2 * row), .931, 2 * row,
                                 transform=fig.transFigure, fc="#F0F5F8", ec="none", zorder=-1))

    def yloc(i):
        return bottom + height - (i + .5) * row

    def heading(x, s, align="left"):
        fig.text(x, .71, s, ha=align, weight="bold", size=11.3, color=NAVY)

    heading(left, "Trigger since 2010")
    heading(.247, "End", "right")
    names = ["India 2y", "Indonesia 10y", "China 10y"]
    rules = ["≤ −35bp in 3 sessions", "≥ +15bp in 3 sessions", "New record low"]
    currencies = list(samples)
    for i, (title, rule) in enumerate(zip(names, rules)):
        center = yloc(i * 2) - row / 2
        fig.text(left, center + .021, title, color=NAVY, weight="bold", va="center", size=13)
        fig.text(left, center - .022, rule, color=MUTED, va="center", size=10.5)
        for j, h in enumerate((5, 20)):
            fig.text(.247, yloc(2*i+j), f"+{h}", ha="right", va="center", size=12.4, color=NAVY)

    for a, b, title, limits, ticks, suffix in [
        (.282, .589, "Yield change · bp", (-40, 50), [-40, -20, 0, 20, 40], "bp"),
        (.649, .956, "Local FX · %", (-3, 1.5), [-3, -2, -1, 0, 1], "pct")
    ]:
        width = b - a - .099
        heading(a + width/2, title, "center")
        heading(b, "Median (n)", "right")
        ax = fig.add_axes([a, bottom, width, height], facecolor="none")
        ax.set(xlim=limits, ylim=(5.5, -.5), yticks=[], xticks=ticks)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: str(int(value)).replace("-", "−")))
        ax.tick_params(length=0, colors=MUTED, labelsize=10.6, pad=7)
        ax.spines[:].set_visible(False)
        ax.grid(axis="x", color="#D3E0E8", lw=.9, zorder=0)
        ax.axvline(0, color="#8094A7", lw=1.3, zorder=1)
        for i in range(6):
            h = [5, 20][i % 2]
            cc = currencies[i // 2]
            key = f"d{h}_bp" if suffix == "bp" else f"fx{h}_pct"
            x = samples[cc][key].dropna()
            q1, med, q3 = x.quantile([.25, .5, .75])
            assert limits[0] < q1 <= med <= q3 < limits[1]
            color = TEAL if med >= 0 else AMBER
            ax.plot([q1, q3], [i, i], color=color, linewidth=5, solid_capstyle="round", alpha=.43)
            ax.scatter(med, i, color=color, s=96, edgecolors="white", linewidth=1.0, zorder=4)
            fig.text(b, yloc(i), f"{fmt(med)} ({len(x)})", color=color, size=11.1,
                     weight="bold", ha="right", va="center")
    fig.text(.045, .099, "Histories through 11 Nov 2026 for India, 11 Dec for SUN and 17 Dec for China. "
             "ECB reference crosses on the same dates.", color=NAVY, size=11.2)
    fig.text(.045, .048, "India benchmark archives   ·   DJPPR SUN   ·   ChinaBond with a pre-2006 low of 2.414% as an extra hurdle   ·   ECB EXR",
             color=MUTED, size=10.7)
    path.parent.mkdir(exist_ok=True, parents=True)
    fig.savefig(path)
    plt.close(fig)
