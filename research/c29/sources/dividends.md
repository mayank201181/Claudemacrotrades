# Cash dividend calendar

**Partial coverage.** The dated releases give the strongest historical foreign cash series for Taiwan. Most other markets lack a long history of either announcement dates or contemporaneous offshore holdings. The broad archive is a way to audit that gap. It cannot establish a complete annual top-ten ranking by foreign receipts in every country.

## Counts before applying market or entry filters

One row per security and local payment day, plus one Korean aggregate. **Prior** requires a public date strictly before payment and payment through 26 December 2026. **Days** counts unique local dates. **Early** counts prior rows through 2018. **Cash** counts prior rows with a usable gross or foreign amount also dated before payment. **Foreign** requires foreign cash or gross plus a published ownership measure. The final three columns cover 28 December 2026 through 27 February 2027. They are counts of schedules, schedules with cash amounts and schedules with foreign proportions. Zero means no qualifying evidence in the sources below.

| Currency | Rows | Prior | Days | Early | Cash | Foreign | Forward | Cash | Foreign |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| KRW | 1,513 | 21 | 11 | 0 | 3 | 1 | 2 | 2 | 1 |
| TWD | 5,633 | 4,092 | 1,084 | 1,246 | 3,384 | 2,728 | 2 | 2 | 2 |
| IDR | 3,386 | 648 | 279 | 0 | 27 | 27 | 15 | 15 | 15 |
| INR | 119 | 65 | 58 | 24 | 51 | 47 | 0 | 0 | 0 |
| THB | 7,384 | 693 | 73 | 0 | 0 | 0 | 1 | 0 | 0 |
| MYR | 48 | 48 | 45 | 0 | 21 | 0 | 0 | 0 | 0 |
| JPY | 5,175 | 5,044 | 251 | 0 | 4,632 | 33 | 73 | 73 | 1 |
| All | 23,258 | 10,611 | 1,377 | 1,270 | 8,118 | 2,836 | 93 | 92 | 19 |

These counts are upper bounds on observations for any lead or lag. Thousands of issuers can share one date. All-market days count each calendar date once. Another 12,517 rows are retrospective, 24 have no dependable public day and 13 were verifiable only on payment day. The oldest schedules come from incomplete samples, with especially heavy overlap between 2026 and the Japanese and Thai series. A dated schedule or first possible distribution day may differ from the credit timestamp, especially on weekends, after amendments or where final approval is pending.

## Reading the evidence

- `date` is the scheduled local payment or first distribution day. Ex, record and AGM dates are kept separately where available. No fixed lag from those dates creates a payment.
- `known_date` records the earliest evidence located for the retained schedule. `exact` denotes a dated issuer filing or exchange announcement. `by` is an upper bound from a dated publication, a snapshot with the same terms or a verified meeting with an explicit prior schedule. A mirror timestamp is evidence of the calendar by that date only. It cannot establish the first dissemination time. `post` and `unknown` are retained for audit. An archive of an old payment can be much newer than the payment itself.
- `source` and `known_source` link to the public records, separated by pipes. The latter can be empty when the first source supplies both facts. Notes identify report pages, filing numbers, units, amendment dates, share categories and the basis for estimates. The records include secondary transcriptions and archived press reports where a direct issuer file was unavailable.
- `amount` is in full units of `unit` before FX translation. A blank means the amount was unavailable or unsupported. `gross` is a published or mechanically derived issuer amount. Multiply by `foreign_share` only where present. `foreign` already represents estimated foreign cash. `none` excludes the amount from sizing. `metric_known` is the latest required date for a usable size, which may follow the calendar announcement or even the payment.
- A foreign registration or published shareholder category proxies eligibility. Tax, direct reinvestment, hedges, depository arrangements, nominee accounts, home-currency retention and actual repatriation remain unobserved. The negative sign tests the local-selling hypothesis. It does not assert an FX conversion.

## Taiwan

