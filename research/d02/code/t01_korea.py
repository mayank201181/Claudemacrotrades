"""USDKRW +1.5% / KOSPI −2% on the same Seoul trading day, 2008–15 Dec 2026."""
from io import BytesIO
import json

import numpy as np
import pandas as pd

from common import BLUE, END, NAVY, TEAL, fetch, plt, save

# Public, dated research datasets. Only the numeric series enter the calculation.
RAW = "https://raw.githubusercontent.com/"
ETF = RAW + "ETFMD/d-capitalism/b5b09fed262f6b356a1e6be73d07dbfb5877f1cb/data/"
DIVE = (RAW + "thekimk/DIVE-Research/6e065afbb7055c14e9462cb1816df462795089c4/"
        "Brand/EUNJI_JO/KAU_Prediction/data/raw/")
WGBI = (RAW + "fullsack73/wgbi-external-debt-illusion/d91eb3e8318d4cf74fb6c6ff087852ae1d53a34e/"
        "data/raw/ecos_usdkrw_daily.csv")
DAILY = RAW + "Raphathewhitecat/Market-Dashboard-White-Cat-/"
# Next morning's Korean market summaries for the two sessions after the ETFMD FX file.
REPORTS = {
    "2026-12-14": "5073578c2b8b78dfa1ffdff83098e9f6b81c556d",
    "2026-12-15": "38c43296e596528c8b84c6dee751b034c380e03e",
}


def history():
    # ETFMD's ETF comparison file holds the Korean daytime close (ECOS 731Y003,
    # item 0000003). Its separate usdkrw.json is a different reference rate.
    fx = json.loads(fetch(ETF + "etfbt/r/F_USDKRW.json"))
    eq = json.loads(fetch(ETF + "crash/kospi.json"))
    usd = pd.Series(fx["c"], index=pd.to_datetime(np.cumsum([fx["d0"], *fx["dd"]]), unit="D"))
    kospi = pd.Series(eq["v"], index=pd.Timestamp(eq["s"]) + pd.to_timedelta(np.cumsum(eq["d"]), unit="D"))
    if fx["k"] != "F:USDKRW" or usd.index[-1] != pd.Timestamp("2026-12-11") or kospi.index[-1] != END:
        raise ValueError("Unexpected Korean close coverage")

    for day, commit in REPORTS.items():
        report = json.loads(fetch(f"{DAILY}{commit}/data/latest.json"))
        (row,) = [r for group in report["groups"] for r in group["r"] if r[0] == "원/달러"]
        level, move = float(row[1].replace(",", "")), int(row[2]) * float(row[3])
        # Align each report to the completed KOSPI session and check the won change.
        k = next(item for item in report["charts"] if item["n"] == "KOSPI")
        if (pd.Timestamp(report["asOf"]) != pd.Timestamp(day) + pd.Timedelta(days=1)
                or not np.isclose(k["s"][-1], kospi.loc[day])
                or not np.isclose(level - usd.iloc[-1], move)):
            raise ValueError(f"Inconsistent dated Korean market summary for {day}")
        usd.loc[day] = level

    # Use the KOSPI trading calendar, ignoring FX-only sessions. Never carry a level.
    prices = pd.DataFrame({"USDKRW": usd.reindex(kospi.index), "KOSPI": kospi}).loc["2007-10":END]
    if (not prices.index.is_unique or not prices.index.is_monotonic_increasing
            or not prices.gt(0).all().all()):
        raise ValueError("Incomplete or invalid Seoul closes")
    # Confirm the exact clock and price series against separately published research
    # files for overlapping dates. These are checks of the same underlying data.
    for name, file, key in [("USDKRW", "ecos_usd", "USD"), ("KOSPI", "krx_indices", "KOSPI")]:
        ref = pd.read_csv(BytesIO(fetch(DIVE + file + ".csv")), parse_dates=["date"], index_col="date")
        if len(ref) < 2700 or not ref[key].eq(prices[name].reindex(ref.index)).all():
            raise ValueError(f"Disagreement with DIVE Research on {name}")
    w = pd.read_csv(BytesIO(fetch(WGBI)), parse_dates=["date"], index_col="date").usdkrw
    if not w.loc[prices.index[0]:].equals(usd.loc[prices.index[0]:w.index[-1]]):
        raise ValueError("Earlier USDKRW closes differ from the WGBI archive")
    return prices


