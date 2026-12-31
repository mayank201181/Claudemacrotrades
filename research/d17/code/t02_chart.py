"""Plot matched Nikkei execution checks. Every dot is sourced from t02_tests."""
import os
from pathlib import Path

D = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(D / ".cache/t02_mpl"))
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def chart():
    df = pd.read_csv(D / "cases/t02_tests.csv")
    df = df[(df.market == "NKY") & (df.side == "long") & (df.h == 2)].set_index("rule")
    ink, dim, grid = "#152d40", "#4e6473", "#d6e1e5"
    teal, orange = "#007963", "#b65128"
    fig = plt.figure(figsize=(12.6, 6.1), dpi=150, facecolor="white")
    fig.text(.042, .915, "Nikkei   /   The gap premium depends on the opening print",
             color=ink, weight="bold", fontsize=19)
    fig.text(.042, .855, "Up gap ≥ 0.5 × prior 14-session ATR  ·  long to the second subsequent close  ·  mean basis points after 5 bp",
             color=dim, fontsize=12)
    ax = fig.add_axes([.355, .245, .417, .48])
    ax.set_xlim(-64, 46)
    ax.set_ylim(-.5, 3.5)
    ax.set_xticks([-60, -40, -20, 0, 20, 40])
    ax.set_xticklabels(["−60", "−40", "−20", "0", "+20", "+40"])
    ax.grid(axis="x", color=grid, linewidth=.8, zorder=0)
    ax.axvline(0, color="#80939f", lw=1.25)
    ax.tick_params(axis="x", colors=dim, labelsize=10, length=0, pad=6)
    ax.set_yticks([])
    ax.spines[:].set_visible(False)
    fig.text(.042, .76, "MEASUREMENT WINDOW", color=dim, weight="bold", size=10)
    fig.text(.829, .76, "NET / BASE", ha="center", color=dim, weight="bold", size=10)
    fig.text(.939, .76, "n / BASE n", ha="center", color=dim, weight="bold", size=10)
    fig.text(.36, .76, "●  Signal", color=teal, weight="bold", size=11)
    fig.text(.47, .76, "○  Same-trend controls", color=dim, weight="bold", size=11)
    rows = [
        ("c0.5", "Cash open", "Index open → T+2 cash close"),
        ("c0.5_close", "Cash close", "Same dates, close → T+2 cash close"),
        ("c0.5_Tokyo", "CME after cash gap  ·  THIN", "10:00 Tokyo → T+2 at 15:00"),
        ("c0.5_globex", "CME’s own opening gap", "Globex open → T+2 daily mark"),
    ]
    for i, (key, name, line) in enumerate(rows):
        r = df.loc[key]
        y = 3 - i
        fy = .245 + .48 * ((y+.5)/4)
        fig.text(.042, fy+.007, name, weight="bold", fontsize=12, color=ink)
        fig.text(.042, fy-.03, line, fontsize=10.4, color=dim)
        ax.plot([r.net_bp, r.base_net_bp], [y, y], lw=3, color="#91bcb6", zorder=2)
        ax.scatter(r.base_net_bp, y, s=90, facecolor="white", edgecolor=dim, lw=2, zorder=3)
        ax.scatter(r.net_bp, y, s=80, facecolor=teal, edgecolor="white", lw=.5, zorder=4)
        fig.text(.829, fy, f"{r.net_bp:+.1f} / {r.base_net_bp:+.1f}".replace("-0.0","0.0"),
                 ha="center", va="center", fontsize=11, weight="bold", color=ink)
        fig.text(.939, fy, f"{r.n:,} / {r.base_n:,}", ha="center", va="center", fontsize=10.5, color=dim)
    fig.text(.042,.112, "Only the first two rows hold dates fixed. The futures checks use different samples and clocks.",
             color=orange, fontsize=11, weight="bold")
    fig.text(.042,.061, "Yahoo Finance  ·  Nikkei 225 and CME NKD through 30 Dec 2026  ·  Extra execution checks follow the initial cash result.",
             color=dim, fontsize=10)
    fig.savefig(D / "charts/t02_execution.png", dpi=150, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    chart()
