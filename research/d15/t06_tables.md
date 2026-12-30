# 6 · What qualified as a currency call

**THIN.** Two firm, personally attributed positions survived. Both were finance ministers. One local currency was stronger on the second subsequent reference date. Neither the cross-country difference nor the timing establishes an effect from the words.

## Admission before returns

Search 1997 through 28 Dec 2026. We checked the file years, source spans, available days and language coverage before merging prices. The [fixed reading list](t06_screen.csv) contains decisions and candidate interpretations, including rejected and collective remarks. Repeated headlines on one statement count once. [All proximity checks](t06_admission.csv) show each qualifying low date. No expansion based on returns.

* [BIS annual files](t06_archives.csv) include 20,866 speech documents across all 30 annual files, ending 2026-09-28. Search institutional and country names in the heading and currency words around a rebound, appreciation or undervaluation phrase. There were 97 candidate passages before reading for speaker, meaning and attribution. The BIS collection misses off-the-cuff executive, press and interview remarks.
* Reuters public archive, 295 dated headline files in deliberately selected stress periods. Calendar coverage spans Oct–Nov 2008, Feb–Mar 2009, Jun–Jul and Aug–Sep 2013, late Jul–early Oct and late Nov–mid Dec 2015, Jan–Feb and Jun 2016. Exact files and missing source receipts are [listed individually](t06_sources.csv). These stress dates oversample crises. The news archive is neither random nor continuous.
* Local corpora below use currency and directional words within roughly 150 characters, then assess personal attribution and the force of the language. [Exact regex and replay](code/t06_search.py) retain snippets privately in the local run cache. Counts are records scanned and matching passages, before deduplication across sources. Dates can be release dates. Absence of an admitted hit has little force.

