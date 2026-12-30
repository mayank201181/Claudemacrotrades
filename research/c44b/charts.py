"""Three fixed figures. Inputs are derived event ledgers, never raw prices."""
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).parent/".local/mpl"))
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.ticker import MaxNLocator
import numpy as np
import pandas as pd

NAVY = "#102b42"
INK = "#112f41"
GREY = "#4c6271"
BLUE = "#2d648d"
TEAL = "#007565"
RUST = "#b44829"
GOLD = "#a26a08"
LINE = "#d8e1e6"
LIGHT = "#eff5f7"
mpl.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.spines.left": False,
                     "axes.edgecolor": LINE, "axes.labelcolor": GREY, "text.color": INK,
                     "xtick.color": GREY, "ytick.color": GREY, "xtick.major.size": 0,
                     "ytick.major.size": 0, "axes.unicode_minus": True})


def page(i, title, subtitle, height=8):
    f = plt.figure(figsize=(13, height), facecolor="white")
    f.text(.055, 1-.48/height, "HENRY HUB    /    C44b                                      "+
           f"{i:02d}     •     24 DEC 2026", fontsize=10, color=TEAL, weight="bold")
    f.text(.055, 1-.94/height, title, fontsize=21, weight="bold", color=NAVY)
    f.text(.055, 1-1.29/height, subtitle, fontsize=11.5, color=GREY)
    return f


def save(f, path, foot):
    f.text(.055, .044, foot, color=GREY, va="bottom", fontsize=9.3, linespacing=1.55)
    f.savefig(path, dpi=155, facecolor="white", metadata={"Software": "C44b"})
    plt.close(f)


def fmt(y):
    return f"{100*y:+.1f}" if np.isfinite(y) else "—"


def matched(root, r):
    chart = page(1, "Does the fall add anything to the premium?",
                 "Median narrowing over 20 sessions from the next close, in ¢/MMBtu. Positive numbers mean the spread narrowed.", 8.5)
    raw = r["tests"].set_index("id")
    periods = r["by_period"].set_index(["id", "sample"])
    rows = []
    for id_, profile in [("T1_90_F4", "M1−4   fall"), ("T1_C44_F4", "M1−4   fall"),
                         ("T1_90_F6", "M1−6   fall"), ("T2_fall", "M1−6   fall"),
                         ("T2_rise", "M1−6   rise")]:
        if "_90_" in id_:
            rows.append((profile, "1990–99", raw.loc[id_]))
        else:
            for k, label in [("through_2018", "2000–18"), ("since_2019", "2019–26")]:
                rows.append((profile, label, periods.loc[(id_, k)]))
    ax = chart.add_axes([.354, .235, .345, .493])
    y = np.arange(len(rows))[::-1]
    ax.set_ylim(-.65, len(rows)-.35)
    ax.axvline(0, color=GREY, lw=1)
    ax.grid(axis="x", color=LINE, lw=.65)
    ax.set_axisbelow(True)
    ax.set_yticks([])
    ax.xaxis.set_major_locator(MaxNLocator(nbins=6))
    ax.set_xlabel("Gross narrowing (¢)", labelpad=10)
    for j in [1.5, 4.5]:
        ax.plot([-.86, 1.75], [j, j], transform=ax.get_yaxis_transform(), color=LINE,
                lw=.8, clip_on=False)
    for x, lab in [(-.86, "Spread"), (-.51, "Period"), (-.2, "Pairs"), (1.055, "Gross"),
                   (1.25, "Cost"), (1.45, "Extra"), (1.63, "Net extra")]:
        ax.text(x, 1.035, lab, transform=ax.transAxes, fontsize=9.3, color=GREY, weight="bold")
    for j, (spec, label, row) in zip(y, rows):
        if np.isfinite(row.control):
            pair = np.array([row.control, row.matched_gross])*100
            ax.plot(pair, [j, j], color="#a7bac3", lw=2.7, zorder=2)
            ax.scatter(pair[0], j, marker="D", s=57, c=GOLD, ec="white", zorder=3)
            ax.scatter(pair[1], j, s=93, c=TEAL, ec="white", zorder=4)
        for pos, lab in [(-.86, spec), (-.51, label), (-.2, f"{int(row.matched_n)}/{int(row.n)}"),
                         (1.055, fmt(row.gross)), (1.25, fmt(row.cost).lstrip("+")),
                         (1.45, fmt(row.difference)), (1.63, fmt(row.after))]:
            ax.text(pos, j, lab, transform=ax.get_yaxis_transform(), va="center", fontsize=10.5,
                    color=(TEAL if row.after > 0 else RUST) if pos > 1.6 else INK,
                    weight="bold" if pos in (-.86, 1.63) else "normal")
    chart.text(.055, .783, "●  Event with a match", color=TEAL, weight="bold")
    chart.text(.26, .783, "◆  Median of five quiet peers", color=GOLD, weight="bold")
    chart.text(.69, .783, "All dates                   Paired differences", color=GREY, fontsize=10)
    save(chart, root/"01_matches.png",
         "Gross and cost include all complete dates. Extra is the median paired difference. Net extra deducts each event’s round trip.\n"
         "Peers share calendar and front delivery months, matched by prior premium in other years. Sources include EIA and named NYMEX contracts.")