def scan(prices):
    moves = prices.pct_change(fill_method=None) * 100
    trigger = (moves.USDKRW >= 1.5) & (moves.KOSPI <= -2)
    falling = moves.KOSPI.lt(0)
    prior = falling.groupby((~falling).cumsum()).cumsum().shift(1)
    # Full forward windows only. The current hit stays visible in the state print.
    events = np.flatnonzero(trigger & (prices.index >= "2008-01-01"))
    rows, paths = [], []
    for pos in events:
        dt, window = prices.index[pos], prices.iloc[pos + 1:pos + 21]
        if len(window) < 20:
            print("Incomplete", dt.date(), prices.iloc[pos].to_dict(),
                  moves.iloc[pos].round(3).to_dict(), "prior down", int(prior.iloc[pos]),
                  "first in 20", not trigger.iloc[pos - 20:pos].any())
            continue
        ret = (window / prices.iloc[pos] - 1) * 100
        fx = window.USDKRW <= prices.USDKRW.iloc[pos - 1]
        eq = window.KOSPI >= prices.KOSPI.iloc[pos - 1]
        joint = fx & eq  # Require both to have reversed at the same close.
        paths.append(joint.to_numpy())
        rows.append({
            "date": dt, "prior": int(prior.iloc[pos]),
            "first20": not trigger.iloc[pos - 20:pos].any(),
            **{f"{asset}_{h}": ret[asset].iloc[h - 1] for asset in ret for h in (5, 10, 20)},
            "FX by 20": fx.any(), "KOSPI by 20": eq.any(),
            "joint by 20": joint.any(), "joint on 20": joint.iloc[-1],
        })
    return pd.DataFrame(rows).set_index("date"), np.array(paths)


def chart(events, paths):
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True, layout="constrained")
    fig.suptitle("Both legs back to pre-spike levels  ·  Seoul closes, 2008–15 Dec 2026",
                 color=NAVY, fontsize=14, weight="bold")
    for ax, (label, sample) in zip(axes, [("All prior spikes", paths),
                                          ("Zero preceding KOSPI declines", paths[events.prior == 0])]):
        ax.set_title(f"{label}  ·  n={len(sample)}", fontsize=11)
        for mask, name, color in [(np.maximum.accumulate(sample, axis=1), "At least once by then", TEAL),
                                  (sample, "On that close", BLUE)]:
            y = mask.mean(axis=0) * 100
            ax.plot(range(1, 21), y, color=color, label=name, lw=2.2)
            ax.scatter(20, y[-1], color=color, s=28, zorder=3)
            ax.annotate(f"{y[-1]:.0f}%", (20, y[-1]), xytext=(5, 0), textcoords="offset points",
                        color=color, weight="bold", va="center", fontsize=10)
        ax.set(xlim=(1, 23), ylim=(0, 72), xticks=[1, 5, 10, 15, 20], yticks=[0, 20, 40, 60],
               xlabel="Sessions after spike")
    axes[0].set_ylabel("Share of spike days (%)")
    axes[0].legend(loc="upper left", fontsize=9, handlelength=1.6, borderaxespad=0)
    save(fig, "01_korea.png")


def main():
    prices = history()
    events, paths = scan(prices)
    print("Seoul sessions since 2008", len(prices.loc["2008":]))
    print(prices.tail(3).to_string())
    print("Last USDKRW move in won", prices.USDKRW.diff().iloc[-1])
    print(events.round(3).to_string())
    for label, sample in [("all", events), ("0", events[events.prior == 0]),
                          ("1–4", events[events.prior.between(1, 4)]), ("5+", events[events.prior >= 5]),
                          ("First in 20", events[events.first20]),
                          ("First in 20, zero prior", events[events.first20 & events.prior.eq(0)])]:
        print(label, "n", len(sample), "in 2008–09", len(sample.loc[:"2009"]),
              "no prior hit in 20", sample.first20.sum(), "USDKRW lower at 5", (sample.USDKRW_5 < 0).sum())
        fx = sample.USDKRW_5
        print("1w USDKRW mean / median decline / median rise (%)",
              fx.mean(), fx[fx < 0].median(), fx[fx > 0].median())
        print(sample.filter(regex=r"_\d+$").median().round(3).to_dict())
        print(sample.filter(regex=r" 20$").sum().to_dict())
    chart(events, paths)


if __name__ == "__main__":
    main()
