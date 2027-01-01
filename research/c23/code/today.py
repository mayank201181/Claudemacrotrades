"""Build C23's 24 December replay from the study inputs and dated evidence.

Run after the study writes latest.json in C23_WORK. Public outputs contain
derived facts only. No provider, network or system-clock dependency here.
"""
import argparse
from copy import deepcopy
from fractions import Fraction
import json
import math
import os
from pathlib import Path

import roll_cards
from card_groups import CUT, OUT, groups, neighbors, past, read_tapes, relatives


SILVER = ("XAGUSD", "SILVER_FUT")
NAMES = {"XAGUSD": "Spot silver", "SILVER_FUT": "Silver futures",
         "XAUUSD": "Spot gold", "GOLD_FUT": "Gold futures", "AUDNOK": "AUD/NOK"}
FEEDS = {"LBMA": "LBMA London fix", "Yahoo": "Yahoo", "EIA": "EIA", "FedNoon": "Fed noon rate",
         "ECB": "ECB fixing", "DukaNY": "Dukascopy", "YahooNY": "Yahoo hourly",
         "Treasury": "US Treasury", "Treasury1": "US Treasury", "FedH15": "Fed H.15", "SpotNY": "Dukascopy"}
RECENT = "2000-01-01"
METHOD = {
    "source": "See data_sources.csv by market. Only closes dated 2026-12-24 qualify for a card.",
    "positions": "Fraction from lowest to highest close over 63, 126, 252, 504 and 1260 sessions, including today.",
    "zones": "Active outer tenth only. Age starts at one. Three successive closes beyond that line by more than half the simple 14-day true range confirm the last inside close as the end. A smaller move breaks that count.",
    "one_margin": "The full true range check. reference uses zero margin. Both count elapsed sessions to the latest inside close. closes_outside includes all intermediate closes outside the tenth.",
    "proxy": "atr_proxy_today labels today's range. proxy_used means any proxy range from start to confirmation or today. using_proxy counts such spells. Proxies use 14-day mean absolute change scaled by a paired market or class ratio.",
    "since_2000": "The second sample retains episode starts from 2000. Same clocks and warm-up as full history. start_year and sources describe the first observation and feeds available to that history.",
    "interesting": "Yes only for a current one-year stay with at least 80% of completed same-side spells strictly shorter. No later move enters the decision. Thin means fewer than five prior spells reached this age.",
    "indicators": "RSI(14) at 30/70. MACD(12,26,9) line and signal divided by ATR(14). Tails use the line against the prior 756 sessions. Null means unavailable.",
    "rank": "One plus completed same-market, same-side spells strictly longer. Prior reached includes ties. The rank denominator includes the current spell.",
    "list_rank": "Ranks one-year stays by the share ending sooner. More completed stays break ties, then market identifier.",
    "past_signal": "The main panels use 252 where active, else nearest available horizon or active indicator. All other active signals have separate panels. Oscillator spells do not depend on the price exit margin.",
    "past": "Every completed spell reaching this age. If none, the five longest with no entry and null moves. End is the last day inside, confirmed_on the third consecutive close beyond the required margin.",
    "regime_now": "Latest end-of-day states. Compare our dollar basket with DXY. VIX and dollar states need five closes on the same side of their own 50-session average, else just crossed. The US 2s10s is flat at 0 through 50 bp, inverted below and steep above.",
    "regime": "Past state fields carry source and observation date. Before a reading exists, a named missing state is retained. For shorter fallback spells the hypothetical entry is absent. Their last inside and later confirmation each have a separate regime.",
    "entry": "First qualifying close at or beyond this age. The age includes any intervening breaks. Regime at entry, start_regime at first close of the spell. Dates respect the market close. Our dollar basket and early volatility history include backcasts. Proxy ranges use a later calibration. Exact live historical vintages are unavailable.",
    "moves": "Signed change from entry over 2, 5, 10 or 20 sessions. Percent of absolute entry value, or absolute front close for adjusted commodity futures. Rates and curves in bp. Positive means a rise.",
    "next_10_and_next_60": "Direction from entry. after_end_60 starts at the last qualifying close. No price proxy for missing return data.",
    "record_held_60": "No stricter closing extreme than during the stay over 60 sessions after the last qualifying close. Null without the full 60 sessions.",
    "relatives": "With fewer than five reached, use up to five distinct positive co-movers in this asset class and unit, each with its latest completed same-side spell reaching this age. Pearson correlation over up to 756 changes before the cut, at least 252 matching start and end dates.",
    "groups": "All confirmed prior spells split by duration. Ended-before share describes rarity only. Groups_class pools this class and unit including this market. Effective n uses calendar months at last inside or reached date. The confirmation date has a separate count.",
    "ended_before": "from_last_inside_ex_post includes the initial bounce and requires hindsight. from_third_outside starts at the observable third close beyond the margin. Each uses the stated horizon from that close.",
    "reached": "from_age starts at entry. further_to_extreme measures from entry to the most extreme close from then to the end, including entry. whole_stay_extreme also allows an earlier record. Fewer than five cases are listed individually.",
    "conditional_on_reaching": "Only spells reaching this age. Directional odds use observations with known entry volatility. Native moves in the duration groups can also include earlier observations. A bounce is up from a low or down from a high. All moves, including means in volatility units, keep the sign of the quote. Worst means lowest from a low, highest from a high. Worst tenth averages the adverse 10%, rounded up.",
    "ended": "End by the horizon uses the last close inside. Confirmed uses the third beyond the margin. New record compares the next closes to the running record at entry.",
    "first_hit": "First closing move either way by one 60-session daily standard deviation times square root of ten, over 10 or 60 complete sessions. Neither means neither threshold was touched.",
    "seasonality": "Prior years only. Median in horizon volatility units. Direction requires at least 10 years, at least 65% and an aligned median of at least 0.25.",
    "analogs": "Nearest non-overlapping 120-session paths. Dates mark past endpoints. Direction and median in horizon volatility units over 60 sessions.",
    "cftc": "Legacy non-commercial net position rank from 0 to 100 oriented to this quote, available by this close. cftc_sources.csv names contracts and proxies.",
    "volatility": "vol_ratio compares 20-session daily volatility with its past-year median. width_ratio compares latest ten-session span with first ten in the primary stay.",
    "momentum": "Five-session change in the 20-session move and gap between 20- and 100-session means, each in units of 60-session daily volatility times the square root of 20.",
    "related": "Active peers among observed group members, in either primary stay. See dates and frozen.md for the information cut.",
}


