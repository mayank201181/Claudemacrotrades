# Named WTI contracts | First Sunday trades

**Six of nine** attack weekends with a gap of at least 1% kept half of it through Tuesday. Other qualifying weekends scored **15/29**. Two successes opened in the 18:02 New York minute. Restricting both groups to prints in the 18:00 minute leaves **4/7 versus 15/29**. Those extra two minutes matter even with a transaction archive. The data cannot establish whether the later timestamps reflect a delayed auction or missing trades.

## Same delivery throughout

Each date below is the Monday session. F is the previous Friday mark. O is the open of the first positive-volume one-minute bar in the Sunday 18:00 New York hour. T is the Tuesday mark. All prices and excursions are in USD per barrel. A hit requires T − F ≥ ½(O − F). The adverse and favourable columns run from O through the end of Tuesday’s settlement window, with multiples of the previous 20 full session ranges alongside. The roll component is **$0** for every admitted path.

| Monday | Delivery | NY | F | O | T | Gap | Half kept | Adverse / range | Favourable / range |
|---|---|:---:|---:|---:|---:|---:|:---:|---:|---:|
| 2012-06-11 | CLN12 | 18:00 | 84.10 | 85.72 | 83.32 | 1.93% | No | −4.65 / −1.97× | +0.92 / 0.39× |
| 2019-09-16 | CLV19 | 18:02 | 54.85 | 61.48 | 59.34 | 12.09% | Yes | −2.98 / −1.57× | +1.90 / 1.00× |
| 2021-05-10 | CLM21 | 18:00 | 64.90 | 65.57 | 65.28 | 1.03% | Yes | −1.89 / −1.15× | +0.18 / 0.11× |
| 2026-03-02 | CLJ26 | 18:02 | 67.02 | 75.00 | 74.56 | 11.91% | Yes | −5.80 / −2.59× | +2.98 / 1.33× |
| 2026-06-08 | CLN26 | 18:00 | 90.54 | 93.00 | 88.20 | 2.72% | No | −7.05 / −1.50× | +2.47 / 0.53× |
| 2026-06-29 | CLQ26 | 18:00 | 69.23 | 70.50 | 69.50 | 1.83% | No | −1.28 / −0.30× | +1.10 / 0.26× |
| 2026-07-13 | CLQ26 | 18:00 | 71.41 | 73.69 | 79.34 | 3.19% | Yes | −1.08 / −0.31× | +7.58 / 2.15× |
| 2026-08-31 | CLV26 | 18:00 | 83.40 | 84.69 | 90.22 | 1.55% | Yes | −0.58 / −0.18× | +5.59 / 1.76× |
| 2026-09-14 | CLV26 | 18:00 | 100.05 | 102.25 | 105.83 | 2.20% | Yes | −1.72 / −0.48× | +4.50 / 1.26× |

- **Timing and instrument.** The [CME Globex minute archive](https://github.com/sabsab0808-IA/trade-data/tree/3036e55944fe11f4c89dea52e4f6095ac1b663be/data/CL) rolls on volume. Join the observed instrument ID to [contract and expiry dates](https://raw.githubusercontent.com/gwino/futures-project-group3/332f0fe4f9efe3c07d0e8d1a0757b0f1efcfc91d/data/processed/cl_daily_contract_quality.csv). Require a unique mapping valid on each date, a single ID throughout the bridge, and the nearest expiry still trading through Tuesday. The nine retained opening prices also match the provider’s daily opens to the cent. Their eligibility was established from the trades.
- **Settlements.** Use EIA [first](https://www.eia.gov/dnav/pet/hist_xls/RCLC1d.xls) or [second](https://www.eia.gov/dnav/pet/hist_xls/RCLC2d.xls) nearby by last trading date through 5 April 2024. That subset alone scored **2/3 versus 10/19**. Later prices are Yahoo CL front close proxies, with no second-delivery substitution. Require each Friday, Monday and Tuesday price to fall within the named delivery's 14:28–14:29 New York traded range, with both minutes observed. This checks feasibility. It cannot certify an official settlement. The scale is the mean of 20 daily front high–low differences through Friday. That range history can span contracts.
- **Coverage.** 855 weekends between the June 2010 and October 2026 tape boundaries, 604 pass delivery and mark checks. Of 53 D13 reports in that span, 36 passed. Four switched, two had no print in the opening hour, three lacked dated mappings in October 2026, one was outside the required maturity, six lacked complete settlement windows and one lacked a valid Monday mark. Nine cleared the gap hurdle with no further linked duplicates. The non-report bucket can contain undetected news.
- **Second source.** A [separate archive with exchange instrument IDs and delivery names](https://github.com/gwino/futures-project-group3/tree/332f0fe4f9efe3c07d0e8d1a0757b0f1efcfc91d/data/processed) agrees on the delivery for **38/38** qualifying gaps. Its directly labelled one-minute bars start in December 2020. Every overlapping opening time and price agrees, **7/7** reported and **20/20** other gaps, including the 18:02 print on 1 March 2026. These are copies of the same market observations. [Same-delivery range check](wti_crosscheck.csv) gives a second scale for eight of nine reports. Five use New York sessions reconstructed from 15-minute intervals. Three use the archive’s aggregated UTC days, with a different session boundary. A degraded 26 May record leaves the 8 June 2026 denominator blank on this check. The table above retains its original front-series scale throughout.
- **Implication for a holder.** A successful Tuesday classification allowed a $5.80 drawdown from the first March 2026 print, more than 2½ preceding average ranges. These are concurrent oil shocks, so the WTI result lends support on a different price series without adding nine independent events to Brent.

[Case and control ledger](wti_named.csv) · [Sources and hashes](wti_sources.csv) · [Scoring code](named_wti.py) · [Input code](wti_sources.py) · [Verification code and pinned objects](wti_crosscheck.py)
