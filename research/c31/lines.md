# What followed on each line

**No forward comparison passed the joint 10% cut.** The median paths show what accompanied the flow and what followed it. Use [the verdict](verdict.md) for the mean differences, stability and costs.

## Latest reported flows

State built 26 December 2026 at 16:28 UTC. Each cell is **net USD bn / prior percentile**. The daily columns span 1, 5, 20 and 60 sessions. For Japan they span 1, 4, 12 and 13 reporting weeks. The [tab payload](flows_stats.json) also gives the exact signed counts, dates, case medians, ordinary medians and fractions up.

| Line | Through | 1 day | 5 days | 20 days | 60 days |
|---|---|---:|---:|---:|---:|
| [Foreign investors in KOSPI](#kr_foreign_kospi) | 2026-12-24 | −0.23 / 24.6 | −1.75 / 12.9 | −5.76 / 13.6 | −36.27 / 8.3 |
| [Foreign investors in KOSDAQ](#kr_foreign_kosdaq) | 2026-12-24 | +0.03 / 64.9 | −0.21 / 17.2 | −0.22 / 34.7 | −2.24 / 4.0 |
| [Korean individuals in KOSPI](#kr_retail_kospi) | 2026-12-24 | −1.13 / 4.1 | −2.18 / 5.8 | −7.03 / 2.9 | +0.35 / 46.0 |
| [Korean settlements in US equities](#kr_res_us_equity) | 2026-12-25 | −0.02 / 34.4 | −0.28 / 14.7 | +1.62 / 45.6 | +12.27 / 91.9 |
| [Korean institutions in KOSPI](#kr_inst_kospi) | 2026-12-24 | +1.34 / 98.7 | +3.71 / 99.1 | +3.45 / 94.2 | +10.47 / 97.3 |
| [Foreign investors on TWSE](#tw_foreign) | 2026-12-24 | +0.77 / 84.7 | +2.76 / 89.0 | −0.99 / 57.4 | −65.87 / 1.2 |
| [Mainland purchases in Hong Kong](#hk_southbound) | 2026-12-24 | +0.08 / 32.8 | −1.78 / 2.5 | +4.96 / 47.1 | +3.11 / 6.0 |
| [Foreign investors on HOSE](#vn_foreign) | 2026-12-25 | −0.02 / 24.5 | −0.04 / 44.9 | −0.31 / 26.7 | −1.65 / 6.6 |
| [Foreign investors on the PSE](#ph_foreign) | 2026-12-23 | +0.01 / 82.7 | −0.03 / 31.8 | −0.11 / 37.3 | −0.37 / 31.2 |
| [Indian FPI equity](#in_fpi_equity) | 2026-12-23 | +0.13 / 67.8 | +0.46 / 67.5 | +4.66 / 89.3 | +14.59 / 99.7 |
| [Indian FPI debt](#in_fpi_debt) | 2026-12-23 | +0.52 / 97.3 | +0.36 / 58.9 | −0.34 / 27.4 | −0.34 / 18.5 |

| Line | Through | 1 week | 4 weeks | 12 weeks | 13 weeks |
|---|---|---:|---:|---:|---:|
| [Nonresident purchases of Japanese equities](#jp_nonres_equity) | 2026-12-19 | +1.54 / 63.6 | −6.44 / 22.4 | +38.45 / 95.1 | +36.20 / 92.1 |
| [Nonresident purchases of Japanese long debt](#jp_nonres_bonds) | 2026-12-19 | −1.22 / 32.1 | +16.20 / 87.4 | +59.86 / 98.9 | +51.32 / 96.7 |
| [Japanese residents buying foreign equities](#jp_res_equity) | 2026-12-19 | −0.08 / 36.3 | +10.59 / 91.9 | +19.53 / 84.1 | +20.97 / 84.0 |
| [Japanese residents buying foreign long debt](#jp_res_bonds) | 2026-12-19 | −8.42 / 7.5 | −9.71 / 16.5 | −10.46 / 19.0 | −14.79 / 14.9 |

## Matched histories

Use the top and bottom deciles of one reporting week, or one month for the five slower sources. The history includes [validated prefixes](monthly/EXTENSIONS.md). Its ranks can differ from those in the state above. A lower tail can still contain positive amounts.

- **Before / during** are successive median moves over the flow window length, using the +5 paired sample. The two entries in this column are consecutive periods.
- **+5 and +20** each show median event move / median on earlier ordinary-flow dates with similar normalized price action. Count from the first close strictly after release. The entry gap is excluded.
- **Dates** gives paired release counts at +5 / +20. Fewer than ten is descriptive only. A dash means no measurement.
- Prices are log %. Positive FX is local appreciation. Yields are bp, positive higher. Fees are assumed round trips in the same unit. Grades are for mean gaps at +5 / +20. The ID locates +5 in [tests.csv](tests.csv), which also holds the other windows, sides, cutoffs and horizons.

The [dated ledger](history.csv.gz) includes the currency, equity, yield and extra legs on individual dates. See [thin observations](thin.csv), [clock coverage](markets/coverage.csv) and [domestic curve coverage](rates/coverage.csv).

<a id="kr_foreign_kospi"></a>
### Foreign investors in KOSPI

2005-01-03 to 2026-12-24 · 5,410 valid sessions · 13 gaps · reference **KOSPI**

See the [paired dates](audit/matched_dates.csv) and [other side](audit/korean_accounts.csv). KRX and Nextrade are combined from 4 March 2025.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | KRW % | 75 / 72 | +0.01 / −0.31 | 0.00 / +0.08 | +0.08 / −0.66 | 0.15 | C / C | T00640 |
| Low | KOSPI % | 689 / 683 | −0.13 / −1.92 | +0.60 / +0.62 | +1.34 / +1.56 | 0.20 | D / D | T00641 |
| Low | KR10 bp | 689 / 683 | +1.00 / +0.40 | +1.00 / −1.00 | +1.00 / −1.60 | 1.00 | C / B | T00642 |
| High | KRW % | 43 / 39 | +0.22 / +0.51 | −0.48 / +0.15 | −0.19 / −0.56 | 0.15 | C / C | T00832 |
| High | KOSPI % | 718 / 702 | +1.19 / +1.90 | +0.42 / +0.21 | +1.03 / +0.42 | 0.20 | B / B | T00833 |
| High | KR10 bp | 719 / 702 | 0.00 / +1.10 | −1.00 / −1.00 | +1.60 / 0.00 | 1.00 | C / B | T00834 |

<a id="kr_foreign_kosdaq"></a>
### Foreign investors in KOSDAQ

2005-01-03 to 2026-12-24 · 5,410 valid sessions · 13 gaps · reference **KOSDAQ**

The smaller board uses its own index. Retail and institutional buckets in the state start in 2019. The earlier foreign history extends to 2005.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | KRW % | 108 / 106 | +0.16 / −0.30 | +0.15 / −0.11 | +0.63 / −0.38 | 0.15 | C / C | T02320 |
| Low | KOSDAQ % | 998 / 989 | +0.32 / −1.10 | +0.08 / +0.48 | +0.77 / +0.77 | 0.25 | B / D | T02321 |
| Low | KR10 bp | 998 / 989 | +1.00 / +0.20 | +0.45 / −1.00 | −1.60 / −3.00 | 1.00 | C / D | T02322 |
| High | KRW % | 78 / 72 | +0.17 / −0.06 | −0.39 / −0.20 | −0.22 / +0.30 | 0.15 | C / C | T02464 |
| High | KOSDAQ % | 986 / 957 | +0.30 / +1.46 | +0.28 / +0.51 | +0.05 / +0.73 | 0.25 | C / B | T02465 |
| High | KR10 bp | 987 / 958 | −0.50 / −1.00 | +0.10 / −0.20 | +2.05 / 0.00 | 1.00 | D / B | T02466 |

<a id="kr_retail_kospi"></a>
### Korean individuals in KOSPI

2009-03-23 to 2026-12-24 · 4,379 valid sessions · 0 gaps · reference **KOSPI**

The domestic individual bucket can identify equity absorption. It does not establish an FX conversion.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | KRW % | 66 / 59 | −0.07 / +0.53 | −0.23 / +0.18 | +0.59 / −0.35 | 0.15 | C / C | T03664 |
| Low | KOSPI % | 480 / 464 | +0.34 / +2.47 | +0.05 / +0.59 | +0.46 / +0.56 | 0.20 | D / D | T03665 |
| Low | KR10 bp | 481 / 465 | −1.60 / 0.00 | −1.10 / −1.00 | +0.10 / 0.00 | 1.00 | C / D | T03666 |
| High | KRW % | 62 / 59 | −0.37 / −0.42 | −0.01 / −0.35 | −0.49 / −0.39 | 0.15 | C / C | T03784 |
| High | KOSPI % | 632 / 628 | +0.61 / −1.72 | +0.55 / +0.11 | +0.52 / +1.39 | 0.20 | D / D | T03785 |
| High | KR10 bp | 632 / 628 | +1.90 / +0.10 | +1.25 / −1.15 | +0.15 / −2.20 | 1.00 | D / D | T03786 |

<a id="kr_res_us_equity"></a>
### Korean settlements in US equities

2026-01-01 to 2026-12-25 · 256 valid sessions · 1 gaps · reference **SPX**

KSD dates are settlements. The measure narrows to 50 names from 17 November 2026. A November balancing entry is excluded from research. SPX is the reference.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | KRW % | 7 / 7 | −0.54 / +0.51 | −1.91 / +0.78 | +0.96 / +2.21 | 0.15 | C / C | T05093 |
| Low | KOSPI % | 7 / 7 | −4.26 / +5.97 | +0.75 / +6.37 | −13.62 / +7.68 | 0.20 | C / C | T05094 |
| Low | KR10 bp | 7 / 7 | +13.80 / −5.30 | −7.90 / +5.90 | −35.40 / +20.70 | 1.00 | C / C | T05095 |
| Low | SPX % | 7 / 7 | +0.09 / +0.87 | +1.17 / +2.50 | −0.09 / +3.18 | 0.12 | C / C | T05096 |
| High | KRW % | 17 / 17 | +0.51 / +0.23 | +0.81 / +0.78 | +0.51 / +2.21 | 0.15 | C / C | T05285 |
| High | KOSPI % | 17 / 17 | −0.50 / −9.26 | +0.67 / +0.52 | −3.88 / −6.47 | 0.20 | C / C | T05286 |
| High | KR10 bp | 17 / 17 | −3.10 / −11.50 | −5.00 / +5.90 | −18.10 / +14.50 | 1.00 | C / C | T05287 |
| High | SPX % | 17 / 17 | −0.52 / −0.42 | −0.16 / +1.69 | −1.30 / +3.17 | 0.12 | C / C | T05288 |

<a id="kr_inst_kospi"></a>
### Korean institutions in KOSPI

2009-03-23 to 2026-12-24 · 4,379 valid sessions · 0 gaps · reference **KOSPI**

This group includes pensions, banks and funds. Other corporations are separate. [See the four-way reconciliation](audit/korean_accounts.csv).

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | KRW % | 30 / 28 | +1.24 / +0.23 | +0.40 / +0.05 | +0.82 / −0.26 | 0.15 | C / C | T06720 |
| Low | KOSPI % | 433 / 430 | +1.06 / −0.12 | +0.47 / +0.28 | +0.07 / +1.45 | 0.20 | B / B | T06721 |
| Low | KR10 bp | 434 / 430 | +1.00 / +1.90 | +1.15 / −0.30 | +2.85 / −3.55 | 1.00 | D / B | T06722 |
| High | KRW % | 69 / 69 | −0.06 / +0.19 | +0.01 / +0.01 | +1.00 / +0.15 | 0.15 | C / C | T06840 |
| High | KOSPI % | 616 / 605 | −0.80 / +1.13 | +0.23 / +0.43 | +1.18 / +0.79 | 0.20 | B / D | T06841 |
| High | KR10 bp | 616 / 605 | −2.00 / −1.40 | −1.00 / −0.60 | −0.40 / −2.00 | 1.00 | D / D | T06842 |

<a id="tw_foreign"></a>
### Foreign investors on TWSE

2004-05-03 to 2026-12-24 · 5,177 valid sessions · 396 gaps · reference **TAIEX**

The combined foreign series includes dealers. The available local investment trust figure explains only part of the other side. TW10 is sparse in 2026.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | TWD % | 55 / 48 | −0.19 / −0.52 | −0.11 / −0.42 | −0.48 / −1.24 | 0.15 | C / C | T07968 |
| Low | TAIEX % | 574 / 498 | −0.54 / −1.92 | +0.55 / +0.42 | +1.21 / +2.10 | 0.20 | D / C | T07969 |
| Low | TW10 bp | 480 / 412 | +0.40 / 0.00 | 0.00 / 0.00 | −1.00 / −1.05 | 1.00 | C / B | T07970 |
| High | TWD % | 65 / 65 | −0.07 / +0.48 | −0.22 / −0.07 | −0.91 / −0.31 | 0.15 | C / C | T08112 |
| High | TAIEX % | 537 / 479 | +1.27 / +2.34 | +0.23 / +0.72 | +1.55 / +1.51 | 0.20 | C / D | T08113 |
| High | TW10 bp | 475 / 413 | +0.10 / 0.00 | 0.00 / 0.00 | −0.50 / 0.00 | 1.00 | C / D | T08114 |

<a id="hk_southbound"></a>
### Mainland purchases in Hong Kong

2019-01-02 to 2026-12-24 · 1,842 valid sessions · 0 gaps · reference **HSI**

Southbound is an equity demand measure under a peg. Some low-rank windows contain net purchases. The available HK 10-year history ends in 2023.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | HKD % | 187 / 184 | −0.02 / −0.02 | −0.03 / 0.00 | −0.05 / 0.00 | 0.06 | C / C | T09360 |
| Low | HSI % | 187 / 184 | −0.32 / −0.39 | +0.04 / +0.19 | −3.04 / −0.67 | 0.20 | C / C | T09361 |
| Low | HK10 bp | 117 / 115 | +0.50 / −0.80 | +3.30 / −0.10 | +7.70 / −1.30 | 1.00 | C / C | T09362 |
| High | HKD % | 334 / 334 | 0.00 / 0.00 | 0.00 / 0.00 | +0.02 / 0.00 | 0.06 | C / C | T09504 |
| High | HSI % | 334 / 334 | −0.23 / +0.05 | +0.58 / −0.33 | +1.04 / −1.46 | 0.20 | C / C | T09505 |
| High | HK10 bp | 148 / 148 | −0.35 / −0.05 | −0.05 / −1.50 | +7.50 / −5.55 | 1.00 | C / C | T09506 |

<a id="vn_foreign"></a>
### Foreign investors on HOSE

2019-01-02 to 2026-12-25 · 1,980 valid sessions · 7 gaps · reference **VNINDEX**

Only six dong marks have a fresh terminal hour. No five-session FX path is continuously fresh. A flat VND quote carries little evidence of absorption.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | VND % | 51 / 46 | +0.02 / −0.01 | 0.00 / +0.02 | +0.08 / 0.00 | 0.30 | C / C | T10752 |
| Low | VNINDEX % | 347 / 291 | +0.47 / +0.06 | +0.52 / +0.51 | +2.35 / +0.70 | 0.40 | C / C | T10753 |
| Low | VN10 bp | 351 / 302 | +0.70 / +0.40 | +0.30 / −1.00 | +1.05 / −6.45 | 2.00 | C / C | T10754 |
| High | VND % | 9 / 6 | +0.13 / 0.00 | −0.01 / −0.08 | +0.39 / −0.32 | 0.30 | C / C | T10896 |
| High | VNINDEX % | 157 / 127 | +0.96 / +1.15 | +0.90 / +0.60 | +1.20 / +0.59 | 0.40 | C / C | T10897 |
| High | VN10 bp | 157 / 126 | +0.70 / −0.40 | −0.90 / −0.60 | −0.05 / −5.55 | 2.00 | C / C | T10898 |

<a id="ph_foreign"></a>
### Foreign investors on the PSE

2023-01-03 to 2026-12-23 · 971 valid sessions · 0 gaps · reference **PSEI**

Friday publication batches several trade dates. Counts reflect distinct releases. The peso has particularly few continuously fresh 20-session windows.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | PHP % | 21 / 21 | −0.46 / −0.35 | +0.12 / +0.07 | −0.56 / +0.48 | 0.20 | C / C | T12144 |
| Low | PSEI % | 37 / 35 | −0.79 / −0.53 | −0.19 / +0.34 | −1.03 / +0.69 | 0.40 | C / C | T12145 |
| Low | PH10 bp | 37 / 33 | +2.23 / +1.27 | −0.70 / −0.88 | +4.30 / −6.03 | 2.00 | C / C | T12146 |
| High | PHP % | 16 / 16 | +0.25 / −0.24 | −0.05 / +0.13 | −0.95 / +0.03 | 0.20 | C / C | T12288 |
| High | PSEI % | 31 / 28 | +1.46 / +0.94 | −0.13 / +0.98 | +0.36 / +0.98 | 0.40 | C / C | T12289 |
| High | PH10 bp | 30 / 30 | −1.08 / +1.67 | +1.11 / −5.49 | +7.29 / −12.96 | 2.00 | C / C | T12290 |

<a id="in_fpi_equity"></a>
### Indian FPI equity

2009-12-31 to 2026-12-23 · 4,091 valid sessions · 80 gaps · reference **NIFTY**

The report covers confirmed transactions, including primary issuance. Entry follows the report day. Earlier labels use the preceding NSE session.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | INR % | 42 / 42 | −0.25 / −0.08 | −0.03 / −0.09 | −0.34 / −0.12 | 0.15 | C / C | T13536 |
| Low | NIFTY % | 640 / 640 | −0.92 / −1.02 | +0.39 / +0.58 | +1.05 / +1.00 | 0.20 | C / C | T13537 |
| Low | IN10 bp | 630 / 629 | +1.40 / +0.40 | −0.30 / +0.45 | +0.20 / +0.50 | 1.00 | C / B | T13538 |
| High | INR % | 38 / 34 | +0.31 / +0.36 | −0.02 / −0.01 | +0.77 / −0.27 | 0.15 | C / C | T13680 |
| High | NIFTY % | 419 / 410 | +1.09 / +1.35 | +0.17 / +0.47 | +1.05 / +1.66 | 0.20 | C / C | T13681 |
| High | IN10 bp | 418 / 406 | −0.40 / −0.80 | −0.30 / +0.20 | +2.03 / −2.90 | 1.00 | B / B | T13682 |

<a id="in_fpi_debt"></a>
### Indian FPI debt

2021-04-01 to 2026-12-23 · 1,384 valid sessions · 11 gaps · reference **IN10**

The matching move is the Indian 10-year yield. Verified daily debt coverage starts in 2021 and leaves no earlier-era comparison.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | INR % | 27 / 27 | −0.62 / −0.11 | −0.18 / −0.17 | −0.42 / −0.43 | 0.15 | C / C | T14928 |
| Low | NIFTY % | 171 / 171 | −0.33 / −0.19 | +0.10 / +0.69 | +0.87 / +1.39 | 0.20 | C / C | T14929 |
| Low | IN10 bp | 169 / 166 | +0.50 / +0.40 | +0.50 / +1.10 | +2.10 / +1.90 | 1.00 | C / C | T14930 |
| High | INR % | 18 / 18 | 0.00 / +0.03 | −0.02 / −0.11 | −0.59 / −0.69 | 0.15 | C / C | T15072 |
| High | NIFTY % | 196 / 196 | +0.57 / +0.81 | +0.18 / +0.65 | +1.17 / +1.55 | 0.20 | C / C | T15073 |
| High | IN10 bp | 196 / 194 | −1.05 / −1.90 | +0.30 / +1.35 | 0.00 / +1.70 | 1.00 | C / C | T15074 |

<a id="jp_nonres_equity"></a>
### Nonresident purchases of Japanese equities

2005-01-08 to 2026-12-19 · 1,144 valid reports · 2 gaps · reference **N225**

Equity and fund shares are reported together. The generic home equity measure is the Nikkei 225.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | JPY % | 151 / 150 | +0.13 / +0.01 | −0.19 / −0.15 | −0.30 / −0.12 | 0.06 | B / D | T15792 |
| Low | N225 % | 151 / 150 | −0.23 / −1.41 | +0.52 / +0.38 | +1.06 / +1.09 | 0.12 | B / D | T15793 |
| Low | JP10Y bp | 149 / 140 | 0.00 / −0.90 | +0.70 / 0.00 | +0.50 / +0.10 | 0.50 | D / D | T15794 |
| High | JPY % | 122 / 121 | −0.43 / −0.39 | −0.10 / −0.07 | −0.52 / −0.20 | 0.06 | D / D | T16056 |
| High | N225 % | 121 / 120 | +0.79 / +2.29 | +0.30 / +0.41 | +1.80 / +0.04 | 0.12 | B / B | T16057 |
| High | JP10Y bp | 113 / 108 | +0.45 / +1.20 | +0.30 / −0.70 | +0.80 / −0.80 | 0.50 | B / B | T16058 |

<a id="jp_nonres_bonds"></a>
### Nonresident purchases of Japanese long debt

2005-01-08 to 2026-12-19 · 1,144 valid reports · 2 gaps · reference **JP10Y**

The reported long debt includes more than JGBs. The reference is the Japanese government 10-year yield.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | JPY % | 133 / 131 | −0.26 / −0.34 | −0.03 / +0.07 | −0.15 / +0.07 | 0.06 | B / B | T17328 |
| Low | N225 % | 134 / 134 | +0.39 / +0.40 | −0.07 / +0.38 | +1.37 / +1.43 | 0.12 | D / D | T17329 |
| Low | JP10Y bp | 131 / 129 | +0.20 / +0.40 | +0.30 / −0.70 | +0.50 / +0.50 | 0.50 | D / D | T17330 |
| High | JPY % | 137 / 133 | +0.22 / −0.25 | −0.09 / −0.24 | −0.52 / −0.64 | 0.06 | B / D | T17592 |
| High | N225 % | 136 / 133 | −0.15 / −0.05 | −0.12 / +0.54 | +0.65 / +0.65 | 0.12 | B / C | T17593 |
| High | JP10Y bp | 134 / 128 | −0.80 / −0.45 | −0.10 / +0.50 | −0.30 / +1.35 | 0.50 | C / D | T17594 |

<a id="jp_res_equity"></a>
### Japanese residents buying foreign equities

2005-01-08 to 2026-12-19 · 1,144 valid reports · 2 gaps · reference **SPX**

SPX represents world equity exposure imperfectly. The MOF survey does not disclose this week's destination or hedge ratio.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | JPY % | 203 / 201 | −0.24 / −0.02 | −0.25 / −0.03 | −0.42 / +0.24 | 0.06 | B / B | T18869 |
| Low | N225 % | 203 / 199 | +0.59 / +0.19 | +0.34 / +0.50 | +0.58 / +1.44 | 0.12 | D / D | T18870 |
| Low | JP10Y bp | 200 / 195 | +0.50 / 0.00 | 0.00 / −0.30 | +0.10 / −0.30 | 0.50 | C / D | T18871 |
| Low | SPX % | 203 / 203 | +0.85 / +0.27 | +0.24 / +0.64 | +1.09 / +1.95 | 0.12 | B / C | T18872 |
| High | JPY % | 184 / 181 | +0.03 / −0.19 | −0.22 / −0.14 | −0.10 / +0.34 | 0.06 | C / D | T19221 |
| High | N225 % | 185 / 180 | −0.26 / +0.29 | +0.45 / +0.29 | +2.10 / +0.73 | 0.12 | D / B | T19222 |
| High | JP10Y bp | 181 / 174 | −0.10 / +0.20 | +0.40 / −0.20 | −0.45 / −1.85 | 0.50 | B / C | T19223 |
| High | SPX % | 184 / 183 | −0.01 / +0.21 | +0.24 / +0.30 | +1.44 / +1.12 | 0.12 | D / B | T19224 |

<a id="jp_res_bonds"></a>
### Japanese residents buying foreign long debt

2005-01-08 to 2026-12-19 · 1,144 valid reports · 2 gaps · reference **US10Y**

US 10Y supplies the reference for all five legs. FR10 is the French TEC10 during this sample. For USD/JPY reverse the displayed yen signs.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | JPY % | 132 / 130 | −0.08 / −0.19 | +0.01 / +0.14 | +0.14 / +0.25 | 0.06 | D / D | T20922 |
| Low | N225 % | 133 / 131 | +0.22 / +0.02 | +0.83 / +0.26 | +0.97 / +0.43 | 0.12 | C / B | T20923 |
| Low | JP10Y bp | 133 / 130 | 0.00 / −0.15 | −0.40 / −0.50 | −0.20 / −2.55 | 0.50 | D / B | T20924 |
| Low | US10Y bp | 133 / 133 | −1.10 / −1.70 | −1.40 / +0.10 | −1.40 / −3.70 | 0.50 | D / C | T20925 |
| Low | FR10 bp | 133 / 133 | 0.00 / −1.00 | −1.20 / +0.20 | −3.20 / −3.00 | 0.50 | D / C | T20926 |
| High | JPY % | 123 / 120 | +0.08 / +0.23 | +0.19 / −0.10 | +0.37 / −0.31 | 0.06 | B / D | T21362 |
| High | N225 % | 123 / 122 | +0.20 / +0.25 | +0.34 / −0.23 | +0.77 / +0.51 | 0.12 | B / D | T21363 |
| High | JP10Y bp | 123 / 122 | 0.00 / −0.90 | −0.40 / −0.50 | −0.55 / −0.40 | 0.50 | C / B | T21364 |
| High | US10Y bp | 123 / 123 | +0.60 / −3.90 | +0.20 / +0.20 | −0.30 / −1.10 | 0.50 | B / C | T21365 |
| High | FR10 bp | 123 / 123 | −1.00 / −2.00 | −0.70 / +0.20 | −3.00 / −6.70 | 0.50 | B / C | T21366 |

<a id="kr_bok_hh"></a>
### BOK overseas equity purchases by households and nonfinancial firms

2007-01-31 to 2026-09-30 · 237 valid months · 0 gaps · reference **SPX**

Allow 60 days after month-end. The category includes nonfinancial companies and destinations beyond the US. This cannot extend the daily KSD series.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | KRW % | 1 / 1 | +3.34 / +2.97 | +0.62 / −0.53 | +0.49 / −1.53 | 0.15 | C / C | T23909 |
| Low | KOSPI % | 9 / 9 | +3.00 / +0.83 | −0.54 / +0.17 | +2.71 / +1.67 | 0.20 | C / C | T23910 |
| Low | KR10 bp | 9 / 9 | −9.60 / +10.80 | −1.30 / −3.10 | −4.00 / −5.70 | 1.00 | C / C | T23911 |
| Low | SPX % | 9 / 9 | +3.36 / +4.33 | −0.72 / −0.40 | +2.19 / +3.35 | 0.12 | C / C | T23912 |
| High | KRW % | 3 / 3 | +1.85 / +1.44 | +1.20 / −0.53 | +2.43 / −1.53 | 0.15 | C / C | T23941 |
| High | KOSPI % | 44 / 44 | +1.47 / +2.78 | +0.27 / +0.42 | +0.57 / +1.67 | 0.20 | D / D | T23942 |
| High | KR10 bp | 44 / 44 | +0.65 / +3.70 | +1.90 / −2.10 | +5.60 / −3.10 | 1.00 | B / B | T23943 |
| High | SPX % | 44 / 44 | +1.59 / +2.41 | +0.57 / +1.56 | +1.85 / +3.35 | 0.12 | D / C | T23944 |

<a id="tw_foreign_monthly"></a>
### TWSE monthly foreign equity purchases

2004-05-31 to 2026-11-30 · 252 valid months · 19 gaps · reference **TAIEX**

Allow seven days after month-end. Official turnover categories include foreign dealers. USD conversion at month-end need not equal the sum at daily FX rates.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | TWD % | 3 / 3 | −1.07 / −1.59 | −0.30 / +0.33 | −0.71 / +1.07 | 0.15 | C / C | T24096 |
| Low | TAIEX % | 16 / 16 | +1.34 / −2.27 | +0.95 / +0.39 | +2.23 / +4.55 | 0.20 | C / C | T24097 |
| Low | TW10 bp | 15 / 13 | +3.65 / +6.45 | +2.10 / +3.50 | −0.60 / +2.50 | 1.00 | C / C | T24098 |
| High | TWD % | 4 / 4 | +0.33 / +0.76 | −0.68 / −0.20 | −1.58 / +0.12 | 0.15 | C / C | T24120 |
| High | TAIEX % | 16 / 11 | +1.25 / +3.92 | −0.33 / +0.24 | −0.66 / −1.04 | 0.20 | C / C | T24121 |
| High | TW10 bp | 14 / 9 | −1.50 / −4.65 | −2.00 / −1.00 | −2.00 / +5.00 | 1.00 | C / C | T24122 |

<a id="in_fpi_equity_monthly"></a>
### NSDL monthly FPI equity

2002-01-31 to 2026-11-30 · 276 valid months · 23 gaps · reference **NIFTY**

Group by printed custodian month, then allow seven days. Transactions near the boundary can belong to another trade month.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | INR % | 5 / 5 | −1.54 / −0.11 | −0.16 / −0.56 | +0.33 / −1.67 | 0.15 | C / C | T23616 |
| Low | NIFTY % | 39 / 39 | −0.08 / −1.59 | +0.82 / +0.20 | +1.32 / +0.84 | 0.20 | D / D | T23617 |
| Low | IN10 bp | 39 / 39 | +6.00 / +6.00 | +2.10 / −1.50 | +0.60 / −16.00 | 1.00 | B / B | T23618 |
| High | INR % | 0 / 0 | — / — | — / — | — / — | 0.15 | C / C | T23640 |
| High | NIFTY % | 27 / 27 | +3.98 / +3.44 | +0.18 / +0.42 | +0.71 / +2.49 | 0.20 | C / C | T23641 |
| High | IN10 bp | 27 / 27 | −5.10 / −2.60 | +2.60 / +0.80 | +5.50 / −1.20 | 1.00 | B / B | T23642 |

<a id="in_fpi_debt_monthly"></a>
### NSDL monthly FPI debt

2002-01-31 to 2026-11-30 · 276 valid months · 23 gaps · reference **IN10**

The long table combines official debt categories and allows seven days. The split before 2005 is less certain. The first 23 months lack a conversion.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | INR % | 0 / 0 | — / — | — / — | — / — | 0.15 | C / C | T23472 |
| Low | NIFTY % | 31 / 31 | −2.01 / +0.31 | +0.46 / −0.20 | −0.04 / +0.25 | 0.20 | C / C | T23473 |
| Low | IN10 bp | 31 / 31 | +3.60 / +5.90 | +3.60 / 0.00 | −3.50 / +0.60 | 1.00 | C / C | T23474 |
| High | INR % | 1 / 1 | −2.28 / +0.96 | −0.11 / +0.76 | −1.00 / +0.23 | 0.15 | C / C | T23496 |
| High | NIFTY % | 35 / 35 | +1.13 / +1.42 | +0.82 / +0.62 | +1.87 / −0.75 | 0.20 | C / C | T23497 |
| High | IN10 bp | 36 / 36 | −5.35 / −4.50 | −1.05 / 0.00 | +0.45 / +1.35 | 1.00 | C / C | T23498 |

<a id="in_rbi_fpi"></a>
### RBI monthly inward FPI

2011-03-31 to 2026-07-31 · 185 valid months · 0 gaps · reference **NIFTY**

Allow 120 days. The broader inward investment series differs from NSDL equity. Nifty supplies an imperfect reference for this cross-instrument total.

| Tail | Market | Dates | Before / during | +5 | +20 | Fee | Grades | ID |
|---|---|---:|---:|---:|---:|---:|---|---|
| Low | INR % | 4 / 4 | −1.34 / −0.85 | +0.05 / −0.11 | −0.30 / −0.43 | 0.15 | C / C | T23760 |
| Low | NIFTY % | 19 / 19 | −0.58 / −0.58 | +0.03 / −0.02 | +0.97 / +2.64 | 0.20 | C / C | T23761 |
| Low | IN10 bp | 18 / 17 | +6.60 / +7.50 | +0.90 / −0.70 | +3.90 / +1.30 | 1.00 | C / C | T23762 |
| High | INR % | 0 / 0 | — / — | — / — | — / — | 0.15 | C / C | T23784 |
| High | NIFTY % | 14 / 14 | +3.82 / +3.03 | +1.11 / +1.05 | −1.28 / −0.48 | 0.20 | C / C | T23785 |
| High | IN10 bp | 14 / 14 | −5.15 / −9.85 | −0.95 / +0.60 | +2.90 / −3.20 | 1.00 | C / C | T23786 |
