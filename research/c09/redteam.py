"""Falsification diagnostics for C09, with no new candidate selection.

Use --self-test for synthetic cases. Use --clocks for an input-only check.
The full audit requires the frozen C08 support, dated private inputs and the
A1/A2 receipt. Dependence on the original C08 publication clock is deliberate.
"""
from __future__ import annotations

import argparse
import json
from hashlib import sha256
from math import comb, prod

import numpy as np
import pandas as pd

from protocol import HERE, REF, SPEC, WORK

DAY = pd.Timedelta(days=1)
CUT = pd.Timestamp("2026-12-16")
INPUT = WORK / "inputs"


def reconstruct(source):
    """Build ternary assessments directly from consecutive seven-print paths."""
    dates = source.date.dt.to_period("M")
    if not (dates.is_unique and dates.is_monotonic_increasing and
            source.available.ge(dates.dt.to_timestamp()).all()):
        raise ValueError("Bad source order or clock")
    values = source.value.to_numpy()
    public = source.available.to_numpy()
    strict = source.eligible.to_numpy()
    decisions = {}
    for i in range(6, len(source)):
        p = dates.iat[i]
        if p - 6 != dates.iat[i-6] or p >= CUT.to_period("M"):
            continue
        ready = pd.Timestamp(public[i-6:i+1].max())
        if ready > min(CUT, p.end_time.normalize() + 125 * DAY):
            continue
        sm = [round(float(values[j-2:j+1].mean()), 10) for j in range(i-4, i+1)]
        mid = sm.pop(2)
        sign = int(mid < min(sm)) - int(mid > max(sm))
        # A subsequent neutral publication in the batch can cancel a turn.
        decisions[ready] = (p.start_time, sign, int(strict[i-6:i+1].min()))
    return pd.DataFrame.from_dict(decisions, orient="index",
                                  columns=["month", "direction", "eligible"]).sort_index()


def clocks():
    lead = pd.read_csv(REF / "lead_calendar.csv.gz", parse_dates=["month", "available"])
    raw = pd.read_csv(INPUT / "usmacro.csv", parse_dates=["date", "available"])
    curve = pd.read_csv(INPUT / "yields.csv", usecols=["date", "T10Y2YM"],
                        parse_dates=["date"]).dropna().rename(columns={"T10Y2YM": "value"})
    curve["eligible"] = 1
    curve["available"] = curve.date + pd.offsets.MonthEnd(0) + 7 * DAY
    tapes = {}
    for label, (name, *_) in SPEC.items():
        src = curve if name == "curve2" else raw[raw.series == name]
        tape = reconstruct(src)
        frozen = lead[lead.series == name].set_index("available").sort_index()[tape.columns]
        pd.testing.assert_frame_equal(tape, frozen, check_names=False, check_exact=True)
        tapes[label] = tape
    return tapes


def cases(grid, phases, true_dates, tape, direction, lag=0):
    """Shift every assessment, including neutral releases, and remake both pools."""
    days = tape.index + lag * DAY
    fires = days[tape.direction == direction]
    lo = grid - 270 * DAY
    hi = grid - 30 * DAY
    enough = (days.searchsorted(hi, side="right") - days.searchsorted(lo)) >= 7
    use = enough & (phases != "")
    last = fires.searchsorted(hi, side="right") - 1
    qualifies = (last >= 0) & (last >= fires.searchsorted(lo))
    pub = np.full(len(grid), np.datetime64("NaT"), dtype="datetime64[ns]")
    pub[qualifies] = fires[last[qualifies]]
    frame = pd.DataFrame(dict(phase=phases, month=grid.month, hit=qualifies,
                              aligned=pub, case=grid.isin(true_dates)), index=grid)
    frame = frame.loc[use].copy()
    frame["stratum"] = frame.phase + "/" + frame.month.astype(str)
    events = frame.loc[frame.case].copy()
    events["group"] = (events.index.to_series().diff() > 270 * DAY).cumsum()
    if events.dropna(subset=["aligned"]).groupby("aligned").group.nunique().gt(1).any():
        raise AssertionError("A release matched more than one episode")
    return frame, events


