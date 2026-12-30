# When did China act?

[Scan](../stands_out.md) · [US issue dates](t01_us.csv) · [Chinese actions and clocks](t01_china.csv) · [Source receipts](t01_sources.csv) · [Matched records](t01_pairs.csv) · [Splits and five nearest](t01_states.md)

## Counting rules

A US restriction enters on statutory approval or the printed Federal Register issue date, including binding interim final rules. Same-package documents on one issue date count once. The 19 and 25 October 2023 issues are separate. Public inspection, a proposal, a prior vote or a report can start the notice period only. **Flagged** means public evidence of the specific action ≥7 calendar days before finality. Shorter notice or no identified advance report goes in the other group. The flag measures documented lead time. It cannot establish what was priced.

Use the first later Beijing announcement date through calendar day 90. An open case has less than 90 days of observation at 24 Dec. No match means none found in this screen. The tally covers final controls on access to computing, chips, software, equipment and connected technology, including named end users, procurement and investment. It omits licence anecdotes, threats, proposals, non-binding votes, standalone tariff changes, technical corrections, pure easing and unrelated sanctions. [D07](https://github.com/mayank201181/Claudemacrotrades/blob/f580dbf56997dcdec98ad019a99623f5df4f688e/research/d07/code/t02_calendar.csv) and [D08](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/code/t04_calendar.csv) supplied the starting inventory. A manual public-archive search cannot establish complete coverage. The 2019 Huawei additions enter despite a simultaneous licence extension. FR 2020-10614 extended a licence, while the separate 2020-10856 tightened the foreign direct product rule.

BIS Unverified List (UVL) additions enter because they suspend licence exceptions for controlled exports, including technology. Count a Chinese addition once per rule, even if the rule also removes names. A listing can target diversion to a third country. A separate Entity List or tax rule on the same day remains a different restriction. For instance, on 23 Oct 2024, the §48D semiconductor capacity clawback and an electronics listing share a later Chinese date. The surveillance-technology securities rule uses its 16 Feb 2022 publication, with the June 2021 executive order as advance notice.

The **9 Oct 2025** US listing and Chinese rare-earth measures share a date. Their order is uncertain, so the latter does not count against that listing. The enacted [FY26 NDAA, §8521](https://github.com/wordstodata/words-to-data/blob/40c023978a1be7a773e382c297896ff2a05d548e/tests/test_data/congress_client_cache/bill/119/s/1071/public_law.xml) gives 18 Dec 2025 as the approval date. Its legislative history dates House passage of the amended text to 10 Dec. The 19 Dec Reuters report came later.

The FY24 NDAA enters for its §805 ban on procurement of technology from listed Chinese military companies. The FY21 NDAA passed over a veto, outside the signature rule. FY22 §851 delayed the printed circuit board ban. The source ledger retains both acts.

The Chinese screen includes implemented list rules, actual listings with a US trade or technology link, strategic technology or material controls, US chip-related investigations, enforcement and a formal chip dispute. It excludes rhetoric, unrelated Taiwan arms and human-rights disputes, and trade measures confined to unrelated goods. Some measures directly answered tariffs or had no identifiable US trigger. Pairing by date alone cannot establish what prompted them.

Chinese cross-checks include [China-TIES and wire identifiers](t01_sources.csv). The 16 Jan 2025 chip subsidy headline describes industry complaints, with case opening still conditional in the Chinese account. The 13 Sep anti-dumping filing qualifies. The public list compilation includes defence names. A response reported solely as a Taiwan arms dispute falls outside the screen. The remaining names may also reflect defence policy.

## Two clocks that change the reading

The graphite announcement on **20 Oct 2023** followed the 19 Oct Biren listing, yet preceded the printed advanced-chip rules on 25 Oct. The **3 Dec 2024** Chinese ban on mineral exports to the US followed the 2 Dec HBM announcement but preceded its 5 Dec publication. The first later action for that issue is the Nvidia investigation. These timing coincidences do not reassign motive.

FinancialJuice records a House vote on 21 Dec ET (9903689), conditional language from Beijing on 22 Dec Beijing time (9904168), possible rare-earth measures on 23 Dec (9905829), and a truce extension on 24 Dec (9907048). The NBC report at 12:42 ET on 24 Dec (9907605) says the president intends to sign. No confirmed signature or new restriction from these reports enters the calendar. The 22 Dec Entity List issue is a separate final rule.

## Calendar days from finality to first subsequent action

Only complete 90-day windows enter the proportions. Each action counts once in the market table even if several restrictions map to it. One action can occur in both notice groups. The median lag counts calendar days from US finality to the first later Chinese announcement, among matches within 90 days only. Unmatched cases have no observed lag.

| Notice | Matched ≤90d | All complete | Median days | All matched | Unique dates in matches | Open windows |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 53/110 | 53/110 | 29 (n=53) | 29 (n=53) | 17 | 4 |
| Flagged | 10/20 | 53/110 | 34 (n=10) | 29 (n=53) | 8 | 0 |
| Short / unclear | 43/90 | 53/110 | 29 (n=43) | 29 (n=53) | 16 | 4 |

### Flagged

| Final | US record | Measure | Notice days | First Chinese date / status | Lag days or cutoff |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2018-08-13 | 115-232 | ECRA mandate and telecom contracting | 12 | None found ≤90d | — |
| 2019-08-13 | 2019-17201 | Federal procurement ban on telecom equipment | 365 | None found ≤90d | — |
| 2019-12-31 | 2019-27824 | Defence telecom procurement restrictions | 505 | None found ≤90d | — |
| 2020-05-19 | 2020-10856 | Huawei foreign direct product rule | 54 | None found ≤90d | — |
| 2020-07-14 | 2020-15293 | FAR covered telecom contracting ban | 701 | 2020-09-19 · Unreliable Entity List rules | 67 |
| 2021-11-11 | 117-55 | Secure Equipment Act | 22 | None found ≤90d | — |
| 2022-02-16 | 2022-03378 | Military and surveillance technology securities restrictions | 254 | None found ≤90d | — |
| 2022-08-09 | 117-167 | CHIPS grant conditions | 12 | None found ≤90d | — |
| 2022-10-13 | 2022-21658 2022-21714 | Advanced computing and chip equipment and UVL | 32 | 2022-12-12 · WTO case on US chip controls | 60 |
| 2022-12-23 | 117-263 | ECRA US persons, chip procurement | 8 | None found ≤90d | — |
| 2023-02-06 | 2022-28263 | FCC equipment authorization ban | 452 | 2023-03-31 · Micron security review | 53 |
| 2023-09-25 | 2023-20471 | CHIPS funds expansion guardrails | 186 | 2023-10-20 · Graphite licences | 25 |
| 2023-10-25 | 2023-23055 2023-23049 | Advanced computing and equipment | 9 | 2023-12-21 · Rare-earth processing technology ban | 57 |
| 2023-12-22 | 118-31 | DoD technology procurement from listed Chinese military companies | 8 | None found ≤90d | — |
| 2024-10-23 | 2024-23857 | CHIPS investment credit clawback for China capacity expansion | 580 | 2024-12-03 · US minerals ban | 41 |
| 2024-11-15 | 2024-25422 | Outbound chip, AI and quantum investment | 133 | 2024-12-03 · US minerals ban | 18 |
| 2024-12-05 | 2024-28270 2024-28267 | High-bandwidth memory and tools | 7 | 2024-12-09 · Nvidia antitrust probe | 4 |
| 2025-01-08 | 2024-31486 | Restricting access to sensitive US data | 71 | 2025-02-04 · Google probe, metals and list | 27 |
| 2025-01-16 | 2025-00592 | Connected vehicle hardware and software | 112 | 2025-02-04 · Google probe, metals and list | 19 |
| 2025-12-18 | 119-60 | Outbound investment in chips, AI and quantum technologies | 8 | None found ≤90d | — |

### Short / unclear

| Final | US record | Measure | Notice days | First Chinese date / status | Lag days or cutoff |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2018-01-26 | 2018-01332 | Chengdu Spaceon and electronics exports | 1 | None found ≤90d | — |
| 2018-05-17 | 2018-10528 | UVL · removal of licence exceptions for 11 China entries | 1 | None found ≤90d | — |
| 2018-08-01 | 2018-16474 | CETC units | 1 | None found ≤90d | — |
| 2018-09-04 | 2018-18766 | LHI Technology (HK) and unlicensed re-exports to China | 4 | None found ≤90d | — |
| 2018-10-30 | 2018-23693 | Fujian Jinhua | 1 | None found ≤90d | — |
| 2018-12-21 | 2018-27558 | Satellite services and Chinese military procurement | 1 | None found ≤90d | — |
| 2019-04-11 | 2019-07211 | UVL · 37 China additions, six more in Hong Kong | 1 | 2019-06-01 · FedEx parcel probe | 51 |
| 2019-05-14 | 2019-09945 | Avin, Multi-Mart and Tenco electronics | 1 | 2019-06-01 · FedEx parcel probe | 18 |
| 2019-05-21 | 2019-10616 | Huawei listing | 5 | 2019-06-01 · FedEx parcel probe | 11 |
| 2019-05-23 | 2019-10778 | Wideband microwave transistors | 1 | 2019-06-01 · FedEx parcel probe | 9 |
| 2019-06-24 | 2019-13245 | Sugon and Haiguang | 3 | None found ≤90d | — |
| 2019-08-14 | 2019-17409 | China General Nuclear technology and research | 1 | None found ≤90d | — |
| 2019-08-21 | 2019-17921 | Huawei affiliates, simultaneous licence extension | 2 | None found ≤90d | — |
| 2019-10-09 | 2019-22210 | Hikvision, Megvii and other surveillance firms | 2 | None found ≤90d | — |
| 2019-12-20 | 116-92 | Huawei removal constraints | 3 | None found ≤90d | — |
| 2020-01-03 | 2019-27610 | FCC subsidy restrictions, Huawei and ZTE | 1 | None found ≤90d | — |
| 2020-03-12 | 116-124 | Secure and Trusted Communications Networks | — | None found ≤90d | — |
| 2020-03-16 | 2020-03157 | Wuhan IRCEN Technology | 3 | None found ≤90d | — |
| 2020-04-28 | 2020-07241 2020-07240 | Military end use and civil exception | 1 | None found ≤90d | — |
| 2020-06-05 | 2020-10868 2020-10869 | CloudWalk, FiberHome, Qihoo 360 and others | 2 | None found ≤90d | — |
| 2020-07-22 | 2020-15827 | Nanchang O-Film and other suppliers | 2 | 2020-09-19 · Unreliable Entity List rules | 59 |
| 2020-07-31 | 2020-16278 | Suspension of Hong Kong licence exceptions | 1 | 2020-09-19 · Unreliable Entity List rules | 50 |
| 2020-08-20 | 2020-18213 | Huawei affiliates and foreign chips | 3 | 2020-09-19 · Unreliable Entity List rules | 30 |
| 2020-08-27 | 2020-18909 | CETC-7, CETC-30, Peaceful Vision and telecoms suppliers | 1 | 2020-09-19 · Unreliable Entity List rules | 23 |
| 2020-09-22 | 2020-18515 | Landa Ariya Electronic and Shenzhen Iprogift, drone parts | 1 | None found ≤90d | — |
| 2020-09-24 | 2020-21193 | ByteDance transactions as published, later challenged | 2 | None found ≤90d | — |
| 2020-10-05 | 2020-18334 | EUV design software | 3 | None found ≤90d | — |
| 2020-10-09 | 2020-20012 | UVL · new China and Hong Kong entries alongside removals | 1 | None found ≤90d | — |
| 2020-10-29 | 2020-23962 | Stricter national security licensing review | 1 | None found ≤90d | — |
| 2020-12-22 | 2020-28031 | SMIC | 4 | None found ≤90d | — |
| 2020-12-23 | 2020-28052 | Initial Military End User list | 1 | None found ≤90d | — |
| 2020-12-23 | 2020-28101 | Hong Kong treatment including microprocessors | 1 | None found ≤90d | — |
| 2021-01-13 | 2021-00052 | FCC removal of covered equipment | 1 | None found ≤90d | — |
| 2021-01-15 | 2021-00977 | Military intelligence and microprocessor controls | 1 | None found ≤90d | — |
| 2021-01-15 | 2021-00995 | Military End User list · Beijing Skyrizon Aviation | 1 | None found ≤90d | — |
| 2021-01-19 | 2021-01234 | ICT supply-chain transactions | 5 | None found ≤90d | — |
| 2021-04-09 | 2021-07400 | Phytium and supercomputers | 1 | None found ≤90d | — |
| 2021-06-24 | 2021-13395 | Hoshine Silicon and material suppliers | 1 | None found ≤90d | — |
| 2021-07-12 | 2021-14656 | Hangzhou Hualan | 3 | None found ≤90d | — |
| 2021-11-26 | 2021-25808 | New H3C | 2 | None found ≤90d | — |
| 2021-12-17 | 2021-27406 | Jingjia and AisinoChip | 1 | None found ≤90d | — |
| 2022-02-08 | 2022-02536 | UVL · Chuzhou HKC Optoelectronics and electronic materials | 1 | None found ≤90d | — |
| 2022-06-30 | 2022-14069 | At One Electronics, Blueschip and Chipwinone | 2 | None found ≤90d | — |
| 2022-08-15 | 2022-17125 | Gate-all-around design tools and substrates | 3 | None found ≤90d | — |
| 2022-08-24 | 2022-18268 | CASC research institutes and CETC | 1 | None found ≤90d | — |
| 2022-12-19 | 2022-27151 | YMTC and Cambricon | 4 | None found ≤90d | — |
| 2022-12-29 | 117-328 | TikTok on federal devices | 6 | None found ≤90d | — |
| 2023-01-18 | 2023-00888 | Macau extension | 1 | 2023-03-31 · Micron security review | 72 |
| 2023-02-14 | 2023-03193 | CETC, remote sensing and airship suppliers | 4 | 2023-03-31 · Micron security review | 45 |
| 2023-02-27 | 2023-03929 | Spacety and HEAD Aerospace | 3 | 2023-03-31 · Micron security review | 32 |
| 2023-03-06 | 2023-04558 | Inspur and Loongson | 4 | 2023-03-31 · Micron security review | 25 |
| 2023-03-24 | 2023-06171 | UVL · Guangzhou Trusme Electronics and other suppliers | 1 | 2023-03-31 · Micron security review | 7 |
| 2023-03-30 | 2023-06663 | Haishi electronics and surveillance suppliers | 2 | 2023-03-31 · Micron security review | 1 |
| 2023-04-17 | 2023-07840 | Avtex and suppliers | 5 | 2023-05-21 · Micron purchase curb | 34 |
| 2023-06-14 | 2023-12726 | Shanghai Supercomputing | 2 | 2023-07-03 · Gallium and germanium licences | 19 |
| 2023-08-14 | 2023-17243 | Nuclear technology to China and Macau | 3 | 2023-10-20 · Graphite licences | 67 |
| 2023-09-27 | 2023-21080 | Nanjing astronomical optics institute and UAV parts | 2 | 2023-10-20 · Graphite licences | 23 |
| 2023-10-11 | 2023-22536 | Integrated circuit diversion | 5 | 2023-10-20 · Graphite licences | 9 |
| 2023-10-19 | 2023-23048 | Biren and related AI companies | 3 | 2023-10-20 · Graphite licences | 1 |
| 2023-11-21 | 2023-25684 | Si2 Microsystems | 4 | 2023-12-21 · Rare-earth processing technology ban | 30 |
| 2023-12-07 | 2023-26935 | Planet Technology, components recovered from a drone | 2 | 2023-12-21 · Rare-earth processing technology ban | 14 |
| 2023-12-20 | 2023-27928 | UVL · Fulian Precision Electronics and other suppliers | 1 | 2023-12-21 · Rare-earth processing technology ban | 1 |
| 2024-02-27 | 2024-03674 | Chengdu Beizhan Electronics | 1 | None found ≤90d | — |
| 2024-02-27 | 2024-03969 | Microelectronics diversion | 4 | None found ≤90d | — |
| 2024-04-11 | 2024-07760 | Chinese military suppliers and Biren alias | 1 | 2024-05-30 · Aerospace technology licences | 49 |
| 2024-04-24 | 118-50 | ByteDance divestment and data transfers | 1 | 2024-05-30 · Aerospace technology licences | 36 |
| 2024-05-14 | 2024-10485 | CETC Chip Technology | 5 | 2024-05-30 · Aerospace technology licences | 16 |
| 2024-07-03 | 2024-14635 | Global Training and Smartech Future | 1 | 2024-08-15 · Antimony controls | 43 |
| 2024-07-03 | 2024-14642 | UVL · Hongkong Delta and Shenzhen Xianhexin Electronics | 1 | 2024-08-15 · Antimony controls | 43 |
| 2024-08-27 | 2024-19130 | Megatek and electronics diversion | 4 | None found ≤90d | — |
| 2024-09-06 | 2024-19633 | Chip and quantum controls | 1 | 2024-12-03 · US minerals ban | 88 |
| 2024-10-16 | 2024-23638 | UVL · Skytop Electronics, Hengye and YXS Technology | 1 | 2024-12-03 · US minerals ban | 48 |
| 2024-10-23 | 2024-24562 | Simulation and electronics suppliers | 2 | 2024-12-03 · US minerals ban | 41 |
| 2024-11-01 | 2024-25411 | E-Chips and suppliers | 2 | 2024-12-03 · US minerals ban | 32 |
| 2024-12-06 | 2024-28335 | Broader coverage of ICTS reviews | 1 | 2024-12-09 · Nvidia antitrust probe | 3 |
| 2024-12-11 | 2024-29136 | Beijing Zhongdun and Zhejiang Uniview | 1 | 2025-02-04 · Google probe, metals and list | 55 |
| 2024-12-23 | 118-159 | Huawei suppliers and chip procurement | 5 | 2025-02-04 · Google probe, metals and list | 43 |
| 2025-01-06 | 2024-31468 | Chengdu electronics and communication technology | 3 | 2025-02-04 · Google probe, metals and list | 29 |
| 2025-01-15 | 2025-00636 | AI diffusion framework as announced | 5 | 2025-02-04 · Google probe, metals and list | 20 |
| 2025-01-16 | 2025-00711 2025-00480 2025-00704 | Foundry due diligence | 1 | 2025-02-04 · Google probe, metals and list | 19 |
| 2025-03-28 | 2025-05427 2025-05426 | Inspur units and IC design suppliers | 3 | 2025-04-04 · Rare earths, DuPont and list | 7 |
| 2025-04-25 | 2025-07185 | UVL · Henixio Aviation and other China entries | 1 | None found ≤90d | — |
| 2025-08-07 | 2025-14970 | FCC certification and test facility restrictions | 1 | 2025-09-13 · US analogue-chip dumping case | 37 |
| 2025-09-02 | 2025-16735 | China fab waiver removal | 4 | 2025-09-13 · US analogue-chip dumping case | 11 |
| 2025-09-16 | 2025-17893 | Fudan Microelectronics | 4 | 2025-09-25 · US defence technology listings | 9 |
| 2025-09-30 | 90 FR 47201 | 50% affiliates rule, later stayed | 1 | 2025-10-09 · Rare-earth controls and listings | 9 |
| 2025-10-09 | 2025-19508 | Goodview and UAV procurement network | 1 | None found ≤90d | — |
| 2025-10-27 | 2025-19658 | FCC foreign adversary cable licensing | 3 | None found ≤90d | — |
| 2025-11-25 | 2025-21001 | Modular transmitter authorizations | 1 | None found ≤90d | — |
| 2026-09-11 | 2026-18535 | FCC logic-bearing hardware component restrictions | 1 | None found ≤90d | — |
| 2026-11-19 | 2026-23529 | Remote access to compute | 3 | Open | through 2027-02-17 |
| 2026-11-25 | 2026-23999 | Megaspeed | 2 | Open | through 2027-02-23 |
| 2026-12-15 | 2026-25447 | Quantum and chip licensing | 1 | Open | through 2027-03-15 |
| 2026-12-22 | 2026-26009 | China and Indonesia among Entity List additions | 4 | Open | through 2027-03-22 |

## Returns on distinct Chinese announcement dates

1 Jan 2018–24 Dec 2026. Last close before the Chinese action → first affected close (D0), then one / two further own closes, cumulative %. All comparable dates use the same 1 / 2 / 3-close distances inside the calendar year.

Cells show the median % (n) for affected dates / all eligible dates. All-date samples include the events. The grouped rows deduplicate within each group. Omit year-crossing starts at each benchmark horizon since no matched window spans year-end.

| Asset | US notice | D0 | +1 | +2 |
| --- | ---: | ---: | ---: | ---: |
| SOX | All | +0.33 (17) / +0.16 (2,249) | +0.13 (17) / +0.40 (2,240) | −0.66 (17) / +0.40 (2,231) |
| SOX | Flagged | +0.20 (8) / +0.16 (2,249) | +1.10 (8) / +0.40 (2,240) | −0.62 (8) / +0.40 (2,231) |
| SOX | Short / unclear | +0.07 (16) / +0.16 (2,249) | −0.06 (16) / +0.40 (2,240) | −0.68 (16) / +0.40 (2,231) |
| TAIEX | All | −0.36 (17) / +0.10 (2,176) | −0.52 (17) / +0.22 (2,167) | −0.35 (17) / +0.29 (2,158) |
| TAIEX | Flagged | −0.22 (8) / +0.10 (2,176) | −0.71 (8) / +0.22 (2,167) | +0.14 (8) / +0.29 (2,158) |
| TAIEX | Short / unclear | −0.22 (16) / +0.10 (2,176) | −0.36 (16) / +0.22 (2,167) | −0.47 (16) / +0.29 (2,158) |
| KOSPI | All | −0.03 (17) / +0.10 (2,195) | +0.10 (17) / +0.17 (2,186) | +0.43 (17) / +0.25 (2,177) |
| KOSPI | Flagged | −0.43 (8) / +0.10 (2,195) | −0.30 (8) / +0.17 (2,186) | +0.47 (8) / +0.25 (2,177) |
| KOSPI | Short / unclear | −0.02 (16) / +0.10 (2,195) | +0.12 (16) / +0.17 (2,186) | +0.44 (16) / +0.25 (2,177) |
| HSCEI | All | +0.01 (17) / −0.03 (2,202) | −1.48 (17) / −0.08 (2,193) | −0.41 (17) / −0.11 (2,184) |
| HSCEI | Flagged | −0.81 (8) / −0.03 (2,202) | −1.43 (8) / −0.08 (2,193) | −0.54 (8) / −0.11 (2,184) |
| HSCEI | Short / unclear | +0.04 (16) / −0.03 (2,202) | −1.41 (16) / −0.08 (2,193) | −0.40 (16) / −0.11 (2,184) |
| USDCNH | All | −0.07 (17) / 0.00 (2,321) | −0.10 (17) / 0.00 (2,312) | −0.15 (17) / −0.01 (2,303) |
| USDCNH | Flagged | −0.08 (8) / 0.00 (2,321) | −0.11 (8) / 0.00 (2,312) | −0.23 (8) / −0.01 (2,303) |
| USDCNH | Short / unclear | −0.10 (16) / 0.00 (2,321) | −0.08 (16) / 0.00 (2,312) | −0.14 (16) / −0.01 (2,303) |

## Last pre-announcement close and subsequent moves

Beijing dates. Each asset cell gives **pre close date → D0 / +1 / +2** in cumulative %. The [machine-readable ledger](t01_actions.csv) prints every exit. The Links column counts US actions for which this was the first measure within 90 days. Zero-link dates are included only for completeness. Some individual paths share the same session. An archived time is when coverage was visible in a dated public snapshot. It can lag the actual announcement, particularly across local closes. A day-only weekday uses a noon Beijing proxy. The Asian cut is 13:30 Taipei, 14:30 Beijing for Seoul, 16:00 Hong Kong. The US cash and 17:00 New York FX marks follow those headlines.

| Date | China measure · clock | Links | SOX | TAIEX | KOSPI | HSCEI | USDCNH |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2019-06-01 | FedEx parcel probe · Weekend | 4 | 2019-05-31 → +0.33 / +4.56 / +3.77 | 2019-05-31 → +0.02 / −0.66 / −0.35 | 2019-05-31 → +1.28 / +1.24 / +1.34 | 2019-05-31 → +0.42 / −0.44 / −0.41 | 2019-05-31 → −0.21 / −0.22 / −0.11 |
| 2020-09-19 | Unreliable Entity List rules · Weekend | 5 | 2020-09-18 → −0.31 / +0.89 / −1.59 | 2020-09-18 → −0.63 / −1.79 / −2.27 | 2020-09-18 → −0.95 / −3.31 / −3.28 | 2020-09-18 → −1.66 / −2.31 / −2.49 | 2020-09-18 → +0.21 / +0.08 / +0.69 |
| 2022-12-12 | WTO case on US chip controls · Day only | 1 | 2022-12-09 → +2.14 / +3.69 / +2.07 | 2022-12-09 → −0.63 / −1.24 / +0.23 | 2022-12-09 → −0.67 / −0.70 / +0.43 | 2022-12-09 → −3.01 / −2.62 / −1.93 | 2022-12-09 → +0.25 / −0.10 / −0.40 |
| 2023-03-31 | Micron security review · Snapshot 21:18 | 7 | 2023-03-30 → +0.70 / −0.24 / −2.05 | 2023-03-31 → −0.36 / −0.20 / +0.05 | 2023-03-31 → −0.18 / +0.15 / +0.74 | 2023-03-31 → −0.41 / −1.34 / −1.07 | 2023-03-30 → −0.03 / +0.03 / +0.06 |
| 2023-05-21 | Micron purchase curb · Weekend | 1 | 2023-05-19 → +0.36 / −0.81 / −2.48 | 2023-05-19 → +0.04 / +0.08 / −0.10 | 2023-05-19 → +0.76 / +1.17 / +1.17 | 2023-05-19 → +1.51 / +0.15 / −1.76 | 2023-05-19 → +0.31 / +0.56 / +0.53 |
| 2023-07-03 | Gallium and germanium licences · Snapshot 20:11 | 1 | 2023-06-30 → +0.83 / −1.38 / −2.60 | 2023-07-03 → +0.33 / −0.16 / −1.88 | 2023-07-03 → −0.35 / −0.90 / −1.77 | 2023-07-03 → +0.34 / −1.53 / −4.89 | 2023-06-30 → −0.17 / −0.50 / −0.06 |
| 2023-10-20 | Graphite licences · Day only | 5 | 2023-10-19 → −1.53 / −2.06 / −0.71 | 2023-10-19 → −0.07 / −1.22 / −0.87 | 2023-10-19 → −1.69 / −2.43 / −1.34 | 2023-10-19 → −0.89 / −2.11 / −1.19 | 2023-10-19 → −0.14 / −0.36 / −0.32 |
| 2023-12-21 | Rare-earth processing technology ban · Snapshot 19:02 | 4 | 2023-12-20 → +2.77 / +3.12 / +4.99 | 2023-12-21 → +0.30 / +0.35 / +1.19 | 2023-12-21 → −0.02 / +0.10 / +0.52 | 2023-12-21 → −2.33 / −0.29 / +2.58 | 2023-12-20 → −0.13 / +0.07 / −0.15 |
| 2024-05-30 | Aerospace technology licences · Day only | 3 | 2024-05-29 → −0.88 / −1.84 / −1.28 | 2024-05-29 → −1.38 / −2.25 / −0.58 | 2024-05-29 → −1.56 / −1.52 / +0.19 | 2024-05-29 → −1.44 / −2.51 / −0.39 | 2024-05-29 → −0.29 / −0.15 / −0.30 |
| 2024-08-15 | Antimony controls · Day only | 2 | 2024-08-14 → +4.87 / +4.80 / +6.75 | 2024-08-14 → −0.60 / +1.46 / +1.74 | 2024-08-14 → +1.99 / +1.13 / +1.97 | 2024-08-14 → +0.17 / +2.27 / +3.33 | 2024-08-14 → +0.47 / +0.21 / −0.17 |
| 2024-12-03 | US minerals ban · Snapshot 17:19 | 6 | 2024-12-02 → −0.38 / +1.31 / −0.57 | 2024-12-03 → +0.99 / +1.04 / +0.72 | 2024-12-03 → −1.44 / −2.33 / −2.88 | 2024-12-03 → +0.18 / −0.82 / +0.91 | 2024-12-02 → +0.19 / −0.12 / −0.32 |
| 2024-12-09 | Nvidia antitrust probe · Snapshot 20:15 | 2 | 2024-12-06 → −0.84 / −3.29 / −0.66 | 2024-12-09 → −0.64 / −1.59 / −0.97 | 2024-12-09 → +2.43 / +3.47 / +5.15 | 2024-12-09 → −0.74 / −1.51 / −0.01 | 2024-12-06 → −0.21 / −0.35 / −0.04 |
| 2025-02-04 | Google probe, metals and list · Snapshot 14:24 | 7 | 2025-02-03 → +1.05 / +3.38 / +3.41 | 2025-02-04 → +1.61 / +2.29 / +3.00 | 2025-02-03 → +1.13 / +2.25 / +3.37 | 2025-02-03 → +3.51 / +2.47 / +4.15 | 2025-02-03 → −0.33 / −0.40 / −0.31 |
| 2025-03-04 | US listings and fibre probe · Snapshot 13h | 0 | 2025-03-03 → +0.64 / +2.74 / −1.91 | 2025-03-03 → −0.70 / +0.51 / −0.18 | 2025-02-28 → −0.15 / +1.00 / +1.71 | 2025-03-03 → −0.62 / +2.50 / +6.16 | 2025-03-03 → −0.66 / −0.92 / −0.81 |
| 2025-04-04 | Rare earths, DuPont and list · Snapshot 18h | 1 | 2025-04-03 → −7.60 / −5.10 / −8.49 | 2025-04-02 → −9.70 / −13.33 / −18.34 | 2025-04-04 → −5.57 / −5.32 / −6.97 | 2025-04-03 → −13.75 / −11.75 / −10.50 | 2025-04-03 → +0.22 / +0.89 / +2.02 |
| 2025-04-09 | US entity listings · Day only | 0 | 2025-04-08 → +18.73 / +9.27 / +12.01 | 2025-04-08 → −5.79 / +2.93 / +5.79 | 2025-04-08 → −1.74 / +4.75 / +4.22 | 2025-04-08 → +1.41 / +3.20 / +4.99 | 2025-04-08 → −1.08 / −1.54 / −1.94 |
| 2025-07-31 | Nvidia security summons · Day only | 0 | 2025-07-30 → −3.10 / −4.49 / −2.81 | 2025-07-30 → +0.34 / −0.12 / −0.35 | 2025-07-30 → −0.28 / −4.15 / −3.28 | 2025-07-30 → −1.72 / −2.59 / −1.60 | 2025-07-30 → −0.03 / −0.26 / −0.40 |
| 2025-09-13 | US analogue-chip dumping case · Weekend | 2 | 2025-09-12 → +0.97 / +1.29 / +0.97 | 2025-09-12 → −0.46 / +0.61 / −0.14 | 2025-09-12 → +0.35 / +1.59 / +0.53 | 2025-09-12 → +0.21 / +0.23 / +2.48 | 2025-09-12 → −0.07 / −0.29 / −0.31 |
| 2025-09-15 | Nvidia deal scrutiny · Day only | 0 | 2025-09-12 → +0.97 / +1.29 / +0.97 | 2025-09-12 → −0.46 / +0.61 / −0.14 | 2025-09-12 → +0.35 / +1.59 / +0.53 | 2025-09-12 → +0.21 / +0.23 / +2.48 | 2025-09-12 → −0.07 / −0.29 / −0.31 |
| 2025-09-25 | US defence technology listings · Day only | 1 | 2025-09-24 → −0.20 / +0.13 / +0.29 | 2025-09-24 → −0.66 / −2.35 / −1.44 | 2025-09-24 → −0.03 / −2.48 / −1.18 | 2025-09-24 → +0.01 / −1.48 / +0.12 | 2025-09-24 → +0.10 / +0.07 / −0.12 |
| 2025-10-09 | Rare-earth controls and listings · Snapshot 10:59 | 1 | 2025-10-08 → −0.29 / −6.60 / −1.99 | 2025-10-08 → +0.88 / −0.52 / −1.00 | 2025-10-02 → +1.73 / +1.00 / +0.36 | 2025-10-08 → +0.07 / −1.74 / −3.16 | 2025-10-08 → −0.17 / −0.04 / −0.17 |
| 2026-03-27 | US trade probes · Day only | 0 | 2026-03-26 → −1.69 / −5.85 / +0.03 | 2026-03-26 → −0.68 / −2.46 / −4.84 | 2026-03-26 → −0.40 / −3.35 / −7.47 | 2026-03-26 → +0.76 / +0.11 / −0.19 | 2026-03-26 → −0.01 / −0.07 / −0.47 |
| 2026-06-22 | US rare-earth company listings · Day only | 0 | 2026-06-18 → +2.04 / −5.99 / −6.16 | 2026-06-18 → +2.75 / +1.37 / −0.91 | 2026-06-19 → +0.69 / −9.37 / −6.42 | 2026-06-18 → −0.77 / −2.72 / −2.65 | 2026-06-19 → −0.10 / +0.14 / +0.42 |
| 2026-08-05 | Drone export curbs and sanctions · Day only | 0 | 2026-08-04 → −1.40 / −1.07 / +1.46 | 2026-08-04 → +2.88 / +2.39 / +2.00 | 2026-08-04 → +3.76 / −0.98 / −1.58 | 2026-08-04 → +0.34 / −0.88 / −0.50 | 2026-08-04 → 0.00 / +0.01 / −0.07 |
