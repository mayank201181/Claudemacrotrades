# Policy inputs for FX carry

The carry input uses the last publicly announced target at the 17:00 New York FX cut. Each local decision date has a separate implementation date and a UTC availability bound. Dates with no intraday time enter at the New York close on that calendar date. This can delay some New Zealand observations. A precise UTC time can put a New Zealand release before the previous New York close. Fractional seconds round up.

## Rate sources

| Currency | Instrument and source |
| --- | --- |
| USD | Federal funds point target, then the target range upper bound from the [Federal Reserve](https://www.federalreserve.gov/monetarypolicy/openmarket.htm). Identical decision clocks to the Fed regime file. |
| EUR | [ECB deposit facility rate](https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?format=csvdata) throughout. This avoids changing the instrument when the BIS euro area series switches from refinancing to deposit rates. |
| AUD | [Reserve Bank of Australia cash target](https://www.rba.gov.au/statistics/cash-rate/), with the linked earlier statements. This avoids small daily fluctuations in the historical BIS series. |
| CAD | Bank of Canada overnight target, BIS D.CA. A [dated release](https://www.bankofcanada.ca/core-functions/monetary-policy/key-interest-rate/) supplies the last change beyond the BIS extract. |
| CHF | Swiss National Bank target range midpoint, then policy rate, BIS D.CH. |
| GBP | Bank of England repo rate, then official Bank Rate, BIS D.GB. |
| JPY | Bank of Japan short-term target, including the BIS midpoint when a range applies, BIS D.JP. The documented periods without a quantitative target have no usable rate. |
| KRW | Bank of Korea overnight call target, then Base Rate, BIS D.KR. |
| NOK | Norges Bank deposit rate, BIS D.NO. |
| NZD | Official cash rate from BIS D.NZ. The last calendar change after the BIS snapshot cancels the previous value. The replacement was unavailable from the eligible feeds. |
| SEK | Sveriges Riksbank repo or policy rate, BIS D.SE. |

The [BIS daily archive](https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip) identifies the national central banks. Its [documentation](https://www.bis.org/pages/statistics/cbpol-doc.pdf) gives instrument changes and gaps. Daily effective values in the weekly BIS publication are historical checks on announced targets. The clock for each change comes from contemporaneous releases, histories or event calendars. Those records are reconstructed from public archives and can contain retrospective corrections. Any unresolved change must wait for its effective date and receive the flag `effective_only`.

CNH has no separately verified offshore policy target. Substituting the onshore loan prime rate would change the input. Singapore conducts monetary policy through its exchange rate. No SGD overnight target was identified. Both carry inputs remain unavailable. RBNZ and Investing.com were marked `source_blocked` and excluded. The direct Bank of England history page returned 403 and was excluded.

## Date evidence

- The [decision ledger](policy_calendar.csv) and [document index](policy_calendar_sources.csv) record official releases, meeting calendars and exceptional dates. They include the Norges Bank announcement table, Riksbank annual press indexes, Bank of Korea meeting and emergency notices, and SNB chronicle. A contemporaneous SNB release takes precedence over a retrospective discrepancy. A pair of ECB announcements for the same day remains in effective order, with the last announced deposit target governing the New York close.
- The other dates use the RBA statement metadata, Bank of Japan statement links in the [BIS metadata](https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.?lastNObservations=1&format=csv), or an independently compiled calendar matched to the official rate. A candidate calendar date must uniquely match the implementation window. The archive records the source and evidence type per event. Earlier European calendar entries without a deposit level must have an independent meeting date. An unconfirmed recent change resets the old target. A missing rate event must survive an as-of join.
- Calendar credit goes to [InterestRateDecision.com](https://interestratedecision.com/), [Central bank interest rates since 2008](https://interestratedecision.com/central-bank-data/), and Henry Weiland and Megan Yeo, [Who's the Leader? Evaluating International Monetary Policy Spillovers](https://github.com/henryrweiland/Central-Bank-Meeting-Dates), Stanford Undergraduate Economic Review 13(1), 2–12. The former can omit meetings. Both help date public announcements. Rate levels come from the official series and releases above.

## Reproduction

Run from the repository root after producing `macro/fed.csv`. The two roots are siblings. Use a fresh scratch directory for live downloads. A new release or correction can change the live files.

```sh
python research/c01/policy.py --root /workspace/work/c01/policy --mode fetch
python research/c01/policy.py --root /workspace/work/c01/policy --mode replay
python research/c01/policy_check.py --root /workspace/work/c01/policy
```

`policy.py` reads the checked-in decision ledger and writes local `rates.csv`, `coverage.csv` and `sources.csv`. The audit compares effective observations and Fed decisions with reconstructed histories, verifies missing periods and checks the clocks. The optional `policy_probe.py`, `policy_inspect.py` and `policy_compare.py` contain the source discovery and comparison diagnostics.

To re-extract the ledger, `python research/c01/policy_calendar.py --list` prints the public Exa source groups and offsets. Each `official/<document>.json` has the unchanged indexed Markdown response in `text`, plus its `offset` when nonzero. Request URLs in the listed order for each document, with 13,000 characters per URL in multi-page groups and 39,000 otherwise. Digests cover the UTF-8 response text per group. Use `policy_calendar.py --root PATH --out PATH/derived.csv` to regenerate. Original snapshots remain outside Git. With the snapshots present, `policy_check.py --root PATH --rebuild` verifies byte identity of both ledger files, the rates and the coverage table from a clean scratch directory.