def risk_chart(root, r):
    f = page(2, "Losses before the final close",
             "All complete M1−6 falls. Each line starts at the next close. Widening is below zero. Daily closes can miss intraday extremes.", 8.2)
    mat = r["paths"].pivot(index="date", columns="session", values="narrowing_cents")
    a = r["risk"].set_index("date")
    mat = mat.loc[a.index]
    ax = f.add_axes([.086, .252, .51, .51])
    for date, row in mat.iterrows():
        ax.plot(row.index, row, color="#b2c6cc", alpha=.58, lw=.84)
    row = a.mae.idxmax()
    ax.plot(mat.columns, mat.loc[row], color=RUST, lw=2.3, label=f"Worst path   {row:%d %b %Y}")
    ax.plot(mat.columns, mat.median(), color=TEAL, lw=3, label="Median at each close")
    ax.set_xlim(0, 20)
    ax.axhline(0, color=INK, lw=.9)
    ax.set_xticks(np.arange(0, 21, 5))
    ax.grid(axis="y", color=LINE, lw=.65)
    ax.set_xlabel("Sessions after entry", labelpad=8)
    ax.set_ylabel("Gross narrowing (¢/MMBtu)", labelpad=8)
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(-.035, -.19), ncol=2, fontsize=9.5)
    f.text(.649, .746, "Widened at least once by day 19", fontsize=12.5, weight="bold")
    table = r["seasons"].query("sample == 'all'").set_index("season")
    x = [.65, .738, .803, .87, .935]
    for k, name in enumerate(["Season", "n", "20¢", "50¢", "$1"]):
        f.text(x[k], .676, name, color=GREY, ha="left" if not k else "right", fontsize=10, weight="bold")
    for j, key in enumerate(["DJF", "MAM", "JJA", "SON", "all"]):
        z = table.loc[key]
        for k, val in enumerate([key.upper(), int(z.n), *[int(z["touch_"+str(t)]) for t in (20, 50, 100)]]):
            f.text(x[k], .605-j*.066, str(val), ha="left" if not k else "right", fontsize=11.5,
                   weight="bold" if key == "all" else "normal", color=NAVY if k < 2 else RUST)
    s = table.loc["all"]
    f.text(.65, .235, f"Median / mean / worst after cost", color=GREY, fontsize=10)
    f.text(.65, .182, f"{s.median_net:+.1f}   /   {s.mean_net:+.1f}   /   {s.worst_net:+.1f} ¢",
           color=INK, fontsize=13.5, weight="bold")
    save(f, root/"02_path_risk.png",
         "Close-to-close spread P&L, excluding the signal and entry day. Seasons use trigger month. Multiple dates can share the same shock.\n"
         "Gross paths exclude friction. Terminal net figures deduct 3.6¢ plus 3.6¢ per complete switch. Sources include EIA and named NYMEX contracts.")