def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [clean(v) for v in x]
    if isinstance(x, float):
        return round(x, 9) if math.isfinite(x) else None
    return x


def seasonal(raw, h):
    out = {k: raw.get(f"season{h}_{k}") for k in ("n", "up", "down", "median")}
    n, median = out["n"], out["median"]
    direction = None
    if n is not None and n >= 10 and median is not None:
        if 100 * out["up"] >= 65 * n and median >= .25:
            direction = "up"
        elif 100 * out["down"] >= 65 * n and median <= -.25:
            direction = "down"
    return dict(**out, direction=direction)


def split_ids(x):
    return x.replace(",", " ").split() if isinstance(x, str) else x


def evidence(meta, raw):
    analogs = {k: raw.get("analog_" + k) for k in ("n", "up", "down", "median")}
    analogs["dates"] = split_ids(raw.get("analog_dates")) or []
    analogs["outcomes"] = split_ids(raw.get("analog_outcomes")) or []
    if not len(analogs["dates"]) == len(analogs["outcomes"]) == int(analogs["n"] or 0):
        raise ValueError("analog dates or outcomes missing")
    cftc = {k: raw.get("cftc_" + k) for k in ("contract", "position_date", "release", "rank", "weeks", "timing")}
    if raw.get("date") != CUT:
        raise ValueError("stale evidence date")
    if raw.get("peers") is not None and raw["peers"] != len(raw.get("peer_ids") or []):
        raise ValueError("peer count and identities differ")
    if cftc["release"] and cftc["release"] > CUT:
        raise ValueError("CFTC release after cut")
    if any(t >= CUT for t in analogs["dates"]):
        raise ValueError("analog after cut")
    return dict(seasonality={str(h): seasonal(raw, h) for h in (10, 20)}, analogs=analogs,
                cftc=cftc, momentum={k: raw.get(k) for k in ("momentum_change", "ma_gap")},
                volatility={k: raw.get(k) for k in ("vol_ratio", "width_ratio")},
                related=dict(group=meta["group"], observed=raw.get("peer_observed"),
                             n=raw.get("peers"), markets=raw.get("peer_ids")))


