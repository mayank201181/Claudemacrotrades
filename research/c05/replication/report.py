"""Build the Technicals audit note and findings exclusively from retained evidence."""
import argparse
import csv
import json
import subprocess
from pathlib import Path

import pandas as pd


def revision(folder):
    return subprocess.check_output(["git", "-C", str(folder), "rev-parse", "HEAD"], text=True).strip()


def render(repo, release, out):
    def read(name):
        return json.loads((out/(name+".json")).read_bytes())

    def table(name):
        return pd.read_csv(out/(name+".csv"))

    summary, source, window = [read(name) for name in ("summary","sources","window")]
    counts, measures = summary["totals"], summary["static_checks"]
    steps = summary["inputs"]["steps"]
    calendar, fixed = read("calendar"), read("calendar_fixed")
    holiday, mixed = calendar["holiday"], calendar["partial"]
    assert fixed["holiday"]["outcome"] == "published" and not fixed["partial"]["reappeared"]
    assert all(fixed["units"].values()) and all(all(v.values()) for v in fixed["dst"].values())
    coverage, diffs, groups = [table(name) for name in ("coverage","max_diffs","by_group")]
    events, rolls, overlay, guard = [table(name) for name in
                                    ("direction_exceptions","futures_rolls","overlap","guard")]
    total = counts["D_cuts"] + counts["W_cuts"]
    tests = groups[groups.group.str.contains("_replay")]
    assert tests.checked.sum() == counts["replay_checked"] and tests.different.sum() == counts["replay_different"]
    assert not tests.loc[~tests.group.str.endswith(("A49",".age")), "different"].any()
    assert not coverage[["W_date_mismatches","W_value_mismatches"]].sum().any()
    assert not counts["static_different"] and not source["exceptions"]
    assert not guard.before_close.any() and not guard.wrong_slot.any() and (guard.expected == guard.accepted).all()
    assert set(overlay.asset) == set(guard.asset) == set(rolls.asset)
    exact = pd.DataFrame(source["rank_checks"])
    bad = exact[exact.exact != exact.production]
    rank_error = (bad.exact-bad.production).abs().max()
    assert ((bad.exact<=10) == (bad.production<=10)).all()
    assert not ((exact.production!=exact.oracle) & (exact.exact!=exact.production)).any()
    assert all(r["exact"] == r["production"] for r in source["sma535_boundary_checks"])
    counts3 = sum(v["latest_v_permanent"] for v in window.values())
    counts2 = sum(v["default_vs_one_bar"] for v in window.values())
    brent = overlay.set_index("asset").loc["BRENT"]
    bz = rolls.set_index("asset").loc["BRENT"]
    fix = "astra/c05-audit-fixes"
    findings = [
        ("TA01","high","technicals/audit.py:186",
         "A valid Friday holiday label dated after the Thursday close aborts publication.",
         f"calendar.json, {holiday['daily']} XNYS close, {holiday['weekly']} label, {holiday['outcome']}. "
         "calendar_fixed.json accepts the completed week.",fix),
        ("TA02","high","technicals/data.py:200",
         "One later close-only yield caused incomplete earlier OHLC weeks to reappear in weekly history.",
         f"calendar.json, omitted {mixed['omitted']}. Week ending {mixed['reappeared'][0]} reappears "
         "after appending a later close. calendar_fixed.json excludes it.",fix),
        ("TA03","high","scripts/trendlabels/trendlabels.py:194",
         "A same-date generic futures quote does not establish the same delivery month as the historical series.",
         f"overlap.csv, {brent.as_of} BZ hourly sequence {brent.h1_legs}. HG and SI daily versus hourly "
         "legs differ. guard.csv checks the dated-contract and prior-session tests.",fix),
        ("TA04","medium","site/technicals.js:186",
         "The board implies permanent exclusion once reversed. Only today's opposition suppresses a prior flag. "
         "technicals/indicators.md:15 describes one bar for the two-bar default.",
         f"window.json, {counts3:,}/{total:,} three-bar counts differ under permanent exclusion. "
         f"Default differs from fresh1 on {counts2:,} cuts.","astra/c05-ui + astra/c05-audit-fixes"),
        ("TA05","low","technicals/signals.py:187",
         "Floating point ranks can split equal bandwidths on whole-bp Treasury slopes.",
         f"sources.json, {len(bad)} tied ranks differ by at most {rank_error:.2f} percentile points. "
         "No squeeze classification changes.","astra/c05-research (measurement only)"),
        ("TA06","low","technicals/data.py:130",
         "Brent uses the ICE weekly calendar for a NYMEX financial contract.",
         f"futures_rolls.csv, {bz.vendor} exchange {bz.exchange}. Calendar differences in the sample "
         f"{int(bz.ice_vs_cmes_calendar_diffs)}.","astra/c05-research (measurement only)"),
    ]
    with (out/"findings.csv").open("w",newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id","severity","file:line","what is wrong","evidence","fix PR"])
        w.writerows(findings)

    replay = groups.set_index("group")
    def n(what, field):
        return sum(replay.loc[f"{tf}_{what}.{field}","different"] for tf in ("D","W"))

    def names(rows):
        return ", ".join(sorted(set(rows.asset)))

    def omitted(tf):
        return names(coverage[coverage[tf+"_first"].notna() & coverage[tf+"_snapshot_checked"].isna()])

    def source_total(key):
        return sum(v[key] for v in source["sources"].values())

    def details(tf):
        return " | ".join(f"{replay.loc[tf+'_snapshot.A51.'+key,'different']:,}" for key in
                          ("reading","state","flags","age","duration","text"))

    first = source["sma535_boundary_checks"][0]
    study_changes = events[events.field.str.startswith(("A51.","confluence"))]
    net = diffs.set_index("field").loc["confluence.net"]
    max_net = max(net.D_snapshot_max_abs, net.W_snapshot_max_abs)
    cuts = coverage.groupby("group")[["D_cuts","W_cuts"]].sum().astype(int)
    class_rows = "\n".join(f"| {k} | {d:,} | {w:,} |" for k,d,w in cuts.itertuples(name=None))
    note = f"""# C05 Technicals replication

The baseline publisher and independent calculation agreed on **every A51 reading, state, current flag, duration, text and confluence field** and every A49 live marker, age and risk multiple on identical inputs. [Per-field differences](max_diffs.csv) separate that replay from the direct comparison with the public release at {summary['technical_release']}.

## Identical-input replay

Recomputed {measures['studies']} A51 studies and {measures['signal_rows_per_asset']} A49 rule-direction-timeframe combinations over {steps} full trailing observations per instrument. This gives {counts['D_full_windows']} daily and {counts['W_full_windows']} weekly series. The replay uses the last available native observations through each published cutoff, including stale series, and simulates a fresh functional release on every prefix.

| Group | Daily cuts | Weekly cuts |
|---|---:|---:|
{class_rows}

- **Differences.** {counts['replay_different']:,} of {counts['replay_checked']:,} comparisons differ at public precision. {counts['replay_paired']:,} have observations on both sides. Missingness differs on {counts['replay_missing_mismatch']:,}. Counts include individual flags and whole flag lists, so they are dependent checks.
- **Tie verification.** Exact ranks support the publisher for {len(exact[exact.oracle!=exact.production])} A49 bandwidth rank differences. The other {n('replay','A51.age')} differences are repeated weekly 5/35 cross-down ages off by one bar. A whole-bp comparison on {first['asset']} resolves the {first['date']} tie in the publisher's favour. Separately, the exact calculation finds {len(bad)} ranks where both floating implementations split a tie. Largest impact {rank_error:.2f} percentile points. No squeeze threshold changed. See [source and precision checks](sources.json).
- **Method.** The oracle uses TA-Lib, direct trailing-window arrays, scalar TD and SuperTrend references from the existing independent tests, and its own rule expansion, states, ages, card text and family votes. The comparator calls the original production kernels on each prefix. Calendar eligibility is checked separately. ATR20 on A49 uses Wilder smoothing and the first candle's own range. A51 uses Wilder ATR14 for most distances, ATR10 for Keltner and SuperTrend bands and requires a previous close. TL1 uses arithmetic ATR20. Close-only rows have no synthetic extremes.
- **Source checks.** Rebuilt {source_total('bars'):,} daily observations on {source_total('assets')} instruments from hourly FX, exchange bars and official series. {source_total('different')} differences and {source_total('missing')} missing dates. FX uses 24 hourly slots ending at 17:00 New York. Yahoo's thin-hours convention carried the previous observation in {source_total('quiet_hours'):,} explicitly empty slots, so those slots have no fresh vendor quote. A quote rising means its base appreciated against its terms currency. Yields rise in bp and US slopes subtract the shorter maturity on the same date. See [DST, quote inversion and unit probes](calendar.json).
- **Weekly construction.** {int(coverage.W_reference.sum()):,} reconstructed weeks agree exactly on dates and candles for recovered histories. Both calendar implementations use exchange_calendars where applicable, with a weekday assumption where no venue is configured. Synthetic holiday and mixed-history probes found two baseline failures outside this sample. [Fixed probes](calendar_fixed.json) check both.

## Snapshot comparison

The public branch supplies one release at its tip. Different source vintages, history lengths and retained native candles can alter a date-matched comparison. Original private histories are unavailable. No assertion about archived releases follows from the simulated prefixes.

| A51 differences | Reading | State | Flag list | Flag ages | Duration | Text |
|---|---:|---:|---:|---:|---:|---:|
| D across {counts['D_snapshot_assets']} assets | {details('D')} |
| W across {counts['W_snapshot_assets']} assets | {details('W')} |

Across A49 and A51, {counts['snapshot_different']:,}/{counts['snapshot_checked']:,} comparisons differ, including {counts['snapshot_missing_mismatch']:,} on missingness. All A51 state, current flag and net discrepancies are confined to {names(study_changes)}. Net differs by at most {max_net:g} family. A49 live, age or transition discrepancies occur on {names(events[events.field.str.startswith('A49.')])}. Those sovereign histories were reacquired as wholly official, close-only observations. This is consistent with differences from retained mixed histories. Attribution remains unresolved. Duration and prior flag ages can also depend on archive length. [Directional exceptions](direction_exceptions.csv) identify each affected asset and field.

[Coverage](coverage.csv) gives native cut dates, source and SHA-256 receipts. Daily endpoint comparisons omit {omitted('D')}. The weekly endpoint comparison omits {omitted('W')}. Some FX series have no released weekly endpoint. {int((coverage.status=='no_retrieval').sum())} instruments had no acquired input and {int((coverage.status=='short_history').sum())} had insufficient daily history. A missing retrieval can reflect a source outside this sample.

All {counts['static_checked']:,} [static checks](static_checks.csv) agree on the {measures['assets']} release shards, transposed studies, leaderboards, brief, units, suppressed stale signals, catalogue and frozen statistics. The original A49 trial statistics are frozen inputs. The grading gates were reapplied independently. The smallest available q was {measures['min_q']}, so no row reached the placebo gate. {measures['lookup_rows']['unassessed']:,} rows across {len(measures['no_frozen_lookup'])} assets have no frozen assessment and carry the legacy NO EDGE fallback with missing sample sizes. No new trials were run.

## Futures and release integrity

- [Roll decompositions](futures_rolls.csv) use the unique dated contract matching at least three consecutive trailing daily candles. They measure the strip change as the incoming contract's own change plus its prior-day gap versus the strip. Each component uses the previous arithmetic ATR20. Opposite signs occurred on {names(rolls[rolls.sign_changed])}. The outgoing delivery is independently confirmed for {names(rolls[rolls.outgoing!='unverified'])}. Elsewhere the incoming match supports a possible switch, with the outgoing month or a missing scheduled session unresolved.
- [Hourly overlap](overlap.csv) compares the full 18:00–17:00 New York strip with the daily series over {steps} sessions per contract. High and low comparisons allow relative error 1e-8 and absolute error 1e-10. An hourly last trade can differ from a daily settlement. The trace shows exact hourly OHLC matches to dated contracts, with ? for no complete match. BZ mixes deliveries inside the session. HG and SI hourly and daily months differ.
- The [corrected release guard](guard.csv) accepts provisional observations on {names(guard[guard.accepted])} and withholds {names(guard[~guard.accepted])}. It rejects every early observation and a deliberately altered dated-leg close. The checks apply to the recorded release day. They cannot guarantee the next roll.
- [Window definitions](window.json) compare the actual latest-bar opposition rule with a permanent reset after any intervening reversal. The default counts two bars. [Findings](findings.csv) distinguish implementation changes from measurement-only issues.

## Reproduce

Use baseline `{revision(repo)}`, Technicals release `{revision(release)}`, seed {summary['seed']}, and Python 3.12 with the baseline test dependencies plus TA-Lib=={summary['ta_lib']}. Keep this research directory alongside the baseline code at its repository-relative path. Run from the repository root with D set to the Technicals branch checkout, C to a fresh scratch directory outside Git, and F to the audit-fixes checkout. Reacquired public feeds can revise observations or retire delivery months. Keep raw inputs outside publication paths.

```sh
export PYTHONPATH=.
# D, C and F must be absolute paths
R="$PWD/research/c05/replication"
python research/c05/collect_technicals.py "$D" "$C"
python research/c05/collect_sovereign.py "$D" "$C"
python "$R/compare.py" "$D" "$C/tech" "$C/prefix" --workers 2
python "$R/summarize.py" "$D" "$C/tech" "$C/prefix" "$R"
python "$R/sources.py" "$D" "$C" "$R/sources.json"
python "$R/calendar_probes.py" "$D" "$R/calendar.json"
python "$R/window.py" "$D" "$C/tech" "$R/window.json"
python "$R/futures_rolls.py" "$D" "$C/native" "$R/futures_rolls.csv"
python "$R/overlap.py" "$C" "$D" "$R/futures_rolls.csv" "$R/overlap.csv"
(cd "$F" && python "$R/calendar_probes.py" "$D" "$R/calendar_fixed.json")
(cd "$F" && python "$R/overnight_check.py" "$C" "$D" "$R/overlap.csv" "$R/guard.csv")
python "$R/report.py" "$PWD" "$D" "$R"
```

[Summary](summary.json) records seed, code hashes and build IDs. [Aggregates](by_group.csv) and [field maxima](max_diffs.csv) count null pairs in checked, two observed values in paired, and unilateral nulls in missing_mismatch. Numeric maxima use pairs only. Categorical, boolean and list comparisons use exact mismatch counts and have no numeric maximum.
"""
    (out/"README.md").write_text(note)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("repo","release","out"):
        p.add_argument(key,type=Path)
    args = p.parse_args()
    render(args.repo,args.release,args.out)
