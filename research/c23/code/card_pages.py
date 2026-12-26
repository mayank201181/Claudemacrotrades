"""Render the two card drill-downs from today.json, without a data dependency."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]


def link(market, check=False):
    return ("one_atr/" if check else "") + "card_dates.md#" + market.lower()


def count(g):
    if not g["completed"]:
        return "No prior stays"
    return (f'{g["ended_before"]["n"]}/{g["completed"]}' +
            ("†" if g["using_proxy"] else "") + f' ({g["ended_before"]["share"]:.1%})')


def signed(x):
    if x is None:
        return "—"
    return f"{x:+.2f}".replace("-", "−") if abs(x) >= .005 else "0.00"


def date_row(obs, show_check=False):
    u = obs["regime"] or obs["last_inside_regime"]
    vix = u["vix"]
    if (u["vix_source"] or "").startswith("VXO"):
        vix = "VXO "+vix
    dollar = u["dollar"]+" / "+u["dxy"]
    if u["dollar"] != u["dxy"]:
        dollar = "**"+dollar+"**"
    curve = u["curve_level"]+" / "+u["curve_slope"]
    who = obs["market"]+" " if "correlation" in obs else ""
    feed = who + obs["source"] + ("†" if obs["proxy_used"] else "")
    entry = f'{obs["entry"]} ({obs["entry_age"]})' if obs["entry"] else "—"
    record = {True: "Yes", False: "No", None: "—"}[obs["record_held_60"]]
    moves = [signed(obs["moves"][str(k)]) for k in (2, 5, 10, 20)]
    if obs.get("brent_switch_flag"):
        feed += " ⚠"
    old = obs.get("moves_adjusted_check")
    if show_check:
        moves.append(" / ".join(signed(old[str(k)]) for k in (2, 5, 10, 20)) if old else "—")
    return "| "+" | ".join([feed, obs["start"], entry, obs["end"], obs["confirmed_on"],
                            str(obs["length"]), *moves, vix, dollar, curve, record])+" |"


def tabulate(out, rows):
    check = any("moves_adjusted_check" in r for r in rows)
    comparison = " Adjusted check 2 / 5 / 10 / 20 |" if check else ""
    out.extend(["| Source | Start | First eligible (day) | Last in | Confirmed | Days | 2d | 5d | 10d | 20d |"
                + comparison + " VIX | Basket / DXY | Curve / change | Held 60 |",
                "|---|---|---|---|---|---:|---:|---:|---:|---:|" + ("---:|" if check else "") + "---|---|---|---|"])
    out.extend(date_row(r, check) for r in sorted(rows, key=lambda r: r["start"], reverse=True))
    out.append("")


def build():
    doc = json.loads((ROOT/"today.json").read_text())
    cards = doc["markets"]
    head = ["# Card index · 24 December 2026", "",
            "Choose an age to see the underlying dates. **Show** uses only 252-session rarity at half ATR. A shorter price window or oscillator alone cannot qualify. For the other markets the table shows the first active clock on the card. The counts refer to that clock at half ATR. The market name opens the two groups and context, while the age opens the dates.", "",
            "Day / outside gives elapsed sessions and the number outside the zone. **Shorter** is the share of previous completed stays that ended sooner. A tie counts as reaching the age. † marks an estimated range somewhere in the count or current age. An oscillator-only signal uses its own clock independently of the exit margin.", "",
            "⚠ marks a [large removed Brent gap](brent_switches.csv) in a comparison. On these cards that exposure is confined to the commodity class. Metal futures use raw fronts, with the old adjustment alongside in the date lists.", "",
            "Each row shows the first available year. Since 2000 keeps the later start where applicable. Source codes resolve in the [dated segments](source_segments.csv). [Top ten and silver](cards.md) · [Snapshot](today.json) · [Study](verdict.md)", "",
            "| Market | Show | Clock | Side | Day / outside | 1 ATR day / outside | Start and feed | Shorter | Since 2000 |",
            "|---|---|---:|---|---:|---:|---|---:|---:|"]
    for r in cards:
        m, g = r["market"], r["groups"]
        def age(v, wide=False):
            if not v.get("age"):
                return "Same indicator"
            txt = f'{v["age"]} / {v["closes_outside"]}'+("†" if v["proxy_used"] else "")
            return f"[{txt}]({link(m,wide)})"
        src = str(g["start_year"])+" · "+" → ".join(g["sources"])
        title = f'[{m}](card_groups.md#{m.lower()})'
        if r["interesting"] == "yes":
            title = "**"+title+"**"
        if r.get("brent_warning"):
            title += " [⚠](brent_switches.csv)"
        head.append("| "+" | ".join([title, r["interesting"], r["past_signal"].upper(), r["side"],
                                     age(r), age(r["one_margin"], True), src, count(g), count(r["since_2000"]["groups"])])+" |")
    (ROOT/"card_index.md").write_text("\n".join(head)+"\n")
    for check in (False, True):
        prefix = "../" if check else ""
        folder = ROOT/"one_atr" if check else ROOT
        title = "1 ATR check" if check else "0.5 ATR main"
        out = [f"# Earlier cases · {title} · 24 December 2026", "",
               f"[All cards]({prefix}card_index.md) · [Sources and years]({prefix}source_segments.csv) · [Regime timing]({prefix}evidence_sources.md) · [Full data]({prefix}today.json)", "",
               "Every earlier completed stay reaching the current age on the selected side, newest first. The first eligible date is inside the zone at or after that age. All changes are signed from this close, in the unit beside the market. A dash means unavailable. † marks proxy use. Held 60 asks whether the record held for 60 sessions after the last inside close.", "",
               f"Gold, silver and copper use raw front changes including carry. The adjusted check gives the earlier estimate on the same dates. ⚠ flags an estimated [Brent gap over 3%]({prefix}brent_switches.csv). Class warnings do not change any own-market count.", "",
               "Regime tags are the available observations at entry. The two dollar columns show our dollar basket and DXY, with differences in bold. The curve column gives the band and the 63-session change. A previously shorter stay has no eligible date. If none qualified, the five longest examples show the regime at the last inside close and no subsequent moves from a hypothetical entry.", ""]
        for r in cards:
            m = r["market"]
            panel = r["one_margin"] if check else r
            if not panel.get("age"):
                continue
            g = panel["groups"]
            other = "../card_dates.md" if check else "one_atr/card_dates.md"
            other_name = "0.5 ATR" if check else "1 ATR"
            alt = f" · [{other_name}]({other}#{m.lower()})" if r["one_margin"].get("age") else ""
            out += [f"## {m}", "",
                    f'**{panel["past_signal"].upper()} {panel["side"]} · day {panel["age"]} · {panel["closes_outside"]} outside · moves in {g["unit"]}** · [Groups and context](card_groups.md#{m.lower()}){alt} · [Index]({prefix}card_index.md)', "",
                    f'{g["start_year"]} · {" → ".join(g["sources"])}. Shorter {count(g)}. Since 2000 or start, shorter {count(panel["since_2000"]["groups"])}. '
                    + ("All earlier matches appear below." if panel["past_basis"] == "reached_age" else "No earlier match. Longest prior stays below."), ""]
            if r.get("brent_warning"):
                out += ["⚠ "+r["brent_warning"], ""]
            if panel["past"]:
                tabulate(out, panel["past"])
            if panel["relatives"]:
                out += ["**Other markets** · separate from the counts above. One recent example per related market.", ""]
                tabulate(out, panel["relatives"])
        (folder/"card_dates.md").write_text("\n".join(out))


if __name__ == "__main__":
    build()