def dec_chart(root, r, now):
    frame = r["december_paths"]
    mat = frame.pivot(index="date", columns="session", values="narrowing_cents").reindex(columns=range(21))
    dates = pd.DatetimeIndex(now["december"]["trigger_dates"])
    mat = mat.reindex(dates).sort_index()
    f = page(3, "Every December trigger, close by close",
             "Gross narrowing in ¢/MMBtu from the next close. Each row follows one trigger. Blank cells have no verified path.",
             max(7.8, 5.4+.34*len(mat)))
    ax = f.add_axes([.16, .29, .697, .46])
    palette = LinearSegmentedColormap.from_list("signed", [RUST, "#fae4d9", "#f9faf9", "#cae7dd", TEAL])
    palette.set_bad("#e4e9ec")
    span = max(1, float(np.nanmax(np.abs(mat.values))))
    im = ax.imshow(mat.values, cmap=palette, norm=TwoSlopeNorm(0, -span, span), aspect="auto")
    ax.set_yticks(range(len(mat)), [d.strftime("%d %b %Y") for d in mat.index])
    ax.set_xticks(range(21))
    ax.set_xticks(np.arange(-.5, 21, 1), minor=True)
    ax.set_yticks(np.arange(-.5, len(mat), 1), minor=True)
    ax.tick_params(axis="both", which="minor", length=0)
    ax.tick_params(axis="both", which="major", labelsize=10, pad=7)
    ax.grid(which="minor", color="white", linewidth=1.15)
    ax.set_xlabel("Sessions after entry", labelpad=9)
    ax.text(1.055, 1.04, "Cost", transform=ax.transAxes, fontsize=10, weight="bold")
    ax.text(1.126, 1.04, "Net", transform=ax.transAxes, fontsize=10, weight="bold")
    for i, date in enumerate(mat.index):
        a = frame.loc[(frame.date == date) & frame.narrowing_cents.notna()]
        if not len(a):
            continue
        latest = a.iloc[-1]
        for j, v in enumerate(mat.loc[date].to_numpy()):
            if np.isfinite(v) and (j in (0, 5, 10, 15, 20) or j == latest.session):
                ax.text(j, i, f"{v:z.0f}", va="center", ha="center", fontsize=8.5,
                        color="white" if abs(v) > span*.78 else INK)
        for x, y in [(1.055, f"{latest.cost_cents:.1f}"), (1.126, f"{latest.net_cents:+.1f}")]:
            ax.text(x, i, y, transform=ax.get_yaxis_transform(), ha="left", va="center", fontsize=9.5)
        if date == now["trigger"]["as_of"]:
            ax.get_yticklabels()[i].set_weight("bold")
            ax.axhline(i-.5, color=NAVY, lw=1.5)
    color = f.colorbar(im, cax=f.add_axes([.3, .151, .406, .019]), orientation="horizontal")
    color.ax.tick_params(labelsize=9)
    f.text(.16, .797, "Widening", color=RUST, weight="bold")
    f.text(.275, .797, "Narrowing", color=TEAL, weight="bold")
    f.text(.49, .797, f"Latest after {now['sessions_after_entry']} closes   {now['gross_narrowing_cents']:+.1f}¢ gross",
           color=NAVY, weight="bold")
    save(f, root/"03_december.png",
         "Labels in the grid round to whole cents. Cost and net refer to the last visible mark, including for incomplete paths.\n"
         "A switch removes the change of contracts and adds a round trip. All dates and exact moves are in december_paths.csv.")


def render(root, reports, current):
    matched(root, reports)
    risk_chart(root, reports)
    dec_chart(root, reports, current)