def summarize(pool, events, which="first"):
    """One opportunity per anchor, or the exact expectation of a within-chain OR."""
    by = pool.groupby("stratum").hit.agg(["sum", "size"])
    groups = events.groupby("group")
    reps = events if which == "all" else groups.tail(1) if which == "last" else groups.head(1)
    if which == "any":
        seen, expected = [], []
        for _, group in groups:
            seen.append(bool(group.hit.any()))
            chances = []
            for key, count in group.stratum.value_counts().items():
                hits, size = by.loc[key]
                chances.append(comb(size - hits, count) / comb(size, count))
            expected.append(1 - prod(chances))
    else:
        seen = reps.hit.to_numpy()
        expected = (by["sum"] / by["size"]).reindex(reps.stratum).to_numpy()
    n = len(seen)
    actual = sum(bool(h) for h in seen) / n if n else np.nan
    base = np.mean(expected) if n else np.nan
    return dict(events=len(events), episodes=events.group.nunique(), scored=n,
                hits=sum(bool(h) for h in seen), hit_rate=actual, control_rate=base,
                lift_pp=100 * (actual - base))


def spacing(label, pool, events):
    """How often would ordinary matched controls violate the case spacing?"""
    anchors = events.groupby("group").head(1)
    key = ("20261217|C09|redteam|" + label).encode()
    rng = np.random.default_rng(int.from_bytes(sha256(key).digest()[:8], "little"))
    pieces = []
    for st, count in anchors.stratum.value_counts().sort_index().items():
        ids = np.flatnonzero(pool.stratum == st)
        draws = np.array([rng.choice(ids, count, replace=False) for _ in range(1000)])
        pieces.append(draws)
    selected = np.sort(np.concatenate(pieces, axis=1), axis=1)
    gaps = np.diff(pool.index.to_numpy(dtype="datetime64[D]").astype("i8")[selected], axis=1)
    dates = pool.aligned.to_numpy(dtype="datetime64[D]")[selected]
    repeats = ((dates[:, 1:] == dates[:, :-1]) & ~np.isnat(dates[:, 1:]))
    return dict(overlap_draws=int((gaps <= 270).any(axis=1).sum()),
                reused_release_draws=int(repeats.any(axis=1).sum()), draws=len(gaps))


def matched_null(pool, anchors, rng, size=20_000):
    """Exact count distribution and independent draws with fixed stratum counts."""
    y = np.zeros((size, len(anchors)))
    chance = np.zeros(len(anchors))
    law = np.ones(1)
    for name, indices in anchors.groupby("stratum").indices.items():
        flags = pool.loc[pool.stratum == name, "hit"]
        n, good, take = len(flags), int(flags.sum()), len(indices)
        law = np.convolve(law, [comb(good, x) * comb(n-good, take-x) / comb(n, take)
                                for x in range(take+1)])
        chance[indices] = good / n
        left = np.full(size, good)
        for k, position in enumerate(indices):
            selected = rng.random(size) * (n-k) < left
            y[:, position] = selected
            left -= selected
    assert np.isclose(law.sum(), 1.) and np.isclose(law @ np.arange(len(law)), chance.sum())
    return law, chance, y - chance


def marginal_size(draws, weights):
    """Marginal tail frequencies under the matched null with block dates fixed."""
    all_tails = []
    for chunk in np.array_split(draws, 40):
        observed = chunk.sum(axis=1, keepdims=True)
        boot = (chunk - chunk.mean(axis=1, keepdims=True)) @ weights.T
        tails = ((boot >= observed - 1e-12).sum(axis=1) + 1) / (len(weights)+1)
        all_tails.append(tails)
    return np.concatenate(all_tails)


