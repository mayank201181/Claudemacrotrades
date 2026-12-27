# Money due in Watch

**The largest near-term overseas payment is SK hynix on 29 December, an expected date.**
The next large Taiwan payment is on 7 January, with a currency reference likely on 31 December.
The amounts measure potential exposure. Reinvestment, elections, hedges and early funding all break
the link between a payment and a currency order. [C29](https://github.com/mayank201181/Claudemacrotrades/tree/85e0eaee1f104a1478f2aaca121d048fb825d427/research/c29)
found no reliable currency move. This build reuses that work without repeating its tests.

The [sample](../flowcal/sample/flowcal.json) is a real 27 December 2026 run. Of 318 entries, 85 fall in
the first five business days through 4 January. Between 28 December and 31 January there are 224 entries,
190 with a gross dollar amount, 38 with a foreign dollar amount and 37 with a turnover comparison.
Four exceed 1%. One earlier local payment remains in the previous three days. The file ends on 1 March
2027. Coverage thins beyond January.

## Reading the page

- The default is the current New York trading day through the fifth business day's close. The day rolls
  at 17:00 New York, including in summer. Like Next 2 days, the count skips weekends, 25 December and
  1 January. Local events between the endpoints remain visible. Four weeks means 28 calendar days.
  All dates runs to the last row. Day headings use the payment market. If the publisher gives no hour,
  the Singapore range covers 09:00 to 17:00 local time, using the market's time zone and daylight saving.
- Up to three sentences name the largest overseas exposures. Within a day, the overseas percentage sorts
  first. One fold holds everything lacking that comparison, including a published overseas amount without
  a denominator. Bars use a single zero-based scale rounded up to the next whole percentage point.
  Only shares strictly above 1% qualify. Colour and words give the possible direction in the named currency.
- Opening a payment gives both parties, reason, dates, local and dollar totals, ownership, timing, previous
  cases and links. **Certain** means a fixed term or a confirmed result. **Expected** means a published
  plan, conditional payment or reported expectation. **Estimated** means a calendar or settlement inference.
  A separate estimate label applies to cash. “Public by” is an upper bound on the first public date found,
  often the issue date or the latest constituent date in a group. A first announcement is unavailable for
  the calculated hedge windows. There are no unannounced annual forecasts in this edition.
- A dividend can convert after receipt. For Korea, [Yonhap Infomax](https://news.einfomax.co.kr/news/articleView.html?idxno=4446436)
  and the [Korea Center for International Finance](https://www.kcif.or.kr/finance/financeView?mn=002002&pg=1&rpt_no=37739&skey=A&sval=)
  discuss staggered conversion and reinvestment. For Taiwan, [Central News Agency](https://www.cna.com.tw/news/afe/202605060336.aspx)
  reports the central bank's description of remittances. The individual issuer's terms take precedence.
  No exchange day is assigned from a payment date alone.

## Evidence for the five anchors

The extracts below retain the publisher's numbers. Ellipses omit intervening fields. Where a date and
amount come from separate publications both are identified. Dollar equivalents use 24 December observations.

### SK hynix, 29 December 2026

The [28 October Korea Exchange filing](https://kind.krx.co.kr/external/2026/10/28/000045/20261007000694/61500.htm)
says “5. 배당금총액(원) 14,103,466,480,000 … 6. 배당기준일 2026-11-30 … 7. 배당금지급 예정일자 -”.
The total can change with the final share count. The record date is 30 November. The payment field is blank.
[Yonhap Infomax, 25 November](https://news.einfomax.co.kr/news/articleView.html?idxno=4446436) says
“지급일은 삼성전자가 이달 27일로 확정됐고, SK하이닉스는 12월 29일로 추정된다.”
That is an estimate for SK and a November payment for Samsung. [Herald Economy](https://biz.heraldcorp.com/article/10955183)
reports “이달 말 6조9799억원을 외국인에게 지급할 SK하이닉스”. That gives KRW 6.9799 trillion overseas,
about $5.235 billion or 3.996% of a day. No fixed exchange time is public.

### Hyundai Motor, 30 December 2026

The [29 October filing](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261029800269)
([archived filing text](https://raw.githubusercontent.com/mhju0/filing-footnote/fa526f9e8b4dc3acde9e6eb56abd3a6b517bebd7/backend/tests/fixtures/events/dart/document/20261029800269.xml))
says “5. 배당금총액(원) 656,885,882,500 6. 배당기준일 2026-11-30 7. 배당금지급 예정일자 2026-12-30”.
The board's estimated KRW 656.886 billion includes ordinary and preferred shares. A matched foreign
split across classes was unavailable. The row therefore has no turnover bar.

### Taiwan Semiconductor Manufacturing Company, 7 January 2027

The [11 August board release](https://pr.tsmc.com/english/news/3332) states “the dividend will be paid on January 7, 2027.”
The [issuer filing reproduced in Taiwan](https://tw.stock.yahoo.com/news/%E5%85%AC%E5%91%8A-%E5%8F%B0%E7%A9%8D%E9%9B%BB%E8%A8%82%E5%AE%9A%E6%B0%91%E5%9C%8B115%E5%B9%B4%E7%AC%AC%E4%BA%8C%E5%AD%A3%E4%B9%8B%E7%8F%BE%E9%87%91%E8%82%A1%E5%88%A9%E9%99%A4%E6%81%AF%E4%BA%A4%E6%98%93%E6%97%A5-111356412.html)
has “3.普通股發放股利種類及金額:現金股利 NT$181,526,590,469元 … 12.普通股現金股利發放日期:116/01/07”.
The [25 November amendment](https://investor.tsmc.com/sites/ir/dividend/additional-detailed-announcement/Dividend%20adjustment_20261125.pdf)
left the total unchanged. [Exchange ownership on 16 December](https://www.twse.com.tw/rwd/zh/fund/MI_QFIIS?date=20261216&selectType=ALLBUT0999&response=json)
gives 17,471,115,532 foreign and mainland shares out of 25,932,364,970 issued. That implies an estimated
$3.707 billion before tax, 3.821% of a day. Eligible overseas investors default to dollars and can elect
Taiwan dollars. The [issuer terms](https://investor.tsmc.com/english/dividends/2q26) use the previous Friday
at 11:00 Taipei with a prior-business-day holiday fallback. That points to 31 December. The reminder
does not duplicate the payment or imply that a trade takes place then.

### United States Treasury, 31 December 2026

- **Issues.** The [quarterly calendar](https://home.treasury.gov/system/files/221/TentativeAuctionScheduleQ42026.xml)
  gives `<SettlementDate>2026-12-31</SettlementDate>` for the two-, five- and seven-year notes and
  the inflation-linked five-year reopening. The [financing statement](https://home.treasury.gov/news/press-releases/sb0678)
  gives “2-Year 3-Year 5-Year 7-Year 10-Year 20-Year 30-Year FRN … Dec-26 69 58 70 44 39 13 22 28”
  in billions and “the December 5-year TIPS reopening auction size at $24 billion”. The four plans
  are $69 billion, $70 billion, $44 billion and $24 billion, **$207 billion face**. Final proceeds can
  differ. The issuer's last two abbreviations denote floating-rate notes and inflation-protected securities.
- **Interest and principal.** There is no single published aggregate sentence. The
  [monthly statement, table 3](https://fiscaldata.treasury.gov/datasets/monthly-statement-public-debt/detail-of-treasury-securities-outstanding)
  ([30 November copy](https://raw.githubusercontent.com/hplendl/predictive-hourglass-model/main/data/mspd3.json))
  gives, for example, `security_class2_desc = 912828YX2`, `interest_pay_date_2 = 12/31`,
  `maturity_date = 2026-12-31` and `outstanding_amt = 35011.7014` in millions of dollars. That line
  contributes $306,352,387.25 of interest. The [28-line reconciliation](../flowcal/us_20261231.csv)
  shows each scheduled half-year coupon on outstanding face less [settled repurchases](https://raw.githubusercontent.com/SecondOrderEdge/duration-monitor/main/data/processed/buybacks_security_details.parquet)
  through 22 December. Blank principal cells denote other maturities. Blank repurchase cells mean no matched
  retirement in that interval. Add before rounding. Estimated interest is **$26,572,170,153.50**.
  Three notes return **$168,177,259,300** of principal. Neither total is netted against issues.
- For each security the [Treasury investor table](https://home.treasury.gov/system/files/276/December-22-2026-IC-Coupons.xls)
  gives original foreign and international awards, including reopenings. Apply the security's fraction to
  each remaining payment, then sum. This estimates $3.303 billion of foreign interest and $20.948 billion
  of foreign principal. Trading since issue and the allocation of repurchases can change both.

### Eurosystem, 7 January 2027

The [European Central Bank operation history](https://www.ecb.europa.eu/mopo/implement/omo/html/top_history.en.html)
prints “20260111 | OT | USD | USD 7-days | 17/12/2026 | 07/01/2027 | 21 | 0.3465 bn”.
Despite the standard seven-day label, the actual dates span 21 days. Banks repay **$346.5 million**.
The [daily operations series](https://data-api.ecb.europa.eu/service/data/OMO/B.U2.T.OT....USD?startPeriod=2007-01-01&format=csvdata)
rounds this to 347 million. One tender reference earns one maturity. No spot conversion is required.

## What runs and how the inputs are read

[The workflow](../.github/workflows/flowcal.yml) runs on main at 11:03 and 23:03 UTC, or 19:03 and
07:03 in Singapore, on relevant main pushes and by manual dispatch on main. The minutes avoid existing
schedules. The two actions use commit hashes. Python 3.12 packages, including transitive dependencies,
use exact versions. The checkout does not persist credentials. The built-in repository token is confined
to the publication step. Only `flowcal.json` and `site/vercel.json` with deployments off go to
`flowcal-data`. A lease on its previous tip prevents overwriting a newer publication. No login or key is
needed to collect data. This draft does not activate the job.

[build.py](../flowcal/build.py) reads the last edition, runs independent readers and matches a payment
by a stable key before filtering its day. [model.py](../flowcal/model.py) applies units, time zones,
ownership and historical comparisons. [feeds.py](../flowcal/feeds.py) supplies public downloads,
payment calendars and dollar translations. [flowcal.js](../site/flowcal.js) reads the data branch only
when selected. The [sample](../flowcal/sample/) includes the four offline browser captures.

### Reachability

[probes.csv](../flowcal/probes.csv) lists all 83 addresses and both results from [probe.py](../flowcal/probe.py),
one fresh isolated Python process per address on 27 December. In both passes, **44 returned 200, 38
were refused by the network tunnel and one returned 503**. These apply to this runner. A successful
download alone says nothing about the available dates or schema. The sample's 30 successful groups
comprise 27 readers, the hedge calendar and two conversion providers. Some use archives. An empty
future schedule can be a valid result.

| Reader | Source, method and limits |
|---|---|
| [Taiwan](../flowcal/dividends.py) | Taiwan Stock Exchange ownership answered. The distribution endpoint and Taiwan Depository and Clearing Corporation did not. Read cash payment and ex dates from the FinMind archive and fill documented gaps from company notices. Use foreign plus mainland shares over issued shares on the record day, or the latest available preceding observation. Advanced Echem Materials trades on the separate Taipei Exchange. |
| [Japan](../flowcal/japan.py) | Direct exchange pages failed here. Read archived exchange accounts and resolutions. [filings.csv](../flowcal/filings.csv) holds 72 document references and names, without cash dates. Compare the tagged and visible payment dates, scale thousands and millions, prefer a matching resolution, use annual cash only when there is one instalment. Otherwise estimate from shares less treasury stock where unambiguous. Reopen earlier active disclosures and scan the latest seven days of accounts. Corrections and separate resolutions still need a person. |
| Indonesia and Thailand | Direct exchange and depository pages failed. Read archived Indonesian payment files and the latest eligible monthly depository snapshot, no more than 75 days old. Divide foreign units by securities held. Substitute checked filing totals when available. Read the Thai exchange calendar archive for baht cash payments. Without a defensible share count, leave totals open. |
| Other company notices | Korea's KIND and DART filing services, Hong Kong Exchange, Singapore Exchange and both Indian exchanges failed direct probes. Use the linked issuer, exchange or regulatory text in [dates.csv](../flowcal/dates.csv). The same file carries the checked Australian and European corporate dates, deals, pension authority, index entry, tax deadlines and options. A press reproduction or estimate names its publisher. |
| [United States](../flowcal/treasury.py) | Treasury refunding calendars, financing statement and investor allotments answered. Match auction month, original tenor and type. Replace a plan with awarded face when the public results archive includes it. TreasuryDirect and Fiscal Data failed direct probes. Use archived monthly debt, original allotments and two matching buyback files. Verify security totals against operation totals. Keep buyback settlement once and withhold unfilled ceilings. |
| [Japan, supply and loans](../flowcal/jgb.py) | Ministry calendars, awards and plans answered. Read awarded yen in billions and include published noncompetitive awards. The notice supersedes the settlement convention and results supersede both. A two-year issue normally pays at the start of the following month. Read Japanese six-month transfer and one-year energy loan notices for repayment day and accepted amount. |
| [Britain and Japan, debt service](../flowcal/bonds.py) | The British register and ownership pages failed direct probes. Read the archived debt office stock, redemption dates and semiannual interest days. Use the Bank of England's published indexed payments for the two January dates. Estimate overseas receipts using the [June gilt share of 33.4%](https://www.dmo.gov.uk/media/rtfb2i0z/jul-sep26.pdf). Japan's ministry tables answered. Match the two-year maturity register and later auction amounts, require four tranches per interest group and apply the [September ex-bill share of 7.5%](https://www.mof.go.jp/english/policy/jgbs/reference/Others/holdings01.pdf). Both broad ownership assumptions expire after March. |
| [Other government debt](../flowcal/registers.py) | Read public copies of the German, French, Swiss and Canadian registers, Italy and Spain auction dates, Australian indexed issues and New Zealand tenders. Direct probes failed. Use dated stock for fixed interest, withhold irregular first amounts, keep auctions separate from outstanding balances and roll holidays on local payment calendars. Italian and Spanish amounts require a separate check. |
| [European issuers](../flowcal/registers.py) | Commission stock and European stability funds' transaction copies answered. Group reopenings by security. Estimate annual dates from maturity and the euro settlement calendar. The stability funds' unverified outstanding amounts stay blank. |
| [Central banks](../flowcal/operations.py) | The European Central Bank daily series answered, the detailed history did not answer directly. Match nonzero dollar tenders by number. Read three Bank of England workbooks for allotted short, six-month and dollar amounts. The Japanese central bank archive supplies dates, but an unconfirmed amount cannot establish an allotment. No payment for a zero bid. A Federal Reserve page answering is insufficient to establish a separate swap leg. |
| [Index and hedge windows](../flowcal/operations.py) | Nikkei's newsroom and notices answered. Six recent documents flagged 13 January, without a verified passive foreign amount. MSCI and FTSE Russell failed direct probes. Use the [published hedging method](https://www.msci.com/index/methodology/latest/Hedged) and last New York exchange day for nine currencies. One month or quarter window per currency, with no assigned direction or size. |

### Measurement

- [The 2025 Bank for International Settlements survey, table 3](https://www.bis.org/publications/202509-commentary-otc-derivatives.pdf)
  supplies **worldwide daily spot plus outright forwards by currency** for April, adjusted for double
  counting. [The two columns](../flowcal/bis2025.json) are millions of US dollars. Use the September
  release consistently because it separates the Indonesian rupiah by instrument. The later bulk file
  did not provide that split. Examples in billions are KRW 44 + 87, TWD 22 + 75, GBP 269 + 190,
  IDR 7 + 18, AUD 205 + 109 and USD 2,577 + 1,649. No country volumes, swaps or residual “other”
  bucket. No separate comparison here for PHP, RUB or THB. An offshore yuan row would use the survey's
  combined yuan turnover and would need that qualification.
- A bar uses `100 × foreign dollars / normal dollars`. Gross and foreign estimates carry separate labels.
  An exchange or company ownership share describes an entitlement before tax. It cannot establish how
  much will be converted. Unknown amounts are null. Quoted dollar totals take precedence over conversion.
  Otherwise use the completed 16:00 to 17:00 New York hour from Yahoo Finance or a newer or missing-day
  substitute from one dated European Central Bank reference set. No mixed-day crosses. No rate, option
  strike, security price or personal information is published.
- [reference.py](../flowcal/reference.py) reads the pinned C29 history via `git show`. It keeps past
  currency observations known at the outset with a recorded daily comparison, groups payments in the
  same currency, kind and trading session, then bins them below 0.1%, 0.1 to 1%, 1 to 10%, 10 to 100%
  or at least 100% of the same turnover base. It matches overseas amounts first and falls back to
  gross against gross, named on screen. [past.json](../flowcal/past.json) holds counts and median
  absolute moves relative to C29's ordinary day. C29 used the preceding 21 sessions' mean absolute
  move scaled by 1.2533 with a floor. The direction count uses up days for purchases and down days
  for sales. Unknown directions stay unscored. A missing match reads “No past case”.

## C29 recheck and corrections

The starting file is `research/c29/upcoming.csv` at `85e0eaee1f104a1478f2aaca121d048fb825d427`.
[review.py](../flowcal/review.py) screens all 1,602 records by local date, 28 December through 31 January
inclusive. It reconstructs gross dollars from C29's own conversions where its dollar column is foreign-only,
checks settlement and tender yen separately, and includes known foreign amounts, shares and named foreign
allocations regardless of size. The cut is strictly above $500 million for the other rows.

- [199 decisions](../flowcal/recheck.csv) use spreadsheet line numbers including the header. **38 kept,
  27 revised, 40 combined and 94 omitted**. Each entry gives its old terms, action, calendar identifier
  where applicable, reason and references into the [151 source receipts](../flowcal/receipts.csv).
  These include the older turnover references, even where those denominators are no longer used.
- 150 addresses returned bytes. 56 hashes matched earlier copies, 56 had no comparable hash and 38 changed
  (24 Japanese ministry pages, nine archive indexes and five market history files). Recheck the relevant
  fields even on an unchanged document. A changed hash alone says nothing about the payment. The remaining
  [consumer price series](https://fred.stlouisfed.org/data/cpiaucns) returned 503. October and November
  observations were read in indexed public text via Exa. That receipt has no byte hash. The broader
  check including optional sources covered 392 distinct addresses.
- The 94 omissions comprise 86 bill auction, settlement or rollover records, three own-share purchase
  records and five central bank programme or operation records without a dated award. The combinations
  remove repeated auction and settlement rows, multiple accounts of the same sovereign payment, and
  matching official loan maturities. A tender operation date alone never becomes the payment date.

| Rows or group | Change |
|---|---|
| 9, 32, 71, 144, 310 | The August Treasury calendar already showed the December 20-year and indexed five-year settlements. Advanced Echem's date was public by 10 November. Use the SK filing total and earlier November report. Taiwan Semiconductor's election means direction is open. |
| 17, 471 | Convert Liberaware and Healios share counts to subscription cash. The overseas allocations sit in a separate column in C29. Count only the ordinary shares. Registration can differ from the funding location. |
| 123, 125, 126, 515, 609, 610, 611 | Use filing totals in rupiah, including exact Cita Mineral, Trimegah, Roda Vivatex, Bank Mandiri and Jasa Armada amounts. Bank Mandiri and Gunawan Dianjaya publish equal upper and lower figures. Golden Energy Mines declared $100 million. Estimate rupiah paid using the local schedule and keep the stated dollars. |
| 513, 516, 608, 682 | Inti Bangun and Kedawung amounts rely on named local reporting. Saratoga and Bank Rakyat Indonesia give maxima. Flag the estimates at those ceilings. The latter uses 38,279,327,208 foreign units out of 151,559,001,604 on 30 November. |
| 285, 320, 489, 699, 716, 810 | The Treasury's planned purchases are limits. Show the settlement day with cash unpublished until a result arrives. |
| 410, 925, 953 | Argentina pays dollars. Park24 gives overseas ownership of 41.7%, with payment subject to a vote. The [August 2022 remit](https://www.dmo.gov.uk/media/ktkj3rmi/pr310822.pdf) identifies the January 2027 gilt maturity earlier than the October issue. |
| Other corrections outside the screen | C29 row 314 assigned the Eurosystem tender to EUR. Use USD and the unrounded allotment. The French register includes mixed-case month names. The 25 February coupon estimate across all matched lines rises from €3,182,885,000 to €6,601,877,500. Use published remaining amounts for Spain on 1 February and Italy on 15 and 25 February. |

C29's January indexed Treasury amounts use the two reference months, base indices and outstanding
balances. The hand checks retain estimated principal of $80,095,448,624.61 and interest of
$6,289,096,499.63 separately from nominal securities. The broad US investor share is withheld where
original allotments do not cover every constituent.

## Further searches and open items

[The search log](../flowcal/searches.csv) contains **538 distinct public web queries** on 27 December,
including follow-ups on the anchors, source availability and ownership. It excludes direct document
fetches and the second reader's searches. Numbers that could identify a price or a per-share term
are masked. The log gives the number of returned documents and first domain to help repeat the
search. It includes 35 queries in Korean script, 41 with Japanese kana, 62 further queries containing
Chinese characters, 10 in Devanagari, four in Thai and six in Cyrillic. These are script counts.

The search prioritised a possible foreign amount above $300 million through 31 January and kept smaller
verified payments. The following findings change the calendar or explain a missing date.

| Search area | Finding and limit |
|---|---|
| Korea and Taiwan | Samsung Electronics' large payment was 27 November. No additional qualifying Samsung payment was verified. MediaTek pays on 29 January. The [company filing carried by MoneyDJ](https://www.moneydj.com/kmdj/news/newsviewer.aspx?a=b6831c4b-846a-43a9-8c98-f8c199c3dd99) gives TWD 39,320,596,791. The 24 December ownership proxy implies about $617 million overseas. Recheck on 11 January. |
| Japanese takeovers | Kakaku.com on 8 January depends on the tender following a competing approach. Hokuriku Electric Industry on 20 January remains conditional. The latter's full-take-up estimate is JPY 32,808,514,860. Neither funding mix justifies an overseas amount. Domestic negotiated transfers, director awards and contributions in kind are excluded. |
| India | The 24 December sale by Mahogany Singapore of TVS Supply Chain Solutions shares points to 28 December after the Christmas closure. Its estimated $20 million falls below the search threshold. No larger dated foreign block was verified. GAIL's 15 January entry is the calculated 30-day deadline under section 9.3 of its policy. Credit could come earlier. Can Fin Homes supplied a deadline in press reports without a verified credit date. |
| China and Hong Kong | Six late-December listings were checked under stock codes 09875, 03917, 06678, 03257, 06155 and 03671. The prospectus or first trading date did not settle when the international accounts would pay. No qualifying foreign cash day verified. Four mainland bank distributions use the default Hong Kong dollar amount as an estimate. Offshore yuan elections and mainland ownership are open. Counting the full amount a second time in yuan would duplicate it. |
| Cross-border closings | The [Egetis acceptance result](https://www.sec.gov/Archives/edgar/data/1023024/000102302426000086/anip-20261221xexx992.htm) points to about $467 million around 29 December. The buyer disclosed a contingent hedge. Further acceptances have a separate January window with amount unknown. Other deals with only a quarter or an offer expiry stay out. |
| Australia | [Steadfast's effective scheme](https://announcements.asx.com.au/asxpdf/20261222/pdf/0784f3ppd0y9ly.pdf) has an indicative 19 January payout. Estimate AUD 6.450 billion on 1,111,991,628 fully diluted shares after both dividends. [Funding terms](https://cdn-api.markitdigital.com/apiman-gateway/ASX/asx-research/1.0/file/2924-03152557-2A1705923) allow AUD 1.65 billion of acquisition debt. The estimate assumes all of that funds the purchase locally and overseas sponsors and Amwins fund the rest. Refinancing, expenses and early hedging can change the amount. Section 6 requires trust funding by the prior joint banking day, Friday 15 January given the [US holiday](https://www.frbservices.org/about/holiday-schedules/) on Monday. Only the 19th is ranked. |
| Passive funds | The Philippines starts phased bond index inclusion on 29 January. One tenth of the midpoint of the reported $4 billion to $5 billion range gives an estimated $450 million. The monthly split is unknown. No verified foreign passive amount for the Nikkei change. A change of constituents alone need not produce a net currency trade. |
| Options, taxes and official windows | [Tradersweek](https://tradersweek.com/forex/option-expiries) provides 39 published pair totals for the 10:00 New York expiry on 28 to 31 December. Gross first-currency amounts say nothing about exercise, holder residence or net hedging. Russia's mineral extraction and Norway's petroleum tax dates are funding deadlines. Korea's pension extension is an authority window. No independently dated intervention settlement or additional confirmed swap draw was found. |

The calendar also excludes lock-up ends, commodity rolls, isolated record dates and domestic events
without an overseas or official liquidity channel. It cannot establish every listed company's foreign
register, overseas allocation at new bond auctions or a complete calendar of public offerings, passive
trades or intervention. Coverage of Japanese government debt service is confined to two-year stock.

## Keeping the list current

- **Each run.** Compare a new notice with the same payment identifier before discarding old dates.
  An automatic date change replaces yesterday's date. If fresh publishers differ, show the alternative
  date, reduce certainty and withhold the foreign comparison. Incompatible published cash amounts
  are withheld. A displaced hand date stays suppressed through an outage until checked again. A
  checked primary notice can supply a precise total alongside automatic ownership. A retained source
  stays on its original read clock.
- **If a download fails or is empty.** Keep the last good rows from that group for at most 168 hours.
  Mark them and identify the failed source at the foot. An independently verified hand notice may
  remain without that source's amounts. A valid table with no live payments clears its old rows.
  All readers failing or an empty final file stops publication. An existing file shows its age, a stale
  warning after 16 hours and a refresh warning on a failed read. With no usable file the tab offers a
  retry. It never substitutes the sample. A page left open checks the clock each minute.
- **Age limits.** Remove events more than three Singapore calendar days past their local date, including
  from a stale file. Never reset a source date by copying. Only identical cash and ownership can reuse a
  previous dollar calculation, for at most seven calendar days. Anything older than the previous completed
  close shows its age. After 30 days a hand row shows “Last checked” on the closed line.
- **Manual register.** In [dates.csv](../flowcal/dates.csv), `owner` assigns a desk role and `review`
  is the next check in Singapore. Reopen `url` and `links`, confirm the payment, terms, overseas basis and
  whether the recipient has already been paid. Update the same `id`, `checked` and next `review`.
  Remove withdrawn notices and expired deadlines. Set `known_by` when the original publication is
  uncertain. Enter cash in currency units and `fraction` between zero and one. Leave unavailable fields
  empty. Use `estimate=yes` for a ceiling or calculation and explain it. An optional `milestone` is
  earlier than payment and requires `milestone_text`. A forecast needs last year's payment date and
  amount in `prior`, expected status and blank current cash and ownership. Run the checks below.
- **Maintenance dates.** On 27 December review the previous Thai entry. On 28 December 52 checks
  fall due, including the public currency option expiries, the two Korean payers and the
  Indian sale. Recheck published options totals daily ahead of the New York expiry, retaining only
  one total per pair and day. Asia equities should check for payment or revisions each working day
  through the close or payment, especially GAIL and the Japanese tenders. Korea should recheck the
  pension and swap terms on 30 December. European equities should recheck TotalEnergies on 3 January.
  The other 43 checks are due by 4 January, including government stock, bank currency elections,
  index weights and scheme conditions. Recheck funding before 15 January and ownership on any new
  record day. Refresh the British and Japanese ownership assumptions and Japanese issuance plan by
  31 March. The historical filing seed winds down after 3 March. The new filing scan continues.

## Checks and independent reading

The final sample was built **27 December 2026 at 04:31:46 UTC** using the previous live run as input.
All 30 groups returned successfully, with no carried rows. The SHA-256 is
`80bd155c72e05f88ad173ddfec44682f05e2aeeed91b102215389df1c01ebeb4`.

A second reader who did not write the calendar compared the underlying public notices, dates,
Singapore windows, units, foreign fractions, conversion and survey arithmetic. The seed was set
before inspecting the rows. Draw 15 from the sorted identifiers with Python's
`random.Random(2026122747).sample`. Check every row above 1% separately. In the 318-row edition
SK hynix appeared in both groups, so the 16th draw supplied an extra distinct entry.

| Edition | Outcome and every discrepancy found |
|---|---|
| First real sample, 311 entries | 16 of 19 passed outright. The Japanese name at code 7827 was Orbis instead of [Orvis Corporation](https://orvis.co.jp/ir/company.html). Bank Rakyat Indonesia needed the maximum qualification. One further entry, 31 December dollar against Swiss franc, lacked a pair label in the English text export. The [Thai edition](https://tradersweek.com/th/forex/option-expiries) explicitly identifies the pair and $13.1 million. All three were checked again. |
| New draw after additions, 318 entries at 04:24:36 UTC | 18 of 19 passed. TotalEnergies' New York payment was public by [11 February 2026](https://totalenergies.com/system/files/documents/totalenergies%5Fpr-calendar-dividend%5F2026%5Fen.pdf), before the 23 July declaration. The sister European date was already available [24 July 2025](https://totalenergies.com/system/files/documents/totalenergies_pr-indicative-calendar-dividend_2025_en.pdf). Outside the draw, the effective Steadfast scheme still calls its timetable indicative. Its status is now expected. |
| Final real sample | **19 of 19 passed**. The reader confirmed the same identifiers, all four large cases, the corrected publication bounds, the 14 January Paris reference and the Australian timetable. No remaining sample error. The result applies to the selected rows only. |

The first corrections also prompted a wider check of issuer names, local spellings and ceilings.
The names for 3495, 648A, 7150, 3248, 3121, 3160 and 8077 were normalised to Koryojyuhan, LECRE,
The Shimane Bank, Early Age, MBK, Oomitsu and TORQ. The Russian tax date gained tax authority
evidence and a 7 December public bound. The gilt gained the earlier remit. Saratoga gained the same
ceiling treatment as Bank Rakyat Indonesia. [Individual checks](../flowcal/reader_check.csv) give the
two draws, the extra draw and results by identifier.

### Reproduce

Use the exact packages from the workflow on Python 3.12. Run from the repository root. For the browser
check use the repository's Playwright installation and Chromium. Its request is stubbed with the real
JSON and the clock is set 15 minutes after generation. Both themes open every detail and check horizontal
overflow at 390 and 1280 pixels. Dark captures include the open SK notice.

```sh
python -m unittest discover -s tests -p test_flowcal.py
node tests/flowcal_browser.cjs flowcal/sample/flowcal.json flowcal/.scratch/screens
python -m flowcal.build --out flowcal/.scratch/live --previous flowcal/sample/flowcal.json
```

The 27 offline checks cover failure, empty pages, moves, disagreement, expiry, calendar rolls, units,
duplicates, settlement holidays, the ledger and row consistency. Four browser runs passed. The
49 existing Next 2 days Python checks and 59 Watch JavaScript tests passed. The workflow's YAML,
shell syntax, pinned packages, branch condition and deployment setting were checked locally.
No live publication was attempted.

The one-off audit commands are `python -m flowcal.probe`, `python -m flowcal.review` and
`python -m flowcal.reference`. The latter two need the pinned C29 object locally. Run on a fresh
checkout for new receipts, since audit downloads are cached under the ignored `flowcal/.scratch/`.
The reference command uses `pdftotext`. Neither the archive branch nor the audit cache is needed
by the twice-daily job.

## Second search, 27 December 2026

A separate search by Gemini (ten helpers, 87 finds, not shown this calendar) looked for the same payments. It gave the
same day and total for SK hynix, Taiwan Semiconductor, Hyundai Motor, Bank Rakyat Indonesia, Bank Mandiri, MediaTek,
the 31 December Treasury notes, the Kakaku.com offer, Argentina and the 7 January Eurosystem dollar loan.

Nine payments it found were missing here and are now in `dates.csv` (109 hand records with the two below), each read at its source again:
Ashtead Technology takeover, Ambev (press only), Riksbank currency sales from 1 February, China Merchants Bank,
British American Tobacco, Experian, APL Apollo Tubes open offer, Petrobras and Compass Group.

A third search the same evening (Gemini, 95 finds: offerings, lock-ups, index changes, central bank swaps, large closings)
added two payments, Rotork (ABB, pounds, by 15 February) and Meier Tobler (Ahlsell, francs, 7 January). Not in the
calendar because no day is set yet: Intertek (EQT and partners, about 9.3 billion pounds, first quarter), Allfunds
(Deutsche Boerse) and Arc Infrastructure (Western Australia). Add them when the court or closing day is announced.
Central bank swap and forward books are published by maturity bucket only, never by day.

- A dividend set in dollars and paid in pounds has `fixed_usd` and no local total; it may carry an overseas share.
- `official_fx_sale` rows have no one-day size and stay in view on the page.
- Left out on purpose: bills, stock figures, payments without a day, and those already settled.
