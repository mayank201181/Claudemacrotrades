# D10b reproducibility | 24 December 2026

The [verdict](../verdict.md) uses the [frozen rules](../rules.md) committed at 4d2abc22ccc6f9d014ef42923e5b5e5018e86056 before computing the tests. The last completed mark is 23 Dec 2026. The 24 Dec entry is prospective. All files here are public-source research outputs or code.

## Recheck the published test offline

From research/d10b, with Python 3.12 and [these dependencies](requirements.txt), run the following commands.

```sh
python code/inference.py
python code/check.py
```

The first command needs just NumPy, pandas and the checked-in CSVs. The second checks the report and its calculations, including an independent simulation from [the W1 scores](w1_scores.csv), SciPy BH, an SVD of the common panel and the Brownian probabilities. If Pandoc is installed it also parses the five GitHub Markdown tables and two figures. The test needs no login, network, data-branch checkout or live price service.

## Rebuild from source

The pinned inputs are [D10 topic 6, PR 942](https://github.com/mayank201181/Claudemacrotrades/tree/b02281d02cef6b4d55212afa5a958dc34f024bd7/research/d10/code) and its [C12 dependency](https://github.com/mayank201181/Claudemacrotrades/tree/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code). Fetch those objects from the public repository if missing. In research/d10b, use a writable external cache.

```sh
git fetch --depth=1 origin b02281d02cef6b4d55212afa5a958dc34f024bd7 ba4d863e9534369c48c5da76053eee7df9c95d18
python -m pip install -r code/requirements.txt
export D10B_CACHE="/workspace/scratch/d10b"
bash code/rebuild.sh
```

[Public HTTP receipts](sources.csv) list the exact URLs, UTC retrieval times and byte digests. The script caches successful responses and never follows redirects. It stops on a blocked input. Historical intraday endpoints can expire and public payloads can change, including live metadata. The original cache bypasses redownloads. The rebuild stops before recomputing if a URL, status, size or byte digest differs from the snapshot. No raw archives are distributed here. The score panel provides a stable inference replay.

## What is in each table

- [Ranking](ranking.csv) includes both halves, matching close and residual gaps, sample sizes, marks, carry, the current split buckets and nearest-five counts. [Tests](tests.csv) gives exceedances, p, q, controls and two years removed. Rank is descending minimum of full, early, late and residual excess gaps. The grade tests W1 range evidence. DXY has no self-hedge and is unranked in economic terms.
- [Eligible and excluded dates](coverage.csv) has one row per attempted pair, window and year. [Events](events.csv) contains every eligible path with the two extrema, end price, state and first side. [Windows](windows.csv) summarizes end returns, adverse moves, first touches and gaps. [Touches](touches.csv) gives integer numerators, both, neither and percentages at every fixed and scaled distance, including December legs and January. Negative L or H in events means that the entire subsequent path stayed on the opposite side of entry.
- [Current marks](targets.csv), [setups and rates](context.md), [nearest entries](nearest.csv), [splits](splits.csv) and [current membership](state_map.csv) show which historical rows correspond to the last available state. The splits use separate marginal conditions. Other starts are restricted to the relevant state. A blank statistic with n=0 means no usable observations. Net counts are direct futures positions. The 21 Dec report was public on 23 Dec.
- [W1 input scores](w1_scores.csv) are +1 for lower only, −1 for higher only and 0 for both or neither. A blank means ineligible. [Per-year controls](w1_controls.csv) and [draw support](null_support.csv) permit exact reclassification. Common dates are an intersection by year. They number 47–221 and can be seasonally uneven. The observed benchmark is still each pair’s full D10 pool. Controls overlap. The permutation addresses date and pair selection only within this specified family.
- [Correlations](correlations.csv) use paired start years and show each n. [Factor summary](diagnostics.json) and [loadings](loadings.csv) use the same seven complete years for 17 bilateral pairs. [Hedges](hedge.csv) include residual W1 returns by year, matched counts, betas and closing barriers. [The W2 comparator](walk.csv) uses an arithmetic walk at recent realized volatility. [Annual rates](rates.csv) have individual dates and age in days.

## Data lineage and material limits

- [D10's saved events](https://github.com/mayank201181/Claudemacrotrades/blob/b02281d02cef6b4d55212afa5a958dc34f024bd7/research/d10/code/t06_events.csv) and targets are authoritative for all 11 common pairs including the original six Asian pairs. The program reuses t06.clock, calendar, paths, proxies, yahoo and common.nearest directly. It checks D10 exclusions, entry levels, RV, ranges, raw counts for turns and controls, and neighbour identities. Original inputs supply unsaved daily sequencing, W2, sub-windows, end prices, betas and controls. No change to D10’s Asia sources or event selection.
- OANDA daily archives have 17:00 New York **open** stamps, so the closing date is the next local date. All use the D10 calendar, even where a supplementary series includes an extra holiday bar. NY targets use the 16:00 hourly close and last available 16:xx minute on 23 Dec. Historical DXY is the D10 Yahoo index series on reported business sessions. Both boundary dates must exist. Ignore any appended live print. The 23 Dec index mark uses the 16:59 NY minute.
- D10’s ECB crosses for KRW, IDR, INR and MYR are level proxies. SGD uses the OANDA revision in D10 topic 9. TWD uses D10 H.10 noon history and the same Yahoo daily range screen, switching to D10’s NY marks for December 2026. The range filter rejects absent, flat or inverted quotes and tails more than 3% outside the previous/current reference band. This may exclude real jumps. No stale mark is used as an endpoint. H.10 and ECB holidays can reduce matched close counts. D10 has no dated PHP series.
- In 1990–2004, MT5 timestamps use the verified C12 New York offset and MT4 QHS4 uses UTC. Require a last-hour close for intraday histories. Earlier daily QHS records have Christmas gaps. Where the range path fails use a separate full Fed noon close path with that source’s own equal-session comparator. No mixed-clock repair within a window. For crosses only equal-time fixes are combined. No artificial highs or lows. For DXY the index’s own trading calendar applies. No synthetic pre-1999 EUR. Missing RV removes a scaled comparison only.
- CFTC futures-only TFF uses the C12 release calendar, the 2026 exceptions verified against both weekly HTML releases and D10’s three-year midrank. The two directly reported EUR crosses have intermittent history. Suppress their stale observations beyond 14 days. The isolated CNH reports in April–May 2022 and April 2024 do not cover any turn. A missing direct contract is not inferred from two legs.
- W1 hedge betas use 250 log changes on joint dates, with early-fix information cut back a day. Use identical joint closes before and after the hedge, requiring both endpoints. Apply a fixed beta throughout each path. The residual EM uses the prior 20 hedged log changes and the nominal session count. Same-date reference marks and DXY remain asynchronous. This limits ex-DXY to a closing-path diagnostic. Returns are signed simple returns in the displayed quote. Opposite quote conventions reverse signs without inverting the raw D10 barriers.
- [Prior research](../prior_research.csv) separates spot episodes from funding evidence. The Thai rebalancing paper is cited only for the mechanism. The blocked NBER PDF and unavailable Fed index are listed in the verdict. The market and statistical results do not depend on either.