def calibration(data):
    """Fresh resampling, a variance diagnostic and a finite-sample null experiment."""
    ref = pd.read_csv(HERE / "primary.csv").set_index("lead")
    rng = np.random.default_rng(int.from_bytes(sha256(b"20261217|C09|redteam|calibration").digest()[:8], "little"))
    start = pd.Timestamp("1900-01-01")
    count = 1 + (CUT-start).days // 270
    common = rng.multinomial(count, np.full(count, 1/count), size=50_000) - 1
    records, errors, scaled = {}, {}, {}
    for label, (pool, anchors) in data.items():
        observed = ref.loc[label]
        blocks = (anchors.index - start).days // 270
        assert blocks.is_unique and blocks.min() >= 0 and blocks.max() < count
        weights = common[:, blocks]
        law, chance, draws = matched_null(pool, anchors, rng)
        hit = int(anchors.hit.sum())
        diff = anchors.hit.to_numpy() - chance
        p = law[hit:].sum()
        sd = np.sqrt(law @ (np.arange(len(law)) - chance.sum())**2)
        centred = diff - diff.mean()
        width = np.linalg.norm(centred)
        floor = max(sd, width)
        np.testing.assert_allclose([len(anchors), hit, p, diff.sum()/floor, 100*floor/len(diff)],
                                   [observed.n_episodes, observed.hits, observed.placebo_p,
                                    observed.t, observed.se_pp], atol=1e-10, rtol=0)
        raw = weights @ centred
        errors[label] = raw / floor
        scaled[label] = raw / width
        simulated = marginal_size(draws, weights[:2000])
        exact = law[::-1].cumsum()[::-1]
        records[label] = dict(
            centred_se_pp=100*width/len(diff), matched_se_pp=100*sd/len(diff),
            error_skew=(centred**3).sum()/width**3,
            marginal_p_replay=(1 + (raw >= diff.sum()-1e-12).sum()) / (len(raw)+1),
            matched_p=p, matched_tie_mass=law[hit], rw_primary=observed.rw_p,
            null_marginal_at_1=(simulated < .01).mean(),
            null_matched_at_1=law[exact < .01].sum(),
            null_marginal_at_10=(simulated < .10).mean(),
            null_matched_at_10=law[exact < .10].sum())
    for col, simulation in [("rw_replay", errors), ("rw_unit", scaled)]:
        previous = 0.
        for label in ref.sort_values("t", ascending=False).index:
            threshold = ref.at[label, "t"]
            joint = np.maximum.reduce([v for k, v in simulation.items() if ref.at[k, "t"] <= threshold])
            previous = max(previous, (1 + (joint >= threshold-1e-12).sum()) / (len(joint)+1))
            records[label][col] = previous
    return records


