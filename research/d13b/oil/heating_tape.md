# May 2026 heating oil · first opening trades

**The 2 March attack weekend kept more than the entire opening gap in the May contract.** It was excluded from the original prompt series because it crosses month-end. Holding a single delivery restores this observation without changing the original score.

| May NYMEX heating oil, USD/gal | Price or move |
|---|---:|
| Friday 27 Feb, last minute close in the settlement window | 2.5335 |
| Sunday 1 Mar, first positive-volume minute at 18:02 New York | 2.7545 |
| Monday 2 Mar, settlement-window close | 2.7707 |
| Tuesday 3 Mar, settlement-window close | 2.9818 |
| Opening gap | +0.2210 / +8.72% |
| Tuesday retention | 202.9% |
| Adverse / favourable from entry | −0.0918 / +0.3801 |
| Prior 20 front ranges, mean | 0.103465 |
| Adverse / favourable in ranges | −0.89 / +3.67 |

- The [public collector](https://github.com/axb0306/cme-futures-ohlc/blob/60abd3fb6369c6ce0b6a4a65b0f2562fc96b1264/update_data.py#L60) maps HO to `CON.F.US.HOE.K26`. [Minute bars](https://raw.githubusercontent.com/axb0306/cme-futures-ohlc/60abd3fb6369c6ce0b6a4a65b0f2562fc96b1264/HO/HO_1min_20260215_20260415.csv) run from 15 Feb to 15 Apr UTC. All six overlapping opens agree with the [finer bars](https://raw.githubusercontent.com/axb0306/cme-futures-ohlc/60abd3fb6369c6ce0b6a4a65b0f2562fc96b1264/HO/HO_tick_20260308_20260415.csv), which start on 8 March. These are two aggregations from one source. Both retrieved 27 Dec 2026 at 02:22 UTC. [Analysis and input hashes](heating_tape.py).
- The contract is inferred from the collector configuration. The bars omit exchange instrument IDs. For 1 March, 31 contracts traded in the first visible minute. The two missing minutes could reflect a delayed opening or a feed gap. Finer bars do not cover that Sunday. The settlement proxies are the last traded closes in the 14:28 and 14:29 NY minutes. The range includes every high and low observed from entry to the end of Tuesday's window. The 20-day scaling history uses the front, which can cross an expiry. The reaction stays in May, with **zero scheduled roll**.
- Any combination of Friday and Tuesday prices inside those two-minute high–low windows yields **8.71–8.88%** for the opening gap and **196–205%** for Tuesday retention. These bounds are conditional on the window. They do not certify exchange settlements.
- [All nine weekends](heating_tape.csv) give seven measurable paths and five qualifying upward gaps. The lone D13 attack scored 1/1 versus 0/4 for other eligible gaps. Four misses remain misses throughout the endpoint bounds. The 16 March gap at 0.96% can cross 1% under a different Friday mark. Friday prices are missing on 13 February, before coverage, and 3 April, Good Friday.
- The 9 March comparison is sensitive to event classification. [UKMTO 015](https://raw.githubusercontent.com/sjbe/hormuz-incident-log/354ae200f2aa276b3eee4b1ae08039e9e8d14624/data/incidents.json) appeared in the feed on Sunday. [D13](https://github.com/mayank201181/Claudemacrotrades/blob/5205a4d9ca2bd47aacc48511af12c3b03ad902cf/research/d13/detail/oil_sources.md) excludes the tug incident with a Friday document and occurrence before settlement. UKMTO 016 off Jubail did not identify a tanker. These are D13 report labels. Other weekends still carry war exposure. One attack cannot independently establish a frequency.
