# The prior week is a weak guide to post-meeting FX

**Skip the automatic GBP fade on a hike.** After an up week, home FX fell by day +1 on **429/857** decisions (50.1%) against **486/959** otherwise (50.7%). On hikes alone the gap flips to +7.5 pp. That sample depends on the decision itself. Sterling’s short positioning made a squeeze plausible if guidance lifted the UK rate path. A down week alone offered little protection.

*C12 · 1 of 2 · 17 Dec 2026, 11:42 UTC, before the announcements. Last completed NY close 16 Dec.* · [Print edition](study.pdf)

## The prior week and the hike screen

**Window for both tables.** Five observed closes through the last 17:00 New York close strictly before the decision. Measure simple home FX % from that close to the first strictly later close (D0), or one / five observed sessions after D0. Skip exact ties. US uses daily DXY. [Early clock caveat](code/fx_sources.md#what-the-clock-can-change).

| Home FX falls / n, up vs down week | D0 | +1 | +5 | +1 medians, % |
|---|---:|---:|---:|---:|
| All decisions, flats with down | 447/857 vs 471/959 | 429/857 vs 486/959 | 415/857 vs 467/959 | −0.003 vs −0.018 |
| Hikes | 73/131 vs 47/96 | 74/131 vs 47/96 | 65/131 vs 49/96 | −0.29 vs +0.07 |
| D03 hikes priced ≥70% | 57/94 vs 39/68 | 57/94 vs 36/68 | 53/94 vs 36/68 | −0.33 vs −0.10 |
| BoE, D03 one-month OIS ≥70% | 4/6 vs 6/9 | **6/6 vs 6/9** | 5/6 vs 5/9 | −1.15 vs −0.64 |

- **The claimed 10/11 vs 5/9 does not replicate.** D03 all UK proxies give 9/10 vs 6/11 at +1. Filling 10 Feb 2000 gives 10/11 vs 6/11. Updating pricing gives 9/11 vs 7/12. [Reconciliation](code/fx_sources.md#d03-reconciliation) · [Chart](charts/week.png)
- **The ≥70% screen divides by the actual hike.** In the [15 OIS cases](charts/boe.png), sterling fell 4/4 vs 5/5 at 70–100% of delivery. All three gains came when OIS exceeded the eventual hike. Eight meetings were in 2022. GBP/EUR fell 5/6 vs 8/9 using the same GBP/USD week.
- **The pooled OIS and Fed funds split also turns on pricing.** At 70–100%, +1 falls were [16/24 vs 14/19](tables.md#hikes-and-surprises). Above 100%, 11/19 vs 3/11. Fixing the UK bar in advance at [≥17.5 bp on the BoE curve](tables.md#a-threshold-observable-before-the-decision) gives 7/7 vs 6/9. All 16 turned out to be hikes.

## What separated outcomes most

**Largest absolute +1 fall-rate gap** per bank, Jan 2000 to 16 Dec 2026. Each side shows falls/n, median and minimum home FX % from the same pre close. Δ is state less rest. [All 20 states, D0 / +1 / +5, both tails and ranks](tables.md) · [Chart](charts/states.png)

| Bank | State | In state · median / min | Otherwise · median / min | Δ pp |
|---|---|---:|---:|---:|
| All | RV20 above 1y median | 381/823 · +0.10 / −8.01 | 526/980 · −0.07 / −5.09 | −7.4 |
| BoE | 63-close z > 0 | 81/138 · −0.27 / −2.59 | 62/140 · +0.14 / −3.72 | +14.4 |
| ECB | Leveraged funds long | 27/54 · +0.02 / −3.46 | 58/94 · −0.19 / −3.50 | −11.7 |
| Fed | Weekly repricing > 0 | 36/80 · +0.13 / −1.79 | 64/104 · −0.28 / −4.37 | −16.5 |
| BoJ | Leveraged funds long | 15/42 · +0.21 / −1.80 | 57/119 · +0.06 / −4.63 | −12.2 |
| RBA | 2y up over 21 marks | 69/136 · −0.02 / −2.42 | 65/152 · +0.19 / −8.01 | +8.0 |
| BoC | 20-close FX gain | 45/106 · +0.20 / −2.09 | 61/103 · −0.09 / −5.03 | −16.8 |
| RBNZ | RV20 above 1y median | 34/82 · +0.33 / −4.09 | 61/113 · −0.16 / −5.09 | −12.5 |

**Volatility ranked first** on both pooled gaps at every horizon. Above-median RV meant fewer +1 falls in all seven banks, but the worst move was −8.01% in AUD, 6 to 8 Oct 2008. The weekly direction ranked 16th of 20 by +1 hit gap. Ranks require ≥10 per side and omit missing states.

**[In-sample logistic](code/fit.csv), +1, n=1,816.** Adding 5/21/63-close returns and z-scores to bank and pricing reduced Brier error from 0.24914 to 0.24860, a 0.22% improvement. With all other states present, 0.24603 fell to 0.24555. Overlap, regime changes and noisy proxies limit attribution.

<div style="break-after:page"></div>

# Sterling was stretched in a broad dollar rally

*C12 · 2 of 2 · Frozen at 17 Dec 2026, 11:42 UTC. All setups use the 16 Dec 17:00 NY close. No subsequent decision enters.*

## BoE, 17 December

- **Spot and trend.** GBP/USD 1.27567. Over 5 / 21 / 63 closes through 16 Dec, −2.28 / −3.42 / −4.76%, z −2.60 / −2.09 / −2.52. Below 50 / 200-day means of 1.3190 / 1.3358, negative 20-day momentum, at the 252-close low and 7.88% off the high. RV20 6.12% vs 5.84% prior-year median. DXY rose 1.88% over five marks. GBP/EUR fell only 0.22%. [Marks](code/setup_states.csv)
- **Rates and consensus.** UK 2y fell 21.9 / 34.9 bp over 5 / 21 prints against US declines of 7 / 12 bp. Yet 1m OIS less known SONIA priced **+17.7 bp**, up 2.8 bp since 9 Dec. The [11 Dec poll](code/upcoming_sources.md) had 34/60 for +25. The 16 Dec calendar showed a 5–4 hike. A hike would beat the proxy by 7.3 bp, a hold miss by 17.7. The proxy embeds tenor and basis.
- **Positioning.** [CFTC leveraged funds](code/tff_sources.md) were −6,549 GBP contracts on 14 Dec, down 13,693 from 8 Dec, percentile 1.59 over 157 reports. Published 16 Dec at 15:30 NY. Only 2/281 BoE meetings had a weekly z this low. Neither was a hike. Only 3/151 had as low a positioning percentile.
- **Decision.** Lean long GBP only if a 25 bp hike lifts the forward path and widens the UK–US 2y spread. A hold, dovish guidance or a flat spread cancels that read. Both BoE and ECB fall inside D0. Japan CPI, BoJ and UK retail sales enter +1.

## Similar setups

**Historical window.** Last 17:00 NY close strictly before → first strictly after (D0) or one / five observed sessions later, always from the same start. US uses daily DXY. Counts per ten nearest same-bank decisions, prior states and priced bp only. No surprise sign is known. **Each later target is provisional.**

| Target | Priced bp | Hikes / 10 | Falls / 10, D0 · +1 · +5 | +1 median % | +1 min / max % |
|---|---:|---:|---:|---:|---:|
| [BoE 17 Dec](similar.md#boe-2026-12-17) | +17.7 | 0 | 8 · 6 · 6 | −0.61 | −1.97 / +1.08 |
| [ECB 17 Dec](similar.md#ecb-2026-12-17) | +23.3 | 0 | 5 · 6 · 6 | −0.22 | −3.50 / +1.11 |
| [BoJ 18 Dec](similar.md#boj-2026-12-18) | +21.4 | 3 | 6 · 7 · 6 | −0.36 | −1.07 / +0.70 |
| [BoC 27 Jan 2027](similar.md#boc-2027-01-27) | +6.0 | 1 | 4 · 5 · 5 | −0.02 | −2.18 / +0.52 |
| [Fed 27 Jan](similar.md#fed-2027-01-27) | +20.1 | 4 | 2 · 4 · 2 | +0.73 | −0.44 / +2.08 |
| [BoE 4 Feb](similar.md#boe-2027-02-04) | +12.2 | 0 | 8 · 6 · 6 | −0.61 | −1.97 / +1.08 |
| [ECB 4 Feb](similar.md#ecb-2027-02-04) | +4.8 | 0 | 5 · 6 · 6 | −0.22 | −3.50 / +0.46 |
| [RBA 9 Feb](similar.md#rba-2027-02-09) | +1.0 | 0 | 5 · 6 · 4 | −0.34 | −1.06 / +2.37 |
| [RBNZ 10 Feb](similar.md#rbnz-2027-02-10) | +7.0 | 3 | 4 · 6 · 5 | −0.23 | −2.30 / +1.51 |

**Weak UK and euro matches.** All ten December matches for each were holds with at most +8.0 / +7.0 bp priced. Six UK matches lack TFF data. ECB and BoJ polls were unanimous for +25 (73/73 and 70/70).

**BoJ.** JPY fell by +1 in all three hike neighbours. A quarter point would beat the repo proxy by only 3.6 bp. Leveraged funds were net short 20,884 contracts, yet at their 72nd percentile. A yen squeeze would likely require a steeper forward path. Japan CPI shares D0. The decision time is unfixed. [Dates and scenario signs](similar.md) · [Dispersion](charts/nearest.png)

BoC and RBNZ prices are stale by one day. Their bills and Australian bills span multiple meetings. Australian 2y is missing. February UK and euro prices are incremental estimates. [Pricing](code/rates_sources.md) · [Definitions](definitions.md)

## CPI and labour behave differently

**Jan 2012 to 14 Dec 2026.** From the pre-release close to +1 as above, DXY fell after US payrolls in 48/90 up weeks vs 29/84 otherwise (medians −0.06% vs +0.13%). On Australian quarterly CPI, AUD fell 14/33 vs 19/27 (+0.28% vs −0.55%). C03 has 3,813 indicators, some simultaneous, and no GDP series. [Release tables and clocks](releases.md) · [Chart](charts/releases.png) · [Sources wanted](README.md#sources-wanted)
