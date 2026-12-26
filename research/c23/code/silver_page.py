"""Make the silver case list readable without opening the large JSON archive."""
from pathlib import Path
import json

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def pct(v):
    if v is None or pd.isna(v):
        return "—"
    return "0.00" if abs(v) < .005 else f"{v:+.2f}".replace("-", "−")


def cell(x):
    return " / ".join(pct(x[k]) for k in ["median", "mean", "worst"])


def moves(out, panel):
    o, n = panel["groups"], panel["since_2000"]["groups"]

    old, old_recent = o["adjusted_check"], n["adjusted_check"]

    def columns(x):
        a, b = x["ended_before"], x["reached"]
        return [a["from_last_inside_ex_post"], a["from_third_outside"], b["from_age"]]
    out += [
        "| Entry close | Sessions later | 1975 LBMA → Yahoo, n | Median / mean / worst % | Since 2000, n | Median / mean / worst % | Adjusted check 1975 | Adjusted check 2000 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|"]
    names = ["Shorter · last inside, hindsight", "Shorter · confirmation", "Reached · first eligible"]
    for name, left, right, a0, b0 in zip(names, columns(o), columns(n), columns(old), columns(old_recent)):
        for h in ["2", "5", "10"]:
            a, b = left[h], right[h]
            out.append(f'| {name} | {h} | {a["n"]} | {cell(a)} | {b["n"]} | {cell(b)} | {cell(a0[h])} | {cell(b0[h])} |')
    a, b = (x["reached"]["further_to_extreme"] for x in (o, n))
    out += [f'| Reached · further to low | Rest of stay | {a["n"]} | {cell(a)} | {b["n"]} | {cell(b)} | {cell(old["reached"]["further_to_extreme"])} | {cell(old_recent["reached"]["further_to_extreme"])} |', ""]
    out += ["Only earlier stays reaching 41 enter the next table. Direction uses the raw front. The last two columns above give median / mean / worst for the old adjustment. A new low refers to a break of the running low on the original series.",
            "", "| LBMA → Yahoo | Sessions | n | Up / down / flat | Mean up / down % | Worst tenth mean % | New low | Last inside | Confirmed |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for label, block in zip(("1975", "2000"), (o, n)):
        for h in ["2", "5", "10"]:
            case = block["conditional_on_reaching"][h]
            up, down = case["bounce"], case["continuation"]
            count = case["n"]
            counts = f'{up["n"]} / {down["n"]} / {count-up["n"]-down["n"]}'
            flags = " | ".join(str(case[l]["count"]) if l in case else "—" for l in ["new_record", "ended", "confirmed"])
            out.append(f'| {label} | {h} | {count} | {counts} | {pct(up["mean"])} / {pct(down["mean"])} | {pct(case["worst_tenth_mean"])} | {flags} |')
    out += ["", "Worst tenth uses whole cases rounded up. The exit and new-low counts at five and ten sessions can overlap.", ""]


def regimes(out, panel):
    labels = {"last_inside": "Shorter · last inside", "confirmation": "Shorter · confirmation", "reached": "Reached · day 41+"}
    out += ["| 1975 LBMA → Yahoo | All | VIX below | Our dollar basket above | Curve flat | Missing VIX / dollar / curve | All three, anchor dates |",
            "|---|---:|---:|---:|---:|---:|---|"]
    for k, views in panel["regime_views"]["views"].items():
        cols = []
        for tag in ["unfiltered", "vix", "dollar", "curve_level"]:
            x = views[tag]
            cols.append(str(x["n"]) + (" thin" if x["fewer_than_ten"] else ""))
        omit = " / ".join(str(views["missing"][f]) for f in ["vix", "dollar", "curve_level"])
        joint = ", ".join(d for _, _, d in views["all_three"]["cases"]) or "None"
        out.append("| "+ " | ".join([labels[k]]+cols+[omit, joint+" (thin)"])+" |")
    out.append("")


def case_list(out, panel, lookup):
    out += ["| Feed | Start | Reached | Age | Last inside | Confirmed | 2d % | 5d % | 10d % | 20d % | Further % | Adjusted check, 2 / 5 / 10 / 20 % | Volatility | Basket / DXY | 2s10s / change |",
            "|---|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|---|---|"]
    for r in panel["past"]:
        u = r["regime"]
        rec = lookup.loc[panel["margin"], r["start"]]
        assert r["entry"] == rec.date and r["end"] == rec.end
        src = "VXO" if (u["vix_source"] or "").startswith("VXO") else "VIX"
        vol = f'{src} {u["vix"]}' if u["vix_source"] else "No VIX reading"
        fx = u["dollar"]+" / "+u["dxy"]
        if u["dollar"] != u["dxy"]:
            fx = "**"+fx+"**"
        curve = u["curve_level"]+" / "+u["curve_slope"]
        origin = r["source"]+("†" if r["proxy_used"] else "")
        out.append("| "+" | ".join([origin, r["start"], r["entry"], str(r["entry_age"]), r["end"], r["confirmed_on"],
                        *(pct(r["moves"][h]) for h in ["2","5","10","20"]), pct(rec.further),
                        " / ".join(pct(r["moves_adjusted_check"][h]) for h in ["2","5","10","20"]), vol, fx, curve])+" |")
    out.append("")


def page():
    data = json.loads((ROOT/"today.json").read_text())
    row = next(a for a in data["markets"] if a["market"] == "SILVER_FUT")
    assert row["age"] == row["one_margin"]["age"] == 41
    assert data["as_of"] == "2026-12-24"
    fields = ["scope", "market", "signal", "anchor", "margin", "start", "end", "date", "further"]
    raw = pd.read_csv(ROOT/"regime_cases.csv.gz", usecols=fields, dtype={"signal": str})
    lookup = raw[(raw.market == "SILVER_FUT") & (raw.anchor == "reached") &
                 (raw.scope == "market") & (raw.signal == "252")].set_index(["margin", "start"])
    ten = row["groups"]["reached"]["from_age"]["10"]
    recent = row["since_2000"]["groups"]["reached"]["from_age"]["10"]
    vol = row["volatility"]["vol_ratio"]
    lines = [
        "# Silver futures | 41 sessions near the low · 24 December 2026", "",
        "**The median ten-session move was flat.** Nine earlier stays rose, nine fell and one was unchanged. Ten of the 19 set a fresh low within ten sessions. Only five ended. The 87 earlier exits tell us how unusual this is. They cannot tell us what follows day 41.", "",
        "London silver fixings from 1975, then Yahoo SI=F from 30 August 2000. No stay crosses the change. Since 2000 includes earlier London dates that year. Both margins start the present stay on 28 October 2026 with zero closes outside the bottom tenth. [Source reconciliation](metals.md) · [Ten hand checks](card_checks.md) · [Spot and class groups](today.json)", "",
        "## Evidence beside the stay", "",
        "- **Positioning.** The CFTC legacy non-commercial net balance for silver was at the bottom of its 156-week history on 21 December, released 23 December. The [outright balance](position_at_cut.csv) was still **net long 11,837 contracts**. The low rank alone is insufficient evidence of a crowded short. [Dated report](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/deacmxsf122126.htm)",
        "- **Price and dates.** The close moved above its five-day average on 24 December. Across prior years on the 1975 LBMA/Yahoo history, 31 of 51 ten-session moves were up. The 20-session window qualifies for seasonal support with 34 of 51 up and a +0.53σ median. Four of five non-overlapping historical paths rose over 60 sessions, short of the unanimous rule.",
        f"- **Company.** All six observable metal peers in the [market ledger](data_sources.csv) were also in low stays at the last eligible cut on 23 December. They include cash and fund exposures to the same underlying markets. The 20-session volatility measure was {vol:.0%} of its prior-year median. Common pressure can persist.",
        f"- **Where the mean comes from.** The long sample averaged {ten['mean']:+.2f}% over ten sessions, versus {recent['mean']:+.2f}% across eight matches since 2000. The 1 December 2008 entry alone gained 13.25%. The 10 June 2013 entry lost 11.08%. The whole-stay downside after entry reached 31.85% in the April 1982 example.", "",
        "- **[Correction after the freeze](data_correction.md).** The 28 October 2014 entry fell 4.62%, 7.32% and 8.85% over two, five and ten sessions. The earlier splice had removed the 30 October overnight fall. Reinstating actual changes cuts the ten-session mean from +0.92% to +0.63% and flips the post-1999 mean from +0.13% to −0.56%. The rarity counts and nine-nine-one split are unchanged.",
        "- **[Brent warning](brent_switches.csv).** Only the broader commodity-class comparison includes windows crossing a removed Brent gap over 3%. These do not enter the silver moves below.", "",
        "## Reading the lists", "",
        "Changes are signed percentages from the first qualifying close on or after day 41. Further is the move to the lowest subsequent close in that stay, including the entry. London moves use the fixing. Futures use raw front closes, including roughly a month of carry at a switch. Adjusted check columns reproduce the earlier splice. † indicates an estimated true range at least once. The last inside close is observable as an end only at confirmation.", "",
        "Context uses the [available observations at each anchor](evidence_sources.md). A short stay never had a day 41. Its two filters use their own dates. Bold dollar tags differ. VXO precedes VIX, including historical reconstructions. The 63-session curve change is descriptive. A filtered list below ten cases is thin. See [all dates, sources and native moves](regime_cases.csv.gz) and [the single-switch summaries](regime_views.csv.gz).", ""]
    for label, panel in [("Main · 0.5 ATR", row), ("Check · 1 ATR", row["one_margin"])]:
        lines += ["## "+label, ""]
        for window in [panel, panel["since_2000"]]:
            g = window["groups"]
            lines.append(f'- **{g["start_year"]} · LBMA → Yahoo.** {g["ended_before"]["n"]} of {g["completed"]} completed stays ended sooner ({g["ended_before"]["share"]:.1%}). {g["reached"]["n"]} reached this age. {g["using_proxy"]} used an estimated range.')
        lines.append("")
        moves(lines, panel)
        regimes(lines, panel)
        case_list(lines, panel, lookup)
    (ROOT/"silver.md").write_text("\n".join(lines))


if __name__ == "__main__":
    page()
