"""Adjacent windows for review. All inputs are PR tables, including direct counts."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = ("all", "since_2000")
CLOCKS = (1, 5, 10, 20, 45)
SIDES = ("low", "high")
SOURCES = ("[Same public panel](data_sources.csv) starting in 1975 where available, through 24 December 2026. "
           "Yahoo and Dukascopy closes, LBMA, EIA, Treasury, Fed, ECB and other official fixings. "
           "Separate series start later. The second sample includes entries from 2000. "
           "† marks counts with some estimated exit ranges.")


def fmt(v, form=".1%"):
    return "—" if pd.isna(v) else format(v, form).replace("-", "−")


def join(out, fields):
    out.append("| "+" | ".join(map(str, fields))+" |")


def header(out, fields):
    join(out, fields)
    join(out, ["---"]+["---:" for _ in fields[1:]])


def write(name, lines):
    (ROOT/name).write_text("\n".join(lines).strip()+"\n")


def n_proxy(n, proxy):
    return f"{int(n):,}" + ("†" if proxy else "")


def odds():
    lines = ["# One stay, one observation | Both margins", "", SOURCES, "",
             "A bounce is up from a low or down from a high. Continuation is the other direction. Flats keep their weight. Each row starts on the first close inside at or beyond day k. A stay that ended earlier never enters. Pooled sizes are signed toward the bounce, in units of that market’s entry volatility over the horizon.", "",
             "**Read across.** Each triplet gives the bounce share on the entry, normal days and matched days. Matched days are off both edges of the range, in the same market, move tercile and distance-to-average tercile. The “Days” column counts every qualifying close from k onward. The mean includes continuations and flats. More detail, including control coverage, comparable-only samples and sizes in native units, is in the [half-ATR tables](bounce.csv.gz) and [one-ATR tables](one_atr/bounce.csv.gz).", ""]
    for margin, folder in [("0.5", ROOT), ("1", ROOT/"one_atr")]:
        df = pd.read_csv(folder/"bounce.csv.gz")
        t = df[df.population == "All"].set_index(["side", "k", "h", "period", "sample"]).sort_index()
        for side in SIDES:
            lines += [f"## {margin} ATR · {side}s", ""]
            header(lines, ["k","Ahead","1975 n","Stay / normal / match","Days","Mean σ","2000 n","Stay / normal / match","Days","Mean σ"])
            for k in CLOCKS:
                for h in (2, 5, 10, 20, 60):
                    fields = [k, h]
                    for era in WINDOWS:
                        def row(name):
                            return t.loc[side, k, h, era, name]
                        e = row("stays")
                        rates = [row(x).bounce for x in ("stays", "base", "match")]
                        fields += [n_proxy(e.n, e.proxy_n), " / ".join(map(fmt, rates)),
                                   fmt(row("all_in_zone_days").bounce), fmt(e.mean_s, "+.3f")]
                    join(lines, fields)
            lines += ["", "### Size conditional on direction", "",
                      "Pair values are median / mean in σ. Tail is the mean of the worst tenth. The year identifies the sample in the first table, which gives its counts. New records and exits are measured at five and ten sessions here. New record and end use the original close series. An end is dated at the final inside close and becomes observable on confirmation. The three barrier columns describe the first touch of equal, opposite one-σ ten-session distances by the stated horizon.", ""]
            header(lines, ["k","Ahead","Since","Bounce","Continuation","Bounce size","Continuation size","Tail","New record","End","Confirmed","Bounce first","Other first","Neither"])
            for k in CLOCKS:
                for h in (2, 5, 10, 20, 60):
                    for era in WINDOWS:
                        e = t.loc[side,k,h,era,"stays"]
                        values = [fmt(e.bounce), fmt(e.continuation)]
                        for direction in ("bounce","continue"):
                            values.append(" / ".join(fmt(e[direction+"_"+label+"_s"], "+.2f") for label in ("median","mean")))
                        values.append(fmt(e.worst_tenth_mean_s, "+.2f"))
                        values.extend(fmt(e[k]) for k in ("new","end","confirmed","bounce_first","continue_first","neither"))
                        join(lines, [k, h, int(e.start_year), *values])
            lines.append("")
    write("horizons.md", lines)


def evidence():
    lines = ["# What was present on the first eligible day from age 21?", "", SOURCES, "",
             "Each row compares qualifying stays with other stays where the same signal was observable. Presence counts include right-censored moves. **Up from a low or down from a high** ten sessions later is the bounce. The change in percentage points subtracts each market’s usual bounce rate first. A blank means there was no valid comparison. These are descriptive rows. Only the two seasonal contrasts per horizon in [primary.csv](primary.csv) enter the tests.", "",
             "The first table uses the same price age on each side of the comparison. The [full scan](tests.csv) also has separate indicator ages, first triggers, later first hits, all two-family combinations, other ages, horizons and eras. [Stress checks](scan_stress.csv.gz) omit classes, crosses and the best two years for every such day-21 evidence split, plus the other price buckets for RSI and MACD.", ""]
    names = {"RSI":"RSI", "MACD":"MACD", "both":"Both", "RSI_only":"Only RSI", "MACD_only":"Only MACD",
             "season_for":"Season supports", "season_against":"Season opposes", "season10_for":"10-session season supports",
             "season10_against":"10-session season opposes", "season20_for":"20-session season supports",
             "season20_against":"20-session season opposes", "analog_for":"Five paths support",
             "analog_against":"Five paths oppose", "mom_improving":"20-day move improves", "gap_for":"20 vs 100 supports",
             "crowd_for":"Positioning could unwind", "crowd_against":"Opposite positioning tail",
             "vol_high":"High realised volatility", "vol_low":"Low realised volatility", "narrowing":"Range narrows",
             "alone":"Alone", "company":"At least one peer"}
    for margin, folder in [("0.5",ROOT), ("1",ROOT/"one_atr")]:
        t = pd.read_csv(folder/"tests.csv", low_memory=False)
        sub = t[(t.age == "21+") & (t.h == 10) & t.section.isin(["D_price","E"])]
        lookup = sub.set_index(["side","period","signal","arm"]).sort_index()
        for side in SIDES:
            lines.extend([f"## {margin} ATR · {side}s", ""])
            header(lines, ["At entry", "1975 present / known", "n", "With / without", "Δ pp",
                           "2000 present / known", "n", "With / without", "Δ pp"])
            for key, label in names.items():
                row = [label]
                for era in WINDOWS:
                    p = lookup.loc[side,era,key,"with"]
                    q = lookup.loc[side,era,key,"without"]
                    row.extend([f"{p.cases:,} / {int(p.observed_cases):,}", n_proxy(p.n,p.proxy_n),
                                f"{fmt(p.bounce)} / {fmt(q.bounce)}", fmt(p.base_excess_vs_without*100, "+.1f")])
                join(lines, row)
            lines.append("")
    lines += ["## Timing and scope", "",
              "- CFTC reports start in 2000 on [mapped contracts](cftc_sources.csv). A three-year history is required. Before coverage begins, the position flag is unknown. The whole and recent columns therefore coincide for that input.",
              "- Separate 10- and 20-session seasons can differ. The primary comparison requires coverage at both horizons and support from at least one without opposition from the other. Five paths means unanimity at 60 sessions. Only two different evidence families can enter a pair.",
              "- The price age is the first eligible observation from 21, including any break before that close. Magnitude, volatility, analogue and positioning observations have separate clocks. [Source and release notes](evidence_sources.md) explain the coverage differences. Matched excess, effective months and 2–9 case cells are in the [guide](README.md)."]
    write("evidence_scan.md", lines)


if __name__ == "__main__":
    odds()
    evidence()
