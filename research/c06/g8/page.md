## G8 · Alt data and Asia flows

**Verdict.** The latest flows reconcile to the public inputs. Japan’s historical coverage and the Alt percentile populations need correction. The Asia carry also published 32,634 vendor FX observations. The draft retains only dated, derived FX results. Existing public history is unchanged.

### Verified problems

- **Japan.** MOF published 1,144 consecutive Saturday periods through 5 Dec. The importer skipped 17 with an explicit second year, including 3 Jan 2026. Restoring them changes all four YTD and prior-YTD pairs and eight current ranks. Latest purchases and signs match.
- **Comparisons.** Each EIA series included 3 four-week and 12 thirteen-week comparisons touching the excluded pandemic period. Gasoline’s 13-week percentile moves from 49.7 to 50.6. Removing six overlapping dates per trailing Indeed index changes five of ten ranks. All 42 daily overlays included a 2022 curve despite the legend. Zero activity, missing sessions and year-end collisions have regression tests.
- **Flow display.** Seven daily comparisons through 16 Dec used FX through 15 Dec. All 154 sampled NY closes match. The dual-axis chart placed 770 of 3,071 rolling points across its only zero guide, including the latest foreign KOSPI reading. The draft aligns the guides, dates FX, labels the Philippine backlog in weeks and checks the first eligible YTD session.

### Independent checks and limits

- The pinned 57 Alt panels, 14 alerts and 14 flow panels pass their stated build-time freshness rules. EIA historical workbooks and 10 Indeed indexes reconcile to publisher files. The separate EIA release table was **source_blocked** on its scheduled update day. Taiwan’s two foreign legs reconcile. Hong Kong’s two channels and Vietnam’s net signs reconcile internally.
- **Timing.** An earlier publication need not forecast the next release. Across 109 matched weeks, TSA versus jet fuel four weeks later ranges from −0.115 to +0.070 by sampling phase. US postings versus claims has similar associations in either direction. These are latest-vintage comparisons. Net purchases measure transactions. Settlement timing and hedge shares are unobserved.
- **Open.** A synthetic malformed NSDL subtotal becomes zero. No live incidence established. India-specific code is unchanged. Twelve Alt rows lack the documented market tags. See `g8/coverage.csv` for every definition and lead limitation and `g8/methods.md` for source blocks and alternatives.

### Ranked additions

1. **High / M.** Compare matched alternative passages and vessel classes alongside tonnage, with revision flags.
2. **High / M.** Normalize purchases by turnover on identical venue coverage and distinguish pre/post-Nextrade samples.
3. **High / L.** Compare first-seen release vintages with independent later targets. **Medium / M.** Flag reused dates in holiday windows while preserving the stated calendar.

Run `g8/alt.py`, `flows.py`, `scope.py`, `timing.py CHECKOUT` and `replay.py CHECKOUT`. Before and after outputs separate publisher checks from failure fixtures. The original 57 targeted Python tests passed. The [later release](../g8/compatibility.json) adds ten rows under #611. The reconciled draft passed 70 Python tests, the economy-filter check and both 57- and 67-series renders. It preserves China’s holiday anchor and the study table. New monthly changes retain US$ millions. Blank Hong Kong arrival days no longer contribute zeros. Ordinary missing Treasury weekdays withhold affected weeks. Partial control-point coverage and exceptional closures remain unverified.
