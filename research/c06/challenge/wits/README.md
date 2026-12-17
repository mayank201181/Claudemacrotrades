# Annual trade rankings and trade display

**The annual rankings matched. Display units and age warnings needed correction.** The [107 checks](checks.csv) cover 22 economies, both directions and all 19 published commodity rows.

## What the print reader verifies

- The 2023 edition and latest available text for each economy have identical ranked names and figures. The 88 lists include 220 partner names, whole USD million amounts and shares to two decimals, plus 220 HS6 product descriptions and amounts in thousands of USD. All 440 entries agree in order. The 19 commodity names and amounts occur in the corresponding export list, including eight outside first place. The printed narrative does not establish the ISO or HS6 code or the desk’s definition of a commodity.
- Australia’s 2024 and 2025 title pages returned no totals or rankings. A newer year in the heading is insufficient. The Australian 2023 partner list includes “Unspecified”. Another source with different coverage, classifications or treatment of trade blocs is not a like-for-like update.
- The [edition log](sources.csv) covers the 44 narrative pages and two negative controls. The underlying HTML table endpoint remains marked `source_blocked`. The latest text edition can itself lag the publisher’s source data. No later national figures were substituted.

## Display checks

[Both views](render.json) use the frozen published file in a local JavaScript VM. The test checks 151 live non-India compositions. All seven India compositions match the earlier renderer byte for byte. The 151 rows include 86 partner shares and 65 amounts in USD bn.

- **G4-29.** 23 of the amounts also printed a source unit in thousands or millions. All 23 conflicts disappear. The draft labels the denominator of each share. All 18 eligible commodity amounts get an export rank using the same period, HS6 code and amount. Other years, a different country, a duplicate, malformed JSON and changed amounts fail the comparison.
- **G4-30.** The original age test was bypassed in the text return path. The draft shows elapsed days at the snapshot for 102 annual and 40 monthly breakdowns above their respective 500-day and 75-day limits. None of the nine remaining non-India rows receives this label. A new release is not implied. A retained response may be recent and an apparently successful response may carry an older period.
- **G4-31.** The 29 China preliminary customs entries have both legs. The synthetic control drops one leg at a time. The revised view preserves an available import and a genuine zero and shows a dash for a missing leg. The first five entries can include both a region and individual members. They do not form an additive ranking.

## Replay

Use [fetch.mjs](fetch.mjs) with the Exa public text reader. For each URL in `sources.csv`, pass the three-letter country code and the year segment from the URL, including `LTST`. Save the returned entries under `$C06_CACHE/wits-text` outside Git. Compare hashes before running these checks from the research checkout.

```sh
python research/c06/challenge/wits/check.py
node research/c06/challenge/wits/render.mjs ../g4 3939674 | cmp - research/c06/challenge/wits/render.json
```

The additional fixture and observed-data tests are in [the Countries draft](https://github.com/mayank201181/Claudemacrotrades/blob/3939674/research/c06/test_country_audit.py).
