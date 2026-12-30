"""D09.08. Six Sunday ballots. The state precedes admission to the 120-day window."""
import re

import numpy as np
import pandas as pd

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, publish, record, states, table
from news import headlines, wires
from sources import CACHE, CODE, END, fetch, verify

SPREAD = "OAT−Bund 10y"
FX = "EURCHF"
ASSETS = [SPREAD, "EURUSD", FX, "CAC/DAX"]
KEYS = ["120d", "60d"]
D = pd.Timedelta(days=1)
RULE = ("Each pair runs from the last common close on or before D−120 / D−60 calendar days "
        "to the last common close before the Sunday vote (D0). "
        "The base includes every Sunday from 1 Jan 2012 through 22 Dec 2026. Windows overlap.")
WINDOW = (RULE + " Prior state through the close before D−120. The event column dates entry "
          "to the window. FR and IT both use the French spread. ")


def calendar():
    """First ballot in each named case. Ignore runoffs and subsequent legislatives."""
    presidents = (CACHE / "t08_elections.yaml").read_text()
    fr = [(re.search(rf"^{y}:\s+first_round: (\S+)", presidents, re.M)[1],
           "FR", "Presidential R1", "t08_elections.yaml", str(y)) for y in (2012, 2017, 2022)]
    district = (CACHE / "t08_bdv.yaml").read_text().split("24_L_T1.csv:", 1)[1]
    leg = re.search(r"date_scrutin: '(\d{4}-\d{2}-\d{2})'", district)[1]
    fr.append((leg, "FR", "Legislative R1", "t08_bdv.yaml", "24_L_T1.csv"))
    elections = pd.read_csv(CACHE / "t08_parlgov.csv")
    italy = elections.loc[elections.country_name.eq("Italy") &
                          elections.election_type.eq("parliament") &
                          elections.election_date.str[:4].isin(["2018", "2022"])]
    it = [(v, "IT", "Parliament", "t08_parlgov.csv", "Italy parliament")
          for v in sorted(italy.election_date.unique())]
    votes = pd.DataFrame(fr + it, columns=["vote", "country", "ballot", "calendar_file", "source_key"])
    votes.vote = pd.to_datetime(votes.vote)
    assert len(votes) == 6 and votes.vote.dt.dayofweek.eq(6).all()
    # These two dates were announced after window admission. Verify the public date evidence.
    for day, prefix in [("2024-06-09", "bb908b9179e9"), ("2022-07-21", "e686acb099b1")]:
        rows = headlines("(?i)macron|italy", day, day)
        row = rows.loc[rows.article_id.str.startswith(prefix)]
        assert len(row) == 1 and "attributed" in row.headline_semantics.item()
        which = votes.vote.dt.year.eq(int(day[:4])) & votes.vote.gt(day)
        assert which.sum() == 1
        votes.loc[which, ["snap_call", "call_wire_id"]] = [day, row.article_id.item()]
    # Scan dated headline metadata as raw bytes. Never unpickle an external payload.
    archive = (CACHE / "t08_20120405.pkl").read_bytes()
    assert re.search(rb"USL2E8F55N520120405.{1,200}SNB's 1.20 franc floor", archive, re.S)
    return votes.set_index("vote")


def markets():
    """Keep the official-yield proxy throughout. Do not splice traded benchmark quotes."""
    raw = pd.read_csv(CACHE / "t08_mi_spread_oat_bund.csv", parse_dates=["date"], index_col="date")
    bp = (100 * (raw.taux_france_10ans_pct - raw.taux_allemagne_10ans_pct)).round(1)
    np.testing.assert_allclose(bp, raw.spread_pb)
    assert bp.loc["2022-06-27":"2022-06-29"].tolist() == [52., 24., 55.]
    eu = price("EURUSD")
    series = {SPREAD: bp, "EURUSD": eu, FX: (eu * price("USDCHF")).dropna(),
              "CAC/DAX": (price("CAC") / price("DAX")).dropna()}
    assert all(x.index[-1] == END for x in series.values())
    return series


def onset(flag, dates):
    """First of three consecutive common marks. Identifiable only on the third mark."""
    starts = np.flatnonzero(flag[2:] & flag[1:-1] & flag[:-2])
    return dates[starts[0]] if len(starts) else pd.NaT