The principal sources are [FinMind issuer schedules](https://github.com/ed123698745ed-oss/mops-fetch-test/tree/6693a44b58bd1037c0ffd6cfd5fe57902fae545d), [archived MOPS disclosures](https://github.com/shinbutou/nccu_bigdata/tree/4c3a9cceee4709886a963cf0ae372d2506e29170/databases) and a [second FinMind export](https://raw.githubusercontent.com/wenchiehlee/Python-Actions.FinMind/da3f777581e414b295486fb552c71c87ac47f3db/data/stage1_raw/raw_dividend_schedule.csv). The latter uses an ambiguous meeting-date header. [Line 23 of its mapper](https://github.com/wenchiehlee/Python-Actions.FinMind/blob/da3f777581e414b295486fb552c71c87ac47f3db/skills/skill-finmind-fetch/scripts/fetch_type19.py#L23) populates that field from `AnnouncementDate`. A FinMind date may reflect amended terms. Where an earlier MOPS filing names the same payment day, that filing dates the schedule. Rate changes delay sizing. Explicit weather changes move the payment, while 21 unresolved weather notices lose prospective status. Older Goodinfo-format cash histories without a matching release stay retrospective.

The usual holding measure is TWSE MI_QFIIS foreign shares including mainland holdings divided by issued shares. The snapshot is the Friday strictly before the FinMind or MOPS entry, falling back to the nearest earlier available session within ten days. When participating shares are available the cash estimate is DPS times participating shares. With only a foreign share count, foreign cash is DPS times that count. Empty holdings never imply domestic ownership.

- **TSMC, 7 January 2027.** The 11 August board release named payment day. The November amendment changed the rate to TWD 7.00000137 and fixed gross at TWD 181,526,590,469. The [16 December register](https://www.twse.com.tw/rwd/zh/fund/MI_QFIIS?date=20261216&selectType=ALLBUT0999&response=json) gives 17,471,115,532 foreign shares of 25,932,364,970. The check using DPS gives TWD 122,297,832,659 before tax. The row links the original 6-K, contemporaneous CNA dispatch and amendment.
- **TPEx 4749, 28 December 2026.** An issuer snapshot dated 27 November before the ex-date supplies 94,732,865 shares and 13.99% foreign ownership. TWD 4.5 times issued shares is a gross proxy. The register on record day may differ.

## Korea

- The [FineAnts cash payment field](https://raw.githubusercontent.com/codesquad-members-2023/FineAnts-team-02/49b67fe3af72fda005d5df667ff39d051463f52c/fineAnts_app/src/main/resources/dividends.tsv) is separate from the allocation base date. Its 2 November 2023 snapshot leaves most payments, in particular April, retrospective. The DART receipts for Kakao, SK Telecom, Samsung Electronics and Hyundai Motor carry actual announcement dates and explicit values for items 3, 5, 6 and 7. Kakao's 25 April 2023 payment can therefore be used from its February filing. The rest of the 2023 April book still lacks firm advance dates.
- **27 November 2026.** The KCIF projection cited by Edaily on 25 November is KRW 15.8tn of foreign receipts across payers. The 29 October Samsung filing gives its separate company-wide amount. That issuer row has `scale_basis=none` and contributes no incremental size to the KCIF total.
- **29 December 2026.** The 27 November Korea Economic TV and Hankyung digests put SK hynix foreign receipts at KRW 6.9799tn on gross of KRW 14.1035tn. The proportion in the file is their quotient.
- **30 December 2026.** DART receipt 20261029800269 gives Hyundai Motor's expected KRW 656,885,882,500 including three preferred classes. The issue-wide foreign amount could not be verified. A common-only holding percentage would measure a different base.

## Indonesia

[IDX histories](https://github.com/mitbal/daguerreo-data/tree/fe396683631694388a7d4be6d946a1e373607eb5/jkse/dividends) use the first committed matching ticker, ex-date, cash date and rate, timed in Jakarta. [Issuer disclosures and KSEI notice transcriptions](https://github.com/seoultra/stocks-idx-data/tree/16c51d3a7a58da0db3ffd57e52a41490071fb530/issuers) take precedence over conflicting archive dates. A dated schedule release can improve the public day. A standalone meeting date cannot. Where a historical total has no reliable joint as-of date with foreign ownership, it is kept for reference only.

For recent payments the loader checks an [IDX disclosure digest](https://github.com/komunika-mi/the-signal/tree/f855c65b90f921d910fe672d884bb5237dce19b6/berita) for a named issuer, explicit payment phrase and matching calendar day. Forward gross values are checked at the precision published in each article. GEMS is USD-denominated. Its receipt does not necessarily generate an IDR sale. The [30 November KSEI holder file](https://raw.githubusercontent.com/yufyfirdiansyah/ksei-foreign-flow/182fe8bc600f681b5b2e7a329ee94a8bf4ffefc8/data/snapshots/2026-11.json) was archived on 6 December. Divide foreign registered units by total registered units, or multiply the foreign count by an established IDR DPS. The monthly archive gives no earlier independent publication proof for its older snapshots. No November ownership is applied retrospectively to the April–July season.

## India

The [FY25 annual reports](https://github.com/hemanth090/nifty-rag/tree/06712ac77d00babd97c65507520d0bcdee3e5caa/data/pdfs), other issuer reports and BSE letters are linked by name and physical PDF page. A signed exchange cover letter dates the accompanying calendar. For older packets the AGM day is a conservative publication bound only if the notice names the payment start and a later report confirms the same meeting took place. The later report corroborates the meeting and supplies no inputs to that estimate. Where the publication day remains unresolved the archive or later release supplies retrospective evidence.

- A single date framed as “on or after” denotes the first scheduled day. Dates given only as deadlines, undated formulas or ranges are excluded. The 2024 Nestlé interim had conflicting August dates. The 2026 Nestlé final amount excludes a second special component for the same day. The 2026 TCS schedule was public before payment while the size evidence was established later.
- Foreign categories differ by firm. Most rows use March FII or FPI holdings. Notes specify treatment of GDRs, ADRs, non-residents and foreign banks. Maruti uses Suzuki's foreign promoter stake alone. Trent uses the reported foreign corporate share. These are partial ownership estimates. March shares × DPS can differ from actual qualifying shares.
- Approaching record dates such as TCS in January do not establish future payment days. No Indian schedule inside the horizon met both date checks in these sources.

## Thailand and Malaysia

[SET and mai cash actions](https://github.com/kidchenko/thaidividends/tree/e815a0af009f105caf51ee3b89189de7ed1cce0c/data) require a current ordinary equity listing, positive baht dividend and confirmed payment. Funds, tentative rows and international depositary receipts are excluded. The first matching commit is dated in Bangkok. This creates survivorship risk and leaves the pre-2026 archive retrospective. Multiple distributions on a single ticker-day count once. **Frasers Property Thailand** has THB 0.35/share scheduled for 12 February 2027, verified by 8 November. A stale May share count would not establish the November entitlement count.

Malaysian coverage combines [dated AGM notices and announcement reports](https://github.com/RainyBread/IDQSmodel/tree/7e6e5cd48cfb9f98d3a0440e49889cd6aee7219b), AEON Credit's notice and numbered articles from The Edge Malaysia. Conditional final distributions and amendments matter. Apollo’s superseded 2020 proposal is excluded. Aggregate amounts are proposed company totals or the F&N stated share basis times DPS. No dependable nonresident participation measure was established for either country. No confirmed Malaysian forward schedule was found.

## Japan

The [TDnet archive](https://github.com/yukizi1113/tdnet/tree/dcdc3d7ff3a9d7d4f6cdd52cd75a995c7f92aaea) spans 17 December 2025 to 24 December 2026. Each event links its filing and dated manifest. The procedure reads 15,687 results ZIPs and 2,341 dividend-related PDF releases. Of the ZIPs, 168 have no supported summary. There are 5,235 instances of an explicit payment day matching both the XBRL field and the visible label, before consolidating amendments and repeated filings. Two submissions for 5721 wrongly tag the securities report date as the payment day. Both have nil ordinary DPS and a dash next to the rendered payment label. They are excluded.

- Keep the latest terms for a company, fiscal year and reporting quarter, dated from the first filing in the uninterrupted run of those terms. Changes to the amount delay sizing. For 4762, the change to 30 November 2026 was public on 27 November.
- Prefer the explicitly scheduled payment start. The resulting file has 5,025 such TDnet entries. When the resolution's record day exactly matches the reported period end, 38 discrepancies with a nearby legal effective date can be reconciled to a single payment. Subaru's June 2026 legal effective day was the 24th and cash began on the 25th. For 52 additional releases only the legal effective day is supported. Four are upcoming, namely 8077, 7640 preferred, 7888 and 5869. Bank credit on that exact day remains unverified.
- Resolution totals come from the current column of the filing. An annual amount applies only when the sole distribution was the final dividend. For 1,983 rows including 21 forward, ordinary DPS times reported ordinary shares less treasury is a gross proxy. The share period is the payment's own quarter-end. The parser avoids split and consolidation disclosures unless the post-split basis was verified. Treasury trusts and rounding can make these estimates differ from the ultimate distribution. 9206 paid Class A only and is explicitly labelled.
- Supplementary historical Tanshin releases, archived OCR texts and [EDINET annual returns](https://github.com/knowyouareloved/tokyo-comps/tree/c98560f282ab50c5da16283f2b9e877e4e8c05fe/data) supply older schedules and ownership. EDINET ordinary foreign corporate and individual trading units are divided by total ordinary units and gated by the annual filing date. A later annual filing cannot establish an earlier pre-payment size. Separate Astellas disclosures supply the March and September 2026 holdings.
- **Park24, 29 January 2027.** The largest observed upcoming Japanese gross is JPY 11.097bn at JPY 65/share. The 15 December data book on PDF page 19 shows 71.303m foreign shares of 171.048m issued, or a reported 41.7%, at end October. This is the only forward Japanese schedule with a verified foreign proportion in this collection.

## Large-payer coverage

This check ranks each issuer or share class by its largest **observable single distribution**, including upcoming dates. It requires a pre-payment schedule and local-currency gross known before payment. Samsung's gross is included for coverage only. A foreign-only estimate, USD cash, an undated figure or a later archive cannot establish rank. The rank is descriptive and never used to select historical observations. It is sample-dependent, especially for India, Korea and Malaysia. Complete national top-ten lists each year remain unverified.

| Market | Gross amounts available for ranking | Largest observed codes | Foreign measure on ranked payments |
|---|---:|---|---:|
| Taiwan | 326 | 2330, 2603, 2454, 2317, 2609, 2382, 1303, 2891, 2303, 3711 | 10 of 10 |
| Indonesia | 14 | BBRI, BMRI, UNVR, SRTG, NCKL, CITA, IBST, DVLA, RDTX, GDST | 10 of 10, forward only |
| India | 24 | HDFCBANK, SBIN, TCS, INFY, ICICIBANK, ITC, HINDUNILVR, TATASTEEL, MARUTI, BAJAJ_AUTO | 10 of 10, differing categories |
| Japan | 3,082 | 7203, 8306, 8316, 3659, 7182, 4519, 2914, 8411, 8058, 9432 | 3 of 10 |
| Korea | 5 | 005930, 000660, 005380, 017670, 035720 | 1 of 5 plus the separate KCIF aggregate |
| Malaysia | 7 | HEIM, FN, CARLSBG, CCK, APOLLO, CIHLDG, OCB | 0 of 7 |

For Thailand the only comparable screen here uses [FY2025 dividends paid](https://raw.githubusercontent.com/kidchenko/thaidividends/295e7cc6d6ba84bd9a10677a68fa0fc47f1e5a21/data/fundamentals.json) in the 10 May 2026 snapshot. The [same-day company file](https://raw.githubusercontent.com/kidchenko/thaidividends/295e7cc6d6ba84bd9a10677a68fa0fc47f1e5a21/data/companies.json) gives the baht-denominated domestic company names. Among 563 with a 31 December year-end, a nonzero reported dividend and “PUBLIC COMPANY LIMITED” in the name, the ten largest were PTT, ADVANC, PTTEP, KBANK, KTB, CPF, BBL, TTB, CPALL and BDMS. All ten have later payment days with advance evidence. None has a verified foreign fraction in these files. Annual totals are deliberately kept separate from individual distributions.

## Reproduction

Use Python 3.11 or later, Requests, Git, Poppler `pdftotext` and pytest. Run from the repository root. Keep the public archive outside the checkout. The cold build is large and rate-limited. TWSE history is requested at most once every four seconds. A completed cache permits an offline repeat by omitting `--fetch`.

```sh
python research/c29/sources/dividends.py --cache /tmp/c29-dividends --fetch --out /tmp/c29-payments.csv
cmp /tmp/c29-payments.csv research/c29/sources/dividends.csv
python research/c29/sources/dividends_coverage.py --cache /tmp/c29-dividends
python -m pytest -q research/c29/sources/dividends_test.py
```

GitHub sources are pinned to public commits. The loader uses bare repository history for the SET and IDX observation clocks and a few related filing archives. The July 2025 IDX snapshot used two dots before the CSV suffix. Its source links retain that spelling. Report pages transcribed by hand are recorded in `dividends_india.py` and `dividends_records.py`. TWSE's dated endpoints can be revised, and a public mirror may later disappear. The CSV includes the extracted event facts and citations. External price histories, issuer documents and other source files remain outside this directory.

The source audit matched 9,855 distinct GitHub file links to commit paths, TDnet manifests or direct downloads and 320 TWSE URLs to dated responses. The 783 GitHub revisions linked in the event file predate 26 December 2026 at 16:04 UTC. The offline rebuild matched the supplied CSV byte for byte. These checks establish provenance and reproducibility. They cannot guarantee a mirror captured every revision, a projected distribution was ultimately paid or the cash crossed the FX market.
