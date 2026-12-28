# C58 | Update the release packet

All commands run from `research/c58/` with Python 3.12, Git and tar. The [tested versions](requirements.txt) are pinned. The first run expands the five immutable Git trees in [acquire.py](acquire.py) into the ignored `.cache/` directory. It fetches a missing object by SHA from the repository’s existing origin. Subsequent packet updates need no market downloads. The date range is specific to this release week.

```sh
python -B code/update.py inputs.csv --as-of 2026-12-28T15:40:00Z
python -B code/test_update.py
```

The first command writes `latest/brief.md`, `leans.json`, `codex_research.json`, the full calculation in `update_detail.json` and four CSVs in the same directory. The tests reproduce the baseline, reject bad inputs and simulate the US and European sequence through the jobs release. The simulation uses invented numbers and never writes to the baseline.

## Updating the CSV

Work on a copy of [inputs.csv](../inputs.csv). Replace the file name and cutoff in the first command with the updated path and observation time. For an explicitly hypothetical packet use `--scenario` with a simulated as-of. This writes to `scenario/` and tags every record. The baseline, latest and scenario directories are separate. Each successive run replaces the previous output in its own directory.

| Column | Meaning |
|---|---|
| `id` | One of each supplied ID. Preserve the row set. Input order is immaterial. |
| `time_utc`, `unit` | First publication time with UTC offset and original unit. Use the actual clock when known. Simultaneous packet members share a clock. C19 and commodity availability times are pinned. |
| `actual`, `print_source` | First release and named source. Leave the value empty until published. Zero is a value. The two dated Dallas readings are fixed. |
| `consensus`, `kind` | `calendar` for an indicative reference, `survey` only for a documented independent median, `absent` for no reference. Keep a labelled scenario for each inherited primary target. |
| `poll_utc`, `poll_source` | Timestamp and identifiable source for each nonempty reference. The timestamp must precede publication and be known by the cutoff. A new quote or reclassification requires a fresh observation after the original cut. The code checks labels and dates. It cannot authenticate respondents. |

The script rejects future observations even in a scenario if they fall after its simulated cutoff. It closes a target on its publication clock, including a missing release. An actual minus a calendar indication is never exported as an observed survey surprise. After a publication, the brief reports the entered first print and its error where a survey exists. A mechanically updated forecast may use calendar indications as scenarios. Only an eligible rule with a verified target poll can become an active lean. The output distinguishes `mechanical`, `mechanical_p` and `lean`. A blank probability means there is no approved calibration for that call.

- **Manufacturing and services.** Enter Chicago, Dallas services revenue, jobs and input prices, then the two ISM headlines and their components separately. Enter `oil`, `gasoline`, `copper` and `steel` as price changes from the last November to last December daily closes of CL, RB, HG and HRC. Use an endpoint only when volume is positive at both closes. Keep an unavailable leg blank. At 1 Jan 04:59 UTC the provisional observations retire. At least three final legs and an own poll are needed for the commodity rule. A tied vote abstains. The earlier C19 and C20 models retain their own publication stages and gates.
- **US jobs.** Enter employment diffusion indices as levels, JOLTS in millions, ADP, payrolls and both dated pairs of weekly claims in thousands. AHE is monthly percent, U3 is percent. C21 uses the new releases only for subsequent eligible targets. The D2 survey-week pairing stays fixed on the week ending 12 December. Later weekly claims do not replace it. Optional `NFP_peer1` and `NFP_peer2` are additional independent survey medians for the spread proxy. Leave blank without source evidence. A model forecast is ineligible.
- **Europe.** National CPI, national core and services are distinct rows. Use national year-on-year figures for Spain, France and Germany. Give each German state its observed release time. Three eligible state changes feed the inherited German rule. National headline surprises update the original C45 cascade. The brief shows the seven state rows separately once clocks diverge or a state supplies a number. National core changes use only comparable first observations. The three-beat flag is conditional on entered references. Its separate validity flag requires three survey labels.

`--baseline` is reserved for the exact committed template and original cut. It rewrites the dated brief, both JSON lists and the update files under [tables](../tables/update_detail.json). The historical [verdict](../verdict.md), [market evidence](../reaction.md), costs, price windows and inference family remain fixed through ordinary updates.

## Reproduce the study

```sh
python -B code/rebuild.py
python -B code/checks.py
```

The default replay starts with the saved first prints, district vintages, commodity changes, calendar captures and event/control windows. It uses C19, C20, C21, C45 and the staged survey tree at the SHAs in [acquire.py](acquire.py). Add `--refresh-git` to re-extract those trees. The replay rebuilds the historical scores, joint adjustment, reports, update outputs and diagnostics. It includes the update tests and independent checks. The second command can be run separately to audit the saved outputs.

```sh
python -B code/rebuild.py --raw
```

The optional raw pass also rebuilds the source extractions, candles, release clocks, controls, windows and cross-feed checks. It checks file hashes from [sources.csv](../tables/sources.csv) and the supplementary `*_sources.csv` manifests. Historical URLs can change, especially rolling market feeds. Missing or changed content stops this pass. The smaller replay preserves the dated sample in that case. Blank source hashes are failed or unavailable requests and supply no observations. The raw cache and temporary Parquet files stay local.

The [70 ALFRED queries](../tables/district_queries.csv) are pinned at the selected-cell level. Both paths verify ordered selection digests against [the issue-day cells](../tables/district_prices.csv). [vintages.py](vintages.py) documents the separate extraction from dated CSVs and matches each header to its vintage. Running that extractor is a source refresh and can replace the two ledgers. It is deliberately outside the replay. An issue-day value cannot rule out a within-day correction.

## Reading the ledgers

- [Freeze](../frozen.md) · [Coverage](../completeness.md) · [Singapore calendar](../tables/calendar.csv). The baseline cut is 28 December 2026, 15:40 UTC. Daily market inputs stop at 24 December. A date and a publication timestamp serve different purposes.
- [Events](../tables/events.csv) use the first observation less its own poll. `period` is reference month. `year` is release year. The 60-observation SD excludes the current error and needs 12 historical errors. Splits are `early`, `late`, `all`, `pandemic`, `ex20` and `late_ex20`. The last two omit 2020–21 from scoring while retaining the historical information set.
- [Window ledger](../tables/market_events.csv.gz) keeps asset, unit, packet and horizon. `c_` denotes the earlier ordinary clock. Event returns, paired differences and net continuation are distinct. [Reactions](../tables/reactions.csv) gives the compact side and size lookup. Full F1/F5, F2 and F3 comparisons are compressed CSVs. Missing prices remain blank. Do not sum counts across labels sharing a clock.
- [All comparisons](../tables/tests.csv.gz) link by ID to the section tables. Positive signs are successes under the indicated orientation. `N` includes ties, exact sign probabilities omit them. Same-poll Fisher tables treat exacts as non-misses. `q` uses one common BH adjustment. The deletion columns hold sensitivity to the most supportive dates. [Fisher deletions](../tables/D1_deletions.csv) use the worst feasible removal across treated and ordinary dates. [Study code](study.py) fixes the seed and flips shared event dates together.
- [Checks](checks.py) verify vintage hashes, arithmetic, original clocks, controls, sign-test tails, adjusted probabilities, price overlaps, costs, report links and row limits. [Reaction introduction](reaction_intro.md) is a template whose links resolve from the rendered root report. CSVs ending in `.gz` are ordinary gzip files and can be loaded directly by pandas.