def windows(px):
    rows = []
    dates = px.index
    for vote in pd.date_range("2012-01-01", END, freq="W-SUN"):
        cutoffs = vote - pd.to_timedelta([120, 60, 1], unit="D")
        first, mid, last = dates.get_indexer(cutoffs, method="pad")
        assert 0 <= first < mid < last and (cutoffs - dates[[first, mid, last]]).max() <= 6*D
        path = px.iloc[first:last+1]
        dates_in_window = path.index
        d_spread = (path[SPREAD].to_numpy() - path[SPREAD].iloc[0]).round(1)
        d_fx = path[FX].to_numpy() / path[FX].iloc[0] - 1
        s = onset(d_spread >= 5, dates_in_window)
        c = onset(d_fx <= -.01, dates_in_window)
        row = dict(vote=vote, event=cutoffs[0], entry=dates[first], middle=dates[mid], end=dates[last],
                   marks=len(path), spread_onset=s, chf_onset=c, lag_days=(c-s).days)
        for asset in ASSETS:
            x = path[asset].to_numpy()
            for label, mark in zip(KEYS, (0, mid-first)):
                change = x[-1] - x[mark] if asset == SPREAD else 100 * (x[-1] / x[mark] - 1)
                row[asset + label] = round(change, 9)
        rows.append(row)
    return pd.DataFrame(rows).set_index("vote")


def condition(series, votes, base):
    for asset, x in series.items():
        spread = asset == SPREAD
        z = states(asset, px=x, kind="spread" if spread else "price", local=spread or asset == "CAC/DAX")
        state = z.loc[votes.entry].set_axis(votes.index)
        assert (z.index[z.index.searchsorted(votes.event)-1] == votes.entry).all()
        own = {asset + h: h for h in KEYS}
        dates = votes.drop(columns=[a + h for a in ASSETS if a != asset for h in KEYS])
        df = state.join(dates.rename(columns=own))
        df["context"] = df.country + " " + df.index.strftime("%Y-%m-%d")
        units = "Spread changes in bp." if spread else "Simple returns in %."
        near = record("08", asset, df.reset_index(), z.iloc[-1], KEYS, WINDOW + units,
                      base=base.rename(columns=own))
        assert len(near) == 5
        if spread:
            prior = df.w
    return prior


def draw(px, votes):
    fig, blank = chart("The French spread widened early in 2017 and late in 2024",
                       "10y OAT−Bund change in bp from the last common mark by D−120 to the final pre-vote close. Six Sunday votes.", 5.9)
    blank.remove()
    fig.subplots_adjust(left=.066, right=.978, top=.80, bottom=.20, wspace=.11, hspace=.52)
    panels = fig.subplots(2, 3, sharex=True, sharey=True)
    for ax, (vote, r) in zip(panels.flat, votes.iterrows()):
        level = px.loc[r.entry:r.end, SPREAD]
        change = level - level.iloc[0]
        # The start label denotes the as-of cutoff, even when its quote is Friday's.
        day = np.maximum((change.index - vote).days, -120)
        ax.axvspan(-60, 0, color="#eaf1f5")
        ax.axhline(0, color=GREY, lw=.8)
        ax.grid(axis="y")
        ax.plot(day, change, color=NAVY, lw=1.35)
        for stamp, marker, color in [(r.spread_onset, "o", TEAL), (r.chf_onset, "D", BRICK)]:
            if pd.notna(stamp):
                ax.scatter((stamp-vote).days, change.loc[stamp], color=color, s=48, marker=marker,
                           edgecolor="white", linewidth=.75, zorder=3)
        ax.set_title(f"{r.country}  {vote:%d %b %Y}", fontsize=10)
        ax.set(xlim=(-120, 0), xticks=[-120, -90, -60, -30, 0], ylim=(-42, 43),
               yticks=[-40, -20, 0, 20, 40])
        ax.tick_params(labelbottom=True, labelsize=8)
    fig.text(.061, .103, "●  Spread ≥ +5 bp", color=TEAL, weight="bold")
    fig.text(.267, .103, "◆  EURCHF ≤ −1%", color=BRICK, weight="bold")
    fig.text(.49, .103, "Days to vote  ·  final 60 shaded  ·  D0 is Sunday", color=GREY)
    finish(fig, "08", "First of three consecutive common marks versus entry. No symbol if absent. "
           "Vigie Dette France, Banque de France and Bundesbank. The 28 Jun 2022 print is retained.")


