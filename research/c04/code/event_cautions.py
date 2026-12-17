"""Reconcile the published event inventory and describe sensitivities.

Inputs are the core policy tapes, Phase 4 event tables, three ECB series and
the US Treasury secretary register. Only event_cautions.md and event_cautions.csv
go to output. HTTP responses stay in work/raw/event_cautions. Replays verify
the private input hashes. No policy dates or market windows are re-estimated.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from html import unescape
from pathlib import Path
import re

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
ECB = "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR."
SOURCES = {k: ECB + k + ".LEV?format=csvdata" for k in ("MRR_FR", "MRR_MBR", "MLFR")}
SOURCES["secretaries"] = "https://home.treasury.gov/about/history/prior-secretaries"
BANKS = ("Fed", "ECB", "BoE", "BoJ", "RBA", "BoC")
H = (5, 10, 20, 30, 60)


def _snapshot(work, cutoff, fetch):
    folder = work / "raw" / "event_cautions" / cutoff.strftime("%Y%m%dT%H%M%SZ")
    ledger = folder / "sources.csv"
    if fetch and not ledger.exists():
        folder.mkdir(exist_ok=True, parents=True)
        rows = []
        for key, url in SOURCES.items():
            try:
                response = requests.get(url, allow_redirects=False, timeout=60)
                body, status = response.content, response.status_code
            except requests.RequestException:
                body, status = b"", 0
            (folder / key).write_bytes(body)
            rows.append(dict(key=key, url=url, status=status, sha256=sha256(body).hexdigest(),
                             utc=pd.Timestamp.now(tz="UTC").isoformat()))
        pd.DataFrame(rows).to_csv(ledger, index=False)
    records = pd.read_csv(ledger)
    if set(records.key) != set(SOURCES) or records.key.duplicated().any():
        raise ValueError("Incomplete policy audit ledger")
    for r in records.itertuples():
        if r.url != SOURCES[r.key] or sha256((folder / r.key).read_bytes()).hexdigest() != r.sha256:
            raise ValueError("Changed policy audit receipt " + r.key)
        if r.status != 200:
            raise ValueError("Unavailable audit source " + r.key + ", HTTP " + str(r.status))
    return folder


def _presidents(file, earliest):
    """Presidential names over reported secretary tenures, retaining gaps."""
    terms = []
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", file.read_text(), re.S | re.I):
        cols = [" ".join(unescape(re.sub("<[^>]+>", " ", x)).split())
                for x in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S | re.I)]
        if len(cols) != 3:
            continue
        dates = re.findall(r"[A-Za-z]+\.?\s+\d{1,2},\s*\d{4}|Present", cols[1])
        if not dates:
            continue
        stamps = [pd.Timestamp.max.normalize() if x == "Present" else
                  pd.Timestamp(re.sub(r",\s*", ", ", x.replace(".", ""))) for x in dates]
        if max(stamps) < earliest:
            continue
        presidents = re.sub(r"\b(?:[A-Z]\.)+\s*", "", cols[2]).split()
        if len(stamps) != 2 * len(presidents):
            raise ValueError("Unparsed Treasury tenure " + cols[2])
        terms.extend(zip(stamps[::2], stamps[1::2], presidents))
    if not terms:
        raise ValueError("No Treasury register rows")
    return sorted(terms)


def _office(terms, date):
    matches = [person for start, stop, person in terms if start <= date <= stop]
    return matches[-1] if matches else ""


def _rates(work, folder, today):
    base = work / "core"
    official = pd.read_csv(base / "policy.csv").assign(segment=0)
    extra = pd.read_csv(base / "policy_extra.csv")
    tape = pd.concat([official, extra], ignore_index=True)
    tape["date"] = pd.to_datetime(tape.date)
    tape = tape.loc[tape.date <= today].sort_values(["bank", "date"])
    if tape.duplicated(["bank", "date"]).any():
        raise ValueError("Repeated rate observation")
    tape["change"] = (100 * tape.groupby(["bank", "segment"]).rate.diff()).round(8)
    moves = tape[tape.change.notna() & tape.change.ne(0)].copy()
    by = moves.groupby(["bank", "segment"])
    moves["prior_date"] = by.date.shift()
    moves["prior_move"] = by.change.shift()
    moves["gap"] = (moves.date - moves.prior_date).dt.days
    moves["turn"] = moves.change.mul(moves.prior_move).lt(0)
    moves["restart"] = ~moves.turn & moves.gap.ge(180)
    moves["first"] = moves.turn | moves.restart

    def ecb(key):
        f = pd.read_csv(folder / key, parse_dates=["TIME_PERIOD"])
        if set(f.KEY) != {"FM.D.U2.EUR.4F.KR." + key + ".LEV"}:
            raise ValueError("Different ECB instrument " + key)
        return f.set_index("TIME_PERIOD").OBS_VALUE.sort_index().loc[:today].dropna()

    fixed, bid, ceiling = map(ecb, ("MRR_FR", "MRR_MBR", "MLFR"))
    if len(fixed.index.intersection(bid.index)):
        raise ValueError("Overlapping ECB benchmark regimes")
    refinancing = fixed.combine_first(bid)
    corridor = pd.DataFrame({"mro_bp": refinancing.diff(), "lending_bp": ceiling.diff()}).mul(100).round(8)
    df = moves.loc[moves.bank.eq("ECB")].copy().join(corridor, on="date")
    if df[["mro_bp", "lending_bp"]].isna().any().any():
        raise ValueError("Unverified ECB change date")
    # Stand-alone deposit changes stay. Require a simultaneous, opposite
    # change in the ceiling and no change in the main refinancing rate.
    mechanical = df[df.mro_bp.eq(0) & df.lending_bp.mul(df.change).lt(0)].set_index("date")
    moves["corridor"] = moves.bank.eq("ECB") & moves.date.isin(mechanical.index)
    clean = moves.loc[~moves.corridor]
    by = clean.groupby(["bank", "segment"])
    still_first = clean.change.mul(by.change.shift()).lt(0) | (clean.date - by.date.shift()).dt.days.ge(180)
    moves["depends"] = moves["first"] & ~moves.corridor & moves.index.isin(clean.loc[~still_first].index)
    cov = pd.concat([pd.read_csv(base / ("coverage_" + x + ".csv"))
                     for x in ("backdrop", "event_policy")]).set_index("asset")
    return moves, mechanical, cov


def _verify_inventory(events, moves):
    """Independently check the published dates with shifts and cumulative change."""
    for kind, sign in [("first_hike", 1), ("first_cut", -1)]:
        expected = moves.loc[moves["first"] & moves.change.mul(sign).gt(0)]
        actual = events.loc[events.event.eq(kind)]
        if set(zip(expected.bank, expected.date)) != set(zip(actual.clock, actual.anchor_date)):
            raise ValueError("Unreconciled inventory for " + kind)
    cuts = moves.change.lt(0).groupby([moves.bank, moves.segment]).cumsum()
    group = [moves.bank, moves.segment, cuts]
    up = moves.change.clip(lower=0).groupby(group).cumsum().round(8)
    expected = moves.loc[cuts.gt(0) & up.ge(25) & (up - moves.change).round(8).lt(25)]
    actual = events.loc[events.event.eq("hawkish")]
    if set(zip(expected.bank, expected.date)) != set(zip(actual.clock, actual.anchor_date)):
        raise ValueError("Unreconciled cumulative policy turns")


def _flags(history, events, moves, terms):
    """One line per original SPX comparison plus the interrupted-term Dow rows."""
    scope = history[history.asset.isin(["SPX", "USH_DOW_D"])]
    last, flags = {}, []
    indexed = moves.set_index(["bank", "date"])
    speakers = events.loc[events.event.eq("inauguration")].set_index("anchor_date").description
    for item in scope.sort_values(["end_date", "anchor_date"]).itertuples():
        key = (item.clock, item.event, item.cohort, item.basis, item.asset)
        retained = key not in last or item.end_date > last[key]
        if retained:
            last[key] = item.through_60
        row = dict(clock=item.clock, event=item.event, cohort=item.cohort, basis=item.basis,
                   asset=item.asset, anchor_date=item.anchor_date, match=item.end_date,
                   through_60=item.through_60, current_anchor=item.current_anchor,
                   later_same_events=item.later_same_events, disjoint_keep=retained,
                   overlaps_current_event=item.through_60 >= item.current_anchor,
                   transition="", prior_date=pd.NaT, gap_days=None, corridor=False,
                   depends_on_corridor=False, opposite_by_match=False, successor_by_match=False,
                   speaker="", office_at_match="", office_year_before="", in_office_one_year_before=False,
                   interrupted_return=item.interrupted, chart_id=item.chart_id, slot=item.slot,
                   line=item.Index + 2)
        if item.clock in BANKS:
            move = indexed.loc[(item.clock, item.anchor_date)]
            side = moves.loc[(moves.bank == item.clock) & (moves.segment == move.segment)
                             & (moves.date > item.anchor_date) & (moves.date <= item.end_date)]
            row.update(transition=("cumulative" if item.event == "hawkish"
                                   else "reversal" if move.turn else "restart"),
                       prior_date=move.prior_date, gap_days=move.gap, corridor=move.corridor,
                       depends_on_corridor=move.depends and item.event != "hawkish",
                       opposite_by_match=side.change.mul(move.change).lt(0).any())
        elif item.event == "inauguration":
            person = speakers.loc[item.anchor_date]
            surname = person.split()[-1]
            office = _office(terms, item.end_date)
            previous = _office(terms, item.anchor_date - pd.DateOffset(years=1))
            row.update(speaker=person, office_at_match=office or "unverified",
                       office_year_before=previous or "unverified",
                       successor_by_match=bool(office and office != surname),
                       in_office_one_year_before=surname == previous)
        flags.append(row)
    out = pd.DataFrame(flags).sort_values("line")
    out["gap_days"] = out.gap_days.astype("Int64")
    return out


def _date(t):
    return str(pd.Timestamp(t).date())


def _links(df):
    ids = sorted(df.chart_id.unique())
    return " ".join(f"[{i}](event_paths.html#{key})" for i, key in enumerate(ids, 1))


def _link(r, title):
    return f"[{title}](event_paths.html#{r.chart_id})"


def _report(today, flags, history, events, moves, mechanical, coverage):
    current = events.loc[events.is_current].set_index(["clock", "event"])
    spx = flags.loc[(flags.basis == "elapsed_days") & (flags.asset == "SPX")]
    fed = spx.loc[(spx.clock == "Fed") & (spx.event == "first_hike")]
    restart = fed[fed.transition == "restart"]
    out = ["# How the event definitions affect the comparison", "",
           f"Through {_date(today)}. The Fed first-hike row includes {len(restart)} restarts "
           f"among {len(fed)} SPX comparisons. The ECB deposit rate can rise during a corridor change. "
           "An inaugural address can also lead to a match under a different president.", "",
           "[Original comparisons](event_time.md) · [Window flags](event_cautions.csv) · "
           "[Original observations](event_time.csv) · [All overlays](event_paths.html)", "",
           "## Sensitivity of the SPX medians", "",
           "Each row uses elapsed calendar days. The sensitivity removes observations without replacing "
           "them. The last five columns give median percentage moves over observed sessions. "
           "These are descriptive counts. Fewer than five disjoint observations warrant narrative treatment only. "
           "Page numbers open the original overlays, including excluded rows.", "",
           "| Clock | Pages | Original n | Original +20 | Retained | n | +5 | +10 | +20 | +30 | +60 |",
           "|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|"]

    def med(s, h):
        values = history.loc[s.line - 2, "next_" + str(h)]
        return f"{values.median():+.2f}%" if len(values) else "—"

    def compare(title, original, mask, note):
        selected = original.loc[mask]
        if len(original):
            vals = " | ".join(med(selected, h) for h in H)
            out.append(f"| {title} | {_links(original)} | {len(original)} | {med(original,20)} | "
                       f"{note} | {len(selected)} | {vals} |")

    compare("Fed first hike", fed, fed.transition.eq("reversal"), "Direction reversed")
    for event in ("first_hike", "hawkish", "first_cut"):
        group = spx[(spx.clock == "ECB") & (spx.event == event)]
        title = "ECB " + event.replace("_", " ")
        compare(title, group, ~group.corridor, "No corridor anchors")
        if group.depends_on_corridor.any():
            compare(title, group, ~(group.corridor | group.depends_on_corridor), "Also remove dependent starts")
    terms = spx.loc[spx.event.eq("inauguration")]
    repeat, first = terms[terms.cohort.eq("return")], terms[terms.cohort.eq("first")]
    compare("Repeat address", repeat, ~repeat.successor_by_match & repeat.office_at_match.ne("unverified"),
            "Same president at match")
    compare("First address", first, ~first.in_office_one_year_before & first.office_year_before.ne("unverified"),
            "Different president a year earlier")
    duty = spx[spx.event == "tariff"]
    compare("Tariff increase", duty, duty.disjoint_keep, "Disjoint 60-session windows")
    for (bank, event), group in spx[spx.cohort.eq("policy")].groupby(["clock", "event"]):
        if group.overlaps_current_event.any():
            compare(bank + " " + event.replace("_", " "), group, ~group.overlaps_current_event,
                    "Ended before reference event")
    out += ["", "## Which cycle is running?", "",
            "A reversal changes the sign of the previous move. A restart continues the same direction "
            "after at least 180 calendar days without a move. Both qualify as a first move under the "
            "original rule. The run begins with the earliest observed move of the current sign since "
            "a reversal or data reset. A prior cut clock continues to age after hikes resume. "
            "Effective dates can lag announcements.", "",
            "| Bank | Latest change | Run began | Latest first hike | Latest first cut | Record through |",
            "|---|---|---|---|---|---|"]

    def anchor(bank, event):
        if (bank, event) not in current.index:
            return "—"
        day = current.loc[(bank, event), "anchor_date"]
        change = moves.loc[moves.bank.eq(bank) & moves.date.eq(day)].iloc[0]
        tag = "restart" if change.restart else "reversal"
        return f"{_date(day)} · {tag}"

    for bank in BANKS:
        b = moves[moves.bank.eq(bank)]
        b = b[b.segment == b.segment.max()]
        latest = b.iloc[-1]
        run = b.loc[b.turn.cumsum().eq(b.turn.sum())].iloc[0]
        src = coverage.loc[bank + " policy"]
        out.append(f"| {bank} | {_date(latest.date)} · {'hike' if latest.change > 0 else 'cut'} | "
                   f"{_date(run.date)} | {anchor(bank,'first_hike')} | {anchor(bank,'first_cut')} | "
                   f"[{src['last']}]({src.source}) |")
    out += ["", "The Fed uses the target or its upper bound. The ECB uses the deposit facility. "
            "The BoJ’s first restored target after a gap only seeds its segment, so its first observed rise "
            "can precede its first qualifying restart. A dash records insufficient qualifying changes. "
            "Where the record ends before the study date, any later decision remains unverified.", "",
            "These counts show prior SPX matches with an intervening move in the opposite direction "
            "by the matched close. A match can already be in a different phase. The denominator is "
            "all completed comparisons at the current age. Links open the associated chart pages.", "",
            "| Bank | First hike | First cut | Hawkish turn |", "|---|---:|---:|---:|"]
    for bank in BANKS:
        cells = []
        for label in ("first_hike", "first_cut", "hawkish"):
            subset = spx[(spx.clock == bank) & (spx.event == label)]
            cells.append(f"{subset.opposite_by_match.sum()} / {len(subset)} · {_links(subset)}" if len(subset) else "—")
        out.append("| " + " | ".join([bank] + cells) + " |")
    out += ["", "### Fed pauses and overlapping histories", "",
            "Each listed Fed date resumed hikes after a long gap. "
            "The first-hike and hawkish clocks often reuse exactly the same windows.", ""]
    for r in restart.itertuples():
        out.append(f"- {_link(r,_date(r.anchor_date))} followed the prior increase on {_date(r.prior_date)} "
                   f"by {r.gap_days} days. The SPX match was {_date(r.match)}.")
    overlap = spx.loc[spx.overlaps_current_event]
    if len(overlap):
        out += ["", "A historical match can share dates with the current event path. "
                "The sensitivity above drops windows whose final session reaches that path.", ""]
        for r in overlap.itertuples():
            out.append(f"- {r.clock} {r.event.replace('_',' ')} on {_link(r,_date(r.anchor_date))} "
                       f"matched {_date(r.match)} and ran through {_date(r.through_60)}. "
                       f"The reference event was {_date(r.current_anchor)}.")
    out += ["", "### ECB corridor changes", "",
            f"The [fixed rate]({SOURCES['MRR_FR']}) and [minimum bid]({SOURCES['MRR_MBR']}) "
            f"series supply the main refinancing rate. A corridor flag requires an unchanged main rate "
            f"and opposite changes in the deposit and [marginal lending]({SOURCES['MLFR']}) rates "
            "on the same effective date. A stand-alone deposit move stays in the comparison. "
            "A dependent start would fail the reversal or pause rule if mechanical moves were ignored. "
            "All classifications keep the original event dates.", "",
            "| Deposit event | Anchor | Deposit Δ bp | Main Δ bp | Marginal Δ bp | SPX match |",
            "|---|---|---:|---:|---:|---|"]
    for r in spx.loc[spx.corridor].itertuples():
        rates = mechanical.loc[r.anchor_date]
        out.append(f"| {r.event.replace('_',' ')} | {_link(r,_date(r.anchor_date))} | "
                   f"{rates.change:+.0f} | {rates.mro_bp:+.0f} | {rates.lending_bp:+.0f} | {_date(r.match)} |")
    for r in spx.loc[spx.depends_on_corridor].itertuples():
        out += ["", f"The {_link(r,_date(r.anchor_date))} {r.event.replace('_',' ')} depends on the preceding "
                f"corridor change on {_date(r.prior_date)}."]
    out += ["", "## Inaugural addresses and succession", "",
            f"The [US Treasury secretary register]({SOURCES['secretaries']}) identifies the president "
            "during each recorded tenure. The check uses the speaker’s surname at the matched close and "
            "one year before the address. Uncovered tenure gaps remain unverified. The second check catches "
            "an incumbent who previously took office by succession. A repeat address includes consecutive "
            "terms and third or later addresses.", ""]
    for r in repeat[repeat.successor_by_match].itertuples():
        out.append(f"- {_link(r,r.speaker + ' · ' + _date(r.anchor_date))} matched {_date(r.match)} "
                   f"under {r.office_at_match}.")
    for r in first[first.in_office_one_year_before].itertuples():
        out.append(f"- {_link(r,r.speaker + ' · ' + _date(r.anchor_date))} was already in office a year "
                   "before giving a first recorded address.")
    interrupted = flags[flags.basis.eq("interrupted_days")]
    if len(interrupted):
        out += ["", "The closer political comparison requires an intervening president. "
                f"The [railway-inclusive Dow predecessor](event_time.md#returning-after-another-president) "
                f"supplies {len(interrupted)} such earlier comparison. Its constituents and Saturday "
                f"sessions differ from SPX. {_links(interrupted)}"]
    out += ["", "## Selected tariff increases", ""]
    if len(duty):
        latest = duty.current_anchor.iloc[0]
        superseded = duty.later_same_events.gt(0)
        out += [f"The reference is the last selected China duty increase on {_date(latest)}. "
                f"In {superseded.sum()} of {len(duty)} historical SPX windows, a later selected increase "
                "had already taken effect by the target date. Retaining the earliest completed window, "
                "then requiring the next matched close to be strictly after the last retained 60th session, "
                f"leaves {duty.disjoint_keep.sum()}. The windows still share broad market shocks. "
                f"Original pages {_links(duty)}.", ""]
        markers = pd.read_csv(ROOT / "landmarks.csv", parse_dates=["date"])
        changes = markers.loc[(markers.date > latest) & (markers.date <= today)
                              & markers.landmark.str.contains("tariff|duties", case=False)]
        if len(changes):
            out += ["The selected implementation clock continues through subsequent policy changes. "
                    "These [later landmarks](../landmarks.csv) distinguish the age of an increase from the "
                    "age of the current tariff regime.", ""]
            out.extend(f"- [{_date(r.date)}]({r.url}) · {r.landmark}" for r in changes.itertuples())
    out += ["", "## Scope", "",
            "The flags file retains every SPX row and both interrupted-term Dow alignments. "
            "The line column points to the original CSV including its header. The chart ID and slot locate "
            "the observation in the offline overlays. Disjoint windows are counted separately for "
            "each clock, cohort, asset and alignment. Different rows can describe identical market periods. "
            "These sensitivity checks use the published observations without a new forecast or skill test.", ""]
    return "\n".join(out)


def build(work: Path, output: Path, cutoff: pd.Timestamp, fetch: bool):
    work, output = Path(work), Path(output)
    cutoff = pd.Timestamp(cutoff)
    cutoff = cutoff.tz_localize("UTC") if cutoff.tz is None else cutoff.tz_convert("UTC")
    folder = _snapshot(work, cutoff, fetch)
    history = pd.read_csv(output / "event_time.csv", parse_dates=[
        "anchor_date", "current_anchor", "end_date", "as_of", "through_60"])
    events = pd.read_csv(output / "event_inventory.csv", parse_dates=["anchor_date", "current_anchor"])
    today, = history.as_of.unique()
    today = pd.Timestamp(today)
    if today > cutoff.tz_convert("America/New_York").tz_localize(None).normalize():
        raise ValueError("Published comparison postdates the requested cutoff")
    moves, mechanical, coverage = _rates(work, folder, today)
    _verify_inventory(events, moves)
    terms = _presidents(folder / "secretaries", history.anchor_date.min() - pd.DateOffset(years=2))
    flags = _flags(history, events, moves, terms)
    summary = pd.read_csv(output / "event_summary.csv")
    keys = ["clock", "event", "cohort", "basis", "asset"]
    counts = flags.groupby(keys).disjoint_keep.agg(["size", "sum"])
    expected = summary.set_index(keys).loc[counts.index]
    np.testing.assert_array_equal(counts.to_numpy(), expected[["n", "n_nonoverlap"]].to_numpy())
    if flags.chart_id.isna().any() or flags.line.duplicated().any():
        raise ValueError("Incomplete chart crosswalk")
    report = _report(today, flags, history, events, moves, mechanical, coverage)
    flags.to_csv(output / "event_cautions.csv", index=False, date_format="%Y-%m-%d")
    (output / "event_cautions.md").write_text(report, encoding="utf8")
    return flags


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--cutoff", type=pd.Timestamp)
    p.add_argument("--fetch", action="store_true")
    args = p.parse_args()
    cutoff = args.cutoff or pd.Timestamp((args.work / "core" / "as_of.txt").read_text().strip())
    print(len(build(args.work, args.output, cutoff, args.fetch)), "SPX and Dow rows checked")
