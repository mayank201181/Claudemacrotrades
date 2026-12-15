# Reading the episode backdrop

These labels describe the endpoint of a matched path. They play no part in selecting it. The daily lookup spans 1915-03-01 through 2026-12-14. Counts in the backdrop coverage rows refer to calendar days.

**Fed and ECB.** After a target increase the label is *Hiking*, after a decrease *Cutting*. It becomes *Hold* once 180 calendar days have elapsed without a further move. A change takes effect on the date in the official rate history. That can be later than the announcement. The clock does not infer meetings, intentions or market pricing.

| Effective coverage | Measure |
|---|---|
| 1915-03-01 to 1954-10-31 | [New York Fed discount rate](https://fred.stlouisfed.org/data/M13009USM156NNBR), a historical proxy |
| 1954-11-01 to 1990-07-12 | [Federal Reserve H.15 effective funds rate](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip), series RIFSPFF_N.M, a market-rate proxy |
| 1990-07-13 to 2026-12-14 | [Fed target](https://www.federalreserve.gov/monetarypolicy/openmarket.htm) and [archive](https://www.federalreserve.gov/monetarypolicy/openmarket_archive.htm), point then upper bound, 111 changes |
| 1999-01-01 to 2026-12-14 | [ECB deposit facility](https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?format=csvdata), initial level and 63 changes |

- Proxy labels use the prior completed month's average minus the average three months earlier. At least +25 bp is *Hiking (proxy)*, at most −25 bp is *Cutting (proxy)*, otherwise *Hold (proxy)*. This is a retrospective description of rates. The proxy can move without a central bank decision. It never creates a policy event.
- *Pre-ECB* covers dates before the deposit series starts. *Initial* denotes the opening level before any change. A shift in the deposit corridor can alter the label even when the refinancing rate is unchanged. Earlier Fed target dates also predate systematic public announcements.

**US cycle.** [FRED USREC](https://fred.stlouisfed.org/data/USREC) applies the NBER chronology from the month after each peak through the trough month. All dates within a month have the same label. These are retrospective classifications. The committee often announced them later. The latest published month ends 2026-11-30. Later dates are *Unconfirmed*. An expansion label near the end of the series remains subject to redating.

## Data provenance

Direct NBER access returned HTTP 403 and the FRED CSV service returned HTTP 503. Publicly indexed copies of the two FRED tables above supplied the archived monthly observations. [The parser](code/backdrop_index.py) checks the complete date ranges and produces [phase changes only](code/backdrop_calendar.csv). [The refresh](code/backdrop.py) accepts a newer complete USREC series from FRED when available. Otherwise it retains the published cutoff. The direct Fed and ECB files have SHA-256 receipts in the working archive.

| Indexed FRED text | SHA-256 |
|---|---|
| ny_disc.txt | `d45a26b1ae6061ca65c66afdc3ca0db608c4975136c44c84ae10400d3aa9a74e` |
| usrec.txt | `4e21f655a4e64d8fc15d45a5500835ab5284d345d111457d482ac13e8a4822a4` |
| usrec_end.txt | `224d7b5e42e24c8d3798ee87140bfc497ae4faec636ef5192654083f08418f77` |