def describe(votes, base, prior):
    def pair(row, asset):
        return " / ".join(fmt(row[asset+h], 1 if asset == SPREAD else 2) for h in KEYS)

    def timing(row, key):
        date = row[key]
        return str((date-row.name).days).replace("-", "−") if pd.notna(date) else "—"

    rows = [[f"{r.country} {v:%Y-%m-%d}", *(pair(r, a) for a in ASSETS),
             timing(r, "spread_onset"), timing(r, "chf_onset")] for v, r in votes.iterrows()]
    french = votes.loc[votes.country.eq("FR")]
    fm = french.median(numeric_only=True)
    bm = base.median(numeric_only=True)
    for label, med in [(f"France median (n={len(french)})", fm), (f"All Sundays (n={len(base)})", bm)]:
        rows.append([label, *(pair(med, a) for a in ASSETS), "—", "—"])
    grid = table(["Vote", "10y bp", "EURUSD %", "EURCHF %", "CAC/DAX %", "10y day", "CHF day"], rows)
    case = votes.lag_days.dropna()
    comp = base.lag_days.dropna()
    assert case.tolist() == [14, 27, 12]
    assert french[SPREAD+'60d'].tolist() == [35.8, -18.4, 9., 29.]
    split = []
    for label, mask in [("wider", prior > 0), ("narrower", prior < 0), ("flat", prior == 0)]:
        val = votes.loc[mask, SPREAD+"120d"]
        split.append(f"{label} {fmt(val.median(),1)} (n={len(val)})")
    headline = (f"Median 10y OAT−Bund change was {pair(fm, SPREAD)} bp from D−120 / D−60 "
                "to the last pre-vote close across four French first ballots.")
    benchmark = f"{pair(bm, SPREAD)} bp median, n={len(base)}. " + RULE
    caveat = ("The 2024 snap call came on 9 June, inside the window. "
              "Daily constant-maturity yields can differ from traded benchmarks.")
    body = f"""
**The French spread narrowed 18.4 bp in the last 60 days of 2017’s campaign and widened 29.0 bp over the same window in 2024.** France’s 9 June 2024 snap call came just two days before the widening threshold. Both Italian comparisons ended flat or tighter.

{RULE} The sample takes one first ballot per case. France’s first three votes are presidential and 2024 is legislative. Both Italian parliamentary rows also measure the French spread.

{grid}

**Timing.** The day columns mark the first of three consecutive common closes with the spread ≥5 bp wider or EURCHF ≥1% lower than at D−120. A dash means no run. EURCHF lagged by 14, 27 and 12 days in France 2012, France 2022 and Italy 2022. Where both crossed, EURCHF lagged in {int((case>0).sum())}/{len(case)} votes versus {int((comp>0).sum())}/{len(comp)} comparable Sundays. Timing depends on the thresholds. The SNB floor constrained EURCHF in 2012 (Reuters, 5 April, USL2E8F55N520120405). Both Italian 2022 moves preceded the 21 July snap call.

**Prior state.** The setup uses only data before D−120. Across six votes, median D−120 to pre-vote 10y changes by prior five-session move were {', '.join(split)} bp versus {fmt(bm[SPREAD+'120d'],1)} bp on all Sundays (n={len(base)}).

[Ballots and marks](code/t08_votes.csv) · [Calendar and yield receipts](code/t08_sources.csv) · [Market inputs](code/market_sources.csv). Vigie Dette France reproduces Banque de France TEC10 less Bundesbank 10y. The 24 bp print on 28 June 2022 sits between 52 and 55 bp and is retained. EURCHF uses EURUSD × USDCHF at a later daily close. CAC price divided by DAX performance includes a dividend mismatch. Only EURUSD has a direct leveraged-funds series here.
"""
    publish("08", "French spreads into elections", body, headline, len(french), caveat, ASSETS,
            wanted=["A synchronized daily on-the-run OAT and Bund 10y close through 22 December 2026. "
                    "Topic 8 uses the constant-maturity spread throughout."],
            base_rate=benchmark, why_rejected="EURCHF gave no early warning by these thresholds. "
            f"It lagged the spread in {int((case>0).sum())}/{len(case)} paired crossings versus "
            f"{int((comp>0).sum())}/{len(comp)} comparable Sundays. The other three votes had no joint crossing.")


def main():
    verify()
    for r in pd.read_csv(CODE / "t08_sources.csv").itertuples():
        if r.file == "wires.zip":
            wires()
        else:
            fetch((r.file, r.url, r.sha256))
    series = markets()
    px = pd.concat(series, axis=1).dropna()
    base = windows(px)
    votes = calendar().join(base, validate="one_to_one")
    assert votes.entry.notna().all() and votes.end.lt(votes.index).all()
    marks = votes.rename(columns={a+h: f"{a}_{h}" for a in ASSETS for h in KEYS})
    for key in ("entry", "middle", "end"):
        marks[key+"_bp"] = px.loc[votes[key], SPREAD].to_numpy()
    marks.to_csv(CODE / "t08_votes.csv", float_format="%.9g", date_format="%Y-%m-%d")
    prior = condition(series, votes, base)
    draw(px, votes)
    describe(votes, base, prior)


if __name__ == "__main__":
    main()
