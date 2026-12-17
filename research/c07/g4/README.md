# Countries evidence checks

Run from the repository root with the normal Countries dependencies, pytest and jsdom.
The review used public `countries-data` commit `80d9f8f7e589d6fbc9c4e85a56e189579ee82b69`.
No check uses random sampling. The project seed is 20261217.

```sh
python -m pytest -q research/c07/g4
node --test research/c07/g4/views.test.cjs
python research/c07/g4/spot.py "$PUBLIC_COUNTRIES" --live
```

`PUBLIC_COUNTRIES` contains `snapshot.json` and `countries.json`. Omit `--live` for the offline checks.
The live checks re-read three BoE annex sheets, a Treasury yield difference and three statement pairs.
An optional public hist/ directory enables the legacy-field replay and publication audit. No check needs market histories. All India records remain outside these calculations.

## Source receipts

`python research/c07/g4/receipts.py` lists the exact public document URLs and corresponding local file names for G4-22 and G4-23.
Use Exa web_fetch_exa publisher text including the `URL: https://…` line, publication metadata and body in UTF-8.
Keep the entire document outside Git, following the returned offset for long documents.
The supplementary Mexican Senate calendar uses its published HTTP URL and supports the usual hour only.
`receipts.py --transport` checks direct HTTPS for the current releases without storing bodies.
For G4-24, `fiscal_prints.py` specifies the two IMF text ranges and requires the exact C06 hashes.
For `PHnews`, `KRnews` and `TWnews` use the public article's Exa search record with URL, ISO publication timestamp and text.
These are timestamps of independent reports of the decision. They do not determine release eligibility or fill the official time.
Three other articles supply timing context. Reuters via Business Recorder describes the BSP statement schedule.
EToDay reports the usual approximate time for the Korean result, and CM Media reports the Taipei briefing time.
The publisher keeps all three separate from the later news timestamps and requires the completed local day.
Japan's statement gives its own release time in the final section.

For `jpPoll`, `ukPreview` and `zaPoll` retain the matching search receipt's full ISO `Published` timestamp
on the article text after checking that both the URL and the publication day match. The script converts that
timestamp to the release's local time. For `nzPreview` and `caPreview` use only the publication date in the document.
The cutoff is when the comparison was public. The survey fieldwork may predate it.

```sh
python research/c07/g4/policy.py "$RECEIPTS" | diff - countries/policy_decisions.csv
python research/c07/g4/releases.py "$RECEIPTS" | diff - countries/release_notices.csv
python research/c07/g4/fiscal_prints.py "$RECEIPTS" | diff - countries/fm_oct_minus_apr_2026.csv
```

- **Decisions.** The Fed, BoE and RBA advance only after matching the release with the implementation note or published rate history. Other statements are reviewed dated pairs. Re-check those sources before advancing the files, especially links to rolling policy tables. The decision amount is in bp against the previous decision. Indonesia and New Zealand explicitly quote their moves. The Indonesian disclosure links the seven-day reverse repo settlement only after its result was posted. The RBNZ implementation notice is checked against the OCR column on both sides of the change. The B2 publication has no hour, so this supplementary proof requires the completed local release day. No timing is inferred from a meeting's end. The UI marks subsequent unverified meetings.
- **Notices.** The seven dated publications cover the seven linked C06 examples. Permit values, GB monthly volume and NZD seasonally adjusted balances remain distinct from the source rows. The Indonesia poll cutoff is the published pre-release article time. The INEGI final has no restated prior. Subsequent successful calendar-linked macro feeds preserve the first value observed and its timestamp for the current and immediately preceding periods, subject to a matching definition and cadence. Observing a feed does not certify a publication stage. Section 2g in the input bundle passes the bounded desk-pack lines through.
- **Forecasts.** GGMA reports the Japanese nominal earnings consensus. ANZ's own NZD estimate comes from the seasonally adjusted quarterly column. FXNX gives a monthly GB volume forecast. The FX.co calendar compares Canadian permit growth with the published monthly percentage. The Reuters poll via IUX24 compares the South African current account with the SARB's GDP share at footnote precision. The poll's GDP vintage is unknown. Neither percentage is used to infer a currency level. No Mexican PPI forecast had a verifiable pre-release timestamp and matching definition.
- **Comparisons.** The IMF checks are separate from retained rows. The edition convention is month-end for October. Medians exclude the economy being compared and require three other observations from the same table and issue. The April Australian financing cell is ambiguous. OECD [long](https://www.oecd.org/en/data/indicators/long-term-interest-rates.html) and [short](https://www.oecd.org/en/data/indicators/short-term-interest-rates.html) monthly benchmarks generally average daily rates. Daily comparisons use a week with up to three preceding calendar days of tolerance. A single-date ASX publication instead uses the immediately preceding accepted close on the same meeting, up to one week old.
- **Survey.** The BoE sitemap, dated release and workbook are checked separately. A successful file transfer cannot clear a concept warning. The expected release date comes from the validated edition.

The CNY Ministry and ADB benchmark curves also have only one date. An accepted prior must match the
same source, module, market, tenor and unit within seven days. A same-day revision keeps the original
baseline. OECD monthly interbank changes require comparable unit multipliers and definitions across
both dates, without conflicting duplicates or a break at the new month.
