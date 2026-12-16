# G4 supplemental checks through ECB and OECD

**All 34 latest observations matched at the same reference date.** These [supplemental matches](matches.csv) are a subset of the original `source_blocked` population. The original endpoints were unavailable and their status is unchanged. A redistributor can establish coverage and recover some history without proving what the source displayed when the dashboard last refreshed.

| Source relationship | Latest date and value | Earlier and latest comparisons |
| --- | ---: | ---: |
| Eurostat compiled data redistributed by ECB | 21 of 85 initially blocked Eurostat rows | 187 / 187 |
| Comparable ECB series | 3 additional Eurostat rows | 34 / 39 |
| OECD balances for Commission business surveys | 10 of 18 initial Commission rows | 260 / 260 |

The [five differences](differences.csv) are all 0.1 percentage point in absolute value on older euro-area budget observations. The latest observation matches. Vintage and rounding remain possible explanations. For household saving, use gross disposable income adjusted for net pension entitlements. Spain lacks a required debit in this feed. Gross saving plus individual consumption gives the equivalent denominator and matches all seven Spanish periods.

## Coverage sensitivity

The [comparison](composition.csv) identifies the country dimension in the source-map selector. The dashboard takes hours and unit labour costs for changing EA membership, whereas employment and real GDP use fixed EA21. In the hours comparison both sides measure total domestic employment hours with seasonal and calendar adjustment. The fixed sample uses ECB series compiler 4D0, Eurostat. The signed difference rose from −0.0201 pp in 2025 Q4 to +2.1787 pp in 2026 Q3. Comparing current EA21 to archived EA20 in the base period still leaves a difference. Revisions and archived coverage prevent a causal attribution. The unit cost comparison additionally uses a different compiler, 4F0. These are distinct comparisons, excluded from the match counts.

The [rejected controls](controls.csv) include forward demand surveys in place of realised activity, changing-membership inflation for a fixed group, a missing release month and volume in place of nominal turnover. A common series name was insufficient. G4-26 consequently changes labelling only. Public tests cover both membership descriptions plus false positives on EA21 and single-country rows.

## Reproduction

Run `python research/c06/challenge/euro/check.py` from the audit checkout after preparing the [Countries cache](../../g4/README.md). [ecb.py](ecb.py) accepts only ECB and OECD public paths. Each response has a timestamp and SHA-256 in the [manifest](sources.csv). Raw responses remain outside Git in `C06_G4_CACHE/euro`. The calculation converts periods to their month-end dates, checks classifications and adjustment, then uses decimal arithmetic and the documented displayed precision. A later fresh download may incorporate revisions.
