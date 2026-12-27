# Files, symbols and old branches

Evidence from `42c10620dbe162e5213399573bf5bfed21ea9dc8` on 27 December 2026. This is an inventory for review only.

- The root `node_modules/` arrived in one commit, `9b93d23` (#721, 18 Dec). It accounts for 1,534 of 3,697 tracked paths and 20,156,863 bytes. There is no root package manifest. This looks like an accidental install, but it changes how tests resolve modules. On a bare checkout Node resolves jsdom 31.3.0 here. The lock under `tests/` instead specifies 26.1.0. Investigate that difference before any cleanup.
- `site/style.css.append` looks redundant. Keep it. The layout harness in `tests/technicals/technicals_layout.py:198` reads it and appends it to a stylesheet missing its suffix.

## Which repetitions matter?

- Both copies of `calendar_markets.py` are imported by relative path. Keep the runtime mapping (`attention/calendar_events.py:11`, `attention/catalysts.py:12`) and the research snapshot (`research/c14/calendar_build.py:14`, `research/c14/peers.py:9`). Replaying a study should not silently pick up a live remapping.
- Review the 38 shared lines in the Pacific and ANZ readers together when spreadsheet formats change. A type change in the date column could otherwise diverge across the two readers.
- Compare the cut-off and missing-stamp behaviour in the desk pack and bundle before sharing their four-hour freshness checks. Both also have external consumers. Keep the original and reference asset catalogues separate to preserve the historical comparison.
- The 16 matching lines in the study and archive writers are column names. Maintaining that contract is more useful than treating it as dead logic.

## Copies and similar files

115 paths share 36 identical Git blobs. Includes empty files and licences. Identical content alone does not make two paths interchangeable.

- `altdata/__init__.py`, `altdata/sources/__init__.py`, `asiaflows/__init__.py`, `cftc_live/__init__.py`, `drivers_live/__init__.py`, `hybrid/__init__.py`, `hybrid/a42/__init__.py`, `hybrid/reference_a37/__init__.py`, `miltonberg/__init__.py`, `nextdays/__init__.py`
- `attention/calendar_markets.py`, `research/c14/calendar_markets.py`
- `node_modules/@exodus/bytes/fallback/utf8.auto.js`, `node_modules/@exodus/bytes/fallback/utf8.auto.native.js`
- `node_modules/bcp-47-match/license`, `node_modules/bcp-47/license`
- `node_modules/data-urls/LICENSE.txt`, `node_modules/html-encoding-sniffer/LICENSE.txt`, `node_modules/whatwg-mimetype/LICENSE.txt`
- `node_modules/is-alphabetical/license`, `node_modules/is-alphanumerical/license`, `node_modules/is-decimal/license`
- `node_modules/is-potential-custom-element-name/LICENSE-MIT.txt`, `node_modules/punycode/LICENSE-MIT.txt`
- `node_modules/jsdom/lib/generated/idl/Function.js`, `node_modules/whatwg-url/lib/Function.js`
- `node_modules/jsdom/lib/generated/idl/webidl2js-api.js`, `node_modules/whatwg-url/lib/webidl2js-api.js`
- `node_modules/jsdom/lib/generated/idl/webidl2js-internals.js`, `node_modules/whatwg-url/lib/webidl2js-internals.js`
- `node_modules/lru-cache/dist/commonjs/browser/diagnostics-channel-browser.d.ts.map`, `node_modules/lru-cache/dist/esm/browser/diagnostics-channel-browser.d.ts.map`
- `node_modules/lru-cache/dist/commonjs/browser/diagnostics-channel.d.ts`, `node_modules/lru-cache/dist/esm/browser/diagnostics-channel.d.ts`
- `node_modules/lru-cache/dist/commonjs/browser/index.d.ts`, `node_modules/lru-cache/dist/commonjs/index.d.ts`, `node_modules/lru-cache/dist/commonjs/node/index.d.ts`, `node_modules/lru-cache/dist/commonjs/react-native/index.d.ts`, `node_modules/lru-cache/dist/esm/browser/index.d.ts`, `node_modules/lru-cache/dist/esm/index.d.ts`, `node_modules/lru-cache/dist/esm/node/index.d.ts`, `node_modules/lru-cache/dist/esm/react-native/index.d.ts`
- `node_modules/lru-cache/dist/commonjs/browser/index.d.ts.map`, `node_modules/lru-cache/dist/commonjs/node/index.d.ts.map`, `node_modules/lru-cache/dist/commonjs/react-native/index.d.ts.map`, `node_modules/lru-cache/dist/esm/browser/index.d.ts.map`, `node_modules/lru-cache/dist/esm/node/index.d.ts.map`, `node_modules/lru-cache/dist/esm/react-native/index.d.ts.map`
- `node_modules/lru-cache/dist/commonjs/browser/index.js`, `node_modules/lru-cache/dist/commonjs/index.js`, `node_modules/lru-cache/dist/commonjs/node/index.js`, `node_modules/lru-cache/dist/commonjs/react-native/index.js`
- `node_modules/lru-cache/dist/commonjs/browser/index.js.map`, `node_modules/lru-cache/dist/commonjs/node/index.js.map`, `node_modules/lru-cache/dist/commonjs/react-native/index.js.map`
- `node_modules/lru-cache/dist/commonjs/browser/index.min.js`, `node_modules/lru-cache/dist/commonjs/index.min.js`, `node_modules/lru-cache/dist/commonjs/react-native/index.min.js`
- `node_modules/lru-cache/dist/commonjs/browser/perf.d.ts`, `node_modules/lru-cache/dist/commonjs/node/perf.d.ts`, `node_modules/lru-cache/dist/commonjs/perf.d.ts`, `node_modules/lru-cache/dist/commonjs/react-native/perf.d.ts`, `node_modules/lru-cache/dist/esm/browser/perf.d.ts`, `node_modules/lru-cache/dist/esm/node/perf.d.ts`, `node_modules/lru-cache/dist/esm/perf.d.ts`, `node_modules/lru-cache/dist/esm/react-native/perf.d.ts`
- `node_modules/lru-cache/dist/commonjs/browser/perf.d.ts.map`, `node_modules/lru-cache/dist/commonjs/node/perf.d.ts.map`, `node_modules/lru-cache/dist/commonjs/react-native/perf.d.ts.map`, `node_modules/lru-cache/dist/esm/browser/perf.d.ts.map`, `node_modules/lru-cache/dist/esm/node/perf.d.ts.map`, `node_modules/lru-cache/dist/esm/react-native/perf.d.ts.map`
- `node_modules/lru-cache/dist/commonjs/browser/perf.js`, `node_modules/lru-cache/dist/commonjs/node/perf.js`, `node_modules/lru-cache/dist/commonjs/perf.js`, `node_modules/lru-cache/dist/commonjs/react-native/perf.js`
- `node_modules/lru-cache/dist/commonjs/browser/perf.js.map`, `node_modules/lru-cache/dist/commonjs/node/perf.js.map`, `node_modules/lru-cache/dist/commonjs/react-native/perf.js.map`
- `node_modules/lru-cache/dist/commonjs/index.d.ts.map`, `node_modules/lru-cache/dist/esm/index.d.ts.map`
- `node_modules/lru-cache/dist/commonjs/node/diagnostics-channel-node.d.ts.map`, `node_modules/lru-cache/dist/esm/node/diagnostics-channel-node.d.ts.map`
- `node_modules/lru-cache/dist/commonjs/node/diagnostics-channel.d.ts`, `node_modules/lru-cache/dist/esm/node/diagnostics-channel.d.ts`
- `node_modules/lru-cache/dist/commonjs/perf.d.ts.map`, `node_modules/lru-cache/dist/esm/perf.d.ts.map`
- `node_modules/lru-cache/dist/commonjs/react-native/diagnostics-channel-react-native.d.ts.map`, `node_modules/lru-cache/dist/esm/react-native/diagnostics-channel-react-native.d.ts.map`
- `node_modules/lru-cache/dist/commonjs/react-native/diagnostics-channel.d.ts`, `node_modules/lru-cache/dist/esm/react-native/diagnostics-channel.d.ts`
- `node_modules/lru-cache/dist/esm/browser/index.js`, `node_modules/lru-cache/dist/esm/index.js`, `node_modules/lru-cache/dist/esm/node/index.js`, `node_modules/lru-cache/dist/esm/react-native/index.js`
- `node_modules/lru-cache/dist/esm/browser/index.js.map`, `node_modules/lru-cache/dist/esm/node/index.js.map`, `node_modules/lru-cache/dist/esm/react-native/index.js.map`
- `node_modules/lru-cache/dist/esm/browser/index.min.js`, `node_modules/lru-cache/dist/esm/react-native/index.min.js`
- `node_modules/lru-cache/dist/esm/browser/perf.js`, `node_modules/lru-cache/dist/esm/node/perf.js`, `node_modules/lru-cache/dist/esm/perf.js`, `node_modules/lru-cache/dist/esm/react-native/perf.js`
- `node_modules/lru-cache/dist/esm/browser/perf.js.map`, `node_modules/lru-cache/dist/esm/node/perf.js.map`, `node_modules/lru-cache/dist/esm/react-native/perf.js.map`
- `node_modules/parse5-parser-stream/LICENSE`, `node_modules/parse5/LICENSE`
- `node_modules/tldts-core/LICENSE`, `node_modules/tldts/LICENSE`
- `node_modules/tldts-core/dist/cjs/src/lookup/interface.js.map`, `node_modules/tldts-core/dist/es6/src/lookup/interface.js.map`
- `node_modules/tough-cookie/dist/index.d.cts`, `node_modules/tough-cookie/dist/index.d.ts`

### Similar files (49 pairs)

Distinct blobs sharing at least 85% of the union of their distinct trimmed nonblank lines, minimum five such lines. Order and repeated lines do not affect this screen. Compressed JSON was expanded. Binaries are exact-match only.

- 100.0% `node_modules/tldts-core/src/lookup/interface.ts` and `node_modules/tldts-core/dist/types/src/lookup/interface.d.ts`
- 99.7% `node_modules/undici/lib/milo/simd.js` and `node_modules/undici/lib/milo/no-simd.js`
- 99.0% `node_modules/punycode/punycode.js` and `node_modules/punycode/punycode.es6.js`
- 98.9% `node_modules/decimal.js/decimal.mjs` and `node_modules/decimal.js/decimal.js`
- 96.9% `node_modules/lru-cache/dist/esm/react-native/index.js` and `node_modules/lru-cache/dist/commonjs/react-native/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/react-native/index.js` and `node_modules/lru-cache/dist/commonjs/node/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/react-native/index.js` and `node_modules/lru-cache/dist/commonjs/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/react-native/index.js` and `node_modules/lru-cache/dist/commonjs/browser/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/node/index.js` and `node_modules/lru-cache/dist/commonjs/react-native/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/node/index.js` and `node_modules/lru-cache/dist/commonjs/node/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/node/index.js` and `node_modules/lru-cache/dist/commonjs/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/node/index.js` and `node_modules/lru-cache/dist/commonjs/browser/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/index.js` and `node_modules/lru-cache/dist/commonjs/react-native/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/index.js` and `node_modules/lru-cache/dist/commonjs/node/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/index.js` and `node_modules/lru-cache/dist/commonjs/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/index.js` and `node_modules/lru-cache/dist/commonjs/browser/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/browser/index.js` and `node_modules/lru-cache/dist/commonjs/react-native/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/browser/index.js` and `node_modules/lru-cache/dist/commonjs/node/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/browser/index.js` and `node_modules/lru-cache/dist/commonjs/index.js`
- 96.9% `node_modules/lru-cache/dist/esm/browser/index.js` and `node_modules/lru-cache/dist/commonjs/browser/index.js`
- 96.3% `node_modules/tldts-core/dist/es6/src/extract-hostname.js` and `node_modules/tldts-core/dist/cjs/src/extract-hostname.js`
- 96.2% `node_modules/tough-cookie/dist/index.js` and `node_modules/tough-cookie/dist/index.cjs`
- 94.5% `hybrid/reference_a37/hps/asset_catalog.csv` and `hybrid/original_catalog.csv`
- 93.5% `research/c05/verification/ratios_live.json` and `research/c05/verification/ratios.json`
- 93.2% `node_modules/tldts-core/dist/es6/src/is-valid.js` and `node_modules/tldts-core/dist/cjs/src/is-valid.js`
- 91.7% `node_modules/tldts-core/dist/es6/src/is-special-use.js` and `node_modules/tldts-core/dist/cjs/src/is-special-use.js`
- 91.2% `node_modules/tldts-core/dist/es6/src/is-ip.js` and `node_modules/tldts-core/dist/cjs/src/is-ip.js`
- 89.5% `node_modules/is-decimal/license` and `node_modules/character-entities/license`
- 89.5% `node_modules/is-decimal/license` and `node_modules/bcp-47/license`
- 89.5% `node_modules/is-decimal/license` and `node_modules/bcp-47-match/license`
- 89.5% `node_modules/is-alphanumerical/license` and `node_modules/character-entities/license`
- 89.5% `node_modules/is-alphanumerical/license` and `node_modules/bcp-47/license`
- 89.5% `node_modules/is-alphanumerical/license` and `node_modules/bcp-47-match/license`
- 89.5% `node_modules/is-alphabetical/license` and `node_modules/character-entities/license`
- 89.5% `node_modules/is-alphabetical/license` and `node_modules/bcp-47/license`
- 89.5% `node_modules/is-alphabetical/license` and `node_modules/bcp-47-match/license`
- 89.5% `node_modules/character-entities/license` and `node_modules/bcp-47/license`
- 89.5% `node_modules/character-entities/license` and `node_modules/bcp-47-match/license`
- 88.9% `node_modules/undici/lib/web/fetch/LICENSE` and `node_modules/undici/LICENSE`
- 88.9% `node_modules/undici/lib/web/fetch/LICENSE` and `node_modules/@exodus/bytes/LICENSE`
- 88.9% `node_modules/undici/LICENSE` and `node_modules/@exodus/bytes/LICENSE`
- 88.6% `node_modules/tldts-core/dist/es6/src/lookup/fast-path.js` and `node_modules/tldts-core/dist/cjs/src/lookup/fast-path.js`
- 88.6% `site/vendor/lightweight-charts-5.3.0/LICENSE` and `node_modules/xml-name-validator/LICENSE.txt`
- 88.6% `node_modules/tldts-core/dist/es6/src/domain.js` and `node_modules/tldts-core/dist/cjs/src/domain.js`
- 88.0% `node_modules/tldts-core/dist/es6/src/lookup/extra-suffixes.js` and `node_modules/tldts-core/dist/cjs/src/lookup/extra-suffixes.js`
- 85.7% `node_modules/is-decimal/package.json` and `node_modules/is-alphabetical/package.json`
- 85.3% `node_modules/jsdom/lib/generated/idl/StyleSheetList.js` and `node_modules/jsdom/lib/generated/idl/DOMRectList.js`
- 85.2% `node_modules/jsdom/lib/generated/idl/PopStateEventInit.js` and `node_modules/jsdom/lib/generated/idl/CustomEventInit.js`
- 85.2% `node_modules/jsdom/lib/generated/idl/GetRootNodeOptions.js` and `node_modules/jsdom/lib/generated/idl/EventInit.js`

### Repeated code (27235 distinct file pairs)

Twelve or more consecutive matching source lines after trimming, ignoring blanks, very short lines and common comment prefixes. Excludes byte-identical file pairs. This flags copied logic as well as standard scaffolding. 27205 pairs touch vendor files and 17 more are SQL pairs. Longest matches for the remaining 13 follow (up to 40, one per pair). Read each pair before drawing conclusions. The script computes the full set.

- 74 lines at `site/style.css.append:33` and `site/style.css:510`
- 38 lines at `countries/mod/a36_pacific.py:33` and `countries/mod/a35_anz.py:36`
- 26 lines at `scripts/trendlabels/trendlabels.py:731` and `research/c05/freshness/factor_row.py:30`
- 18 lines at `scripts/deskpack/deskpack.py:1144` and `scripts/bundle/bundle.py:430`
- 17 lines at `scripts/trendlabels/test_trendlabels.py:90` and `research/c05/freshness/tl1_edge_patch.py:47`
- 17 lines at `scripts/tests_a16/test_feeders_a16.py:5` and `scripts/tests_a14/test_feeders_a14.py:7`
- 16 lines at `technicals/study.py:501` and `technicals/cell_archive.py:23`
- 15 lines at `.github/workflows/miltonberg.yml:20` and `.github/workflows/alt.yml:21`
- 14 lines at `tests/test_c05_breadth.py:231` and `scripts/trendlabels/breadth.py:23`
- 14 lines at `hybrid/transport.py:139` and `altdata/sources/fred.py:14`
- 13 lines at `.github/workflows/nextdays.yml:16` and `.github/workflows/event_analogs.yml:17`
- 12 lines at `tests/technicals/independent.py:254` and `technicals/data.py:60`
- 12 lines at `.github/workflows/technicals_h4.yml:25` and `.github/workflows/technicals.yml:65`

## Remote heads at the audit cut

All heads except `main`, grouped by most recent same-repo PR matching its tip, then by name. An asterisk means the tip differs. Merged describes the PR, without implying later commits landed. The last group includes publication and infrastructure branches. No pruning proposed here.

### Merged (453)

- `astra/a53-chart-studies` #279, `astra/a54-dtcc-print-medians` #281, `astra/a54-swap-rates` #280, `astra/a55-countries-drivers-privacy` #294
- `astra/a55-fx-response-retry` #296, `astra/a55-ny17-fx` #295, `astra/a55-observed-fx-and-daily-dtcc` #298, `astra/a55-official-yields-and-trade-iv` #297
- `astra/a55-previous-close` #293, `astra/a59-country-calendar` #371, `astra/a59-country-presence` #370, `astra/a59-country-readers` #373
- `astra/a59-country-refresh` #369, `astra/a59-drivers-cftc` #364, `astra/a59-drivers-model` #378, `astra/a59-forex-reports` #376
- `astra/a59-futures-pack` #362, `astra/a59-fx-scanner` #360, `astra/a59-hybrid-dates` #372, `astra/a59-lag-clock` #377
- `astra/a59-mark-outages` #366, `astra/a59-odds-bins` #359, `astra/a59-order-timing` #365, `astra/a59-positioning-health` #368
- `astra/a59-publication-guards` #374, `astra/a59-screen-refresh` #358, `astra/a59-share-url` #363, `astra/a59-sleeve-windows` #361
- `astra/a59-technical-dates` #379, `astra/a59-theme-projection` #357, `astra/a59-trade-marks` #356, `astra/a59-trend-health` #367
- `astra/a59-vol-marks` #375, `astra/a64-accuracy-checks` #424, `astra/a64-accuracy-reader` #423, `astra/a64-close-review` #458
- `astra/a64-curves` #409, `astra/a64-data` #408, `astra/a64-dated-verdicts` #454, `astra/a64-deeper-archives` #452
- `astra/a64-forward-review` #461, `astra/a64-fwdpoints` #410, `astra/a64-fx-comparisons` #415, `astra/a64-fx-review-reader` #431
- `astra/a64-fx-roll-checks` #432, `astra/a64-investing-retry` #418, `astra/a64-jobs` #406, `astra/a64-jump-controls` #460
- `astra/a64-kospi-anchor` #451, `astra/a64-open-snapshots` #459, `astra/a64-private` #405, `astra/a64-publication-clock` #417
- `astra/a64-quarantine-reader` #429, `astra/a64-recover-publisher-feeds` #433, `astra/a64-release-deadlines` #453, `astra/a64-release-ui` #414
- `astra/a64-restore-cash-depth` #434, `astra/a64-review-reader` #450, `astra/a64-run-summary` #416, `astra/a64-source-reader` #421
- `astra/a64-source-replacement` #422, `astra/a64-tab` #407, `astra/a68-drivers` #527, `astra/a68-fix-first-run` #539
- `astra/a68-flows` #529, `astra/a68-flows-job` #528, `astra/a71-trend-charts` #768, `astra/c04-analogs-multi` #556
- `astra/c04-analogs-tab` #534, `astra/c05-audit-fixes` #502 *, `astra/c05-research` #497, `astra/c05-ta-summary` #506 (other base)
- `astra/c06-altdata-fixes` #610, `astra/c06-analogs-fixes` #607, `astra/c06-cftc-fixes` #608, `astra/c06-countries-fixes` #609
- `astra/c06-drivers-fixes` #603, `astra/c06-feeds-fixes` #604, `astra/c06-history-fixes` #606, `astra/c06-hybrid-vol-fixes` #605
- `astra/c06-seasonality-digest` #601, `astra/c06-seasonality-fixes` #600, `astra/c06-technicals-fixes` #602, `astra/c07-altdata-a` #637 *
- `astra/c07-altdata-b` #638 (other base), `astra/c07-analogs` #633, `astra/c07-cftc` #629, `astra/c07-countries-a` #630 *
- `astra/c07-countries-b` #634 (other base), `astra/c07-drivers` #635, `astra/c07-history` #636, `astra/c07-hybrid-vol` #628
- `astra/c07-seasonality` #632, `astra/c07-supabase-a` #639 *, `astra/c07-supabase-b` #646 (other base), `astra/c07-technicals` #631
- `astra/c11-desk` #670, `astra/c11-score` #666, `astra/c11-site` #669, `astra/c11-tabs-a` #667
- `astra/c11-tabs-b` #668, `astra/c14-catalyst` #699, `astra/c14-catalyst-research` #698, `astra/c15-regimes` #719
- `astra/c17-altdata` #761, `astra/c17-analogs` #765, `astra/c17-asiaflows` #757, `astra/c17-countries` #767
- `astra/c17-drivers` #759, `astra/c17-hybrid` #758, `astra/c17-idea-1` #774, `astra/c17-idea-10` #770
- `astra/c17-idea-2` #775, `astra/c17-idea-3` #778, `astra/c17-idea-4` #776, `astra/c17-idea-5` #771
- `astra/c17-idea-6` #769, `astra/c17-idea-7` #779, `astra/c17-idea-8` #773, `astra/c17-idea-9` #777
- `astra/c17-ingest` #764, `astra/c17-positioning` #756, `astra/c17-seasonality` #763, `astra/c17-urgent` #754
- `astra/cnh-ny-guard` #430, `claude/a57-fixes` #350, `claude/a57-status` #351, `claude/a68-adaptive-fx-start` #540
- `claude/a68-mufg-relay` #695, `claude/asia-fx-quiet-hours-1796522648` #291, `claude/attention-floor` #688, `claude/attention-tab` #686
- `claude/attention-top50` #683, `claude/bis-bulk-1798076548` #945, `claude/bundle-analogs-1797305686` #531, `claude/bundle-codex-179729695211274` #517
- `claude/c11-desk-tune` #681, `claude/c11-status` #680, `claude/c11-status2` #682, `claude/c13-brief` #689
- `claude/c13-merge` #692, `claude/c13-unmapped` #693, `claude/c14-addendum` #697, `claude/c14-brief` #696
- `claude/c15-brief` #718, `claude/c59-joint-split` #642, `claude/closes-review-26dec` #1045, `claude/closes-single-fetch-26dec` #1046
- `claude/codegs-full-attachment-179748376320863` #651, `claude/d03c-preevent` #674, `claude/d04-daily` #705, `claude/d05-daily` #745
- `claude/d06-prompt-1797725671` #806, `claude/d07-prompt` #814, `claude/d07b-prompt` #817, `claude/d07c-prompt` #826
- `claude/d08-prompt` #837, `claude/desk-repair-ilo-rplumber` #622, `claude/drop-jpy-swap-179648053113883` #284, `claude/early-close-tails` #992
- `claude/fable-slim-live` #790, `claude/flows-provider-stale` #721, `claude/fred-alfred-fallback` #791, `claude/fred-multi` #793
- `claude/fresh-2bars-1796518651` #287, `claude/fresh-reversal-1796518829` #288, `claude/fx-forward-carry-rule-2l5i3u` #30, `claude/health-clock-kick` #733
- `claude/history-accuracy-guard` #472, `claude/history-duka-cut` #560, `claude/history-futures-evening` #496, `claude/history-held-session` #564
- `claude/history-index-diagnose` #470, `claude/history-label` #420, `claude/history-overnight-yahoo` #491, `claude/history-prior-ratchet` #473
- `claude/history-rename` #427, `claude/history-safe-reason` #469, `claude/history-topix-grace` #466, `claude/hybrid-brief-exvol` #546
- `claude/ingest-split-edition-1797558793` #715, `claude/lag-labels-1796522897` #292, `claude/macro-dashboard` #1, `claude/marketpack-fx-timing` #266
- `claude/new-session-i7ze9g` #5, `claude/ph-openstat-trade` #994, `claude/project-thread-018wlv` #305, `claude/project-thread-01orfk` #394
- `claude/project-thread-023csj` #1131, `claude/project-thread-023l59` #627, `claude/project-thread-0hxe94` #1118, `claude/project-thread-0j77vz` #248
- `claude/project-thread-0ubmkg` #244, `claude/project-thread-0w6xne` #1093, `claude/project-thread-0znwgu` #648, `claude/project-thread-11kitj` #536
- `claude/project-thread-1ectct` #98, `claude/project-thread-1f0bxu` #467, `claude/project-thread-1q6xu3` #1014, `claude/project-thread-23jyeq` #344
- `claude/project-thread-23y0pg` #665, `claude/project-thread-2skxs1` #403, `claude/project-thread-31is3t` #11, `claude/project-thread-364mgq` #32
- `claude/project-thread-36lmof` #88, `claude/project-thread-3g0ana` #393, `claude/project-thread-3in7v6` #1148, `claude/project-thread-3l1xvk` #260
- `claude/project-thread-3leqjk` #743, `claude/project-thread-3n1zkq` #48, `claude/project-thread-3q67xa` #328, `claude/project-thread-48yczm` #67
- `claude/project-thread-4at2en` #926, `claude/project-thread-4cswz2` #381, `claude/project-thread-4gu945` #555, `claude/project-thread-4lejzc` #786
- `claude/project-thread-4xkq0n` #208, `claude/project-thread-50dalw` #619, `claude/project-thread-54btid` #858, `claude/project-thread-56n1ob` #257
- `claude/project-thread-5h88su` #805, `claude/project-thread-5o4uc1` #1176, `claude/project-thread-5ticdh` #108, `claude/project-thread-5vchtj` #338
- `claude/project-thread-60c3dq` #24, `claude/project-thread-6k6334` #1072, `claude/project-thread-6mqbga` #89, `claude/project-thread-6pd3wh` #471
- `claude/project-thread-6slos0` #557, `claude/project-thread-721xqp` #500, `claude/project-thread-7afgo4` #125, `claude/project-thread-7ihwpr` #47
- `claude/project-thread-7oqfbi` #1174 *, `claude/project-thread-7oy42a` #160, `claude/project-thread-7qfuof` #827, `claude/project-thread-7qltjq` #1069
- `claude/project-thread-7t0r7c` #940, `claude/project-thread-80n0ic` #1038, `claude/project-thread-81vk3t` #25, `claude/project-thread-855ao3` #21
- `claude/project-thread-8cj003` #69, `claude/project-thread-8wmozu` #122, `claude/project-thread-8ypo3g` #655, `claude/project-thread-91y9j5` #545
- `claude/project-thread-9du43n` #725, `claude/project-thread-9i1ixv` #28, `claude/project-thread-9ty9kf` #644, `claude/project-thread-9w538b` #390
- `claude/project-thread-9zlwav` #599, `claude/project-thread-abobma` #91, `claude/project-thread-aewmr1` #127, `claude/project-thread-afrg63` #842
- `claude/project-thread-agw3vd` #853, `claude/project-thread-ahb18d` #1179, `claude/project-thread-an4t3g` #1162, `claude/project-thread-b2whm6` #139
- `claude/project-thread-b3ui80` #741, `claude/project-thread-bcz8tf` #40, `claude/project-thread-bfbfyk` #732, `claude/project-thread-bs6i4q` #397
- `claude/project-thread-bvmusy` #148, `claude/project-thread-bztp7y` #647, `claude/project-thread-c65v08` #551, `claude/project-thread-caqvyb` #505
- `claude/project-thread-cb97pc` #789, `claude/project-thread-cjd598` #748, `claude/project-thread-cjyfgb` #313, `claude/project-thread-cp9b5q` #996
- `claude/project-thread-csesf2` #518, `claude/project-thread-d9q9uw` #1165, `claude/project-thread-dioai2` #762, `claude/project-thread-dv42dv` #1168
- `claude/project-thread-dwpigl` #317, `claude/project-thread-e80nxd` #42, `claude/project-thread-ej6z8d` #462, `claude/project-thread-enw8dk` #570
- `claude/project-thread-eo67mu` #205, `claude/project-thread-eopb4q` #706, `claude/project-thread-ex7yrs` #29, `claude/project-thread-foo051` #662
- `claude/project-thread-foxb6p` #559, `claude/project-thread-g3ygez` #704, `claude/project-thread-g9ras6` #274, `claude/project-thread-ghay85` #144
- `claude/project-thread-gip36g` #316, `claude/project-thread-gm5yw9` #663, `claude/project-thread-gwm0li` #339, `claude/project-thread-h61q68` #878
- `claude/project-thread-h6kgdy-statcan` #581, `claude/project-thread-h6kgdy-status` #582, `claude/project-thread-hoy5co` #203, `claude/project-thread-hth67x` #26
- `claude/project-thread-hzy72w` #1159, `claude/project-thread-icri0g` #249, `claude/project-thread-imlw8v` #492, `claude/project-thread-ipw7fg` #772
- `claude/project-thread-iufqti` #988, `claude/project-thread-ixr8rb` #626, `claude/project-thread-iz629c` #1049, `claude/project-thread-izq1zd` #1027
- `claude/project-thread-izuk2j` #911, `claude/project-thread-j2km98` #1048, `claude/project-thread-j3yhzn` #468, `claude/project-thread-j742rf` #830
- `claude/project-thread-kh03e6` #798, `claude/project-thread-kkq4ul` #969, `claude/project-thread-krqi03` #50, `claude/project-thread-kwdmmk` #27
- `claude/project-thread-kzexpr` #584, `claude/project-thread-lbbb2d` #712, `claude/project-thread-lcxim1` #455, `claude/project-thread-llyz1p` #84
- `claude/project-thread-lvy1vz` #119, `claude/project-thread-lwxu69` #523, `claude/project-thread-m05vam` #1095, `claude/project-thread-m0ycvq` #1137
- `claude/project-thread-maagba` #331, `claude/project-thread-mpjvwb` #311, `claude/project-thread-mumoy7` #1087, `claude/project-thread-mv7v4l` #1092
- `claude/project-thread-mzha1q` #664, `claude/project-thread-ne6i63` #342 *, `claude/project-thread-o2xku3` #1023 *, `claude/project-thread-o7cxhv` #1062
- `claude/project-thread-oagrgw` #135, `claude/project-thread-okzdya` #1180, `claude/project-thread-oqvjjg` #1018, `claude/project-thread-ot1yjv` #314
- `claude/project-thread-otk33n` #36, `claude/project-thread-p05mih` #113 *, `claude/project-thread-p141mm` #1177, `claude/project-thread-p67tk4` #983
- `claude/project-thread-paunz2` #41, `claude/project-thread-pd18p4` #616, `claude/project-thread-phcj7m` #1059, `claude/project-thread-plflfu` #261
- `claude/project-thread-pp7au4` #97, `claude/project-thread-ppw3fb` #112, `claude/project-thread-pv918k` #679, `claude/project-thread-pw6igm` #870
- `claude/project-thread-q4ep1y` #573, `claude/project-thread-q5823w` #392, `claude/project-thread-q6hpux` #107, `claude/project-thread-q8oxo7` #85 *
- `claude/project-thread-qjz1ds` #352, `claude/project-thread-qro9m1` #106, `claude/project-thread-qu56aq` #861, `claude/project-thread-qwrcb9` #206
- `claude/project-thread-r5hahz` #126, `claude/project-thread-r7994r` #813, `claude/project-thread-rjrsed` #944, `claude/project-thread-rmy3dk` #396
- `claude/project-thread-rsjs4u` #818, `claude/project-thread-s050rc` #501, `claude/project-thread-s4oaxa` #16, `claude/project-thread-s7alst` #335
- `claude/project-thread-s7vinq` #94, `claude/project-thread-s8joo4` #182, `claude/project-thread-sej87i` #788, `claude/project-thread-sh1gth` #475
- `claude/project-thread-sha46g` #123, `claude/project-thread-skgahx` #625, `claude/project-thread-sq1l18` #723, `claude/project-thread-sqafso` #998
- `claude/project-thread-ssjotd` #860, `claude/project-thread-tj8kok` #846, `claude/project-thread-tww8y4` #18, `claude/project-thread-tzg3gr` #395
- `claude/project-thread-u4veko` #333, `claude/project-thread-u7jbeo` #1067, `claude/project-thread-uktvcs` #184, `claude/project-thread-ut9zpn` #262
- `claude/project-thread-uw49xt` #824, `claude/project-thread-uzw6rb` #73, `claude/project-thread-v0tfeg` #46, `claude/project-thread-v0zrd2` #488
- `claude/project-thread-v21qr0` #801, `claude/project-thread-vd0f4m` #413, `claude/project-thread-vnps11` #256, `claude/project-thread-vnt6vu` #219
- `claude/project-thread-vp5kmz` #836, `claude/project-thread-w1e86x` #183, `claude/project-thread-w3ysin` #255, `claude/project-thread-w6yilp` #110
- `claude/project-thread-w8bv18` #124, `claude/project-thread-wc0wr8` #924, `claude/project-thread-wd635o` #845, `claude/project-thread-wdf4of` #907
- `claude/project-thread-wg5omy` #54, `claude/project-thread-wkbya3` #950, `claude/project-thread-wpneq0` #343, `claude/project-thread-wt4497` #1143
- `claude/project-thread-xczywf` #490, `claude/project-thread-xxcum0` #35, `claude/project-thread-xxpij9` #315, `claude/project-thread-xzv8e7` #554
- `claude/project-thread-y4f5de` #318, `claude/project-thread-yg9yfn` #739, `claude/project-thread-yt3pcy` #852, `claude/project-thread-yzhxgg` #121
- `claude/project-thread-zdzs07` #310, `claude/project-thread-ze89bq` #436, `claude/r102-check` #808, `claude/scan-status-1796515913` #286
- `claude/status-106-clock` #825, `claude/status-289-1796520402` #290, `claude/status-66-history-ratchet` #474, `claude/status-a55-1796535482` #299
- `claude/status-altdata-1766` #586, `claude/status-attention-tab` #687, `claude/status-attention-top50` #684, `claude/status-c10-c12` #678
- `claude/status-c12-done` #685, `claude/status-c13` #694, `claude/status-c14` #702, `claude/status-c15` #724
- `claude/status-closes-rollout-19dec` #780, `claude/status-d04` #709, `claude/status-d05` #753, `claude/status-desk-repair-1797558992` #716
- `claude/status-desk-repair-17dec` #623, `claude/status-feeder-paste-1797561741` #717, `claude/status-gemini-light-text` #209, `claude/status-history-15dec` #538
- `claude/status-hybrid-attention` #548, `claude/status-r100-research-1797668720` #785, `claude/status-r93-live` #587, `claude/status-r97-codegs-1797484123` #652
- `claude/status-r97-item6-1797485309` #653, `claude/status-r99-19dec` #744, `claude/status-r99-gemini` #746, `claude/status-repair-19dec-pm` #792
- `claude/status-repair-19dec-pm2` #796, `claude/status-seasonality` #553, `claude/status-trend-grid` #726, `claude/taiwan-pmi-cier` #993
- `claude/technicals-scan-link-1796514108` #285, `claude/ti-mixed-build-1796519891` #289, `claude/trend-grid-narrow` #728, `docs/d02-prompt-20261216` #563
- `docs/d02b-prompt` #571, `docs/d03-prompt` #615, `docs/status78-c02score` #579, `docs/status78-d02` #566
- `docs/status78-d02b` #567, `docs/status78-d02c` #576, `docs/status78-d03` #672, `fix/a52-immutable-workflow-identity` #278
- `research/a51-cache-restore` #265, `research/a51-retain-dated-yield-cards` #267, `research/a51-technicals-by-indicator` #263, `research/a51-technicals-view` #264
- `research/a52-private-charts` #276

### Closed (45)

- `astra/a69-aemo` #591, `astra/a69-cn_mot` #594, `astra/a69-destatis` #588, `astra/a69-economies` #595
- `astra/a69-kr_customs` #593, `astra/a69-portwatch-calendar` #592, `astra/a69-tw-orders` #590, `astra/a69-tw-peak` #589
- `astra/c05-breadth-strength` #510 (other base), `astra/c05-divergence` #513 (other base), `astra/c05-flip-distances` #507 (other base), `astra/c05-ratio-rows` #511 (other base)
- `astra/c05-state-context` #514 (other base), `astra/c05-ui` #509 (other base), `astra/c05-what-changed` #515 (other base), `astra/c10-odds-refresh` #707
- `astra/c13-forward` #691 (other base), `astra/c13-forward-research` #690, `astra/c15-regimes-live` #720, `astra/c16-attention-subtabs` #727
- `astra/c16-vol-scanner` #729 (other base), `astra/c40-movers-history-20261227` #1101 *, `astra/c46-asia-flows-history-20261227` #1145, `astra/c47-flow-calendar-20261227` #1157
- `astra/c47-watch-event-history-20261227` #1152, `astra/c50-movers-sigma-size-20261227` #1151, `astra/c52-movers-scanner-20261227` #1164, `claude/project-thread-3fctpb` #34
- `claude/project-thread-725avj` #8, `claude/project-thread-8an890` #283, `claude/project-thread-9p8dyv` #650, `claude/project-thread-b6koh6` #19
- `claude/project-thread-cvs37j` #45, `claude/project-thread-fhwtc6` #14, `claude/project-thread-if4yn8` #31, `claude/project-thread-j5p2de` #49
- `claude/project-thread-m2imnp` #516 *, `claude/project-thread-mc37ka` #55, `claude/project-thread-o0x9j6` #33, `claude/project-thread-vhu8wz` #44
- `claude/project-thread-w5ffi0` #9, `claude/project-thread-w783xd` #39, `claude/project-thread-xesxjs` #37, `claude/project-thread-xw9xpp` #20
- `codex/daily-smoke` #483

### Open (52)

- `astra/c01-regime-signals` #479, `astra/c02-uk-nowcast` #489, `astra/c03-reaction-table` #508, `astra/c04-analogs` #499
- `astra/c06-audit` #598, `astra/c08-turning-points` #640, `astra/c09-confirm-leads` #660, `astra/c10-mof-intervention` #673
- `astra/c12-preevent` #676, `astra/c18-layered-dollar-20261226` #1057, `astra/c19-ism-lean-20261226` #1058, `astra/c20-week-ahead-20261226` #1060
- `astra/c21-jobs-lean-20261226` #1103, `astra/c22-cpi-gdp-lean-20261226` #1104, `astra/c23-time-at-extreme-20261226` #1083, `astra/c24-big-day-odds-20261226` #1107
- `astra/c25-after-big-move-20261226` #1108, `astra/c26-overnight-asia-20261226` #1109, `astra/c27-euraud-jgb-20261226` #1102, `astra/c28-touch-odds-20261227` #1105
- `astra/c29-known-flows-20261227` #1115, `astra/c31-asia-flows-20261227` #1113, `astra/c32-curves-links-20261227` #1111, `astra/c33-shock-library-20261227` #1114
- `astra/c41-after-us-data-20261227` #1121, `astra/c42-day-types-20261227` #1120, `astra/c43-asian-index-vol-20261227` #1125, `astra/c44-energy-curves-20261227` #1123
- `astra/c44b-gas-front-20261227` #1134, `astra/c45-europe-asia-leans-20261227` #1129, `astra/c51-official-fx-20261227` #1178, `astra/d01-daily-20261215` #512
- `astra/d02-daily-20261216` #565, `astra/d02b-usdkrw-fade` #574, `astra/d03-daily-20261217` #671, `astra/d04-daily-20261218` #708
- `astra/d05-weekahead-20261219` #749, `astra/d06-daily-20261220` #807, `astra/d07-daily-20261221` #815, `astra/d07b-confirm-20261221` #820
- `astra/d07c-deeper-20261221` #828, `astra/d08-daily-20261222` #848, `astra/d08b-confirm-20261222` #851, `astra/d09-daily-20261223` #905
- `astra/d10-daily-20261224` #942, `astra/d10b-g10-turn-20261224` #956, `astra/d11-daily-20261225` #995, `astra/d11b-treasury-short-20261225` #1004
- `astra/d12-daily-20261226` #1050, `astra/d12b-confirm-20261226` #1052, `astra/d13-daily-20261227` #1124, `astra/d13b-confirm-20261227` #1138

### Open refs without a matching PR (32)

- `alt-data`, `analogs-data`, `asiaflows-data`, `astra/c14-catalyst-data`
- `astra/c15-regimes-data`, `attention-data`, `c09-data`, `cftc-data`
- `claude/attention-next-to-movers`, `claude/desk-jobs-trigger`, `claude/fred-probe-1219`, `claude/seasonality-tab`
- `claude/takeaways-scan-format`, `codex-inputs`, `countries-data`, `desk-jobs-trigger`
- `drivers-data`, `event-analogs-data`, `events-data`, `flowcal-data`
- `flows-data`, `flows-mufg`, `health-data`, `hybrid-data`
- `milton-data`, `nextdays-data`, `seasonality-data`, `seasonality-stories`
- `technicals-data`, `technicals-h4-data`, `trend-data`, `vol-data`