def signal(row, key):
    return row[key] if key in ("rsi", "macd") else row["zones"][key]


def priority(row):
    spell = row["zones"].get("252", {})
    n = spell.get("prior_n")
    if n:
        return (Fraction(spell["prior_reached"], n), -n, row["market"])
    return (2, 0, row["market"])


def silver_lows(tp, m, since=None):
    """For silver outside all zones, retain explicit historical low-side context."""
    completed = [r for r in tp.states["252", m][1][1] if r[2] is not None
                 and (not since or tp.days[r[0]] >= since)]
    ended = []
    for a, b, c in completed:
        if b-a+1 < 21:
            continue
        floor = min(tp.close[a:b+1])
        full = b+60 < len(tp.days) and tp.blocks[b] == tp.blocks[b+60]
        held = min(tp.close[b+1:b+61]) >= floor if full else None
        ended.append(dict(start=tp.days[a], end=tp.days[b], confirmed_on=tp.days[c],
                          source=tp.segments[a], proxy_used=any(tp.proxy[a:c+1]),
                          length=b-a+1, held_60=held))
    start, labels = tp.sample(since)
    return dict(start_year=int(start[:4]), sources=labels, completed=len(completed),
                using_proxy=sum(any(tp.proxy[a:c+1]) for a, b, c in completed),
                reached_21=len(ended), reached_41=sum(r["length"] >= 41 for r in ended),
                long_stays=ended)


def _window(tapes, own, signal_key, side, age, cached, since):
    key, m = signal_key
    panel = groups(tapes, own.market, key, side, age, m=m, since=since)
    roll_cards.annotate_group(panel, tapes, own.market, key, side, age, False, m, since)
    index = (own.meta["asset_class"], own.unit, key, m, side, age, since)
    if index not in cached:
        cached[index] = groups(tapes, own.market, key, side, age, by_class=True, m=m, since=since)
        roll_cards.annotate_group(cached[index], tapes, own.market, key, side, age, True, m, since)
    cases, basis = past(own, signal_key, side, age, since)
    close_relatives = []
    if panel["reached"]["n"] < 5:
        if own.market not in cached:
            cached[own.market] = neighbors(tapes, own)
        close_relatives = relatives(tapes, cached[own.market], signal_key, side, age, since)
    longer = sum(r["length"] > age for r in cases)
    return dict(start_year=panel["start_year"], sources=panel["sources"],
                rank=1+longer, n_including_current=1+panel["completed"],
                past=cases, past_basis=basis, relatives=close_relatives,
                groups=panel, groups_class=cached[index])


