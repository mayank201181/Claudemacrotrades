"""Short, keyboard-searchable summaries of each card's two historical groups."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
H = ("2", "5", "10", "20")


def row(out, *args):
    out.append("| "+" | ".join(str(x) for x in args)+" |")


def header(out, *args):
    row(out, *args)
    out.append("|---|"+"---:|"*(len(args)-1))


def share(value):
    return "—" if value is None else f"{value:.1%}"


def amount(value):
    if value is None:
        return "—"
    return "0.00" if abs(value) < .005 else f"{value:+.2f}".replace("-", "−")


def stats(s):
    if not s["n"]:
        return "—"
    return " / ".join(amount(s[k]) for k in ("median", "mean", "worst")) + f' ({s["n"]})'


def provenance(g):
    return str(g["start_year"]) + " · " + " → ".join(g["sources"]) + ("†" if g["using_proxy"] else "")


def age_table(out, full, recent):
    header(out, "Group and entry", "Forward", "Full history", "From 2000 or start")
    for name, key, origin in (("Shorter · last inside, hindsight", "ended_before", "from_last_inside_ex_post"),
                              ("Shorter · confirmation", "ended_before", "from_third_outside"),
                              ("Reached · first eligible", "reached", "from_age")):
        for h in H[:3]:
            row(out, name, h, stats(full[key][origin][h]), stats(recent[key][origin][h]))
    row(out, "Reached · further to record", "Until last inside",
        stats(full["reached"]["further_to_extreme"]), stats(recent["reached"]["further_to_extreme"]))
    out.append("")


def split(out, title, full, recent):
    header(out, title, "Finished", "Shorter", "Reached", "Effective months reached")
    for group in full, recent:
        def side(k):
            part = group[k]
            return f'{part["n"]} ({share(part["share"])})'
        row(out, provenance(group), group["completed"], side("ended_before"), side("reached"),
            f'{group["reached"]["effective_n"]:.1f}')
    out.append("")
    age_table(out, full, recent)


def odds(out, group):
    table = group["conditional_on_reaching"]
    controls = group.get("comparators")
    if controls:
        header(out, "Ahead", "n", "Bounce / continue", "Normal", "Match", "Matched n", "Days",
               "Mean / worst tenth", "New / ended / confirmed")
    else:
        header(out, "Ahead", "n", "Bounce / continue", "Mean / worst tenth", "New / ended / confirmed")
    for h in H:
        o = table[h]
        odds = " / ".join(share(o[k]) for k in ("bounce_share", "continuation_share"))
        amounts = " / ".join(amount(o[key]) for key in ("mean", "worst_tenth_mean"))
        records = " / ".join(share(o[key]["share"]) for key in ("new_record", "ended", "confirmed")) if "ended" in o else "—"
        fields = []
        if controls:
            c = controls[h]
            fields.extend([share(c["normal"]["bounce"]), share(c["matched"]["bounce"]),
                           c["reached_with_match"]["n"], share(c["qualifying_days"]["bounce"])])
        row(out, h, o["n"], odds, *fields, amounts, records)
    f = table["first_hit_10"]
    out.extend(["", "One normal ten-session move hit first by day ten · bounce / continuation / neither "
                + " / ".join(share(f[k]) for k in ("bounce_first", "continuation_first", "neither"))
                + f' ({f["n"]} paths).', ""])


def filters(out, group):
    labels = {"last_inside": "Shorter · last inside", "confirmation": "Shorter · confirmed", "reached": "Reached"}
    header(out, "Current filters", "Unfiltered", "VIX below", "Our dollar basket above", "Flat", "Missing V / $ / curve", "All three")
    for key, d in group["views"].items():
        def n(k):
            return str(d[k]["n"]) + ("*" if d[k]["fewer_than_ten"] and k != "unfiltered" else "")
        missing = " / ".join(str(d["missing"][k]) for k in ("vix", "dollar", "curve_level"))
        cases = ", ".join(c[2] for c in d["all_three"]["cases"])
        row(out, labels[key], n("unfiltered"), n("vix"), n("dollar"), n("curve_level"),
            missing, n("all_three")+(" · "+cases if cases else ""))
    out.append("")


def build():
    doc = json.loads((ROOT/"today.json").read_text())
    tags = doc["regime_now"]
    assert [tags[k]["state"] for k in ("vix", "dollar", "curve_level")] == ["below", "above", "flat"]
    for margin, folder, prefix in [(.5, ROOT, ""), (1, ROOT/"one_atr", "../")]:
        title = "Half ATR" if margin == .5 else "One ATR"
        out = [f"# {title} · Each card's two groups · 24 December 2026", "",
               f"[Card index]({prefix}card_index.md) · [Sources]({prefix}data_sources.csv) · [Case dates](card_dates.md) · [Raw and adjusted moves]({prefix}data_correction.md) · [JSON]({prefix}today.json)", "",
               "Only the **shorter** share measures rarity. The final inside date is available in hindsight. Confirmation is the third qualifying exit. Only **reached** stays can inform what follows this age. A break at that age defers the entry to the first close back inside.", "",
               "Signed changes read **median / mean / worst (n)** in the unit stated for the market. Positive always means the quote rose. The second sample uses starts since 2000 and keeps any later first year. † marks an estimated exit range. A dash means unavailable.", "",
               "The odds tables use the full history. A bounce is up from a low or down from a high. Normal and matched shares use each market's own days. Matched n counts survivors with comparable non-zone days. Days counts every qualifying day at this age or older in the same prior stays. The price window follows the card, or 252 for oscillators. Normal days can exist even with no survivors.", "",
               "The last table in each section counts matches to current states, using the full market history. * means fewer than ten cases. The final column lists the anchor dates. The first two rows are the same shorter stays observed at two dates. Shared filters give context only. " +
               f"[All classified cases]({prefix}regime_cases.csv.gz) · [Class filters at ages 10, 20 and 45]({prefix}regime_views.csv.gz)", ""]
        for market in doc["markets"]:
            m = market["market"]
            panel = market if margin == .5 else market["one_margin"]
            if not panel.get("age"):
                continue
            g = panel["groups"]
            alternate = ("one_atr/card_groups.md" if margin == .5 else "../card_groups.md")
            link = f" · [Other margin]({alternate}#{m.lower()})" if market["one_margin"].get("age") else ""
            out += [f"## {m}", "",
                    f'**{panel["past_signal"].upper()} {panel["side"]} · day {panel["age"]} · {panel["closes_outside"]} outside · {g["unit"]}** · [Dates](card_dates.md#{m.lower()}){link} · [Index]({prefix}card_index.md)', ""]
            if market.get("brent_warning"):
                out.extend(["⚠ "+market["brent_warning"]+f" [Dates]({prefix}brent_switches.csv)", ""])
            split(out, m, g, panel["since_2000"]["groups"])
            odds(out, g)
            cls = panel["groups_class"]
            split(out, market["asset_class"]+" including this market", cls, panel["since_2000"]["groups_class"])
            odds(out, cls)
            out += [f'**Context for {m} · {provenance(g)}**', ""]
            filters(out, panel["regime_views"])
        (folder/"card_groups.md").write_text("\n".join(out).strip()+"\n")


if __name__ == "__main__":
    build()
