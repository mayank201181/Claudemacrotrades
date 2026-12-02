"""Render the release study from the shipped tables, settings and test evidence."""
import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def rows(filename):
    with (ROOT / filename).open(newline="") as f:
        return list(csv.DictReader(f))


def pct(row, field, places=2):
    return f"{float(row[field]):.{places}f}%"


def signed(row, field):
    return f"{float(row[field]):+.2f}"


def md_table(header, data):
    return "\n".join(["| " + " | ".join(header) + " |", "|"+"|".join("---" for _ in header)+"|"]+
                     ["| "+" | ".join(map(str, row))+" |" for row in data])


def run():
    j=json.loads((ROOT/"comove.json").read_text())
    s, asof=j["settings"],j["as_of"]
    prior=(ROOT/"scripts"/"prior_section.md").read_text().strip()
    partners=rows("best_partners.csv")
    pairs=rows("pair_quadrants.csv")
    examples=j["examples"]["aud_down_cnh_flat"]
    pattern,history=examples["current"],examples["full"]
    audit=json.loads((ROOT/"validation.json").read_text())
    alt=rows("cnh_extra/cnh_sensitivity.csv")
    q=next(r for r in pairs if r['a']=='AUDUSD' and r['b']=='USDCNH' and r['months']=='1')
    def ranked(side, partner): return next(r for r in partners if r['anchor']=='USDCNH'
        and r['anchor_direction']==side and r['partner']==partner)
    def other_source(sample,partner): return next(r for r in alt if r['sample']==sample and
        r['anchor_direction']=='up' and r['partner']==partner)
    krw,try_,thb=ranked('up','USDKRW'),ranked('down','USDTRY'),ranked('down','USDTHB')
    twd_alt,krw_alt=other_source('vendor_full','USDTWD'),other_source('vendor_full','USDKRW')
    krw_mat=other_source('vendor_matched','USDKRW')
    n=len(j["assets"])
    num_pairs=len(pairs)//len(s["months"])
    statuses=Counter(r["status"] for r in pairs)
    group=Counter((r["category"],r["status"]) for r in rows("checks.csv"))
    sources={r["symbol"]:r for r in rows("sources.csv")}
    all_alerts=rows("unusual_now.csv")
    overlap=[r for r in rows("overlap_sensitivity.csv") if r["group"]=="unusual_now"]
    pass_overlap=sum(float(r["nonoverlap_rarity_pct"])>=s['unusual_min_pct'] for r in overlap)
    # Keep source-sensitive counts and presentation denominators externally inspectable.
    evidence=dict(assets=n,ordered_pairs=num_pairs,pair_windows=len(pairs),as_of=asof,
        statuses=dict(statuses),anchor_rows=len(partners),unusual_rows=len(all_alerts),
        checks_by_category={f"{k}/{v}":c for (k,v),c in group.items()},
        overlap_alerts=len(overlap),overlap_above_cutoff=pass_overlap,
        cutoff_min=s['unusual_min_pct'],lookup_example={"a":"AUDUSD","b":"USDCNH","months":1})
    (ROOT/"study_facts.json").write_text(json.dumps(evidence,indent=2)+"\n")
    table=md_table(["Anchor","Top partner","Joint / independent, full","Joint / independent, recent"],
        [(r['anchor']+" "+r['anchor_direction'],r['partner']+" "+r['partner_direction'],
          pct(r,'joint_full_pct')+" / "+pct(r,'independent_full_pct'),
          pct(r,'joint_3y_pct')+" / "+pct(r,'independent_3y_pct'))
          for r in partners if r['rank']=='1'])
    alert_table=md_table(["Window ending","Pair and observed moves","Rarity percentile"],
        [(r['end']+" · "+r['months']+"M",
        f"{r['a']} {signed(r,'move_a')}{r['unit_a']} / {r['b']} {signed(r,'move_b')}{r['unit_b']}",
         f"{float(r['rarity_pct']):.2f}") for r in all_alerts[:3]])
    top=all_alerts[0]
    check_live=group['live_price','PASS']; check_stats=group['analytic_cell','PASS']
    live_secs=audit['live_workflow_local']['total_seconds']
    offline_secs=audit['offline_run']['total_seconds']
    repeats=audit['identical_analytics']
    text=f"""# Directional co-movement monitor

**USD/CNH up pairs best with USD/KRW up once the onshore renminbi is set aside.** Their {s['best_months']}M joint hit rate was {pct(krw,'joint_full_pct')} against {pct(krw,'independent_full_pct')} under independence. Over the latest three years those figures fell to {pct(krw,'joint_3y_pct')} and {pct(krw,'independent_3y_pct')}. For USD/CNH down, USD/THB down offers the clearer dependence result.

**The snapshot uses published marks through {asof}.** Every observation uses its publisher’s own date. The latest common date for the AUD/USD–USD/CNH example was {q['end']}. The ranks describe terminal outcomes under historical spot and yield moves. A dealer premium, implied correlation, forward levels and settlement conventions are needed to evaluate value.

{prior}

## Partner selection

Both legs must pass their own {s['best_sd']} standard-deviation strike in the chosen direction over {s['best_months']} calendar months. The ranking uses joint hits divided by all eligible matched windows. The recent column keeps the full-history choice of partner direction.

{table}

- **Renminbi overlap.** CNY and CNH express much of the same underlying currency exposure. USD/KRW up ranks {krw['rank']} for USD/CNH up, with a full-history gain of {float(krw['gain_full_pp']):.2f} percentage points over independence. Its recent gain was {float(krw['gain_3y_pp']):.2f} points. On identical windows with an alternative vendor CNH close, the joint rate was {pct(krw_mat,'joint_pct')}. Extending that vendor series back to {rows('cnh_extra/source.csv')[0]['first_date']} raises USD/TWD to rank {twd_alt['rank']} at {pct(twd_alt,'joint_pct')}, ahead of USD/KRW at {pct(krw_alt,'joint_pct')}. The ordering outside CNY depends on the starting sample.
- **High marginal frequency.** For USD/CNH down, USD/TRY up ranks {try_['rank']} at {pct(try_,'joint_full_pct')}, barely above its {pct(try_,'independent_full_pct')} benchmark. USD/THB down ranks {thb['rank']} at {pct(thb,'joint_full_pct')} against {pct(thb,'independent_full_pct')}. Its pairing gain was {float(thb['gain_full_pp']):.2f} points over the full history and {float(thb['gain_3y_pp']):.2f} points recently.
- **Comparison discipline.** Each partner has its own eligible dates. A candidate with a later start can move up the table because it misses an earlier regime. Check the first and last window-end dates and both marginal hit rates in `best_partners.csv`. The recent sample sits within full history and shares the selected direction. Daily windows overlap, so their counts overstate the number of independent market episodes.

## AUD down with CNH flat

From {pattern['start']} to {pattern['end']}, AUD/USD moved **{signed(pattern,'move_a')}%** ({signed(pattern,'z_a')}σ) and USD/CNH moved **{signed(pattern,'move_b')}%** ({signed(pattern,'z_b')}σ). Their location in the joint distribution was at the **{float(q['rarity_pct']):.1f}th rarity percentile**.

The broader pattern of AUD down with USD/CNH flat occurred in {history['joint_count']:,} of {history['n']:,} prior monthly windows ({pct(history,'joint_pct')}). Independence implies {pct(history,'independent_pct')}. Conditional on AUD being down, USD/CNH was flat {pct(history,'b_given_a_pct')} of the time. The size of the AUD fall explains why this particular observation stood out even though the broad pattern recurred. Here, flat means an absolute standardized move at or below {s['near_flat_abs_z']}σ. Beyond that band the sign determines up or down.

## Unusual now

{alert_table}

The screen picks each unordered pair’s higher eligible rarity at the monthly or quarterly horizon. After excluding reference windows that overlap the window under test for each neighbor search, {pass_overlap} of the {len(overlap)} published alerts remained above the {s['unusual_min_pct']}th percentile. Several alerts can reflect the same currency move. A multiple-pair screen and the choice between tenors make the percentiles descriptive. The maximum empirical rank means the observed point had the largest neighbor distance under the specified calculation.

## Coverage, marks and methods

- The payload holds {n} instruments, {num_pairs:,} ordered pairs and {len(pairs):,} pair-window records. The requested terminal windows are {', '.join(str(m)+'M' for m in s['months'])}. Inputs before {s['history_start']} supply volatility warm-up. Every historical window starts on or after that date. A late start is visible in each pair’s first eligible end.
- NY Fed H.10 marks are noon New York spot observations published in weekly batches. These base pairs and their derived crosses end on {sources['AUDUSD']['last_date']}. Offshore USD/CNH uses the Bank of England’s London-noon input to the IMF SDR basket, from {sources['USDCNH']['first_date']} through {sources['USDCNH']['last_date']}. The UK observation-day screen omits some IMF dates. The IMF can use backup contributors and does not identify them day by day. The supplemental vendor CNH series has an unconfirmed closing clock. No CNH history is backfilled with CNY.
- Equity and vol rows use cash index levels. XAU/USD is a vendor spot composite with an unverified closing clock. WTI, Brent and Henry Hub are physical spot assessments. EU10Y is the ECB AAA euro-area zero-coupon yield, distinct from a Bund benchmark. The assets share dates but can be marked hours apart. Confirm both contractual fixing times before requesting a price.
- Both legs use the same observed end date and the last common observed start on or before the calendar-month anniversary, with at most {s['max_gap_days']} days of rollback. No marks are carried across holidays. At least {round(100*s['min_native_window_coverage'])}% of nominal sessions are required for each leg over the window. Price moves are simple percentages. A yield move is the difference of two yield levels in percent, converted to bp.
- Volatility uses the sample standard deviation of native daily percentage moves, or daily bp changes, over the trailing {s['vol_calendar_days']} calendar days through the start date. At least {s['min_native_daily_changes']} changes are required. Scale by the square root of {s['nominal_sessions_per_month']} times the number of months. This is a square-root-of-time estimate of window SD. Mean reversion can make it differ materially from the empirical dispersion of terminal moves, particularly for vol indices.
- Dual hit rates use standardized moves at or beyond {s['strikes_sd'][0]}σ or {s['strikes_sd'][1]}σ in each sign combination. The independence baseline multiplies the two empirical marginal probabilities on the exact same windows. The quadrant columns use strict signs of raw moves. `zero_pct` counts an exact zero on either leg. Crosses use same-date, same-fixing USD inputs, including USD/JPY divided by USD/CAD for CAD/JPY.
- Joint rarity uses Euclidean distance in the two signed standardized moves. The current point’s distance to its {s['rarity_neighbors']}th nearest historical neighbor is ranked against the same leave-one-out distances for prior points, with midranks for ties. The current window is excluded throughout. It can identify a nearly flat leg alongside a large move in the other.
- Every row reports its last usable common end and age in calendar days. The snapshot has {statuses['stale']} stale pair-window records. A pair older than {s['max_gap_days']} days cannot enter the unusual table. Historical partner tables still display their observation dates. Windows containing a nonpositive price, including WTI around its negative spot observation, are excluded. Gaps longer than the rollback limit are excluded from daily vol.

## Validation and daily use

{check_live} distinct prices were re-read from live sources. An independent scalar implementation reproduced {check_stats} published statistics. All {group['cross_arithmetic','PASS']} cross identities passed. A fresh offline build reproduced {repeats} dashboard and source files byte for byte. The live job including source downloads and structural checks took {live_secs:.1f} seconds in this Linux environment. Frozen-input replay took {offline_secs:.1f} seconds. GitHub-hosted runtime remains unmeasured.

From the unzipped project root, install `requirements.txt` into Python {audit['python_major_minor']}, and run the commands below.

```sh
python -m pip install -r requirements.txt
python scripts/daily.py --out replay --compare . --keep-series observations
python scripts/daily.py --refresh --out current
```

For another database, supply one `SYMBOL.csv` per base asset with `date,close` and a matching source catalog. The loader ignores optional high and low. Preserve quote orientation, clock, units and genuine observation dates. Run `python scripts/daily.py --raw YOUR_SERIES --source-map YOUR_CATALOG.csv --out current`. `scripts/series.py` contains the loader and cross formulas. Preserve the workflow path when placing the package in a repository. It is configured for {audit['scheduled_sgt']} Singapore, with read-only repository permissions and no data API keys. Each successful run publishes a GitHub Actions artifact containing the dashboard files. A failed source or validation stops publication.

`comove.json` exposes asset units and dates, ordered-pair rows, the anchor list, ranked partner and unusual tables, and the AUD/CNH pattern example. Each table stores column names once, followed by row arrays. `scripts/lookup.mjs` supports ordered lookup and filtering current pairs by state. The following command queries historical pattern frequencies for any named pair.

```sh
python scripts/pattern.py --raw observations --sources replay/sources.csv --as-of {asof} --a AUDUSD --b USDCNH --months {examples['months']} --a-state down --b-state flat
```

`checks.csv` records the observations, endpoints, numerical errors and offline hashes. `sources.csv` records the actual source, quote convention, coverage and series hash. The package manifest covers every other archive member. A rerun against live data can change historical values if a publisher revises its series.
"""
    (ROOT/"study.md").write_text(text,encoding="utf-8")


if __name__ == "__main__":
    run()