def panels(section, own, tapes, cached, margin):
    keys = ["252", "126", "504", "63", "1260"]
    if margin == .5:
        keys += ["rsi", "macd"]
    active = [k for k in keys if (k in section["zones"] or k in section) and signal(section, k).get("age")]
    primary = active[0] if active else None
    section.update(margin=margin, past_signal=primary, side=None, age=None, closes_outside=None,
                   past=[], relatives=[], groups=None, groups_class=None)
    for key in active:
        spell = signal(section, key)
        side, age = spell["side"], spell["age"]
        target = section if primary == key else spell
        state_key = (key, margin if key.isdigit() else None)
        if primary == key:
            section.update({k: spell[k] for k in ("start", "age", "side", "closes_outside", "proxy_used")})
        full = _window(tapes, own, state_key, side, age, cached, None)
        if (full["groups"]["completed"] != spell["prior_n"] or
                full["groups"]["reached"]["n"] != spell["prior_reached"] or
                full["groups"]["using_proxy"] != spell["prior_using_proxy"] or
                full["rank"] != spell["rank"]):
            raise ValueError(f"{own.market} inconsistent stay count")
        spell.pop("history", None)
        target.update(full)
        target["since_2000"] = _window(tapes, own, state_key, side, age, cached, RECENT)
    if own.market in SILVER:
        section["yearly_lows"] = silver_lows(own, margin)
        section["yearly_lows"]["since_2000"] = silver_lows(own, margin, RECENT)


def load(work, tapes=None):
    work = Path(work)
    latest = json.loads((work / "latest.json").read_text(encoding="utf-8"))
    latest_one = json.loads((work / "latest_one.json").read_text(encoding="utf-8"))
    now = json.loads((work / "regimes" / "current.json").read_text(encoding="utf-8"))
    if tapes is None:
        tapes = read_tapes(work)
    cached = {}
    eligible, stale, silver = [], [], []
    for market, tp in tapes.items():
        meta, facts = tp.meta, tp.facts
        age = facts["stale_by_days"]
        if age:
            stale.append(dict(market=market, last_close=meta["end"], stale_by_days=age,
                              source=meta["source"], start_year=int(meta["start"][:4]),
                              interesting="no", interesting_reason="There is no close dated 24 December.",
                              status=f"stale by {age} day" + ("s" if age != 1 else "")))
            continue
        if not facts["extreme"] and market not in SILVER:
            continue
        row = dict(market=market, name=NAMES.get(market, meta["name"]), asset_class=meta["asset_class"],
                   data_status=meta["status"], source=meta["source"], segments=meta.get("segments"),
                   close_block=tp.block, regime=tp.regimes[-1], **deepcopy(facts), **evidence(meta, latest[market]))
        row["atr_method"] = tp.atr_method
        panels(row, tp, tapes, cached, .5)
        check = row["one_margin"]
        alternate = evidence(meta, latest_one[market])
        check.update(related=alternate["related"], volatility=alternate["volatility"])
        panels(check, tp, tapes, cached, 1)
        (eligible if row["extreme"] else silver).append(row)
    eligible.sort(key=priority)
    for rank, row in enumerate(eligible, 1):
        row["list_rank"] = rank if row["zones"].get("252", {}).get("prior_n") else None
    coverage = dict(fresh=len(tapes)-len(stale), flagged=len(eligible),
                    one_year=sum("252" in r["zones"] for r in eligible),
                    interesting=sum(r["interesting"] == "yes" for r in eligible))
    return clean(dict(as_of=CUT, coverage=coverage, regime_now=now, method=METHOD, markets=eligible,
                      stale=stale, silver_outside_screen=silver))


def _outcomes(n, up, down):
    """Spell out split and flat observations, including a single historical case."""
    flat = n - up - down
    if n == 1:
        state = "up" if up else "down" if down else "flat"
        return f"The only match was {state} ten sessions later."
    if up == down and not flat:
        return ("Ten sessions later, one was up and one down." if n == 2 else
                f"Ten sessions later, {up} were up and {down} down.")
    if up == n or down == n:
        which = "Both matches" if n == 2 else f"All {n} matches"
        return f"{which} were {'up' if up else 'down'} ten sessions later."
    if flat:
        return f"Ten sessions later, {up} were up, {down} down and {flat} flat."
    return f"Ten sessions later, {max(up, down)} of {n} were {'up' if up > down else 'down'}."


