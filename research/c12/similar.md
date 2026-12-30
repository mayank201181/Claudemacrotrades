# Similar setups

[Two-page note](study.md) · [Each rank, distance component and endpoint](nearest.csv) · [Snapshot](today.json) · [Pricing methods](code/rates_sources.md)

As of **17 Dec 2026 11:42:03 UTC**, with inputs ending at **16 Dec 17:00 New York**. The BoJ and 2027 dates are provisional. No subsequent decision enters the snapshot. The ten observations for each target are earlier scheduled decisions of that bank with all three returns available.

Distance is the root mean of squared standardized gaps. Give each of the five [state blocks](definitions.md) and pricing equal weight. Fields are averaged within block. A missing candidate field costs one squared unit. Coverage shows observed / active fields. A rank does not establish a close match.

**Historical outcomes** · Last **17:00 New York** close strictly before → first strictly after (D0), then +1 or +5 observed sessions from D0, all from the same pre close. US uses daily DXY. Exclude exact ties. All FX columns in %, positive for home appreciation. Week is five observed closes ending at that same pre mark. Price, decision and surprise are in bp. A dash for delivery identifies a non-comparable BoJ decision. Counts are home FX falls.

## Surprise scenarios

For +1 use the last pre-decision 17:00 NY close → one observed session after the first strictly later close. US uses daily DXY. **Unknown** omits surprise. The other columns add the standardized sign of delivered less priced as a distance coordinate. Each shows **falls / 10 · same-sign count**. These are hypothetical rerankings. BoE and BoC have no exact zero surprises. Their zero targets add the same squared distance to every candidate and leave the baseline ranking unchanged.

