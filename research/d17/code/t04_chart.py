"""Contrast the same 11 D16 cases with and without the first session."""
from common import D
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np


def chart():
    cases = pd.read_csv(D / "cases/t04_jan10.csv")
    events = cases[(cases.d16_gate == True) & cases.bp5.notna()].reset_index(drop=True)
    costs = pd.read_csv(D / "cases/t04_costs.csv")
    summary = costs[(costs.profile == "D16_clock") & (costs.tenor == 10)
                    & (costs.gate == "D16") & (costs.round_trip_bp == .5)].set_index("outcome")
    ink, blue, teal, red, gray = "#162638", "#185D9E", "#087461", "#B54330", "#51657A"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "text.color": ink,
                         "axes.labelcolor": ink, "xtick.color": gray, "ytick.color": ink})
    fig = plt.figure(figsize=(13.25, 7.35), dpi=154)
    fig.text(.03, .946, "04   /   USD 10Y SWAP SPREAD     •     JANUARY OPENINGS     /     2001–2026",
             color=blue, size=10.3, weight="bold")
    fig.text(.03, .88, "Waiting for the first January close erased the edge",
             size=21, weight="bold")
    fig.text(.03, .833, "Receive fixed, short duration-matched Treasuries. Net bp per unit of DV01 after an assumed 0.50 bp round trip.",
             color=gray, size=11.8)
    fig.text(.03, .759, "January", weight="bold")
    fig.text(.105, .759, "Benchmark", weight="bold")
    y = np.arange(len(events))
    for left, field, title in [(.225, "bp5", "December close → S5  ·  5 sessions"),
                               (.621, "S1_S5_bp", "S1 close → S5  ·  4 sessions")]:
        ax = fig.add_axes([left, .235, .352, .50])
        fig.text(left, .759, title, weight="bold")
        ax.set(xlim=(-7.95, 11.7), ylim=(len(y)-.5, -.5))
        ax.set_xticks([-6, -3, 0, 3, 6, 9])
        ax.set_yticks([])
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=6, labelsize=10)
        ax.grid(axis="x", color="#DBE3EB", linewidth=.7, zorder=-1)
        ax.axvline(0, color=ink, linewidth=.8)
        ax.axhspan(9.5, 10.5, color="#EAF2FA", zorder=-2)
        ax.set_axisbelow(True)
        for i, v in enumerate(-events[field] - .5):
            color = teal if v >= 0 else red
            ax.barh(i, v, height=.55, color=color)
            ax.text(v + (.21 if v >= 0 else -.21), i, f"{v:+.2f}".replace("-", "−"),
                    va="center", ha="left" if v >= 0 else "right", color=color,
                    fontsize=9.7, bbox=dict(facecolor="white", edgecolor="none", pad=.25))
            if field == "bp5":
                row = events.iloc[i]
                fy = .235 + .50*(1-(i+.50)/len(events))
                col = blue if row.source == "Workbook_SOFR" else ink
                fig.text(.03, fy, row.month[:4], weight="bold", color=col, va="center")
                label = {"Fed_LIBOR": "Fed LIBOR", "Workbook_LIBOR": "LIBOR",
                         "Workbook_SOFR": "SOFR"}[row.source]
                fig.text(.105, fy, label, color=col, va="center", size=10.2)
        r = summary.loc[field]
        fig.text(left, .147,
                 f"Mean  {r.jan_net_mean_bp:+.2f}  vs  {r.other_net_mean_bp:+.2f} bp".replace("-", "−"),
                 weight="bold", size=11.1)
        fig.text(left, .112,
                 f"Net wins  {int(r.jan_net_wins)}/{int(r.jan_n)}  vs  {int(r.other_net_wins)}/{int(r.other_n)} non-January",
                 color=gray, size=10.4)
    fig.text(.03, .066,
             "D16 conditions at month-end used a 10y yield above its 50-session mean and payrolls by S5. Actual release dates are retrospective.",
             color=gray, size=9.6)
    fig.text(.03, .029,
             "S1 and S5 are the first and fifth US bond sessions. Sources include Treasury par yields, Fed H.15 and the evirtz rates workbook.",
             color=gray, size=9.6)
    fig.savefig(D / "charts/t04_entry.png", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    chart()