def sentence(row):
    past = [r["next_10"] for r in row["past"] if r["next_10"]]
    a = row["analogs"]
    short = {"SILVER_FUT": "Silver", "XAGUSD": "Silver", "XAUUSD": "Gold", "DXY": "The index"}
    subject = short.get(row["market"], row["name"])
    if past:
        first = _outcomes(len(past), past.count("up"), past.count("down"))
    elif a["n"]:
        higher = a["up"] >= a["down"]
        count = int(a["up"] if higher else a["down"])
        direction = "rose" if higher else "fell"
        first = (f"{subject} {direction} over 60 sessions after {count} of the {int(a['n'])} "
                 "closest price patterns.")
    else:
        first = f'{subject} is {row["ma5"]["side"]} its five-day average.'
    year = row["seasonality"]["10"]
    if not year["n"]:
        return first
    n, up, down = (int(year[k]) for k in ("n", "up", "down"))
    if up == down:
        second = f"Around 24 December, {up} years were up and {down} down over ten sessions."
    else:
        direction = "rose" if up > down else "fell"
        if not past and a["n"]:
            second = f"Over ten sessions around 24 December, it {direction} in {max(up, down)} of {n} years."
        else:
            second = f"{subject} {direction} in {max(up, down)} of {n} years around 24 December."
    return f"{first} {second}"


def providers(group, source=None):
    names = [source if source and k == "Official" else k for k in group["sources"]]
    return " then ".join(dict.fromkeys(FEEDS.get(s, s) for s in names))


def label(group, source=None):
    return str(group["start_year"]) + " · " + providers(group, source) + ("†" if group["using_proxy"] else "")


def count_line(group):
    marker = "†" if group["using_proxy"] else ""
    return f'{group["ended_before"]["n"]} of {group["completed"]} since {group["start_year"]}{marker}'


def card(row, number=""):
    spell = row["zones"]["252"]
    day, off, end = spell["age"], spell["closes_outside"], spell["side"]
    tag = "†" if spell["proxy_used"] else ""
    outside = "1 close outside" if off == 1 else f"{off} closes outside"
    name = row["name"]
    if row["asset_class"] == "Fund" and row["market"] not in name:
        name = f'{row["market"]} ({name})'
    from card_pages import link
    title = f'### {number}[{name}]({link(row["market"])}) · Day {day}{tag} near the one-year {end} · {outside}'
    full, since = row["groups"], row["since_2000"]["groups"]
    sources = providers(full, row["source"])
    line = f"**Shorter stays** · {count_line(full)}"
    if full["start_year"] < 2000:
        if full["sources"] != since["sources"]:
            line += f' ({sources})'
            sources = providers(since, row["source"])
        line += " · " + count_line(since)
    line += " · " + sources
    reached = full["reached"]["n"]
    if not reached:
        line += " · *No earlier stay lasted this long*"
    elif reached < 5:
        line += " · *Thin sample*"
    if row.get("brent_warning"):
        line += " · [Brent switch in " + ("history" if row.get("brent_case_flag") else "class only") + "](brent_switches.csv)"
    return [title, "", line, "", sentence(row), ""]


def silver_line(row):
    stats = row["yearly_lows"]
    seen = [x["held_60"] for x in stats["long_stays"] if x["held_60"] is not None]
    follow = f'The low held another 60 sessions in {sum(seen)} of {len(seen)}.' if seen else ""
    side = row["ma5"]["side"]
    return (f'### {row["name"]} · {side.capitalize()} its five-day average\n\n'
            f'**{label(stats)}** {stats["reached_21"]} of {stats["completed"]} earlier stays near the one-year low lasted at least 21 sessions. '
            f'{follow}').strip()