def recessions():
    """The ex-post chronology only labels sensitivity checks, never a signal."""
    calls = pd.read_csv(REF / "events/macro.csv", parse_dates=["date"])
    old = pd.read_csv(REF / "nber_history_only.csv", parse_dates=["date"])
    spine = pd.concat([old, calls[calls.instrument == "NBER"]]).sort_values("date")
    spine = spine.loc[spine.date >= "1948-01-01", ["event", "date"]]
    assert list(spine.event) == ["peak", "trough"] * (len(spine) // 2)
    dates = spine.date.tolist()
    return {d.strftime("%Y-%m"): (d.to_period("M").start_time, end)
            for d, end in zip(dates[::2], dates[1::2], strict=True)}


def with_regime(pool, events, bounds, only):
    """Remove entire connected components, without admitting later substitutes."""
    def overlaps(index):
        touched = np.zeros(len(index), bool)
        for begin, end in bounds:
            touched |= (index >= begin) & (index - 270 * DAY <= end)
        return touched

    involved = events.loc[overlaps(events.index), "group"]
    keep = events.group.isin(involved) == only
    eligible = pool if only else pool.loc[~overlaps(pool.index)]
    return summarize(eligible, events.loc[keep])


def challenge(label, tape):
    from calendars import event_frame, support

    _, country, family, asset, event, direction = SPEC[label]
    key = (country, family, asset, event)
    actual = event_frame(key).set_index("date")
    grid, phases, _ = support(key)
    pool, events = cases(grid, phases, actual.index, tape, direction)
    reps = events.groupby("group").head(1)
    hits = reps.aligned.dropna()
    assert hits.is_unique and reps.index.isin(actual.index).all()
    recognition = (actual.loc[reps.index, "known"] - reps.index).dt.days
    assert (recognition >= 0).all()
    clock = dict(n_assessments=len(tape), n_eligible=int(tape.eligible.sum()),
                 n_assigned_distinct=hits.nunique(), n_unverified=int((tape.loc[hits, "eligible"] == 0).sum()),
                 later_recognitions=int((recognition > 0).sum()), median_recognition_days=recognition.median(),
                 reused_unclustered=int(events.aligned.dropna().duplicated().sum()),
                 **spacing(label, pool, events))
    rows = []

    def report(test, rates, **extras):
        rows.append(dict(lead=label, test=test, **rates, **extras))

    report("first", summarize(pool, events), **clock)
    for which in ["all", "last", "any"]:
        report(which, summarize(pool, events, which))
    for delay in [1, 7, 30]:
        shifted, new = cases(grid, phases, actual.index, tape, direction, lag=delay)
        anchors = new.groupby("group").head(1)
        shared = anchors.index.intersection(reps.index)
        flips = int((anchors.loc[shared, "hit"] != reps.loc[shared, "hit"]).sum())
        report(f"delay_{delay}d", summarize(shifted, new),
               changed_hits=flips, changed_anchors=len(anchors.index.symmetric_difference(reps.index)))

    nber = recessions()
    # Only leave-outs are computed for individual earlier recessions.
    for cycle, bounds in nber.items():
        if bounds[1] + 270 * DAY < pool.index.min():
            continue
        report("without_" + cycle, with_regime(pool, events, [bounds], False))
    pair = [nber["2007-12"], nber["2020-02"]]
    for label_, bounds in [("gfc", pair[:1]), ("pandemic", pair[1:]), ("both", pair)]:
        report("only_" + label_, with_regime(pool, events, bounds, True))
    report("without_both", with_regime(pool, events, pair, False))
    report("without_recessions", with_regime(pool, events, list(nber.values()), False))
    for year in (2008, 2020):
        interval = [(pd.Timestamp(year, 1, 1), pd.Timestamp(year, 12, 31))]
        report(f"without_year_{year}", with_regime(pool, events, interval, False))
        report(f"only_year_{year}", with_regime(pool, events, interval, True))
        report(f"anchors_in_{year}", summarize(pool, reps[reps.index.year == year]))
        report(f"all_events_in_{year}", summarize(pool, events[events.index.year == year], "all"))

    # A single influential episode can sit outside a recession.
    for group, part in events.groupby("group"):
        left = events[events.group != group]
        report("omit_episode", summarize(pool, left), omitted_date=str(part.index[0].date()))
    return rows, (pool, reps)


def signed(pp):
    return "—" if pd.isna(pp) else f"{pp:+.1f}"


def report_a(audit):
    out = ["# C09 | What could break the inference", "",
           "The three US lifts survive each single recession deletion and a 30-day delay. "
           "Counting additional opportunities within an episode roughly halves the SPX and DXY "
           "lifts. Most PMI hits depend on a historical publication convention. The "
           "[original scan replay](primary.csv) remains the test of selection.", "",
           "## US episode checks", "",
           "Lift is the hit rate less matched coverage, in percentage points. "
           "These diagnostics change one convention at a time and cannot select a replacement lead.", "",
           "| Lead | All events | First in chain | Last in chain | Any hit | +1 day | +7 days | +30 days |",
           "|---|---:|---:|---:|---:|---:|---:|---:|"]
    cycle_table = ["| Lead | GFC only | Pandemic only | Both only | Excluding both | Excluding all recessions | Weakest single-recession omission |",
                   "|---|---|---|---|---|---|---|"]
    findings = ["| Lead | Events → episodes | Hits on first | Rescued later | Extra uses before grouping | Weakest leave-one-out lift | Matched sets with close dates | Matched sets reusing a release |",
                "|---|---:|---:|---:|---:|---|---:|---:|"]
    replay = ["| Lead | Centred / matched SE (pp) | Error skew | Matched p | Of which ties | Marginal replay p | RW as frozen | RW replay | RW unit SD |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    sizes = ["| Lead | Block at 1% | Exact at 1% | Block at 10% | Exact at 10% |",
             "|---|---:|---:|---:|---:|"]
    for label in SPEC:
        block = audit.loc[audit.lead == label]
        one = block.loc[block.test != "omit_episode"].set_index("test")
        worst = block.loc[block.test == "omit_episode"].sort_values("lift_pp").iloc[0]
        base = one.loc["first"]
        lifts = [signed(one.at[key, "lift_pp"]) for key in
                 ["all", "first", "last", "any", "delay_1d", "delay_7d", "delay_30d"]]
        out.append("| " + " | ".join([label, *lifts]) + " |")

        def rate(key):
            r = one.loc[key]
            if not r.scored:
                return "No cases"
            return f"{int(r.hits)}/{int(r.scored)}, {signed(r.lift_pp)} pp"

        keep = one.loc[one.index.str.fullmatch(r"without_\d{4}-\d{2}")]
        minimum = keep.lift_pp.idxmin()
        cycles = [rate(key) for key in ["only_gfc", "only_pandemic", "only_both",
                                       "without_both", "without_recessions"]]
        cycle_table.append("| " + " | ".join([label, *cycles, minimum[8:] + ", " + rate(minimum)]) + " |")
        findings.append(f"| {label} | {base.events:.0f} → {base.episodes:.0f} | {base.hits:.0f} | "
                        f"{one.at['any', 'hits'] - base.hits:.0f} | {base.reused_unclustered:.0f} | "
                        f"{signed(worst.lift_pp)} pp omitting {worst.omitted_date} | "
                        f"{base.overlap_draws:.0f} | {base.reused_release_draws:.0f} |")
        replay.append(f"| {label} | {base.centred_se_pp:.2f} / {base.matched_se_pp:.2f} | "
                      f"{base.error_skew:.2f} | {base.matched_p:.5f} | {base.matched_tie_mass:.5f} | "
                      f"{base.marginal_p_replay:.5f} | {base.rw_primary:.5f} | {base.rw_replay:.5f} | "
                      f"{base.rw_unit:.5f} |")
        sizes.append(f"| {label} | {base.null_marginal_at_1:.2%} | {base.null_matched_at_1:.2%} | "
                     f"{base.null_marginal_at_10:.2%} | {base.null_matched_at_10:.2%} |")
    first = audit.loc[audit.test == "first"].set_index("lead")
    pmi, dollar = first.loc["L1"], first.loc["L3"]
    out += ["", "Each chain connects all adjacent eligible dates within 270 days. The frozen first-date "
            "rule avoids extra chances. For the permissive any-hit check, the control gets the same "
            "number of chances in each original month and phase. The within-stratum chance of no hit "
            "is the exact without-replacement probability. Multiply across strata, then average the "
            "complement across chains. This preserves multiplicity of opportunities but cannot mimic "
            "their spacing. Last-date and unclustered counts are counterfactuals only.", "", *findings, "",
            "Later events rescue no misses. Giving controls the same additional chances raises "
            "the SPX and DXY baselines. The last two columns count 1,000 freshly drawn matched "
            "sets per lead. A close pair is ≤270 days apart. A repeated release is the same latest "
            "qualifying publication for multiple controls. Actual anchors never reuse one. "
            "The conditional placebo allows timing patterns excluded by the case rule.", "",
            "The clock stress moves all assessment dates, even neutral ones, and rebuilds eligible "
            "events and controls at the unchanged prior-day phase. The full seven-print direction, "
            "timestamp and strict-eligibility replay agrees with every original US ledger row.", "",
            f"* **PMI → IP trough.** {pmi.n_unverified:.0f} of {pmi.hits:.0f} hits use a historical "
            "PMI prefix with an assumed publication lag. Their real-time release dates are unverified. "
            f"The IP trough itself is recognised a median {pmi.median_recognition_days:.0f} days "
            "after its dated centre. This delay concerns the target, independently of the PMI lag.",
            "* **2s10s → SPX stabilisation.** The trigger uses the monthly spread at month-end "
            "plus seven calendar days by convention. The recovery is recognised at its closing print.",
            "* **IP → DXY peak.** Initial monthly G.17 changes compound to a growth measure. "
            "A single vintage could give a different path. The DXY history includes an early "
            f"reconstruction. Peak recognition lags the extreme by a median {dollar.median_recognition_days:.0f} days.", "",
            "## Single-cycle concentration", "", *cycle_table, "",
            "**The GFC hit for SPX predates 2008.** The six stabilisations from 6 December 2007 "
            "to 18 March 2009 form one chain. The first qualifies on a curve turn dated 7 April 2007. "
            "Only one of the four 2008 dates qualifies individually. The two 2008 DXY peaks both "
            "use the same turn. The IP calendar has no trough in the GFC exposure window and the "
            "DXY calendar no peak in the pandemic window. Those cells supply no evidence.", "",
            "The [NBER chronology](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions) "
            "is used only after the fact. A component is exposed if any member's 270-day lookback "
            "through the event intersects the contraction from the start of the peak month through "
            "the trough month. A deletion takes out the whole component and all control dates with "
            "such exposure, then rematches. Crisis-only cases retain full-history matched pools. "
            "These checks use December 2007 through June 2009 and February through April 2020. "
            "Separate counts for exposure to calendar 2008 and 2020, anchors dated in those years, "
            "individual events and the full set of omissions are in "
            "[the audit table](redteam.csv). A single-episode omission leaves the candidate pool fixed. "
            "The deletions describe dependence on a shock. They cannot establish causality.", "",
            "## Why the stepdown p can be smaller than the placebo p", "", *replay, "",
            "The two tests have different reference distributions. Independent combinatorial counts "
            "reproduce the exact matched p, including substantial probability at exactly the observed "
            "hit count. With about four hits in five, a miss leaves a large negative residual. "
            "The centred block errors are narrower than the matched law and have a short upper tail. "
            "The SE floor divides both the observed score and each resampled error by the same "
            "constant. It cancels in each marginal comparison and affects the relative weighting "
            "in the joint maximum.", "",
            "Replay uses 50,000 fresh common draws of 270-day blocks and the frozen stepdown algorithm. "
            "RW unit SD holds the observed statistic fixed and divides the centred bootstrap numerator "
            "by its own theoretical SD, allowing the errors to reach unit variance. This stress raises "
            "the adjusted p-values. It leaves skew and discreteness unresolved. Monte Carlo differences "
            "are material when only a few of 2,000 frozen draws reach the observed score.", "",
            "### Marginal false positives under the matched null", "", *sizes, "",
            "For each lead, keep the actual episode dates and stratum counts fixed. Draw 20,000 "
            "synthetic hit vectors without replacement inside each stratum, centre each vector "
            "against its own mean excess hit rate, and apply the first 2,000 replay weights. "
            "Block columns show the share of marginal tests below each nominal threshold. Exact "
            "columns sum the probability of counts with exact matched p below threshold. "
            "The experiment tests marginal calibration under the specified placebo law. It cannot "
            "estimate joint familywise size or resolve serial dependence. All alternatives here are "
            "diagnostics and leave the frozen tests and grades unchanged.", ""]
    return out


def fixtures():
    """Reversal, late input, exact endpoints, chain, rescue and deletion traps."""
    d = pd.date_range("2000-01-31", periods=8, freq="ME")
    source = pd.DataFrame(dict(date=d, available=d + DAY, value=[6, 4, 3, 2, 1, 4, 5, 6], eligible=1))
    assert reconstruct(source).direction.tolist() == [1, 0]
    source.loc[0, "eligible"] = 0
    assert reconstruct(source).eligible.tolist() == [0, 1]
    source.loc[6, "available"] = d[-1] + DAY
    assert reconstruct(source).direction.tolist() == [0]
    source["value"] = 2
    assert not reconstruct(source).direction.any()
    # A 270-day chain is transitive, not a rolling lockout from the first accepted case.
    left = pd.Timestamp("2012-01-01")
    dates = pd.DatetimeIndex([left + DAY * i for i in (0, 269, 539, 810)])
    tape = pd.DataFrame(dict(direction=0), index=pd.date_range(left-300*DAY, dates.max()))
    for offset in [-271, -29, 269-30, 539-270, 810-30]:
        tape.loc[left + DAY * offset, "direction"] = 1
    pool, e = cases(dates, np.array(["EQ+"] * 4), dates, tape, 1)
    assert e.group.tolist() == [0, 0, 0, 1]
    assert e.hit.tolist() == [False, True, True, True]
    assert summarize(pool, e)["hits"] == 1
    assert summarize(pool, e, "any")["hits"] == 2
    assert summarize(pool, e, "all")["hits"] == 3
    assert with_regime(pool, e, [(left, left)], False)["events"] == 1
    # Two attempts in the same stratum give one minus 3C2 / 4C2, not 1-(3/4)^2.
    pool["stratum"] = "one"
    pool["hit"] = [False, True, False, False]
    assert summarize(pool, pool.iloc[:2].assign(group=0), "any")["control_rate"] == .5
    assert np.isnan(summarize(pool, e.iloc[:0])["lift_pp"])
    law, chance, draws = matched_null(pool, pool.iloc[:2], np.random.default_rng(1), 100)
    np.testing.assert_allclose(law, [.5, .5, 0])
    assert np.all(chance == .25) and (draws + chance).sum(axis=1).max() == 1


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--clocks", action="store_true")
    mode.add_argument("--audit", action="store_true")
    args = cli.parse_args()
    fixtures()
    if args.self_test:
        print("Synthetic red-team cases passed")
        return
    tapes = clocks()
    if args.clocks:
        print("Signed assessments, clocks and eligibility verified", {k: len(v) for k, v in tapes.items()})
        return
    receipt = json.loads((HERE / "primary_receipt.json").read_text())
    for file in ("primary.csv", "episodes.csv"):
        assert sha256((HERE / file).read_bytes()).hexdigest() == receipt["sha256"][file]
    rows, data = [], {}
    for key, tape in tapes.items():
        parts, data[key] = challenge(key, tape)
        rows.extend(parts)
    tests = calibration(data)
    for row in rows:
        if row["test"] == "first":
            row.update(tests[row["lead"]])
    audit = pd.DataFrame(rows)
    report = report_a(audit)
    audit.to_csv(HERE / "redteam.csv", index=False, float_format="%.12g")
    (HERE / "redteam.md").write_text("\n".join(report))
    print(f"Recorded {len(audit)} primary diagnostics")


if __name__ == "__main__":
    main()