|Search language and dated source|Records|Passages|Example search and disposition|
|---|---:|---:|---|
|[Indonesian BI statements](https://raw.githubusercontent.com/pagesibin/Bank-Indonesia-s-RDG-Corpus/155be01e1ce5c00c039a49f0b4b33f9662b194ec/out/corpus.csv) Jul 2005–Sep 2026|262|34|rupiah + akan menguat or undervalued. 13 collective candidates retained, one proximity hit.|
|[Korean news](https://codeload.github.com/jyshin0926/BOK-Working-Paper/zip/843fd735bce3f4cb6abb04f6def4762f354bd27e) 2016–17 and [minutes](https://codeload.github.com/HanahYoo/Deciphering_BOK_Minutes/zip/61aa317d95d1e1d0566ca5149804725966a1bd42) 2008–22|22,836 + 300|659 + 138|원화 or 원/달러 + 저평가 or 절상될. No qualifying attributed call identified. Mixed news date fields and unattributed speakers.|
|[Turkish Nayn](https://codeload.github.com/naynco/nayn.data/zip/36d7f2083787aabceac27b140e4dcbf59cf0dc80) May 2016–Dec 2018 and [supplement](https://codeload.github.com/abdullahrs/turkish-financial-news-annotation-dataset/zip/14b50edbc34c37fd5122cddcc183fe182798d9ca) with mixed dates|41,083 + 775|28 + 0|TL or lira + güçleneceğ or değer kazanacak. One firm call.|
|[Spanish Mexican pressers](https://codeload.github.com/roicort/ConferenciasMatutinasAMLO/zip/d32c8e80c0070a007829af741a3c61cd8ba2d6bf) Dec 2018–Sep 2024 and speaker extracts Mar–Apr 2020|1,550 + 38|24 + 8|el peso + fortaleciendo or subvaluad. One tentative call by a president in range.|
|[Portuguese presidential speeches](https://codeload.github.com/renatovalis/Clusterizacao_Discursos_Presidentes/zip/848934ff157b827f7f1339eab100e1cbd1001fb4) Jan 1997–Sep 2022|4,812|8|o real or o dólar + subvalorizad or vai cair. No firm call in range.|

Malformed records, noisy OCR, wording outside these expressions and jurisdictions without accessible news or executive archives all reduce recall. Language archives have very different spans. No complete 1997–2026 census is claimed.

## What was said

* **22 Jan 2016, Mexican finance minister.** [Reuters news archive](https://raw.githubusercontent.com/mike0sv/Reuters-full-data-set/f364f74ff3ac1652f16ac9127405684d000230b7/data/20160122.pkl), L2N1550V7, 08:54 UTC. Newspaper report that the peso was undervalued and auctions would continue. USD highs on 20 and 21 Jan. This is a report date, with no verified interview clock.
* **14 Aug 2018, Treasury and Finance Minister Berat Albayrak.** [Nayn archive](https://codeload.github.com/naynco/nayn.data/zip/36d7f2083787aabceac27b140e4dcbf59cf0dc80), 2018 file, record 149999. “TL'nin daha da güçleneceğini göreceğiz” expresses further lira strengthening. USD highs on 9, 10 and 13 Aug. The day's fix may predate the remark.
* **Governor, conditional.** [Reuters, 22 Sep 2015](https://raw.githubusercontent.com/mike0sv/Reuters-full-data-set/f364f74ff3ac1652f16ac9127405684d000230b7/data/20150922.pkl), L4N11R1HX, 03:14 UTC, Bank Negara chief. Ringgit recovery hinged on resolution of 1MDB. Proximity is visible only afterwards, on 23 and 25 Sep.
* **President, expectation.** [López Obrador, 10 Mar 2020](https://raw.githubusercontent.com/NOSTRODATA/conferencias_matutinas_amlo/e70a6cda60146d235b647b9197ba5df07f3ed626/2020/3-2020/marzo%2010%2C%202020/csv_por_participante/PRESIDENTE%20ANDRES%20MANUEL%20LOPEZ%20OBRADOR.csv), “espero que se vaya fortaleciendo el peso”. The low was still two sessions away on 12 Mar. No qualifying PM.
* **Institution.** BI release 176315b, 18 Aug 2015, collective assessment around lows on 13 and 17 Aug. No personal attribution. None of these last three enters the direct count.

## Reference date outcomes

A ten-year low means a high including ties in local units per USD versus all observed fixes since the exact calendar anniversary, with no missing fix in the full decade. Any window with a gap is ineligible, which removes many early comparison dates. An all-time low with that history qualifies automatically. Earlier records without ten years of reliable history are missed. D0 is the report date or next reference date. Use the same day and three sessions either side. Separate the dates that qualify only by a subsequent low to avoid putting future information into the main comparison. Fixing times differ by country and preclude intraday attribution.

Ranked by C12 state distance to 28 Dec IDR using all five rows. Only two direct remarks exist here. Each entry shows **observed % / all comparable dates' median % (n)**. USD pair, previous reference to D0, +1, +2 and +20 reference sessions. +20 is background only, **not caused by the event**. Base includes all complete same-country dates since 1997 in the same low timing category, including the event. Exclude crossing-year controls. No reported event crosses 31 Dec. [Counts, directions, absolute moves](t06_baselines.csv) and [exact endpoints](t06_cases.csv).

|Report|Reading|Distance|D0|+1|+2|+20 background|
|---|---|---:|---:|---:|---:|---:|
| 2015-08-18 IDR | board | 0.41 | -0.39 / +0.10 (225) | -0.18 / +0.15 (224) | +0.30 / +0.17 (224) | +4.00 / +0.93 (206) |
| 2015-09-22 MYR | conditional | 0.52 | +1.03 / +0.13 (32) | +2.03 / +0.43 (32) | +2.02 / +0.65 (32) | +0.16 / +1.34 (28) |
| 2016-01-22 MXN | direct | 0.68 | -0.19 / +0.22 (162) | -0.35 / +0.07 (162) | +0.09 / +0.14 (162) | -1.44 / +0.04 (157) |
| 2020-03-10 MXN | expectation | 1.70 | -1.29 / +0.45 (56) | -0.70 / +1.28 (54) | +3.92 / +1.93 (54) | +14.29 / +3.14 (51) |
| 2018-08-14 TRY | direct | 2.24 | -5.58 / +0.06 (1,395) | -11.15 / +0.14 (1,388) | -15.37 / +0.22 (1,381) | -6.11 / +1.57 (1,268) |

On +1, a local rise occurred on 79/162 comparable Mexican dates and 284/1,388 Turkish dates. Multiplying those proportions gives **10.0%** for two of two under independent draws. This rough benchmark ignores clustered stress days, retrospective wording and selection. On +2 the Mexican pair had fully reversed. Local appreciation was then 1/2 against 72/162 and 234/1,381 respectively. The Turkish magnitude dominates any pooled statistic.

**Policy through D0 + seven calendar days.** Compare BIS effective rates from the last local business day before the remark through the last open day of the week, checking each weekday against national holidays. No increase across the two direct cases or the three supplementary rows. The Turkish holiday on 21 Aug 2018 leaves 20 Aug as the final policy observation. [Prior and last dates, rates and coverage](t06_cases.csv). Mexico [sold USD 200m at auction on 26 Jan](https://raw.githubusercontent.com/mike0sv/Reuters-full-data-set/f364f74ff3ac1652f16ac9127405684d000230b7/data/20160126.pkl), Reuters E1N14R006 at 16:13 UTC. Reserve sales in Turkey and all supplementary observations are unknown. Thus confirmed policy support n=1, verified neither n=0, unresolved n=1 among direct remarks. A weekly reserve change would mix intervention with valuation and other flows.

## State at the previous reference fix

5/21-session changes and distance from 50/200 means in %. US two-year moves in bp over 5/21 observations, with US rates and leveraged positioning lagged one day at the previous fix. Realised volatility is 20-session versus its preceding 252-session median. MXN positioning is leveraged net local contracts and percentile. [All higher, lower or equal, and unknown cells](t06_splits.csv) include n, dates, outcomes and unsplit counts for direct and wider sets separately.

|Anchor|5 / 21|50 / 200|US 2y|RV ratio|Leveraged|
|---|---:|---:|---:|---:|---:|
| IDR 2026-12-28 | -0.10 / +0.48 | +0.93 / +3.43 | +15 / +23 | 0.47 | unknown |
| IDR 2015-08-18 | +2.53 / +3.93 | +3.34 / +7.33 | +0 / +6 | 0.93 | unknown |
| MYR 2015-09-22 | -1.03 / +2.45 | +5.09 / +13.94 | -2 / +2 | 1.53 | unknown |
| MXN 2016-01-22 | +3.37 / +8.40 | +8.04 / +13.52 | -8 / -15 | 0.87 | -38,193 / 25 |
| MXN 2020-03-10 | +7.37 / +13.47 | +12.02 / +10.33 | -37 / -95 | 2.95 | +74,935 / 93 |
| TRY 2018-08-14 | +33.52 / +42.22 | +42.43 / +64.75 | -2 / +1 | 6.01 | unknown |

**Alternative same-currency comparison.** The five nearest previous IDR same or prior-three-session low settings with complete paths, regardless of speeches. Same C12 distance and reference windows. March dates overlap. [Components and endpoints](t06_nearest.csv).

|IDR date|D0 %|+1 %|+2 %|+20 % background, not caused by the event|
|---|---:|---:|---:|---:|
| 2026-03-18 IDR | +0.21 | +0.01 | -0.19 | +1.31 |
| 2026-03-20 IDR | -0.21 | -0.38 | -0.41 | +0.99 |
| 2026-03-19 IDR | -0.20 | -0.40 | -0.57 | +0.80 |
| 2015-07-24 IDR | +0.44 | +0.59 | +0.21 | +3.89 |
| 2026-03-11 IDR | +0.19 | +0.12 | +0.20 | +1.36 |

On 28 Dec USDIDR was 18,448.00 by ECB cross, a ten-year high on this grid, and 18,458 on the final available Yahoo hourly bar ending 16:00 New York. Neither verifies the exact 18,457 print in the brief. Prior fix 24 Dec. The [22–28 Dec audit](t06_marks.csv) uses ECB crosses on 22–24 and 28, with 25–27 outside the reference grid. BIS policy levels end 21 Dec for IDR, MYR, MXN and 18 Dec for TRY. Subsequent policy states unknown.

## Sources wanted

A dated Indonesian statement identifying the speaker on 28 Dec, full regional executive and wire archives, country-by-country gross reserve sales, and seven supplemental Mexican speaker extracts returned HTTP 503 (3, 11, 20, 24 and 31 Mar, 4 and 21 Apr 2020). [Source receipts](t06_sources.csv) list the failed URLs. Rebuild the shared market inputs, then run t06_search.py, t06_scan.py and t06_report.py in order. The manual ledger is in [t06_freeze.py](code/t06_freeze.py).
