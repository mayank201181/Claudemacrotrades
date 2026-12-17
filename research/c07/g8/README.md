# G8 · Alt data and Asia flows

The existing jobs write the new fields to `alt.json` and `asiaflows.json`. Section A reads the Alt summary and a
bounded local turnover line. Bundle 2g already embeds this section. No workflow changes.

- **G8-15.** Compare 28 complete UTC days with the preceding 28, ending on the slowest contributing PortWatch
  feed. Keep Suez, Bab el-Mandeb and the Cape separate. World export tonnes cover all routes. Reconcile the five
  classes exactly for counts and within 0.1% for separately rounded regional tonnes. Withhold changes on a
  missing day, duplicate or failed reconciliation. Daily digests of the four inputs identify revisions, losses
  and gains on overlapping dates across builds. If the cutoff falls, withhold the comparison and keep
  fingerprints to check revisions when those days return. Retain the last six change events. The unexplained India
  coverage break remains open (STATUS item 92). No route attribution.
- **G8-16.** Sum foreign net and one side of cash turnover independently over each complete local window, then
  divide. Naver gross purchases cover all 12 investor groups on each board. The sales cross-check allows at most
  KRW 1m per group and 1 bp in aggregate for rounding. Split KRX alone and KRX plus Nextrade. TWSE BFI82U and
  FMTQIK must document identical scope. Recheck legacy BFI82U notes within the existing request cap and limit
  TWSE to a trailing year. Percentiles require two valid windows, include the latest and half-weight ties. Keep
  only verified TWSE dates and hashes binding them to their amounts in carry. Foreign buys and sells must each
  fit inside reported market turnover. Missing dates on either venue or the official exchange calendar withhold
  windows. The two TWSE typhoon closures outside XTAI are documented in the issuer's
  [July](https://www.twse.com.tw/staticFiles/news/news/tsecnews/8a8216d69ef76943019f46cbd3fd0112.pdf) and
  [October](https://www.twse.com.tw/staticFiles/news/news/tsecnews/8a8216d6a0fa351b01a16385573a0204.pdf)
  notices. Comparisons expire at the next scheduled print or 12 hours after the build, whichever comes first.
  PSE compares foreign net in PHP thousands with one side of total market turnover in PHP divided by 1,000.
  Regular trades, blocks and odd lots are included. Refresh up to 14 completed weekly reports in the existing
  PDF batch, starting each window on a trading day. Require the same dated foreign and market rows plus a
  match to printed foreign activity within 0.005 percentage points. When the PDF exposes all legs, require
  reconciled foreign net and gross and reconciled market components. Withhold any failed day or unsupported
  layout. Friday posting time governs freshness. Other rows lack a verified same-scope denominator. Foreign-only gross
  activity, weekly investor reports and Stock Connect legs cannot substitute for exchange cash turnover. No FX
  settlement assumption.
- **G8-17.** Batch stamps record the first successful desk capture in UTC. Official release times can differ.
  Exclude the initial baseline. Freeze the source at the last successful target check before its first
  appearance. A dated withdrawal disqualifies the observation until a new capture. Expired archive dates keep
  their last known value for existing matches only. Require the latest complete period implied by the source
  date. Calculate TSA Fridays directly from daily readings independently of the shorter chart.
  Report ties and opposite timing separately. The two-sided control compares first captures on the
  same source dates with targets one month or four weeks earlier and later. Correlations require 12 pairs and
  variation. Retain changes at stored precision for 60 monthly or 156 weekly observations. Use BLS private
  aggregate payrolls against the last Friday's four-week withholding YoY because WEI shares inputs. No forecast
  claim.
- **G8-18.** Use completed New York days for TSA and UTC days for PortWatch. Ambiguous dates are gaps.
  Preserve per-day shifts and the 91-day weekday headline. Count distinct mapped dates. Shift the
  comparison block once using the holiday covering the most days, latest in a tie. Withhold the alternative when
  an anchor is missing. The regional lunar dates match Singapore. The holidays 0.111 fixture verifies Korean
  Seollal differs in 2027 and 2028. No local substitution.

The Alt job replaces its data branch. It reads the public branch head via Git with a GitHub ref and
revision-pinned raw fallback. The pre-upgrade edition bootstraps an empty ledger. Later editions require a
matching comparison checksum. A failed individual source withholds that comparison and preserves past captures.
Two failed branch transports or invalid carry stop the job before publication to protect the only archive.

## Checks

From the repo root, run `python -m pytest -q research/c07/g8 scripts/bundle/test_alt_comparisons.py`,
`node research/c07/g8/cash_clock.cjs` and `node research/c07/g8/alt_clock.cjs` for offline fixtures. Seed 20261217.
For public replay set `C07_CACHE` to a directory containing these published files. The
17 Dec 2026 checks used the following revisions.

| Subdirectory and file | Public data revision |
| --- | --- |
| alt/alt.json | a853c99c837c8964103d3ba55a19873ca0384649 |
| asiaflows/asiaflows.json and asiaflows/asiaflows_state.json | c7cbb9830f974bd7092d06ebffc6fd70db978f3d |
| countries/snapshot.json | 80d9f8f7e589d6fbc9c4e85a56e189579ee82b69 |

Use a scratch directory outside the checkout. Never commit the inputs.

```sh
captures=$(mktemp -d)
python -m research.c07.g8.spot "$captures" --urls
python -m research.c07.g8.spot "$captures" --fetch --render
python -m research.c07.g8.pse_spot "$captures" --urls
python -m research.c07.g8.pse_spot "$captures" --fetch --render "$captures/asiaflows.json"
node research/c07/g8/phone.cjs "$captures"
```

`--fetch` fills missing filenames, and omitting it replays existing captures. URLs are publisher endpoints. If
direct downloads are unavailable, the same public documents can be read with a web fetcher. Save JSON bodies
under the printed names. The script also accepts markdown tables from
[TSA](https://www.tsa.gov/travel/passenger-volumes) and its prior-year page as `tsa_YEAR.md`, and from FRED
[ENPLANED](https://fred.stlouisfed.org/data/ENPLANED), [JTSJOL](https://fred.stlouisfed.org/data/JTSJOL) and
[CES0500000017](https://fred.stlouisfed.org/data/CES0500000017) as `SERIES.md`. These alternatives were used in
the cloud replay. Changing upstream vintages or rolling pages can invalidate a pinned comparison. The script
asserts equality and reports any mismatch.

For PSE, the 14 weekly reports from [week 37](https://documents.pse.com.ph/wp-content/uploads/sites/15/2026/09/page01_PSEWeeklyReport2026_wk37.pdf)
through [week 50](https://documents.pse.com.ph/wp-content/uploads/sites/15/2026/12/page01_PSEWeeklyReport2026_wk50.pdf)
gave 67 matched sessions. The executor could read the publisher tables through a web fetcher. It could not
download the original PDF bytes. Save each full page-one markdown table and URL as `pse_WEEK.md` and omit
`--fetch` to repeat that path. The replay checks both full tables and their projection to the fields in the
existing compact pypdf fixture in `tests/test_asiaflows.py`. It reconciles that original compact row as well.
Synthetic page-one PDFs exercise both layouts under the workflow's pypdf 6.17.0. In production an unmatched
report yields no turnover ratio. The legacy USD conversion remains separate.

The replay checked all 24 PortWatch changes through 11 Dec, KRX through 28 Feb 2025 and both venues and TWSE
through 16 Dec 2026. The TSA window ending 28 Sep 2026 mapped 28 days to 27 dates. For October 2026 it compared
archived Indeed revisions with two public Countries checks of JOLTS and the FRED table. These clocks are archive
observations. The phone test exercises this pair in memory only. Production starts prospectively.
