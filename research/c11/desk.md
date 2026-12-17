# C11 desk replay

The [calculation](README.md) is unitless. A high score can reflect a change of state, a large move or a rare reading. The rank is descriptive. Check the observation date, units, lag and any second source before quoting a row.

## Sources and ordering

Each optional tab file has an edition date, generation instant, count of flagged items and up to ten rows. The reader validates dates and clocks again when it builds the desk list. The following sources are independent.

| Directory | Input and use |
| --- | --- |
| `cftc` | Latest released positioning report according to the official schedule. Delayed releases follow the same holiday calendar as the tab. |
| `trend` | Native label changes, ATR-normalized spreads and TM1 rules replayed on TL1 inputs. The replay identifies its basis because some proxies differ from the separate monitor. |
| `technicals`, `technicals-h4` | Combine daily, weekly and four-hour editions by asset, order by score and take fifty. The two clocks share a single cap. Intraday rows expire on grid, quote or file age, whichever comes first. |
| `countries` | Release-appropriate comparisons including the three-month change when its source anchor matches. Use the longest supported tab window up to ten years. Some public checkouts lack histories that are present before archiving. The replay accepts only matching public receipts. |
| `analogs` | Match distance, episode turnover and path dispersion for the default 120-session view. The weekly job's rows age independently on their venue clocks. The desk drops expired observations between weekly publications. |
| `hybrid` | Use `evolving/attention/1Y.json` at the latest completed New York close. Reproduce the default non-volatility and unrelated-pair shortlist from the published scanner. |
| `scanner`, `moves` | Temporary public-only inputs produced by `attention.morning`. No private digest coverage is needed. The adapters keep the original event filters, using completed dates and citable moves only. |

Each directory except Hybrid supplies `attention.json`. Production reads one bounded response per tab branch. The two optional adapters run in fresh temporary directories with an eight-minute shared deadline. Their downloads and legacy files are excluded from publication. A direct local mirror makes no external requests.

Group by canonical instrument. Equivalent symbols such as N225 and NKY collapse. Paired observations keep both legs, ETFs remain distinct and macro indicators keep the country and metric. Within each group take the highest score, breaking ties by tab, ID and label. Record all other qualifying sources in `also_flagged_by`. Apply the per-tab limit after picking the winners: at most 8 of the digest top 20 and 20 of the full 50 (40% each); rows held back from the top 20 compete again for ranks 21-50. A duplicate with a lower score cannot bypass this limit. Publish up to fifty, without padding; the text edition (and so the Takeaways) prints the top 20 within 5,000 characters. A capped 100 can tie with another 100.

The marker records an instant before its usual dispatch loop. The separate workflow waits up to 27 minutes and never past 06:35 Singapore for that dispatch's Hybrid, Trend and Technicals runs. The wrapper polls only manual-dispatch events on main. An older run cannot satisfy the wait. Later manual retries cannot prolong it. A failed or delayed job leaves only genuinely current rows eligible. An entirely unavailable set of sources fails before the publication step. Each partial edition names the omitted sources. The two digest readers reject future and malformed editions and suppress an edition more than 20 hours old (a failed morning publish leaves yesterday's rows withheld, Codex P1 on #670).

## Offline verification

Use an empty work directory outside the checkout. Place the derived editions above under `$WORK/mirror`. The tab checks in `research/c11/check_*.py` document how to make them from public data. Where a source is inaccessible, leave the directory absent. Keep raw downloads and the public branch checkouts separate from tracked files.

```sh
python -m pytest -q tests/test_c11_desk.py tests/test_c11_morning.py tests/test_c11_pack.py
python -m attention.desk --root "$WORK/mirror" --out "$WORK/edition"
python -m research.c11.check_desk "$WORK/mirror" "$WORK/edition"
```

Supply `--now` with a timezone-aware ISO instant to replay a frozen mirror. Append `--cftc "$PUBLIC/cftc"` to the last command in a checkout including the CFTC adapter if the scanner's matching temporary COT cache is also available. This checks identical trader groups on the same release. The desk calculation itself never reads that cache.

To prepare only the two temporary public inputs with network access, run `python -m attention.morning --prepare "$WORK/feeds"` once with a new directory and link its scanner and moves subdirectories into the mirror. Neither command starts a workflow, accesses the private feeder, nor publishes anything.

For the site check run `node tests/c11_attention_browser.cjs "$PUBLIC" "$WORK/mirror" "$WORK/screens"` after installing the test dependencies and Playwright Chromium. Use complete matching local tab editions there, including the sealed Analogs index and files. The script intercepts all requests locally and verifies authorization, rows and jumps at 320, 390 and 1280 pixels.

## Tuning (17 Dec 2026, owner's card "Yes, tune it")
- Hybrid rows enter the desk list only when the co-movement itself changed: a correlation or return-rho signal, or an
  excess-joint change of at least half the joint change (`attention.hybrid.correl_driven`). Leg-driven joint surges stay
  on the Hybrid tab's own scanner.
- Equal scores (Technicals confluence often caps at 100) break on the largest own-history z or standardized change.
