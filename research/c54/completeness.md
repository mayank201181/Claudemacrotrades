# C54 · Coverage and verification

Scope runs from 1 January 2005 through 27 December 2026. Market data stop at the completed 24 December 17:00 New York session. “Done” for a calculation means the specified method ran on every eligible observation. Missing or unusable endpoints and a non-exhaustive public archive remain limitations.

| Request | Status | What can be checked |
|---|---|---|
| Fetch, branch and task | done | Initial origin/main was `bced2e654d623a8a2fdc9e1ce1bfa4d6dd15a2ae`. [C54 mandate](../../astra_tasks/C54_asia_fx_rules_2026-12-27.md) SHA-256 `6c57ee39183c0854fbbc2dd886fe7858bed5ece36ea7e11e9cfee5511825f75f` checked before work and by the code. A second fetch at `736ca99` found the same mandate and imported files. Only `astra/c54-asia-fx-rules-20261227`. |
| 1 · List before markets | done | [rules.csv](rules.csv) committed with the design before retrieving the study prices. All 1,642 components are retained including competing directions. |
| 1 · Every change since 2005 | partial | 1,105 distinct source links. Some early circulars, pilot changes and initial announcement dates remain unverified. No claim of an exhaustive census. Country checks below. |
| 1 · China | partial | Deposit reserves, forward reserves, cross-border factors, debt, bond and equity channels. Unresolved early quota and reserve cases stay outside returns. |
| 1 · India | partial | Oil facilities, FCNR(B) and foreign borrowing swaps, position limits, export rules, debt access. Some staged quota dates, carve-outs and the 2008 end notice unresolved. |
| 1 · Indonesia | partial | Proceeds, purchase thresholds, documentary exemptions and hedging. Partial older texts and lead dates. |
| 1 · Korea | partial | Pension mandates, swaps, forward limits, liquidity ratios and levy. Some inception and activation dates missing. |
| 1 · Malaysia | partial | Export retention, surrender, GLCs and GLICs, access and hedge changes. Some initial pilot dates missing. |
| 1 · Thailand | partial | Repatriation, nonresident accounts, unremunerated reserve, gold and documentation. Carve-out and bond tax first announcements incomplete. |
| 1 · Philippines | partial | Access, position, documentary, rediscount and hedging terms. Unreadable instruments screened. |
| 1 · Taiwan | partial | NDF, options, dealer rules, investment and other terms. Two-sided limits retained unsigned. No verified release clocks. |
| 1 · Hong Kong | done | No directional HKD change found after screening the band adjustment and six liquidity decisions. |
| 1 · Day, hour, zone, first effective date | partial | 293 local clocks, 1,497 starts. No guessed hour or commencement day. Guard against unknown ordering described in [frozen.md](frozen.md). |
| 1 · Old and new terms, size, link, operative text | partial | Every row has before, after, link and excerpt fields. Previous terms, announced amounts and excerpts can be incomplete, particularly on screened leads. No inferred utilisation. |
| 1 · Surprise versus announcement | partial | All are public announcements. No authority source established market surprise. No expectation series or after-the-fact price criterion. |
| 1 · Direction | done | Unclear, evidence-only and contradictory bundles excluded before prices. See the screen counts below. |
| 2 · News, 5, 20 and 60 sessions | done | [cases.csv](cases.csv) separates the previous close to D0 from D0 to each exit, with explicit missing and censored rows. [tests.csv](tests.csv) reports net bp, normal days, costs, hit rates and classifications. |
| 2 · USD pair and Asia | done | One NY vote per pair-date before date averaging. CNH in the main pool, CNY alongside. Equal-weight other Asian pairs fixed at the state cutoff. Direct-only stress and separate earlier official fixes. |
| 3 · Pair trend and location | done | Signed 60-session trend, gaps to both 252-session extremes in bp, normal-day proximity and missing states per case. |
| 3 · Dollar and sequence | done | Six-component DXY change over 20 sessions at the safe close. First and repeated same-instrument news use the preceding 60 sessions. |
| 3 · Rate, spot or alone | partial | BIS changes and [137 dated records](companions.csv). Contemporaneous acknowledgments are scarce. A week with no documented action can still contain intervention. Later actions in the local week are retrospective only. |
| 3 · Matched dates | done | Prior same-pair, same-trend controls exclude ±20 around every listed rule. Dates, control count and paired results by observation. No matching where the trend is unknown. |
| 4 · By type | done | All five families with narrow position, pension and exporter subsets. Turn, pause and continuation need a prior scale and nonflat trend. |
| 4 · Second step | done | [sequences.csv](sequences.csv) and [followups.csv](followups.csv) separate a later rule, later same type, same instrument and reinforcement over 60 sessions. Need for a follow-up is unobservable. |
| 5 · Realised volatility | done | Sample standard deviation, annualised. D−20 through D−1 returns versus D+1 through D+20 and matching controls. Both windows must be complete. |
| 5 · Dated free implied volatility | partial | [BIS September 2024, graph 7](https://www.bis.org/publications/statistics-qt2409a-data_1.xlsx). One-month CNH, 2,158 observations from 1 June 2016 to 6 September 2024. No identified comparable dated free panel for the other pairs. |
| 6 · Last six months | partial | [today.json](today.json) preserves all 79 records found. 56 active including continuous extensions, 14 pending, 7 superseded and 2 expired. Of the active provisions, 38 are unclear and 5 record implementation or reporting details only. Lack of a withdrawal in the public record cannot verify actual operation. |
| 6 · Three examples | done | Checked the [PBOC text](https://jrj.sh.gov.cn/ZXYW178/20261103/21c4f5fe23c54e2bb22c314d0f1308bf.html), [RBI window](https://www.rbi.org.in/scripts/FS_PressRelease.aspx?fn=6&prid=63784) and [Korean decision](https://www.korea.kr/briefing/pressReleaseView.do?newsId=156795384). The pension hedge is approved. The swap extension is planned. |
| 6 · Sessions, moves and histories | partial | News and effective ages, unsigned moves where available. Only the 13 active signed components qualify for direction-matched comparisons. Exact matches, earlier-action-only states, same tool, trend and same pair are separate. Unobserved states or endpoints stay missing. |
| Holder’s question and format | done | [verdict.md](verdict.md) opens with five lines, then gives windows, failure states and limits. No advice or execution assumption. |
| Prior work | done | [prior_research.csv](prior_research.csv), ten papers and repositories. Scan committed at `21739eb` before the price study. Only the agreement column filled later. |
| Public sources, compute limits and scope | done | Five agents including coordinator and independent reviewer. Within five hours. Public permitted hosts and original authority records via Exa. Checked the public codex-inputs tree at `7347b50e9ea982b251341c058608c93cbc1b2d0a`. No relevant FX series there. No SQL, credentials or network-setting changes. |
| Reuse and minimum markets | done | [acquire.py](acquire.py) verifies exact C18, C24, C25 and C51 pins. Main C13, FX calendar and broker guard reused. FX targets, CNY comparator, two Asian peers and DXY inputs only, plus necessary policy rates and volatility. No unrelated cross-asset rebuild. |
| Dates and provenance | done | [sources.csv](sources.csv) holds query, retrieval time and SHA-256 per response. Notice URLs and dated supporting notes in [rules.csv](rules.csv). Reference clocks precede NY. Diagnostic Yahoo comparisons in [dating.csv](dating.csv) and actual NY availability in [coverage.csv](coverage.csv). |
| Futures and roll jumps | done | No futures used. No roll days removed. |
| Normal day and large moves | done | 1.2533 × mean absolute prior 21 daily moves with a 10 bp floor. Complete history required. Big means absolute gross news z ≥ 2. Floor flags and matched standardised differences in cases. |
| Freeze | done | [Design and code](https://github.com/mayank201181/Claudemacrotrades/commit/56cba6defa3dea5d44bd8654f5b9fa55be3cc5b5) at 11:52:53 UTC, 27 December 2026. First price receipt 11:53:01 UTC. No selection or tuning on either period. |
| Date clusters and subsamples | done | Equal weights across dates. Full, through 2018 and from 2019 in separate column blocks. Windows crossing the split are in full only. No second selection on the splits. |
| Placebos and multiplicity | done | 2,000 shared circular shifts over all markets. Recomputed dynamic states. Adjusted all 342 primary upper tails at 10% including empty tests. Separate two-sided checks and wider 10,320-slot diagnostic. |
| Stress checks | done | Drop best two years per cell, 2008 and 2020 together, and each target currency in turn. Removing FX leaves zero observations. Also drop cases using a reconstructed endpoint. |
| Costs | done | Per-pair round trips from [C24](https://github.com/mayank201181/Claudemacrotrades/blob/9565b1ed99593c02856414964d0bfcf63778697b/research/c24/code/design.py#L39-L44) and extra cost for the basket. Each payoff carries its fee. CNY uses CNH’s 6 bp assumption. No fee on volatility. |
| Grades | done | [tests.csv](tests.csv) publishes the three checks and all grades. Every C or D has an appeal, numerical failure and remaining evidence. D flags an adverse gross average regardless of significance. |
| Thin samples | done | [thin.csv](thin.csv) lists every observation in each single-market 3–9-date cell, full and split, alongside both placebo tails and costs. No proof inferred. |
| Output · Inventory, freeze and prior work | done | [rules.csv](rules.csv), [frozen.md](frozen.md), [prior_research.csv](prior_research.csv). Document timing and search gaps are recorded above. |
| Output · Verdict | done | [verdict.md](verdict.md) contains five opening lines and fewer than 150 lines overall. |
| Output · Trials | done | [tests.csv](tests.csv), 6,361 rows, including all primary trials and populated secondary cells. Empty secondary cells still count in the wider adjustment. |
| Output · Cases | done | [cases.csv](cases.csv) has 10,980 rows across metrics, currencies and clocks. Missing windows have recorded reasons. |
| Output · Thin dates | done | [thin.csv](thin.csv) provides dates, units, gross and net changes, counts and tail probabilities. |
| Output · Recent changes | done | [today.json](today.json) has a record per recent provision and explicit stale or missing values. |
| Output · Completeness | done | This ledger, source notes, first-pass differences and independent replication. |
| Output · Two charts | done | [Windows](windows.png) and [instrument types](types.png), generated solely from the tables and visually checked. |
| Output · Research record | done | [codex_research.json](codex_research.json) with the nine requested fields. See the denominator below. |
| Output · Code with tests | done | [Runner](study.py), [synthetic tests](test_study.py), [export tests](test_outputs.py) and [independent audit](audit/independent.py). No raw market series in the checkout. |
| Output · Delivery | done | One draft to main from the specified branch. All files inside research/c54. No SQL, data-branch writes, readiness change or merge. |
| Independent calculation | done | Blind comparison below, using only the decision document, notice records and raw public inputs. |

### From a provision to a test date

| Market | Rows | Source URLs | Clock | Start | Evidence only | Unclear | Mixed date | Signed | Signed dates |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| CNH | 339 | 252 | 32 | 302 | 30 | 110 | 29 | 170 | 135 |
| INR | 465 | 343 | 4 | 454 | 28 | 135 | 33 | 269 | 187 |
| IDR | 202 | 133 | 111 | 187 | 13 | 95 | 13 | 81 | 59 |
| KRW | 211 | 139 | 88 | 173 | 24 | 103 | 0 | 84 | 59 |
| MYR | 105 | 46 | 58 | 91 | 21 | 51 | 0 | 33 | 16 |
| THB | 139 | 63 | 0 | 130 | 6 | 52 | 6 | 75 | 33 |
| PHP | 98 | 59 | 0 | 77 | 6 | 43 | 8 | 41 | 23 |
| TWD | 76 | 63 | 0 | 76 | 7 | 40 | 2 | 27 | 23 |
| HKD | 7 | 7 | 0 | 7 | 6 | 1 | 0 | 0 | 0 |
| **Total** | **1,642** | **1,105** | **293** | **1,497** | **141** | **630** | **91** | **780** | **535** |

The four columns from Evidence only to Signed are mutually exclusive. “Clock” and “Start” count dated fields across all rows. Of the 780 included components, 130 have a release clock, 727 a confirmed start, and 55 an effective date before the document day. There are 514 distinct dates before market availability. The last column counts each currency separately at this stage. A bundle can belong to several categories. The inventory uses 591 distinct primary links for the signed rows. An official reproduction can identify terms even when first circulation is uncertain. A Saturday and a Monday INR disclosure on 10 and 12 October 2026 share one NY session, so the bundle uses the Saturday policy week. Its separate current entries retain both weeks.

### What the authority records support

- **Timing.** A circular date is a public-document date, sometimes a late proxy. The table preserves retrospective starts. A clock on an official release or the government press portal is a posting time. I do not treat file metadata, meeting hours, article crawl times or midnight default timestamps as news times. In Korea the portal stamp in UTC is converted to KST. It agrees with ministry clocks on 19 December 2024 and 26 January 2026. English excerpts can be abridged or translated. A blank size means no verified official amount in that field. Where the printed record is an official register or government mirror, the row identifies the originating authority.
- **China.** [The 3% FX deposit ratio effective January 2005](https://policy.mofcom.gov.cn/claw/clawContent.shtml?id=41874) was announced in October 2004. No 2005 event for it. The 2015 introduction and 2017 removal of the forward risk reserve survive in PBOC chronologies. Notices 273 and 207 could not be recovered. [2015 implementation detail](https://policy.mofcom.gov.cn/claw/clawContent.shtml?id=50945) and the [spokesperson’s explanation](http://www.safe.gov.cn/zhejiang/2015/0909/243.html) do not resolve first publication. These steps have no return. [SAFE's $4bn to $10bn increase](https://www.safe.gov.cn/safe/2005/0925/4203.html), [April 2012 expansion](https://www.csrc.gov.cn/csrc/c100028/c1002481/content.shtml) and [November 2012 RQFII](https://www.pbc.gov.cn/redianzhuanti/118742/118666/119021/2808802/index.html) leave timing gaps. No inference from a firm allotment. Simultaneous northbound and southbound quotas are opposite legs. [Southbound Bond Connect](https://www.hkma.gov.hk/eng/news-and-media/speeches/2026/07/20260707-1/) rose from RMB500bn to 800bn in [July](https://hzfimage.mofcom.gov.cn/attach/202610/20261008150822700.pdf). The exact start day remains unknown.
- **Taiwan.** [CBC, 27 December 2010](https://www.cbc.gov.tw/tw/cp-379-37929-03775-1.html) cut the combined NDF and options sublimit from one third to one fifth. It is still in [article 44](https://www.law.cbc.gov.tw/Law/ShowContent?LawID=LA04C007012&LawNO=44000&LawNO3=0&LawNO4=0). It binds both ways. [9 May 2025](https://www.cbc.gov.tw/tw/cp-432-181454-e7b4c-1.html) repeated existing real-demand checks. The [30 November 2026 statement](https://www.cbc.gov.tw/tw/cp-302-195262-83102-1.html) supplies no new term. Oral guidance without a dated change is outside the count.
- **Hong Kong.** No directional HKD rule identified. [Basic Law art 112](https://www.basiclaw.gov.hk/en/basiclaw/chapter5.html), [18 May 2005 currency-board refinements](https://www.hkma.gov.hk/eng/news-and-media/press-releases/2005/05/20050518-4/) and [internal risk guidance](https://brdr.hkma.gov.hk/eng/doc-ldg/docId/getPdf/20220118-2-EN/TA-2.pdf) explain the boundary. Six dated funding decisions are screened. The facilities provided liquidity to banks without prescribing a one-way HKD exchange.
- **India.** [2008 oil bonds](https://rbi.org.in/scripts/AnnualReportPublications.aspx?Id=813) have operational dates in the annual report. No standalone close notice recovered. The [2013 swap](https://rbidocs.rbi.org.in/rdocs/PressRelease/PDFs/IEPR437SFW0813.pdf) was distinct from the [2026 outright sales](https://www.rbi.org.in/scripts/FS_PressRelease.aspx?fn=6&prid=63784). The [2013 FCNR(B) offer](https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=29480) and borrowing windows had different terms. Daylight, overnight, exchange-traded and netting limits are often symmetric. The 24 September export amendment continued June's nine-month rule. A few staged debt tranches lack first disclosures and sector exemptions cannot be certified exhaustive. The [3 December reserve amendment](https://rbidocs.rbi.org.in/rdocs/notification/PDFs/NOTI320F5687EE410C14F3192976DA802643D45.PDF) changes user categories. It does not rescind the oil window.
- **Indonesia.** Proceeds held onshore are not necessarily converted. PP 36/2023, PP 8/2025, PP 2 and 21/2026, and dated BI implementation orders distinguish the legal and operating clocks. [September relief](https://www.bi.go.id/id/publikasi/peraturan/Pages/PBI_082026.aspx) covers eligible mining exporters under qualifying bilateral arrangements, not all exporters. The $10,000 purchase threshold started on 1 July after 18 June news, outside the six-month news window. [16 December](https://www.bi.go.id/id/publikasi/ruang-media/news-release/Pages/sp_2827126.aspx) targets February 2027 for eligible exporter relief. No launch date yet. Some earlier implementing text and SBI holding-period first announcements remain unresolved.
- **Korea.** The original start of the [2005 predecessor pension swap](https://www.mohw.go.kr/board.es?act=view&bid=0030&list_no=35176&mid=a10504000000&nPage=190&tag=) is unresolved. Authority announcements of caps or flexibility do not measure executed hedging. Separate the temporary levy waiver ending 30 September 2026 from the statutory levy sunset and prospective market-maker incentive. The [24 December announcement](https://www.korea.kr/briefing/pressReleaseView.do?newsId=156795384) was posted at 19:40 KST. The committee meeting time is earlier. No new signed cap or drawing inferred.
- **Malaysia.** [BNM, 27 February 2024](https://www.bnm.gov.my/news/bnm-governor-s-quote-on-the-ringgit-development/) documents engagement with GLCs and GLICs. The [FMC](https://www.bnm.gov.my/our-roles/ringgit-and-financial-markets/financial-markets-committee/statements-by-the-fmc/statement-by-the-financial-markets-committee-on-the-ringgit-foreign-exchange-market-1/) specified repatriation and conversion. Voluntary, no compulsory amount. The initial April 2024 QRI pilot day is unresolved. [The 16 December 2026 extension](https://www.bnm.gov.my/en/our-roles/ringgit-and-financial-markets/foreign-exchange-policy/fep-announcement/bank-negara-malaysia-extends-the-qualified-resident-investor-programme-until-30-june-2033/) keeps the existing terms, including possible reconversion.
- **Thailand.** Where the FIPCS register preceded a press statement I used the earlier dated official text. The [18 December 2006 URR](https://www.bot.or.th/content/dam/bot/documents/en/news-and-media/news-pdf/2006/n5149e.pdf) and [22 December summary](https://www.bot.or.th/content/dam/bot/documents/en/news-and-media/news-pdf/2006/n5249e.pdf) bracket the 19 December equity carve-out. That initial relief is evidence only. The [2008 abolition](https://www.bot.or.th/content/dam/bot/documents/en/news-and-media/news-pdf/2008/n0951e.pdf) came with offsetting relaxations. The [corporate](https://www.rd.go.th/32182.html) and [individual](https://www.rd.go.th/38142.html) tax reversals both reach back to 13 October 2010. First announcement unverified. The [January 2026 gold notice](https://www.bot.or.th/content/dam/bot/fipcs/documents/FOG/2569/EngPDF/25690026.pdf) restricts both sides. [July](https://www.bot.or.th/th/laws-and-rules/public-hearing/public-hearing-20260722-fxregulation-gold.html) and [November](https://www.bot.or.th/th/laws-and-rules/public-hearing/public-hearing-20261120.html) consultations are not enactments.
- **Philippines.** Dated BSP circulars and official reproductions, with publishing dates checked against BSP’s annual [issuance lists](https://www.bsp.gov.ph/Regulations/Published%20Issuances/pub2008.pdf) and explicit starts including [1030](https://www.bsp.gov.ph/Lists/Quarterly%20Report/Attachments/19/LTP_1qtr2019.pdf), [1146](https://www.bsp.gov.ph/Lists/Download%20Section/Attachments/137/Infographics_on_CircularNo.1146dated26May2022.pdf) and [1192](https://www.bsp.gov.ph/Lists/Download%20Section/Attachments/140/Inward_and_Outward_Foreign_Investments_FAQs.pdf). The first 2008 USD repo announcement is screened. Circulars [996](https://www.bsp.gov.ph/Regulations/Issuances/2018/c996.pdf) and [1134](https://www.bsp.gov.ph/Regulations/Issuances/2021/1134.pdf) were unreadable in the public search. Consolidations are evidence only. Could not establish a first announcement for the 2008 swap-limit change. [M-2026-022](https://www.bsp.gov.ph/Regulations/Issuances/2026/M-2026-022.pdf) restates hedge requirements. No separate new Philippines decision verified in the six-month window.
- **Intervention.** Compare [RBI table 4, monthly](https://www.rbi.org.in/Scripts/PublicationsView.aspx?id=24094) with [daily market turnover](https://www.rbi.org.in/ScriptS/BS_ForeignExchangeDisplay.aspx?prid=63929), [BOK quarterly](https://www.bok.or.kr/eng/bbs/B0000298/view.do?depth=400374&menuNo=400374&nttId=11065067&oldMenuNo=400007&programType=newsDataEng&relate=Y), [CBC quarterly](https://www.cbc.gov.tw/tw/lp-6305-1.html) and [Thai disclosure terms](https://www.bot.or.th/en/news-and-media/news/news-20251028.html). Neither market turnover nor changes in reserves identify the date of a central-bank spot deal. An explicit contemporaneous acknowledgment can still lack a ticket date or instrument. [BI, 18 November 2026](https://www.bi.go.id/id/publikasi/ruang-media/news-release/Pages/sp_2825426.aspx) describes an intervention strategy. [CBC, 2 May 2025](https://www.cbc.gov.tw/tw/cp-302-181423-cc30d-1.html) acknowledged actual intervention. The distinction is preserved in [companions.csv](companions.csv).

### Prices, clocks and replay

- The 131 response receipts cover the FX archives and checks, the official references, policy targets and IV. First and last reception were 11:53:01 and 11:57:25 UTC on 27 December 2026. A vendor response with zero bars supplies a receipt and no quote. Checksums of the cached bytes and their query addresses were rechecked. `sources.csv` reports the raw spans, which can run outside the analysis period.
- All USD crosses, peer legs and DXY constituents use the same 17:00 New York close. The OANDA pins include some December starts, with the last candles varying by pair. “Through 30 November” in the freeze is the reader's uniform end for that feed. No partial December segment from that archive is used. Bid or hourly terminal bars supply December. There is no NY primary observation before 2005 for THB or before February 2011 for CNH. The other six primary pairs first have an eligible NY observation in March 2024. Thus the pre-2019 NY comparison is overwhelmingly a different market sample from the later period.
- The [ECB release](https://data-api.ecb.europa.eu/service/data/EXR/D.USD+IDR+MYR+KRW+INR+PHP+THB+SGD+JPY+CNY.EUR.SP00.A?startPeriod=1999-01-01&endPeriod=2026-12-24&format=csvdata) is generally published by 16:00 Brussels, then comes the [H.10](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip) noon New York observation. Both precede 17:00. ECB ends 24 December and the last H.10 date fetched is 18 December. These are separate retrospective checks. They cannot establish a post-news NY response.
- For Yahoo daily bars compare each printed date with independent marks at the previous, same and following weekday over the common intersection. Lowest median absolute log gap wins if there are at least 20 dates. Through 2018 the prior weekday wins for 13 of 15 usable series and the same day for IDR and MYR. From 2019 the prior weekday wins for all 15. For INR the medians are 6.1, 15.1 and 20.9 bp respectively. The CNH daily request returned only a 25 December 2026 record outside the sample. No Yahoo daily prices used.
- The terminal-hour check favours the same day for all 15 usable series. MYR has too few direct bars. CNH has 693 common dates with OANDA, median same-day gap 2.1 bp. Direct versus simultaneous route quorum generally favours the same date, except CNY where the prior date is closer on the 31 complete comparisons. No date is shifted to improve fit. The CNY comparison is weak. MYR relies on routes for 421 of 425 closes. Same-vendor crosses are dependent and can embed stale local marks. Use the direct-only stress and the independent references.
- The NY secondary onshore run is kept separate from the CNH vote in all tests. In the earlier ECB pool CNY substitutes for CNH. For TWD both target and peers use H.10. The price files remain outside the repository, including the raw data needed for offline replay. [Frozen replay instructions](frozen.md#replay) include the four pinned loader revisions. Rolling two-year Yahoo retrievals and revised official observations may differ on fresh download.

### Independent recomputation

A separate agent used [its own implementation](audit/independent.py), the decision document, the original notice fields and raw responses with SHA-256 sidecars. It had no access to the first program, derived panels, cases, statistics or prose results. It rebuilt the calendar, local cutoffs, direction exclusions and date weights. The FX calculation read 63 verified raw files. The separate basket calculation read 69. Both recovered 535 signed currency-dates on 514 dates. The independent code is a post-freeze audit, isolated from the study.

“Blind” used log distance to the cross median. The precommitted [reader](acquire.py) uses absolute relative distance, |rate / median − 1|. The difference can change a choice between two central routes. “Difference” is blind minus study before rounding. “Aligned” is the independent rerun using relative distance. All values are net log bp except where indicated. Currency rows at the bottom are unsigned USD-pair changes. RV is before minus after. Counts match in both runs.

| Measure | Dates or horizon | Study | Blind | Difference | Aligned |
|---|---:|---:|---:|---:|---:|
| Pooled D0 | 169 | −4.2764 | −4.2965 | −0.0201 | −4.2764 |
| Pooled D5 | 166 | −6.2495 | −6.2495 | 0 | −6.2495 |
| Pooled D20 | 164 | −2.4051 | −2.3608 | +0.0443 | −2.4051 |
| Pooled D60 | 158 | −14.4753 | −14.4717 | +0.0036 | −14.4753 |
| Pooled RV change, pts | 134 | −0.2220 | −0.2220 | 0 | −0.2220 |
| Against D5 | 108 | −14.0672 | −14.0672 | 0 | −14.0672 |
| Against D20 | 107 | −17.6302 | −17.5984 | +0.0318 | −17.6302 |
| Against D20 paired event | 85 | −20.5789 | −20.5389 | +0.0400 | −20.5789 |
| Against D20 paired control | 85 | −52.2277 | −52.1897 | +0.0380 | −52.2277 |
| Against D20 paired excess | 85 | +31.6488 | +31.6508 | +0.0021 | +31.6488 |
| Against D20 upper p | 2,000 shifts | +0.2749 | +0.2729 | −0.0020 | +0.2749 |
| Against D60 | 107 | −21.5154 | −21.5154 | 0 | −21.5154 |
| With D20 | 46 | +39.7490 | +39.8330 | +0.0839 | +39.7490 |
| Lock-up/cost D0 | 23 | +20.3996 | +20.3996 | 0 | +20.3996 |
| Cost D0 less 2006 and 2026 | 14 | −2.7353 | −2.7353 | 0 | −2.7353 |
| Cost D0 control hit fraction | 18 | +0.4444 | +0.4444 | 0 | +0.4444 |
| Against vs Asia D20 excess | 85 | +28.5058 | +28.5072 | +0.0014 | +28.5058 |
| With vs Asia D20 excess | 44 | +32.7421 | +32.9032 | +0.1611 | +32.7421 |
| With less against excess | 44 / 85 | +4.2363 | +4.3960 | +0.1597 | +4.2363 |
| USD/CNH news, gross | 1 | +34.7511 | +34.7511 | 0 | +34.7511 |
| USD/CNH subsequent, gross | 37 sessions | +14.4116 | +14.4116 | 0 | +14.4116 |
| USD/CNY news, gross | 1 | +34.0306 | +34.0306 | 0 | +34.0306 |
| USD/CNY subsequent, gross | 37 sessions | +12.4026 | +12.4026 | 0 | +12.4026 |
| USD/INR news, gross | 1 | −107.4664 | −107.4664 | 0 | −107.4664 |
| USD/INR subsequent, gross | 52 sessions | −309.9999 | −309.9999 | 0 | −309.9999 |
| USD/KRW news, gross | 1 | −27.3349 | −27.3349 | 0 | −27.3349 |

The aligned comparison agrees at displayed precision throughout. With log distance, four measured USD windows changed across three dates. The 20-session upper tail for rules opposing the trend had 545 qualifying shifts instead of 549. The one-month relative gap after controls is 4.40 bp versus 4.24 bp. No original outcome, score or eligibility rule was changed. The INR subsequent return ends on 23 December. At the 24 December cutoff its age is 53 sessions and its strict return is missing.

For an offline check, point `C54_CACHE` to the external raw cache described in the freeze. This sequence re-runs the independent code in both modes. It does not require the main study tables.

```sh
for distance in log relative
do
  for scope in full cost basket
  do
    option=""
    if test "$scope" != full
    then
      option="--$scope"
    fi
    python research/c54/audit/independent.py --distance "$distance" $option \
      --rules research/c54/rules.csv --raw "$C54_CACHE/fx/raw" \
      --out "$C54_CACHE/audit-$scope-$distance.json"
  done
done
```

### File checks

- The 16 timing, synthetic and accounting tests passed before prices. All 21 tests passed on the finished export. A fresh offline run from the raw cache reproduced all 11 machine-generated tables, JSON and charts byte for byte. The six independent runs also reproduced the reviewer's output byte for byte. The calculation used the original frozen files without any repair.
- Independently regrouping [cases.csv](cases.csv) reproduced all 6,335 populated full-sample summaries, 4,681 earlier and 5,842 later summaries. The remaining 26 primary cells have no measurable observation. A separate SciPy Benjamini–Hochberg calculation reproduced the primary, two-sided and wider adjustments from the exceedance counts. The wider family pads unobserved secondary slots at one.
- [thin.csv](thin.csv) contains 28,101 rows in 5,198 single-market test-period cells, including overlapping group labels. Repeated dates there are membership records. They are never pooled as independent trials. Counts labelled `n` measure dates, `legs` currency-dates, `normal_n` dates with scales, and `class_n` dates with both scale and trend.
- In the headline record the grade and count refer to the cost-family USD news-day test. The base rate is the positive share of matched date-level control means, 8/18. It has a different denominator from the 23 observed dates. Headline comparisons between pre-specified cells are descriptive arithmetic with no separate significance claim.
