"""Generate the reviewer notes and reproducible findings from the derived tables."""
import argparse
import csv
import datetime as dt
import json
import subprocess
from itertools import combinations
from pathlib import Path

import pandas as pd

from collect_policy import policy_url
from reconcile import KEYS
from tm1_check import window


def sha(path):
    return subprocess.check_output(["git", "-C", path, "rev-parse", "HEAD"], text=True).strip()


def fraction(n, total):
    return f"{n:,.0f}/{total:,.0f} ({100*n/total:.2f}%)"


def generate(repo, data, out):
    def read(name):
        return pd.read_csv(out/(name+".csv"))
    def names(x):
        return ", ".join(x.asset)

    labels = json.loads((data/"trend-data/labels.json").read_text())
    a51 = json.loads((data/"technicals-data/indicators.json").read_text())
    start, end = window(labels)
    stress = json.loads((out/"stress.json").read_text())
    x, d, a = map(read, ("states","disagreement","attribution"))
    t, v, sess, meds = map(read, ("tl1_diffs","tm1_diffs","sessions","er_median"))
    sup, clocks = map(read, ("supplemental","clock"))
    tl = x[x.TL1_id.notna()]
    rates = a[a.wrong_rate_sign_diff.notna()]
    prompt = x[x.A58_scope=="prompt"]
    gaps = prompt[prompt.A51_replay=="short_or_missing"]
    prefix = t[t.scope=="prefix"].set_index("field")
    actual = t[t.scope=="published"].set_index("field")
    n = prefix.loc["row.primary","n"]
    assert len(tl)==labels["n_assets"] and len(x)==len(a51["assets"])
    assert len(x)==x.asset.nunique() and x.asset.equals(d.asset)
    assert len(tl)>=30 and n==len(tl)*60 and prefix.different.sum()==0
    assert not actual.loc[["rows.primary","rows.short","rows.momentum","rows.history.m","rows.read"],"different"].any()
    assert d.FA_diff.sum()==0 and (v.filter(regex='^max_delta_').max()==0).all() and v.state_differences.sum()==0
    assert a.fast_diff.sum()==a[["hysteresis_only","bars_only","both"]].sum().sum()==d.SF_diff.sum()
    assert not (x.TM1_id.notna() & (x.TM1_status!="public_replay_only")).any()
    # TM1's six commodity models use ETFs. Three of these ETFs also have A51 rows.
    # Keep all per-instrument rows, omit duplicate appearances from M headline only.
    m_unique=x.TM1_id.isna()|x.TL1_id.notna()
    assert x.loc[m_unique,"TM1_id"].count()==x.TM1_id.nunique()==len(v)
    table=[]
    for i,j in combinations(KEYS,2):
        k=i+j
        y = d[m_unique] if i=="M" else d
        assert (y[k+"_n"].fillna(0)>=y[k+"_diff"].fillna(0)).all()
        table.append(f'| {i} / {j} | {y[k+"_n"].count()} | {fraction(y[k+"_diff"].sum(), y[k+"_n"].sum())} |')
    results="\n".join(table)
    live_lag=(tl.TL1_last!=tl.last_bar_date).sum()
    sb=actual[actual.different>0]
    changes="\n".join(f"| `{k}` | {int(r.different)}/{int(r.n)} | {r.max_abs_diff:.8g} |" for k,r in sb.iterrows())
    clocks_fx=clocks[clocks.asset=="USDCNH"].iloc[0]
    skipped=", ".join(f"{r.asset} {int(r.no_final_hour)}" for r in sess.itertuples() if r.no_final_hour>0)
    total = a.sum(numeric_only=True)
    replayed = x[x.A51_replay != "short_or_missing"]
    dir_diff = (tl.TL1_short!=tl.A51_fast).sum()
    detail = json.loads((out/"tm1_coverage.json").read_text())
    fields = read("tm1_fields").set_index("field")
    counts = fields.n
    assert counts.sum() == detail["n_checked"]
    assert fields.different.sum() == detail["mismatches"] == 0
    assert len(v) == detail["n_assets"] and min(detail["distinct_sessions"].values()) >= 60
    assert counts["states.state"] == len(v)*detail["n_runs"] == counts["forecasts.rows.trend"]
    assert counts["events.event_type"] == sum(detail["events_by_kind"].values())
    assert counts["machine.FORECAST.combined"] == counts["states.state"]
    assert sum(detail["statuses"].values()) == counts["states.state"]
    policy_date = dt.datetime.fromisoformat(detail["anchor_utc"]).date()
    coverage = detail["policy_coverage"]
    assert len(coverage) == detail["n_policy_areas"]
    caveat = ""
    if coverage:
        area, oldest = min(coverage.items(), key=lambda item: item[1]["last"])
        age = (policy_date - dt.date.fromisoformat(oldest["last"])).days
        caveat = (f'The oldest final observation was {area} on {oldest["last"]}, {age} calendar days before '
                  f'{policy_date}. TM1 uses the latest available observations without a per-area recency check. '
                  'An observation gap does not itself establish a policy change.')
    missing_areas = ", ".join(detail["missing_areas"]) or "none"
    machine_count = counts[counts.index.str.startswith("machine.")].sum()
    table_rows = []
    for section, main in (("meta", "run_date"), ("states", "state"), ("events", "event_type"),
                          ("barriers", "pair"), ("forecasts", "rows.trend")):
        largest = detail["maxima"][section]
        table_rows.append(f'| {section} | {counts[section+"."+main]:,} | {largest:.4g} |')
    detail_table = "\n".join(table_rows)

    (out/"README.md").write_text(f"""# C05 trend reconciliation and independent TL1 audit

Use TL1 primary for the medium horizon and TL1 short for the buffered short horizon, subject to a verified session close. Keep A51 5/35 for the raw cross, A51 50/200 for the slower regime and TM1 for its existing ensemble consumers. A58 and A51 5/35 encode the same underlying trend comparison. Count them once. This is a proposed reading convention only.

- The latest published TL1 short and A51 5/35 signs differ for {dir_diff}/{len(tl)} mapped instruments. Their observation dates differ for {live_lag}. The last common date per pair is in [attribution.csv](attribution.csv).
- On aligned sessions the short definitions disagree on **{fraction(total.fast_diff,total.fast_n)}**. The TL1 buffer alone explains {total.hysteresis_only:,.0f} disagreements and different input bars alone explain {total.bars_only:,.0f}. Both effects contributed on {total.both:,.0f} date and offset on {total.offset:,.0f} others. The decomposition inserts the unbuffered 5/35 sign on the TL1 closes between the two signs.
- The public-input TM1 replay disagrees with TL1 primary on **{fraction(d.MP_diff.sum(),d.MP_n.sum())}** and with TL1 short on **{fraction(d.MS_diff.sum(),d.MS_n.sum())}**. The private TM1 rows, symbol overrides and fallback decisions are unobserved. No live service or SQL was used.
- TL1 prefix tests reproduced every label and all numeric fields within tolerance on {n:,} asset sessions. Direct comparison with the published snapshot has continuous-field exceptions below.

## Reading the evidence

The [state table](states.csv) starts from all {len(x)} A51 rows. Its A51 and TL1 signs are the actual published labels. TM1 is an offline replay. A58 is the requested as-quoted trend formula in the A58 task specification. Its historical archive is unavailable. The separate `A58_implied_at_A51` column reports only the algebraic implication of a published A51 5/35 state. It never enters a historical comparison.

Each source has its own cutoff, observation date and lag. The unprefixed ones belong to A51. TM1 and A58 cutoffs mark the public inputs used in the replay. TM1 lag uses the pinned TL1 clock for the mapped market. The three A51 ETF rows with TM1 mappings are retained for inspection, and each TM1 model enters the aggregate table once via the TL1 mapping. The two retained German yields come from the A51 indicator snapshot, even where the A49 index is unavailable.

[Pairwise counts](disagreement.csv) cover ({start}, {end}] in New York session dates. Each pair uses only exact common dates after warmup. A three-state comparison treats neutral versus directional as disagreement. A missing observation contributes no denominator. Short histories, especially hourly FX after the 252-session TM1 warmup, have less than two years of effective overlap. `available` lists replayable definitions, `matched_n` uses their full intersection and `any_diff_pct` counts days with at least two different directions on that intersection. Coverage differs by asset.

| Key | Measurement and orientation |
|---|---|
| M | TM1 signed state. Combine MA, time-series momentum and carried channel breaks with equal weights and the TM1 neutral band. Merge ordinary and strong directions. Preserve literal state in `TM1_raw`. |
| P | TL1 arithmetic SMA20 minus SMA100, sign only. |
| S | TL1 arithmetic SMA5 minus SMA35 with a half ATR20 buffer in FX and a quarter elsewhere. Carry the prior side inside the band. ATR20 averages true ranges arithmetically. Close-only yields use absolute daily differences. |
| F | A51 daily arithmetic 5/35 direction. Wilder ATR14 scales the displayed spread without changing its sign. |
| L | A51 daily 50/200 direction. |
| A | A58 T(5,35,SMA), independently evaluated as six times the latest five-session sum versus the preceding thirty-session sum. Decimal recheck around ties. A58 counts the cross day as age zero. TL1 starts at one. |

| Pair | Assets | Differing dates / common dates |
|---|---:|---:|
{results}

### Where disagreements come from

- **Sign and units.** Positive means a higher quoted pair or yield. USD/xxx up represents USD strength and xxx/USD up represents USD weakness. TM1 computes on minus the yield in bp. Compare its rate states with the opposite sign. Reading raw TM1 as yield-up would give {fraction(rates.wrong_rate_sign_diff.sum(),rates.slow_n.sum())} differences against primary, versus {fraction(rates.tm_vs_primary.sum(),rates.slow_n.sum())} after normalization. TL1 par yields use percentage points and the Technicals rate inputs use bp. Positive rescaling preserves these signs.
- **Model versus data.** On identical TL1 inputs the full TM1 ensemble differs from primary on {fraction(total.same_input_ensemble_vs_primary,total.slow_n)}. Restricting TM1 to its own 20/100 component gives {fraction(total.same_input_middle_vs_primary,total.slow_n)} from log versus arithmetic averaging and TM1 tie tolerance. Moving that full ensemble from the TL1 bars to the TM1 replay inputs changes {fraction(total.source_sensitivity,total.slow_n)}. These counterfactuals can overlap.
- **Instrument.** TM1 uses adjusted USO, BNO, UNG, GLD, SLV and CPER for the corresponding TL1 front contracts. ETF return, adjustment, holiday, underlying future and roll can differ. A51 CSI300 is cash, TL1 uses a rescaled 510300.SS history, and the public TM1 proxy uses that ETF without assuming the live symbol override. US Treasury par yields proxy the four FRED downloads that returned HTTP 503. They cannot verify a FRED vintage.
- **Clock.** Every desk FX bar in the main table is built from hourly observations on the New York roll. TM1 legacy USDINR and USDIDR daily bars were excluded and USDCNH uses the NY clock in the table. [clock.csv](clock.csv) separately changes only the hourly sampling convention to the first London hour before 03:00. USDCNH's documented legacy clock changes {fraction(clocks_fx.changed,clocks_fx.n)} ensemble signs. INR and IDR are timing sensitivities only. A51 and TL1 also differ in holiday handling and whether a same-day regular quote supplements a missing daily close. A Yahoo daily futures quote after the evening reopening can refer to a new session. Matching date stamps do not establish identical prices.

### Coverage

{len(replayed)} rows have enough recovered inputs for A51 and A58 signs. {int((x.A51_replay=="agrees").sum())} agree at the published cutoff and {int((x.A51_replay=="date_gap").sum())} end earlier ({names(x[x.A51_replay=="date_gap"])}). The A58 task universe covers {len(prompt)} rows here, with unavailable histories for {names(gaps)}. All other A51 rows are marked `extension`. Among all rows the unavailable histories are {names(x[x.A51_replay=="short_or_missing"])}. The mapped TL1 series without comparable A51 history is {names(tl[tl.A51_replay=="short_or_missing"])}.

[Supplemental checks](supplemental.csv) accepted {int(sup.accepted.sum())}/{len(sup)} candidates only after the market identity and date matched, plus the rounded published RSI14, both MA directions and both durations. This checks the endpoint. It cannot certify every auction in a historical hourly proxy. German sovereign, local swaps and MOVE lack verified accessible archives in this environment. A rejected alternative never replaces the desk source.

## Independent checks

- [tl1_diffs.csv](tl1_diffs.csv) separates baseline code rerun on each recovered prefix from direct snapshot checks. The latter cover {actual.loc["rows.history.d","n"]:,} dated history entries plus all latest rows, changes, reversals, freshness and the text report. The original release provides only its last thirty state observations. Historical publisher checks rebuild the last sixty prefixes per instrument using the original build routine and each observation's local evening cutoff. Input identity and source metadata come from the same source capture. Independent logic uses rolling windows, vectorized crossings and a separate momentum recursion.
- The largest absolute numerical gap on those identical prefixes is {prefix.max_abs_diff.max():.8g} at a tolerance of 1e-10. For the published release, the exact input vintage is unavailable. The differing fields are listed here and by asset in [tl1_exceptions.csv](tl1_exceptions.csv). No directional label, state history or report mismatch occurred. Reacquisition and different usable history lengths can change these quantities. Attribution to any one vendor revision cannot be established.

| Published field | Differences | Max absolute difference |
|---|---:|---:|
{changes}

- [sessions.csv](sessions.csv) separately rebuckets the source hourly observations. {int(sess.independent_hlc_diffs.sum())} baseline H/L/C discrepancies occurred. Sessions missing the final New York hour by asset were {skipped}. Of {int(sess.no_final_hour.count()*60)} FX sessions, {int(sess.weekend_print.sum())} included prints during the Friday 17:00 to Sunday 17:00 closure. Excluding them changes {int(sess.weekend_hlc_changes.sum())} candles. Comparing the baseline expected dates to venue calendars found {int(sess.open_skipped.sum())} skipped opens and {int(sess.closed_expected.sum())} expected closures in the sampled spans. Brent BZ=F uses the NYMEX calendar.
- [er_median.csv](er_median.csv) compares TL1's documented field name with the conventional even-sample median. [stress.json](stress.json) records seed {stress["seed"]} and deterministic counterexamples. Appending a close-only suffix changed {stress["changed_momentum"]}/{stress["historical_rows"]} earlier momentum states under the pinned code. Uniform histories avoid this defect.
- [tm1_diffs.csv](tm1_diffs.csv) checks the independent Python state, score and components against the untouched pure TypeScript implementation on {v.n.sum():,} instrument dates across {len(v)} assets. All state differences and numerical maxima were zero. The exercise covers the state ensemble, separate from the Carver sizing forecasts.

### Detailed TM1 replay

The [field comparison](tm1_fields.csv) adds status, age, lag, volatility, stretch, events, FX barriers and Carver calculations to the ensemble check. The [coverage receipt](tm1_coverage.json) includes every instrument's last 60 observations. The union of their session dates produces {detail["n_runs"]} pseudo-runs at the TL1 reference time of day from {detail["from_utc"]} through {detail["through_utc"]}. A closed venue can have the same observation on consecutive runs, so these row counts include repeats.

| Section | Rows | Largest absolute difference |
|---|---:|---:|
{detail_table}

The Python and TypeScript outputs had {detail["mismatches"]:,} differences in {detail["n_checked"]:,} field comparisons, including nulls. Numerical tolerance was {detail["tolerance"]:g}. This includes {machine_count:,} exact formatted string comparisons for META, STATE, EVENT, BARRIER and FORECAST. The per-field table leaves the numerical maximum blank for strings and all-null fields. Python uses rolling windows, an independent EW variance seed, a separate pooled correlation calculation and the complementary error function for touch probabilities. The test takes configured hit-rate and multiplier tables as fixed parameters. It verifies their use without re-estimating them.

[BIS WS_CBPOL]({policy_url(policy_date)}) supplied {detail["n_policy_areas"]} policy-rate areas. Missing area codes were {missing_areas}. {caveat}

Both implementations selected observations dated no later than each cutoff. There were {fields.observed["forecasts.rows.carry"]:,} non-null carry calculations and {fields.observed["forecasts.rows.trend"]:,} non-null trends. An absent rate leaves FX carry blank. These inputs are later data vintages with no guarantee of historical publication timing. The fixed inputs, proxies and NY17 convention above validate the arithmetic only. No live monitor rows or private histories were accessed.

## Reproduce

Pinned main `{sha(repo)}`, trend-data `{sha(data/"trend-data")}`, technicals-data `{sha(data/"technicals-data")}`. Use Python 3.12 with the baseline research dependencies, pandas, NumPy, holidays and exchange_calendars, plus Node 24 for the pure TypeScript differential. Set T to a checkout of pinned main, D to the directory containing the two branch checkouts and C to working storage outside all checkouts. Start here in the reconciliation directory. Public endpoints can revise observations, restrict access or retire data.

```sh
python collect_tl1.py --repo "$T" --labels "$D/trend-data/labels.json" --cache "$C/tl1"
python collect_tm1.py --repo "$T" --labels "$D/trend-data/labels.json" --cache "$C/tm1"
python collect_policy.py --labels "$D/trend-data/labels.json" --cache "$C/tm1-policy"
R="$PWD/.."
(cd "$T" && PYTHONPATH=. python "$R/collect_technicals.py" "$D/technicals-data" "$C")
(cd "$T" && PYTHONPATH=. python "$R/collect_sovereign.py" "$D/technicals-data" "$C")
python collect_extra.py --repo "$T" --cache "$C" --data "$D/technicals-data"
python tl1_check.py --repo "$T" --cache "$C/tl1" --release "$D/trend-data" --out .
python session_check.py --repo "$T" --cache "$C/tl1" --out .
python tm1_check.py --repo "$T" --cache "$C" --release "$D/trend-data" --out .
python tm1_detail.py --repo "$T" --cache "$C" --release "$D/trend-data" --out .
python reconcile.py --repo "$T" --cache "$C" --data "$D" --out .
python stress.py --repo "$T" --cache "$C/tl1" --release "$D/trend-data" --out .
python report.py --repo "$T" --data "$D" --out .
```

## New summary checks

[check_summary.py](check_summary.py) checks the new E1 code separately. It independently computes true ranges, extension and volatility ranks, A51-style RSI ranks, spell ages, range position and completed calendar periods. It also checks CFTC and laggard orientation, label parity and the confluence changes against fresh evaluations of truncated histories. The [counts](summary_checks.json) include checks for correctly missing fields on short inputs.

[check_ladder.py](check_ladder.py) tests the E2 ladder by applying a single hypothetical next quote between successive rungs and beyond the outermost rung. It compares every model direction and the entire cumulative reversal set, then varies that quote on both sides of the delayed 12-1 boundary. [Coverage](ladder_checks.json) separates latest-sixty-session replays from seeded synthetic paths with missing ranges, signed observations and ties.

Set I to an assembled C05 checkout and P to a private scratch directory outside source control. Reuse the public inputs above.

```sh
(cd "$I" && PYTHONPATH=. python "$R/verify_pipeline.py" "$C" "$D" "$P")
PYTHONPATH="$I" python check_summary.py --cache "$C" --data "$D" --demo "$P" --out summary_checks.json
PYTHONPATH="$I" python check_ladder.py --cache "$C" --data "$D" --demo "$P" --out ladder_checks.json
```
""")

    tl_file = "scripts/trendlabels/trendlabels.py"
    def line(file, term):
        found = [i for i, s in enumerate((repo/file).read_text().splitlines(),1) if term in s]
        assert len(found)==1, (term,found)
        return f"{file}:{found[0]}"

    findings = [
        ("R01","high",line(tl_file,"close_only = all("),"Final 30-bar mode selects prior extrema for the whole path, so adding close-only observations rewrites historical momentum.",
         f"stress.json, {stress['changed_momentum']}/{stress['historical_rows']} earlier labels change after a synthetic close-only suffix.","astra/c05-audit-fixes"),
        ("R02","medium",line(tl_file,'out.append(f"primary trend (MA20'),"An exact primary tie is announced as a downward flip, also on the short-flip context.",
         f"stress.json, primary=0 yields {stress['flat_primary_changes'][-1]!r}.","astra/c05-audit-fixes"),
        ("R03","low",line(tl_file,"er_med = sorted("),"ER60_median selects the upper central value for even histories. Document this convention to preserve the live field.",
         f"er_median.csv, {meds.median_changes.sum():,}/{meds.observations.sum():,} comparisons differ from the arithmetic median, {meds.read_changes.sum()} tag changes.","astra/c05-research (documented only)"),
        ("R04","medium",line("site/trend.js","TM1 (slow, 2 weeks"),"The TL1 tooltip combines a yield-up legend with TM1 bond-price-up states and front futures with TM1 ETF proxies.",
         f"attribution.csv, {int(rates.wrong_rate_sign_diff.sum()):,} rate disagreements if taken literally versus {int(rates.tm_vs_primary.sum()):,} normalized. TM1 is a public-input replay.","astra/c05-ui"),
    ]
    with (out/"audit_findings.csv").open("w") as fp:
        w=csv.writer(fp,lineterminator="\n")
        w.writerow(["id","severity","file:line","what is wrong","evidence","fix PR"])
        w.writerows(findings)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("repo","data","out"):
        p.add_argument("--"+key,required=True,type=Path)
    generate(**vars(p.parse_args()))
