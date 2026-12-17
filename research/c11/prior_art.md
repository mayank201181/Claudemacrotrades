# C11 · What deserves a closer look?

Keep Hybrid's 35 magnitude / 30 significance / 20 rarity / 15 depth. The sources below
support better comparisons and clearer evidence. None tests a superior weighting for
this mix of markets, frequencies and measures. A score ranks unusual observations.
It supplies neither a probability nor a directional forecast.

| Published method | What carries over to the desk |
| --- | --- |
| [TradingView, Relative Volume at Time](https://www.tradingview.com/support/solutions/43000635874-how-do-we-calculate-relative-volume-and-relative-volume-at-time/) excludes the current bar from ordinary relative volume and matches clock times in its intraday variant. | Compare a completed reading with earlier observations at the same frequency. Keep 4H and daily histories separate. Including a jump in its own baseline can hide it. |
| [Barchart, Unusual Stock Options Activity](https://www.barchart.com/options/unusual-activity/stocks?orderBy=volumeOpenInterestRatio&orderDir=desc) screens for minimum volume and open interest alongside the ratio and links to contract details. | Require history before ranking an extreme, report depth and let the reader inspect the item. A record in a short series is easy to set. |
| [Da, Engelberg & Gao, *In Search of Attention*](https://academicweb.nd.edu/~zda/Google.pdf) measure unusual search interest against the prior eight weeks' median. [NIST, Detection of Outliers](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h.htm) gives the modified z using median absolute deviation. | Center on the series median and scale by MAD for resistance to past spikes. Keep ordinary z for comparison. Signed metrics can cross zero, so a log ratio is unsuitable. |
| [Chavleishvili & Kremer, ECB Working Paper 2842, §4.2](https://www.ecb.europa.eu/pub/pdf/scpwps/ecb.wp2842~9a4cb3f225.en.pdf) recursively rank stress indicators against their own distributions. | Percentiles compare unlike units and bound the effect of outliers. Give ties half credit so an unchanged series sits at the middle. Retain magnitude because two new records can differ enormously in size. |
| [OFR Financial Stress Index](https://www.financialresearch.gov/financial-stress-index/) breaks out contributors and discloses a two-business-day data lag. | Name the metric behind each flag and distinguish observation date from build time. A new file can contain an old print. |

Hybrid retains its published monthly midranks, block intervals and effective sample
sizes. The extremes scanner keeps its separate historical verdicts and the moves
report keeps its prior-60-change volatility measure. Neither a verdict nor inclusion
in a digest earns attention points.
