"""One bar per positive revision, in chronological order. No extra fitted filters."""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

NAVY, TEAL, RUST, MUTED = "#172F49", "#007D72", "#B44B36", "#50697C"


def main():
    data = pd.read_csv("i01/events.csv", parse_dates=["date"])
    x = data[data.variant.eq("eurgbp_up") & data.era.eq("main")].sort_values("date")
    held = x[x["sample"].eq("holdout")]
    cut = len(x) - len(held) - .5
    large = held[held.revision_pp.ge(.2)]
    concentration = large.net.sum() / held.net.sum()
    assert len(large) == 4 and large.date.dt.year.isin([2021, 2022]).all()
    assert (held.date == held.date + pd.offsets.BQuarterEnd(0)).all()
    assert held.entry_utc.eq("06:30").all() and held.exit_utc.eq("21:00").all()

    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10, "axes.unicode_minus": True}):
        fig = plt.figure(figsize=(15, 7.85), dpi=112, facecolor="white")
        ax = fig.add_axes([.073, .262, .90, .518])
        fig.text(.035, .937, "01   /   STERLING      •      UK FINAL GDP", color=TEAL,
                 ha="left", fontweight="bold", fontsize=11)
        fig.text(.972, .937, "29 SEP 2009 – 30 SEP 2026    /    23 UPGRADES", color=MUTED,
                 ha="right", fontweight="bold", fontsize=10)
        fig.text(.035, .876, f"Four revisions in 2021–22 supplied {concentration:.0%} of the holdout gain",
                 color=NAVY, fontweight="bold", fontsize=22)
        fig.text(.035, .829,
                 "Short EURGBP   ·   Net return per event, %   ·   Release +30 minutes to 17:00 New York   ·   One bar per upgrade",
                 color=MUTED, fontsize=13)
        ax.set_xlim(-.6, len(x)-.4)
        ax.set_ylim(-.54, 1.265)
        ax.axvspan(cut, len(x)-.4, fc="#EAF4F3", zorder=0)
        ax.axvline(cut, color="#78A69F", lw=1.1, ls=(0, (4, 3)))
        ax.bar(np.arange(len(x)), x.net, width=.60, color=np.where(x.net>0, TEAL, RUST), zorder=2)
        for i, (d, ret, size) in enumerate(zip(x.date, x.net, x.revision_pp, strict=True)):
            ax.text(i, ret + (.027 if ret >= 0 else -.027), f"{ret:+.2f}".replace("-", "−"),
                    ha="center", va="bottom" if ret >= 0 else "top",
                    fontsize=9.4, color=TEAL if ret > 0 else RUST, fontweight="bold")
            ax.text(i, -.032, d.strftime("%b\n%Y"), transform=ax.get_xaxis_transform(),
                    ha="center", va="top", fontsize=9.7, linespacing=1.25, color=MUTED)
            ax.text(i, -.176, f"+{size:.1f}", transform=ax.get_xaxis_transform(),
                    ha="center", fontsize=10.5, color=NAVY if size > .1 else MUTED,
                    fontweight="bold" if size > .1 else "normal")
        ax.text(-.019, -.176, "Δ pp", transform=ax.transAxes, ha="right", color=NAVY,
                fontweight="bold", fontsize=10)
        for left, rows, tag in [(-.29, x[x["sample"].eq("is")], "IN SAMPLE"),
                                (cut+.27, held, "HOLDOUT")]:
            ax.text(left, 1.16, f"{tag}    {rows.net.gt(0).sum()}/{len(rows)} wins   ·   mean {rows.net.mean():+.3f}%",
                    color=NAVY, fontsize=11, weight="bold", va="center")
        ax.set_yticks(np.arange(-.5, 1.01, .25))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.2f}".replace("-", "−")))
        ax.tick_params(axis="y", labelcolor=MUTED, pad=9, length=0)
        ax.set_xticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.axhline(0, lw=1.1, color=MUTED, zorder=1.5)
        ax.grid(axis="y", color="#D8E2E9", linewidth=.8, zorder=1)
        ax.set_axisbelow(True)
        fig.text(.035, .105,
                 "All seven held upgrades fell on the last weekday of a quarter. Each came with the current account. "
                 "No isolated upgrade is available.",
                 color=NAVY, weight="bold", fontsize=11)
        fig.text(.035, .055,
                 "D07 calendars and OANDA minute cross, 21 Dec 2026 retrieval. Δ pp is final less prior q/q. "
                 "Returns deduct 1.2 pips. The share uses summed, equal-notional returns.",
                 color=MUTED, fontsize=10)
        fig.savefig(Path("charts/i01_gdp.png"), facecolor="white", metadata={"Software": "Matplotlib"})
        plt.close(fig)


if __name__ == "__main__":
    main()
