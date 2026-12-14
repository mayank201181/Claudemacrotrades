# History release deadlines

The private index keeps the acquisition cutoff (`expected`, the last completed
market session), the raw age in those sessions and the usual lag. A separate
optional `release` object records the latest **observation date due** at the
start of the run, the gap from that date to the cutoff and future UTC release
times paired with cumulative counts of newly due observation sessions. This
lets the open page advance through a release between local market closes.
The page requests a calendar refresh after the existing 15-session horizon.
Older indices continue to use the close-based allowances.

A successful read ending on the latest published date is current. A missing
release becomes overdue at its deadline even if the raw session clock has not
advanced. Transport, parsing and storage failures stay visible independently.
Early releases can be stored through the acquisition cutoff. No holiday,
release or retry logic generates an observation.

## Sources and deadlines

Times are local to the publisher, with daylight saving and the series' business
calendar. Times below are ordinary deadlines. Special delays announced for
individual dates and delays at intermediaries such as FRED can still flag.

| Series | Local clock | Basis |
| --- | --- | --- |
| ESTR | T+1 08:00 Brussels | [ECB €STR](https://data.ecb.europa.eu/data/datasets/EST/data-information), TARGET sessions |
| SONIA via FRED | T+2 10:00 London | [BoE free database](https://www.bankofengland.co.uk/markets/sonia-benchmark), one business day after the first release at 09:00 T+1 |
| SOFR and SOFR99 via FRED | T+1 08:00 New York | [NY Fed](https://www.newyorkfed.org/markets/reference-rates/sofr), US government securities sessions |
| Japanese government curve | T+1 09:30 Tokyo | [MoF Q&A](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm) |
| Swiss government curve | First Swiss banking day at 14:30 Zurich | [SNB set A](https://data.snb.ch/en/publishingSet/A), monthly batch through the preceding Swiss exchange month-end |
| SELIC, SGS 1178 | T+0 19:00 São Paulo | [BCB](https://www.bcb.gov.br/detalhenoticia/17258/nota), 13:30 on 24 December and the last business day of the year |
| UK curves | T+1 noon London | [BoE curves](https://www.bankofengland.co.uk/statistics/yield-curves) |
| ECB curves | T+1 noon Brussels | [ECB daily updates](https://www.ecb.europa.eu/stats/financial_markets_and_interest_rates/euro_area_yield_curves/html/index.en.html), existing desk lag for the portal files |
| CORRA | T+1 09:00 Toronto | [Bank of Canada](https://www.bankofcanada.ca/rates/interest-rates/corra/methodology-calculating-corra/) |
| Canadian benchmarks | T+1 10:00 Toronto | [Bank of Canada](https://www.bankofcanada.ca/rates/), end of the morning publication window |
| MYOR | T+1 10:00 Kuala Lumpur | [Bank Negara Malaysia](https://financialmarkets.bnm.gov.my/about-myor-myori) |
| AUON | T+1 09:20 Sydney | [RBA cash rate](https://www.rba.gov.au/mkt-operations/resources/cash-rate-methodology/index.html) |
| Norwegian government curve | T+1 09:00 Oslo | [Norges Bank](https://www.norges-bank.no/en/topics/Statistics/norwegian-government-securities/generiske-statsrenter/) |

The BoE announced a pause after the 18 December 2026 curve release. The
previously released 17 December observation stays current through the pause.
On 4 January 2027 the Bank expects to publish the intervening sessions together.
This exception applies only to its curve files.

No common publication hour was verified for the AsianBondsOnline files.
Those series keep a T+1 deadline at the next local session close. Other
unverified clocks use the same rule with the existing desk lag for the
relevant series. These include BNM government yields, international Riksbank
rows, FRED feeds outside SOFR, cross-market differences and RBA curve files.

## ECB retrieval

History requests the [official series](https://data.ecb.europa.eu/data/datasets/EST/EST.B.EU000A2X2A25.WT)
between inception and the raw acquisition cutoff, including on append, to
check series identity, percent units, status and date bounds before selecting
the requested interval. A transient error allows one retry of the same
request. An access denial never triggers a retry. The earlier open-ended
request timed out in a local probe. This does not identify the error in a
particular production receipt.

Deploy the compatible private reader before the first writer emits `release`.