| Target | Unknown | Negative | Zero | Positive |
|---|---:|---:|---:|---:|
| [BoE 2026-12-17](#boe-2026-12-17) | 6/10 | 6/10 · 10 | 6/10 · 0 | 6/10 · 10 |
| [ECB 2026-12-17](#ecb-2026-12-17) | 6/10 | 7/10 · 10 | 6/10 · 1 | 5/10 · 9 |
| [BoJ 2026-12-18](#boj-2026-12-18) | 7/10 | 6/10 · 10 | 8/10 · 0 | 7/10 · 7 |
| [BoC 2027-01-27](#boc-2027-01-27) | 5/10 | 5/10 · 10 | 5/10 · 0 | 6/10 · 9 |
| [Fed 2027-01-27](#fed-2027-01-27) | 4/10 | 7/10 · 10 | 4/10 · 0 | 2/10 · 10 |
| [BoE 2027-02-04](#boe-2027-02-04) | 6/10 | 6/10 · 10 | 6/10 · 0 | 6/10 · 10 |
| [ECB 2027-02-04](#ecb-2027-02-04) | 6/10 | 7/10 · 9 | 6/10 · 1 | 4/10 · 9 |
| [RBA 2027-02-09](#rba-2027-02-09) | 6/10 | 6/10 · 8 | 6/10 · 6 | 4/10 · 8 |
| [RBNZ 2027-02-10](#rbnz-2027-02-10) | 6/10 | 5/10 · 10 | 6/10 · 0 | 5/10 · 10 |

## BoE 2026-12-17

BoE OIS 1m - SONIA at 2026-12-16 gave **+17.7 bp**. From 2026-12-09 the change was +2.8 bp. Limitations include fixed-tenor dilution. The historical prices ranged from −3.3 to +8.0 bp.

Last **17:00 New York** close strictly before → first strictly after (D0), then +1 or +5 observed sessions from D0, all from the same pre close. US uses daily DXY. Exclude exact ties.

| Rank | Date | Distance | Fields | Week | Price | Decision | Surprise | D0 | +1 | +5 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2000-05-04 | 0.724 | 17/20 | −0.93 | +6.38 | 0.0 | −6.38 | −1.27 | −1.97 | −3.69 |
| 2 | 2013-03-07 | 0.765 | 20/20 | −0.93 | −2.31 | 0.0 | +2.31 | −0.02 | −0.61 | +0.43 |
| 3 | 2008-08-07 | 0.778 | 17/20 | −1.71 | +8.04 | 0.0 | −8.04 | −0.20 | −1.38 | −4.01 |
| 4 | 2010-05-10 | 0.798 | 17/20 | −3.05 | −0.07 | 0.0 | +0.07 | +0.29 | +1.02 | −2.23 |
| 5 | 2019-08-01 | 0.822 | 20/20 | −2.59 | +0.02 | 0.0 | −0.02 | −0.25 | +0.01 | −0.21 |
| 6 | 2000-09-07 | 0.827 | 17/20 | −1.58 | −1.21 | 0.0 | +1.21 | +0.10 | −1.51 | −2.07 |
| 7 | 2008-09-04 | 0.840 | 17/20 | −3.20 | −2.73 | 0.0 | +2.73 | −0.47 | −0.61 | −1.06 |
| 8 | 2016-06-16 | 0.846 | 20/20 | −2.06 | −1.28 | 0.0 | +1.28 | −0.02 | +1.08 | +4.75 |
| 9 | 2015-01-08 | 0.855 | 20/20 | −2.91 | +0.28 | 0.0 | −0.28 | −0.13 | +0.31 | +0.49 |
| 10 | 2005-07-07 | 0.856 | 17/20 | −2.88 | −3.30 | 0.0 | +3.30 | −0.54 | −0.91 | +0.15 |

| From pre close | Falls | Median | Minimum | Maximum |
|---|---:|---:|---:|---:|
| D0 | 8/10 | −0.17 | −1.27 | +0.29 |
| +1 | 6/10 | −0.61 | −1.97 | +1.08 |
| +5 | 6/10 | −0.64 | −4.01 | +4.75 |

## ECB 2026-12-17

Central Bank Watch OIS model at 2026-12-16 gave **+23.3 bp**. From 2026-12-09 the change was +0.7 bp. Limitations include third-party OIS model. The historical prices ranged from −2.6 to +7.0 bp.

Last **17:00 New York** close strictly before → first strictly after (D0), then +1 or +5 observed sessions from D0, all from the same pre close. US uses daily DXY. Exclude exact ties.

| Rank | Date | Distance | Fields | Week | Price | Decision | Surprise | D0 | +1 | +5 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2010-05-06 | 0.744 | 17/20 | −3.08 | +1.85 | 0.0 | −1.85 | −1.52 | −0.47 | −2.17 |
| 2 | 2015-01-22 | 0.795 | 20/20 | −1.52 | +5.10 | 0.0 | −5.10 | −2.11 | −3.50 | −2.51 |
| 3 | 2000-10-19 | 0.796 | 17/20 | −3.46 | +7.00 | 0.0 | −7.00 | +0.60 | +0.37 | −1.03 |
| 4 | 2014-12-04 | 0.799 | 20/20 | −1.56 | 0.00 | 0.0 | 0.00 | +0.56 | −0.19 | +0.82 |
| 5 | 2005-06-02 | 0.800 | 17/20 | −3.34 | −2.60 | 0.0 | +2.60 | +0.71 | +0.46 | +0.41 |
| 6 | 2015-03-05 | 0.801 | 20/20 | −2.48 | +1.30 | 0.0 | −1.30 | −0.45 | −2.13 | −4.00 |
| 7 | 2008-09-04 | 0.804 | 17/20 | −1.56 | +0.10 | 0.0 | −0.10 | −1.19 | −1.59 | −3.45 |
| 8 | 2010-06-10 | 0.836 | 17/20 | −2.20 | +4.20 | 0.0 | −4.20 | +1.23 | +1.11 | +3.42 |
| 9 | 2014-11-06 | 0.839 | 20/20 | −1.16 | +3.40 | 0.0 | −3.40 | −0.88 | −0.24 | −0.07 |
| 10 | 2026-10-29 | 0.863 | 20/20 | −0.71 | −0.30 | 0.0 | +0.30 | +0.24 | +0.04 | +0.58 |

| From pre close | Falls | Median | Minimum | Maximum |
|---|---:|---:|---:|---:|
| D0 | 5/10 | −0.10 | −2.11 | +1.23 |
| +1 | 6/10 | −0.22 | −3.50 | +1.11 |
| +5 | 6/10 | −0.55 | −4.00 | +3.42 |

## BoJ 2026-12-18

JSDA Tokyo repo 1m at 2026-12-16 gave **+21.4 bp**. From 2026-12-09 the change was +6.0 bp. Limitations include fixed-tenor dilution. The historical prices ranged from +4.1 to +24.7 bp.

Last **17:00 New York** close strictly before → first strictly after (D0), then +1 or +5 observed sessions from D0, all from the same pre close. US uses daily DXY. Exclude exact ties.

| Rank | Date | Distance | Fields | Week | Price | Decision | Surprise | D0 | +1 | +5 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2000-07-17 | 0.819 | 17/20 | +0.13 | +14.00 | 0.0 | −14.00 | −0.27 | −0.47 | −0.92 |
| 2 | 2006-12-19 | 0.977 | 17/20 | −0.98 | +13.69 | 0.0 | −13.69 | +0.03 | −0.27 | −0.83 |
| 3 | 2026-06-16 | 1.082 | 20/20 | −0.11 | +24.68 | +25.0 | +0.33 | −0.07 | −0.20 | −0.76 |
| 4 | 2020-01-21 | 1.111 | 20/20 | −0.22 | +4.60 | 0.0 | −4.60 | +0.29 | +0.32 | +0.95 |
| 5 | 2000-08-11 | 1.149 | 17/20 | −0.40 | +15.28 | +25.0 | +9.72 | +0.19 | −0.60 | +0.39 |
| 6 | 2007-01-18 | 1.176 | 17/20 | −0.86 | +11.37 | 0.0 | −11.37 | −0.46 | −0.44 | −0.48 |
| 7 | 2006-10-13 | 1.193 | 17/20 | −1.40 | +7.25 | 0.0 | −7.25 | −0.22 | +0.28 | +0.53 |
| 8 | 2006-09-08 | 1.196 | 17/20 | +0.83 | +6.12 | 0.0 | −6.12 | −0.44 | −1.07 | −0.97 |
| 9 | 2002-02-28 | 1.203 | 17/20 | −0.46 | +4.12 | — | — | +0.77 | +0.70 | +5.50 |
| 10 | 2025-12-19 | 1.205 | 20/20 | +0.01 | +24.00 | +25.0 | +1.00 | −1.37 | −0.94 | −0.31 |

| From pre close | Falls | Median | Minimum | Maximum |
|---|---:|---:|---:|---:|
| D0 | 6/10 | −0.15 | −1.37 | +0.77 |
| +1 | 7/10 | −0.36 | −1.07 | +0.70 |
| +5 | 6/10 | −0.40 | −0.97 | +5.50 |

## BoC 2027-01-27

Canada bills 3m at 2026-12-15 gave **+6.0 bp**. No comparable weekly quote. Limitations include multi-meeting/dilution, intervening decision or reset. The historical prices ranged from −7.2 to +17.7 bp.

Last **17:00 New York** close strictly before → first strictly after (D0), then +1 or +5 observed sessions from D0, all from the same pre close. US uses daily DXY. Exclude exact ties.

| Rank | Date | Distance | Fields | Week | Price | Decision | Surprise | D0 | +1 | +5 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2018-05-30 | 0.632 | 19/19 | −1.56 | +4.92 | 0.0 | −4.92 | +1.15 | +0.52 | +0.61 |
| 2 | 2008-09-03 | 0.651 | 16/19 | −1.74 | −7.17 | 0.0 | +7.17 | +0.43 | −0.23 | −0.39 |
| 3 | 2007-03-06 | 0.781 | 16/19 | −1.73 | +1.28 | 0.0 | −1.28 | +0.37 | +0.18 | +0.49 |
| 4 | 2018-09-05 | 0.797 | 19/19 | −1.96 | +10.42 | 0.0 | −10.42 | +0.08 | +0.34 | +1.44 |
| 5 | 2014-01-22 | 0.842 | 19/19 | −0.19 | −0.73 | 0.0 | +0.73 | −1.09 | −1.21 | −1.82 |
| 6 | 2023-10-25 | 0.861 | 19/19 | −0.68 | +2.19 | 0.0 | −2.19 | −0.42 | −0.65 | −0.83 |
| 7 | 2019-03-06 | 0.862 | 19/19 | −1.37 | −1.00 | 0.0 | +1.00 | −0.67 | −0.77 | +0.39 |
| 8 | 2022-03-02 | 0.870 | 19/19 | +0.21 | +17.71 | +25.0 | +7.29 | +0.88 | +0.48 | −0.50 |
| 9 | 2015-01-21 | 0.873 | 19/19 | −1.28 | −2.16 | −25.0 | −22.84 | −1.84 | −2.18 | −3.35 |
| 10 | 2013-09-04 | 0.905 | 19/19 | −0.57 | +1.65 | 0.0 | −1.65 | +0.37 | +0.28 | +2.08 |

| From pre close | Falls | Median | Minimum | Maximum |
|---|---:|---:|---:|---:|
| D0 | 4/10 | +0.22 | −1.84 | +1.15 |
| +1 | 5/10 | −0.02 | −2.18 | +0.52 |
| +5 | 5/10 | 0.00 | −3.35 | +2.08 |

## Fed 2027-01-27

ZQ Jan-Feb 2027 strip at 2026-12-16 gave **+20.1 bp**. No comparable weekly quote. Limitations include intervening decision or reset. The historical prices ranged from −1.8 to +25.9 bp.

Last **17:00 New York** close strictly before → first strictly after (D0), then +1 or +5 observed sessions from D0, all from the same pre close. US uses daily DXY. Exclude exact ties.

| Rank | Date | Distance | Fields | Week | Price | Decision | Surprise | D0 | +1 | +5 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2026-10-28 | 0.715 | 18/18 | +0.58 | +13.00 | 0.0 | −13.00 | −0.13 | −0.27 | −0.79 |
| 2 | 2005-06-30 | 0.725 | 15/18 | +0.62 | +9.35 | +25.0 | +15.65 | 0.00 | +1.14 | +1.31 |
| 3 | 2011-09-21 | 0.777 | 18/18 | +0.16 | −1.83 | 0.0 | +1.83 | +0.40 | +1.75 | +1.06 |
| 4 | 2016-12-14 | 0.794 | 18/18 | +0.54 | +22.79 | +25.0 | +2.21 | +0.96 | +2.08 | +1.97 |
| 5 | 2011-12-13 | 0.817 | 18/18 | +1.22 | +1.33 | 0.0 | −1.33 | +0.85 | +1.21 | +0.39 |
| 6 | 2000-03-21 | 0.872 | 15/18 | −0.33 | +20.00 | +25.0 | +5.00 | +0.63 | +0.85 | +0.36 |
| 7 | 2000-11-15 | 0.872 | 15/18 | +0.61 | +2.47 | 0.0 | −2.47 | +0.11 | +0.61 | +1.40 |
| 8 | 2010-06-23 | 0.911 | 15/18 | +0.15 | +1.71 | 0.0 | −1.71 | −0.43 | −0.44 | −0.10 |
| 9 | 2010-04-28 | 0.927 | 15/18 | +1.36 | +0.80 | 0.0 | −0.80 | +0.28 | −0.18 | +2.35 |
| 10 | 2005-09-20 | 0.929 | 15/18 | +0.83 | +25.90 | +25.0 | −0.90 | +0.18 | −0.34 | +1.31 |

| From pre close | Falls | Median | Minimum | Maximum |
|---|---:|---:|---:|---:|
| D0 | 2/10 | +0.23 | −0.43 | +0.96 |
| +1 | 4/10 | +0.73 | −0.44 | +2.08 |
| +5 | 2/10 | +1.19 | −0.79 | +2.35 |

## BoE 2027-02-04

BoE OIS 1m/3m Feb strip at 2026-12-16 gave **+12.2 bp**. From 2026-12-09 the change was −5.1 bp. The historical prices ranged from −3.3 to +8.0 bp.

Last **17:00 New York** close strictly before → first strictly after (D0), then +1 or +5 observed sessions from D0, all from the same pre close. US uses daily DXY. Exclude exact ties.

| Rank | Date | Distance | Fields | Week | Price | Decision | Surprise | D0 | +1 | +5 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2000-05-04 | 0.710 | 17/20 | −0.93 | +6.38 | 0.0 | −6.38 | −1.27 | −1.97 | −3.69 |
| 2 | 2013-03-07 | 0.738 | 20/20 | −0.93 | −2.31 | 0.0 | +2.31 | −0.02 | −0.61 | +0.43 |
| 3 | 2008-08-07 | 0.770 | 17/20 | −1.71 | +8.04 | 0.0 | −8.04 | −0.20 | −1.38 | −4.01 |
| 4 | 2010-05-10 | 0.776 | 17/20 | −3.05 | −0.07 | 0.0 | +0.07 | +0.29 | +1.02 | −2.23 |
| 5 | 2019-08-01 | 0.801 | 20/20 | −2.59 | +0.02 | 0.0 | −0.02 | −0.25 | +0.01 | −0.21 |
| 6 | 2000-09-07 | 0.807 | 17/20 | −1.58 | −1.21 | 0.0 | +1.21 | +0.10 | −1.51 | −2.07 |
| 7 | 2008-09-04 | 0.812 | 17/20 | −3.20 | −2.73 | 0.0 | +2.73 | −0.47 | −0.61 | −1.06 |
| 8 | 2016-06-16 | 0.823 | 20/20 | −2.06 | −1.28 | 0.0 | +1.28 | −0.02 | +1.08 | +4.75 |
| 9 | 2005-07-07 | 0.828 | 17/20 | −2.88 | −3.30 | 0.0 | +3.30 | −0.54 | −0.91 | +0.15 |
| 10 | 2015-01-08 | 0.835 | 20/20 | −2.91 | +0.28 | 0.0 | −0.28 | −0.13 | +0.31 | +0.49 |

| From pre close | Falls | Median | Minimum | Maximum |
|---|---:|---:|---:|---:|
| D0 | 8/10 | −0.17 | −1.27 | +0.29 |
| +1 | 6/10 | −0.61 | −1.97 | +1.08 |
| +5 | 6/10 | −0.64 | −4.01 | +4.75 |

## ECB 2027-02-04

Central Bank Watch OIS model at 2026-12-16 gave **+4.8 bp**. From 2026-12-09 the change was −0.1 bp. Limitations include third-party OIS model less Dec. The historical prices ranged from −16.1 to +7.0 bp.

Last **17:00 New York** close strictly before → first strictly after (D0), then +1 or +5 observed sessions from D0, all from the same pre close. US uses daily DXY. Exclude exact ties.

| Rank | Date | Distance | Fields | Week | Price | Decision | Surprise | D0 | +1 | +5 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2010-05-06 | 0.594 | 17/20 | −3.08 | +1.85 | 0.0 | −1.85 | −1.52 | −0.47 | −2.17 |
| 2 | 2005-06-02 | 0.606 | 17/20 | −3.34 | −2.60 | 0.0 | +2.60 | +0.71 | +0.46 | +0.41 |
| 3 | 2014-12-04 | 0.639 | 20/20 | −1.56 | 0.00 | 0.0 | 0.00 | +0.56 | −0.19 | +0.82 |
| 4 | 2008-09-04 | 0.645 | 17/20 | −1.56 | +0.10 | 0.0 | −0.10 | −1.19 | −1.59 | −3.45 |
| 5 | 2015-03-05 | 0.658 | 20/20 | −2.48 | +1.30 | 0.0 | −1.30 | −0.45 | −2.13 | −4.00 |
| 6 | 2015-01-22 | 0.696 | 20/20 | −1.52 | +5.10 | 0.0 | −5.10 | −2.11 | −3.50 | −2.51 |
| 7 | 2026-10-29 | 0.714 | 20/20 | −0.71 | −0.30 | 0.0 | +0.30 | +0.24 | +0.04 | +0.58 |
| 8 | 2000-10-19 | 0.720 | 17/20 | −3.46 | +7.00 | 0.0 | −7.00 | +0.60 | +0.37 | −1.03 |
| 9 | 2011-10-06 | 0.727 | 20/20 | −1.44 | −16.15 | 0.0 | +16.15 | +0.67 | +0.22 | +3.22 |
| 10 | 2014-11-06 | 0.729 | 20/20 | −1.16 | +3.40 | 0.0 | −3.40 | −0.88 | −0.24 | −0.07 |

| From pre close | Falls | Median | Minimum | Maximum |
|---|---:|---:|---:|---:|
| D0 | 5/10 | −0.10 | −2.11 | +0.71 |
| +1 | 6/10 | −0.22 | −3.50 | +0.46 |
| +5 | 6/10 | −0.55 | −4.00 | +3.22 |

## RBA 2027-02-09

RBA F1 bills 90d at 2026-12-16 gave **+1.0 bp**. From 2026-12-09 the change was −0.5 bp. Limitations include multi-meeting/dilution. No eligible two-year yield change. The historical prices ranged from −2.0 to +5.0 bp.

Last **17:00 New York** close strictly before → first strictly after (D0), then +1 or +5 observed sessions from D0, all from the same pre close. US uses daily DXY. Exclude exact ties.

| Rank | Date | Distance | Fields | Week | Price | Decision | Surprise | D0 | +1 | +5 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2005-07-06 | 0.566 | 15/18 | −2.82 | +1.00 | 0.0 | −1.00 | −0.24 | −0.19 | +1.20 |
| 2 | 2018-05-01 | 0.578 | 18/18 | −0.98 | 0.00 | 0.0 | 0.00 | −0.51 | −0.49 | −1.01 |
| 3 | 2000-10-04 | 0.678 | 15/18 | −1.55 | +5.00 | 0.0 | −5.00 | −0.41 | −1.06 | −1.11 |
| 4 | 2005-11-02 | 0.693 | 15/18 | −1.61 | +1.00 | 0.0 | −1.00 | −0.21 | −0.67 | −1.06 |
| 5 | 2002-08-07 | 0.706 | 15/18 | −2.46 | +1.00 | 0.0 | −1.00 | +1.21 | +0.83 | +1.44 |
| 6 | 2014-11-04 | 0.711 | 18/18 | −1.38 | 0.00 | 0.0 | 0.00 | +0.68 | −1.00 | +0.07 |
| 7 | 2000-03-08 | 0.713 | 14/18 | −2.22 | +1.00 | 0.0 | −1.00 | +0.78 | +1.65 | +1.41 |
| 8 | 2015-06-02 | 0.726 | 18/18 | −2.79 | −2.00 | 0.0 | +2.00 | +2.19 | +2.37 | +1.11 |
| 9 | 2023-10-03 | 0.749 | 18/18 | −0.95 | −2.00 | 0.0 | +2.00 | −0.96 | −0.60 | +1.09 |
| 10 | 2024-02-06 | 0.770 | 18/18 | −1.93 | 0.00 | 0.0 | 0.00 | +0.62 | +0.59 | −0.45 |

| From pre close | Falls | Median | Minimum | Maximum |
|---|---:|---:|---:|---:|
| D0 | 5/10 | +0.20 | −0.96 | +2.19 |
| +1 | 6/10 | −0.34 | −1.06 | +2.37 |
| +5 | 4/10 | +0.58 | −1.11 | +1.44 |

## RBNZ 2027-02-10

RBNZ B2 bills 90d at 2026-12-15 gave **+7.0 bp**. No comparable weekly quote. Limitations include multi-meeting/dilution, intervening decision or reset. The historical prices ranged from −24.8 to +25.2 bp.

Last **17:00 New York** close strictly before → first strictly after (D0), then +1 or +5 observed sessions from D0, all from the same pre close. US uses daily DXY. Exclude exact ties.

| Rank | Date | Distance | Fields | Week | Price | Decision | Surprise | D0 | +1 | +5 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2018-08-09 | 0.508 | 19/19 | −1.26 | −3.00 | 0.0 | +3.00 | −1.81 | −2.30 | −2.24 |
| 2 | 2006-03-09 | 0.629 | 16/19 | −1.95 | +2.25 | 0.0 | −2.25 | +0.48 | −0.45 | −0.31 |
| 3 | 2017-05-11 | 0.704 | 19/19 | −0.54 | +2.00 | 0.0 | −2.00 | −0.70 | −0.57 | +0.03 |
| 4 | 2008-09-11 | 0.725 | 16/19 | −2.73 | −24.75 | −50.0 | −25.25 | −1.85 | −0.01 | +1.30 |
| 5 | 2019-02-13 | 0.726 | 19/19 | −2.27 | +1.00 | 0.0 | −1.00 | +0.90 | +1.49 | +1.78 |
| 6 | 2004-07-29 | 0.727 | 16/19 | −4.08 | +25.25 | +25.0 | −0.25 | +0.98 | +1.51 | +2.60 |
| 7 | 2005-09-15 | 0.759 | 16/19 | −0.95 | +3.00 | 0.0 | −3.00 | +0.47 | +0.39 | −1.31 |
| 8 | 2026-07-08 | 0.764 | 19/19 | +0.02 | +21.00 | +25.0 | +4.00 | +0.39 | +1.36 | +3.03 |
| 9 | 2026-12-09 | 0.788 | 19/19 | −0.07 | +20.00 | +25.0 | +5.00 | +0.42 | −1.07 | −1.78 |
| 10 | 2019-09-25 | 0.789 | 19/19 | −0.53 | +6.00 | 0.0 | −6.00 | −0.87 | −0.47 | −0.88 |

| From pre close | Falls | Median | Minimum | Maximum |
|---|---:|---:|---:|---:|
| D0 | 4/10 | +0.41 | −1.85 | +0.98 |
| +1 | 6/10 | −0.23 | −2.30 | +1.51 |
| +5 | 5/10 | −0.14 | −2.24 | +3.03 |
