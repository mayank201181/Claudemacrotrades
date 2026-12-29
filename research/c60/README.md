# C60 · 28 Dec 2026 replay

**Keep the screen in draft.** Gamma has the broadest coverage. Only 20 of 278
one-year dots have a valuation date of 28 Dec. A score of ±100 can mean that the
one previous observation was on the other side. Every replay point is hollow.

[Initial branch inventory](coverage.md) · [Derived points](preview/maps.json) ·
[Charts](preview) · [Independent differences](differences.csv) · [Close checks](close_checks.csv)

## After rebuilding New York closes

Each cell gives **plotted / thin or old / absent**, in tenor order. Thin is a
subset of plotted. Correlation covers 75 crosses. Other maps cover 103 pairs.
The replay uses the latest common **recoverable** IV date per dot. A more recent
mark may exist in the private archive. There is no substitution of the current
close for a missing historical one.

| Map | Terms | 1Y | 2Y |
|---|---|---|---|
| Gamma | 1W 2W 1M 2M 3M | 25/25/78 · 24/24/79 · 44/44/59 · 29/29/74 · 27/27/76 | 26/26/77 · 24/24/79 · 44/44/59 · 31/31/72 · 30/30/73 |
| Vega | 6M 1Y 2Y | 11/11/92 · 9/9/94 · 0/0/103 | 11/11/92 · 9/9/94 · 0/0/103 |
| FVA | 1M1M 2M1M 3M3M 6M6M | 15/15/88 · 7/7/96 · 11/11/92 · 6/6/97 | 16/16/87 · 7/7/96 · 11/11/92 · 7/7/96 |
| Correlation | 3M 6M 1Y | 0/0/75 · 0/0/75 · 0/0/75 | 0/0/75 · 0/0/75 · 0/0/75 |
| Implied vs realised | 3M 6M 1Y | 27/27/76 · 22/22/81 · 21/21/82 | 30/30/73 · 22/22/81 · 21/21/82 |

The only matched triangles were EURJPY 3M on 24 Dec, AUDJPY 1Y on 29 Sep and
EURCHF 1Y on 30 Jan 2026. Each lacks a second observation. The correlation
preview shows the exclusions.

## Measurement

- Vol's dated DTCC medians include the existing Asia NDO fallback. A pooled
  mark carries one **valuation date** and may include older prints. The panel
  flags the pool. No leg gets carried to a different valuation date.
- The same matched days feed both midranks. Start at the calendar anniversary
  and stop before the dot. One earlier date suffices. See [coverage](coverage.md)
  for the proposed hollow rule and [the implementation](../../vol/maps.py).
  Exactly 50 on either axis is Mixed.
- Gamma uses Vol's premium and range including the starting close. The next
  flat session shifts the anchor, includes today's realised ratio in the
  comparison and drops observations outside the new lookback. A bar that
  closes at the high or low spends one more session as the anchor. Dates
  assume the desk FX calendar and no future gaps or repeated extremes.
- FVA uses sessions / 252. For 2M1M the comparison uses 1M IV on the same
  date as the 2M and 3M endpoints. An invalid latest variance or triangle
  excludes that dot. Invalid prior observations leave the history.
- The two USD legs use identical dates before log differencing, both USD per
  foreign currency. Realised correlation is Pearson. The spread subtracts
  Vol's annualised close-to-close RMS in vol points. Noon bridges are excluded.

## Carry exposure

Carry tags flag JPY, BRL, MXN, ZAR, HUF, TRY or INR on either side. This is a
sensitivity list, independent of current rates. On 1Y replay dots, screening
all inputs for 100% forward treatment gives the following counts.

| Map | Tagged | Mix known on every leg | Any leg ≤50% forward among known | All legs 100% forward |
|---|---:|---:|---:|---:|
| Gamma | 48 | 28 | 22 | 4 |
| Vega | 8 | 0 | unknown | unknown |
| FVA | 11 | 1 | 1 | 0 |
| Correlation | 0 | — | — | — |
| Implied vs realised | 25 | 10 | 8 | 2 |

No pair-tenor has two recoverable IV dates with confirmed all-forward
samples. The screen measures exposure to the basis choice. The actual
rank shift remains unknown. In the job, replay each original receipt using
DTCC's existing filter and median. Where the same latest date and earlier
history have three or more forward prints per leg, use that forward-only
sample. The panel also shows the original mixed score and both ranks when
available. Compare those before interpreting a carry extreme.

## Verification and reproduction

The 2,245 distinct IVs come from Vol's chart IV dates, current marks and
historical window entries. No provisional quote or monthly median range enters
a point. Counts refer only to matched publication receipts. The 55-pair hourly
replay rolls Dukascopy bid bars and Yahoo fallback through Hybrid's NY17
routine and CNH checks. The Yahoo window is limited to 730 days. No Fed
noon or synthetic closes were added. Source revisions and gaps can change
which days went into a window.

At the latest published endpoints, 42 of 55 pairs matched all 14 outcomes.
320 of 385 realised vols and 359 of 373 comparable ranges matched to eight
decimals. Largest absolute differences were 0.299 vol point and 0.604
percentage point of range. Twelve ranges could not be checked.
The independent standard-library calculation on the **same replay inputs**
matched all 567 dots, including 304 flat scenarios. Largest score difference
was 8.89 × 10⁻⁹. CSV differences are replay minus comparator.

From the repo root, use a separate scratch directory and an export of
`vol-data` at `094a3474f7e46d6c8091b6ddf0731b20dfcf54f8`. A fresh hourly
download may differ. Keep its files out of Git.

```sh
python research/c60/coverage.py ../vol-tree
python -m research.c60.public_closes ../vol-tree ../ny-replay
python -m research.c60.replay ../vol-tree ../ny-replay ../map-preview
python research/c60/check.py ../vol-tree ../ny-replay ../map-preview/maps.json ../differences.csv
python -m research.c60.extremes ../vol-tree ../map-preview/maps.json
python -m pytest -q --import-mode=importlib tests/test_c60_maps.py
node tests/c60_maps_browser.cjs ../map-preview ../screens
```

The publication runs after Vol's core audit. It validates the candidate
outside the publication directory, omits it on failure and never reuses
yesterday's file. On the first authorised run, check the actual private
coverage, print groups, matched ranks and extremes, run time, file budget,
generation ID, data-branch response and the authenticated page.