def cards(doc):
    top = [r for r in doc["markets"] if r["list_rank"]][:10]
    n = doc["coverage"]
    lines = ["# Unusual stays at the 24 December 2026 close", "",
             f'**{n["interesting"]} of {n["flagged"]} flagged markets would show this line.** '
             "They are near a one-year high or low and at least four in five previous stays there ended sooner.", "",
             f'Of {n["fresh"]} [fresh closes](data_sources.csv), {n["one_year"]} were in the outer tenth of their one-year range. '
             "The ten below rank by the share of shorter stays. The comparisons use the full history and the next "
             "ten sessions unless stated. Matches are earlier stays on the same side that lasted at least as long.", ""]
    for i, row in enumerate(top, 1):
        lines.extend(card(row, f"{i}. "))
    names = {r["market"] for r in top}
    extra = [r for r in doc["markets"] + doc["silver_outside_screen"]
             if r["market"] in SILVER and r["market"] not in names]
    late = [r for r in doc["stale"] if r["market"] in SILVER]
    if extra or late:
        lines += ["## Silver outside the ten", ""]
        for row in extra:
            if row["zones"].get("252", {}).get("age"):
                lines.extend(card(row, f'{row["list_rank"]}. ' if row.get("list_rank") else ""))
            else:
                lines += [silver_line(row), ""]
        for item in late:
            lines += [f'**{NAMES[item["market"]]}** last closed on {item["last_close"]}, {item["status"]}.', ""]
    lines += ["## How to read the counts", "",
              "The wider screen covers five price ranges, RSI and MACD. Only one-year stays enter this ranking. "
              "A tie in length counts as a match. More completed stays break ties "
              "in the ranking. Fewer than five matches give context only. If no stay lasted this long, the separate "
              "60-session comparison uses the closest 120-session price patterns.", "",
              "A stay starts in the outer tenth. Age includes intervening closes outside it. Three consecutive closes "
              "beyond that line by more than half the 14-day average true range confirm the last close inside as the end. "
              "Historical comparisons start at the first close inside at this age or later.", "",
              "The year marks the start of each sample. One count means the history starts in 2000 or later. "
              "The calendar comparison starts on 24 December or the next session within seven days "
              "in each prior year. † marks an age or count that relies on at least one daily range estimated from closing moves.", "",
              "Gold, silver and copper futures use raw front closes for moves, keeping the carry at switches. [The earlier adjustment](primary_before_after.md) is a check. "
              "Brent stays adjusted. The class warning flags Brent windows crossing a removed gap greater than 3% in either direction.", "",
              "[All cards](card_index.md) · [Silver detail](silver.md) · [Full data](today.json) · [Ten checks](card_checks.md) · [Market sources](data_sources.csv) · [Study](verdict.md)", ""]
    return "\n".join(lines)


def write(doc, output=OUT):
    """Write the card index with compact dated cases for local or enriched builds."""
    output = Path(output)
    output.mkdir(exist_ok=True, parents=True)
    with (output / "today.json").open("w", encoding="utf-8") as f:
        f.write("{\n")
        for j, (key, value) in enumerate(doc.items()):
            if j:
                f.write(",\n")
            f.write("  " + json.dumps(key) + ": ")
            if isinstance(value, list):
                f.write("[")
                for i, entry in enumerate(value):
                    f.write((",\n" if i else "\n") + "    ")
                    f.write(json.dumps(entry, ensure_ascii=False, allow_nan=False, separators=(",", ":")))
                f.write("\n  ]")
            else:
                f.write(json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")))
        f.write("\n}\n")
    (output / "cards.md").write_text(cards(doc), encoding="utf-8")
    print(doc["coverage"], len(doc["stale"]), "stale markets withheld")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, nargs="?", default=Path(os.environ.get("C23_WORK", "/workspace/scratch/c23")))
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    from regime_views import add_regime_views
    args.output.mkdir(exist_ok=True, parents=True)
    tapes = read_tapes(args.work)
    payload = load(args.work, tapes)
    write(add_regime_views(payload, tapes, args.output), args.output)


if __name__ == "__main__":
    main()
