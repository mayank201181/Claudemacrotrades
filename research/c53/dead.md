# Files, symbols and old branches

Evidence from `42c10620dbe162e5213399573bf5bfed21ea9dc8` on 27 December 2026. This is an inventory for review only.

**Only four generated compiler caches met the omission test.** They total 155,329 bytes. No live code, SQL, data or dependency is in that set. The result is specific to the comparison below.

- The root `node_modules/` arrived in one commit, `9b93d23` (#721, 18 Dec). It accounts for 1,534 of 3,697 tracked paths and 20,156,863 bytes. There is no root package manifest. This looks like an accidental install, but it changes how tests resolve modules. On a bare checkout Node resolves jsdom 31.3.0 here. The lock under `tests/` instead specifies 26.1.0. Investigate that difference before any cleanup.
- `site/style.css.append` looks redundant. Keep it. The layout harness in `tests/technicals/technicals_layout.py:198` reads it and appends it to a stylesheet missing its suffix.

## What was counted

The [inventory](dead.csv) contains **54,721 rows**. The file rows cover exactly **3,697 Git entries and 78,212,275 bytes**. Other rows refer to overlapping parts of those files. The last column counts entries for which the static search found no other text match for the name. It excludes anonymous entries.

| Kind | Total | KEEP | CHECK OUTSIDE | SAFE | No name match |
|---|---:|---:|---:|---:|---:|
| Tracked file | 3,697 | 1,730 | 1,963 | 4 | 568 |
| Function, including non-RPC SQL | 46,384 | 14,813 | 31,571 | 0 | 2,831 |
| CSS rule | 2,770 | 60 | 2,710 | 0 | 21 |
| RPC definition | 79 | 0 | 79 | 0 | 0 |
| Workflow | 29 | 0 | 29 | 0 | 0 |
| Dependency occurrence | 1,762 | 1,376 | 386 | 0 | 84 |
| **All** | **54,721** | **17,979** | **36,738** | **4** | **3,504** |

The [raw CSV](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/astra/c53-report/research/c53/dead.csv) is too large for a normal GitHub preview. Filter on `kind`, `verdict` and `evidence`. A path-token count can include the other package’s same-named file. It is not a caller or a second content reference.

## What changes if the four compiler files are absent?

**Nothing in the deployed paths was tried or changed.** Both worktrees point at the same commit. The second was created without checking out the four generated build records. Its index still contains them. No existing worktree was stripped, and there is no deletion patch. A clean reinstallation could recreate the same files.

| Path below `node_modules/` | Bytes | Contents |
|---|---:|---|
| `tldts-core/dist/cjs/tsconfig.tsbuildinfo` | 40,020 | TypeScript 6.0.3 state, 195 source entries |
| `tldts-core/dist/es6/tsconfig.bundle.tsbuildinfo` | 38,723 | TypeScript 6.0.3 state, 195 source entries |
| `tldts/dist/cjs/tsconfig.tsbuildinfo` | 38,441 | TypeScript 6.0.3 state, 189 source entries |
| `tldts/dist/es6/tsconfig.bundle.tsbuildinfo` | 38,145 | TypeScript 6.0.3 state, 189 source entries |
| **Total** | **155,329** | **0.20% of tracked bytes** |

A second reviewer got the four paths without the first review's results. They read the Git objects into two fresh snapshots using [check_buildinfo.py](check_buildinfo.py). No other blob referred to `tsbuildinfo`. There was no tracked `tsconfig*.json` to consume this incremental state. **All 3,693 retained entries matched in path, bytes and mode**. The reviewer then loaded CommonJS and all 16 ES modules through [check_buildinfo.cjs](check_buildinfo.cjs), verified the public-suffix and cookie cases through jsdom 31.3.0 and ran the Attention tests. Both trees gave the same answers and **30/30 passed** on each. We agree on these four. This evidence does not apply to other parts of the install.

### Matched suites

P/F/S/E means passed, failed, skipped, errors. All counts below come from the base and omission trees. The new ingest tests are a separate comparison in [completeness.md](completeness.md#run-just-the-new-tests). A failure reproduced on the reference tree remains a failure. It cannot establish a regression caused by omitting the files.

| Group | Before P/F/S/E | Omit four P/F/S/E | Same failures |
|---|---:|---:|---|
| python | 2562/5/0/0 | 2562/9/0/0 | No |
| scripts | 185/0/0/0 | 184/1/0/0 | No |
| prompt | 1/0/0/0 | 1/0/0/0 | Yes |
| research.c06 | 135/1/14/0 | 135/1/14/0 | Yes |
| research.c07 | 87/2/2/0 | 87/2/2/0 | Yes |
| research.c15 | 132/0/0/0 | 132/0/0/0 | Yes |
| node | 209/0/0/0 | 209/0/0/0 | Yes |
| other | 140/0/0/0 | 140/0/0/0 | Yes |
| archive | 99/16/6/0 | 99/16/6/0 | Yes |
| timing | 2/0/0/0 | 2/0/0/0 | Yes |
| ts | 147/0/0/0 | 147/0/0/0 | Yes |
| mts | 2/0/0/0 | 2/0/0/0 | Yes |
| **Runner totals** | **3701/24/22/0** | **3700/29/22/0** | |

Separate executable checks count one script per exit, regardless of internal assertions.

| Group | Before passed / ran | Omit four passed / ran | Same exits |
|---|---:|---:|---|
| standalone | 15 / 16 | 15 / 16 | Yes |
| browser | 21 / 26 | 20 / 26 | No |
| probe | 2 / 7 | 3 / 7 | No |

### Reading the comparison

These are the **first full runs** of each group after package setup. I kept the original outcomes even where a separate repeat passed. A browser timeout counts as a failure. As in pytest, a failing subtest contributes to the failure count while passing subtests appear separately. The summary above does not double-count passing subtests. The tests compare the checked-out files, not any installed service.

**Six additional timeouts, all passing on repeat.** All 24 failures in the original runner totals recur at the same locations. The omission tree added four six-second timeouts in `tests/test_asiaflows_history_browser.py` at the two widths in both themes. Three timed out on navigation and one on a locator. Pytest counted 341 passing subtests before and 337 after. Repeating that file on the omission tree gave one pass and four passing subtests. The fifth runner difference was `test_live_path_with_no_route_fails_every_feed_fast`. It took 9.366 s against a 9 s limit. The isolated test passed on both trees. The sixth difference, in the separate browser list, was an eight-second navigation timeout in `c16_vol_browser.cjs`. All seven widths passed on the unchanged omission checkout on repeat.

**Equal counts can hide different outcomes.** The 49 extra scripts gave 38 passes per tree. Vol failed only after omission on the first run. The Technicals layout probe failed only before. These are separate observations, not a matching pair of successes.

**Executable checks.** The 16 stand-alone Python checks under `scripts/`, 26 JS scripts outside the TAP totals and seven extra Python probes each count by exit. These are separate from the [controlled, paired tab visits](#local-tab-test).

- `test_fxopt_financepy.py` failed to import `discount_curve_flat` with FinancePy 1.1.3 on each side. In isolated directories with 1.1.2 and matching compiler dependencies, the same checks passed on both sides. No version changed in Git.
- Both browser runs hit navigation timeouts in `analogs_render` and `nextdays_browser`. `c11_attention_browser` timed out at a click before and on navigation after. `flowcal_browser` exceeded its six-second wait for all row details at [line 113](../../tests/flowcal_browser.cjs#L113). `hybrid_render` still expects Countries immediately before Hybrid. They are now in different groups at [lines 88 and 109](../../site/index.html#L83-L109).
- Both trees passed the A54 print check and the disposable A52 publication guard. Both failed `c05_driver_parity` at [the exact equality check](../../tests/c05_driver_parity.py#L48) against the pre-C05 parent `e800393f`. The test dates from #526. The driver has since changed, including #992. The difference remains unresolved.
- Both `a53_mobile` runs reported no pan on a one-finger drag after a pinch. The extra Technicals layout probe passed in the omission tree. The first baseline run lacked a public indicator asset. After filling the three required asset paths from the pinned snapshot, three separate runs failed once at the five-second card check and twice at the same one-finger gesture. There is no isolated evidence here of a regression from the omission.
- `history_mobile` initially declined an output directory with a Git ancestor. On an isolated memory filesystem outside Git, both runs then timed out at the [old selector](../../tests/history_mobile.py#L153). Historical data now lives under [Analytics](../../site/index.html#L83-L86). The local [test server](../../tests/history_mobile.py#L127) also has no SVG MIME entry.
- `history_export` generated the workbooks on both sides. Both exceeded the test's [120-second limit](../../tests/history_export.py#L37-L39) for LibreOffice. In a separate check I omitted only conversion and the second reader from a temporary copy in memory. The original CSV and OpenPyXL assertions passed on each side, including all 96,541 XLSX cells and 69,325 CSV cells across the two cases. For a diagnostic, I allowed 420 seconds for conversion with a clean, writable headless profile. Both converted the shorter workbook but timed out before finishing the larger case.

I also repeated browser scripts that had timed out on both sides. I kept their internal time limits and local inputs unchanged. The first three scripts had a five-minute ceiling each. The two Analogs repeats each had 250 seconds. A stop at the outer limit is inconclusive.

| Browser replay | Before | Omit four |
|---|---|---|
| `nextdays_browser` | Passed | Passed |
| `flowcal_browser` | Passed | Failed |
| `c11_attention_browser` | Failed | Failed |
| `analogs_render` | Stopped at diagnostic limit | Passed |

The original checkout also passed the Analogs script in a later isolated run under the same 250-second limit. Its first replay hit that outside limit before it reported a result.

The Flow Calendar replay in the smaller tree passed the first three views and timed out again at the fourth, the dark 1280 px layout. I then repeated that script with its original limits on the smaller tree. All four layouts passed. This remains a timing-sensitive test.

The C11 replay reached Trend and waited for a hidden strip. [The test](../../tests/c11_attention_browser.cjs#L161-L171) exempts Trend from selecting the Attention pane. [Trend now supplies a label](../../site/trend.js#L806), so the [pane switcher](../../site/attention-strip.js#L416-L437) starts on the main view. For a diagnostic in memory I changed only `const tabsEnabled = tab !== 'trend';` to `const tabsEnabled = true;` in the test and passed `trend` as its only tab argument. The Trend checks passed at all three widths on both trees. That result does not certify the other tabs.

**Decision.** The four SAFE rows passed a paired removal check. No other tracked text refers to them, the direct module tests passed, all tab comparisons matched and every new failure in the smaller tree passed a targeted repeat without restoring a file. Contention is a plausible cause for the timeouts. The trials do not prove it. Neither full run was green. The verdict is limited to local use of those four generated files on this commit. It is not a recommendation to change a dependency, the root install or a deployed copy.

### What explains the failures?

- **Two different calendar pins.** The main comparison used [holidays 0.110](../../.github/workflows/flowcal.yml#L32). It lacks the XPHS and XSTC calendars. A second pass put [Asia flows’ 0.111](../../.github/workflows/asiaflows.yml#L37) first on the Python path in both worktrees. The four C06 first-day checks, one C07 PSE check, two PSE cases in `tests/test_asiaflows.py`, one context build and the C17 interbank weekend check then passed on each side. These nine include passing controls. They are repeat observations, excluded from the totals.
- **Two health tests miss the reader.** [The Flows case](../../tests/test_a68_flows_job.py#L73-L91) substitutes `get`, as does [the C07 receipt case](../../research/c07/g9/test_health.py#L146-L161). [The current checks](../../scripts/desk_health.py#L582-L610) call [`published`](../../scripts/desk_health.py#L86-L87), which uses `download`. Both tests still failed with the newer calendar. To isolate the cause, a separate process routed the published-data lookup through each test’s existing fake with `h.published = lambda url: h.get(url)`. Both cases then passed on each side. That diagnostic changes the test environment. It does not convert either original result into a pass.
- **Older dashboard assertions.** The sixteen Node failures have identical locations in both trees. Six are in `research/c06/feeds.test.cjs`, three in `research/c06/g9_health.test.cjs`, four in `research/c06/seasonality.test.cjs` and three in `research/c07/g2/seasonality.test.cjs`. They include missing elements, edition-selection assertions and recovery cases. Treat them as unresolved. Matching a red baseline is not a clean suite.
- **Environment.** An initial Python dependency check without Numba produced 17 collection errors. The main comparison included Numba 0.68.1 and llvmlite 0.50.0. Counts exclude the setup attempt. The suite labels follow [suites.py](suites.py). `node` covers ordinary `tests/*.test.cjs` and nested cases. The 209 passes include four nested chart checks and the contract replay with the public input file. The README command uses a top-level glob and has no contract file, hence 204 passes and one skip there. `other` covers other Node test modules and `archive` covers the remaining CJS test files. `ts` and `mts` are the shared and standalone TypeScript groups. The timing group contains the two non-database cases. Browser and standalone checks use process exits, separate from the test case totals.

### Local tab test

Both trees opened News, all 30 other entries and News again at 390 and 1280 px on cold and warm documents. In **128 matched pairs** the selected view reached content, without a page exception, failed HTTP response or outstanding request. Every pair agreed on the sorted requested paths, number of server requests and decoded size. This is a functional comparison with [the timing baseline](speed.md#measurements-by-tab), separate from the deeper [control checks](completeness.md#5-interface).

| Width | Cache | Valid before / after | Requests before / after | Decoded bytes before / after |
|---|---|---:|---:|---:|
| 390 | Cold | 32 / 32 | 128 / 128 | 21,228,921 / 21,228,921 |
| 390 | Warm | 32 / 32 | 68 / 68 | 21,228,921 / 21,228,921 |
| 1280 | Cold | 32 / 32 | 128 / 128 | 21,228,921 / 21,228,921 |
| 1280 | Warm | 32 / 32 | 68 / 68 | 21,228,921 / 21,228,921 |

Some conditional reads returned bodies in one walk and used cached bodies in the other. Their compressed transfer sizes can therefore differ. An empty state counts as content where the synthetic reply is empty. Exercising a tab says nothing about use of a dependency by a private tool.

### Replay the omission test

Use Git with the pinned commit and its history available. Start with a fresh external directory. Run these from the report checkout. Keep this comparison separate from the timed trials. The snapshot and browser dependency setup is described in [the timing recipe](speed.md#replay).

```sh
R="$PWD/research/c53"
BASE=42c10620dbe162e5213399573bf5bfed21ea9dc8
W=$(mktemp -d)
git worktree add --detach "$W/before" "$BASE"
git worktree add --no-checkout --detach "$W/after" "$BASE"
git -C "$W/after" read-tree HEAD
git -C "$W/after" ls-files -z -- ':(exclude)*.tsbuildinfo' |
  git -C "$W/after" checkout-index --stdin -z
git -C "$W/after" diff --name-status
python3 "$R/check_buildinfo.py" "$W/check"
for state in full omit; do
  (cd "$W/check/$state" && node --experimental-vm-modules "$R/check_buildinfo.cjs" &&
   node --test tests/*attention*.test.cjs)
done
```

The broader run used Linux, Python 3.12.14 and Node 24.22.3. Python packages included pytest 9.2.0, pandas 2.2.3, NumPy 2.3.5, SciPy 1.17.0, exchange-calendars 4.13.4, holidays 0.110, OpenPyXL 3.1.5, pypdf 6.21.4, xlrd 2.0.1, requests 2.32.3, QuantLib 1.44 and Playwright 1.62.0. The optional FinancePy 1.1.3 check uses a separate dependency directory at `$W/finance` with SciPy 1.16.3, NumPy 2.3.5, pandas 2.3.3, Numba 0.67.0 and llvmlite 0.49.0. Node resolves Playwright 1.66.1, the two scoped installs below, then the tracked root install. Use the same Chromium 156 browser on both sides. Set `CHROMIUM` to its executable. Both Playwright installations must be able to launch it.

Run the public setup in [speed.md](speed.md#replay) with the existing `$W` and `before` tree. The two render scripts that explore beyond the default view also need all JSON files from the pinned Vol and Hybrid branches. The comparison used the GitHub archives of those exact commits. Put their JSON trees under `$W/data/vol-data` and `$W/data/hybrid-data`. For the optional technicals layout probe supply the matching indicator studies and assets under `$W/data/technicals-data`. Use a scratch directory whose ancestors have no Git metadata. The mobile History test refuses to write screenshots under a Git root. All saved trial output stays outside the project.

```sh
mkdir -p "$W/guards" "$W/public"
cp "$R/offline.py" "$W/guards/sitecustomize.py"
cp "$R/offline.cjs" "$W/guards/node.cjs"
for dir in "$W"/data/*-data; do
  ln -s "$dir" "$W/public/$(basename -- "$dir" -data)"
done
for tag in before after; do
  (cd "$W/$tag" &&
    npm ci --prefix site --ignore-scripts --no-audit --no-fund &&
    npm ci --prefix tests --ignore-scripts --no-audit --no-fund)
done
export PYTHONPATH="$W/guards"
for tag in before after; do
  (cd "$W/$tag" && python3 "$R/suites.py" "$W") > "$W/$tag-status" 2>&1
done
python3 "$R/compare_suites.py" "$W"
for width in 390 1280; do
  SMOKE=1 node "$R/bench.cjs" "$W" "$W/after" "$width" 1 > "$W/smoke-$width.jsonl"
done
python3 "$R/speed_table.py" "$W" omission
```

[suites.py](suites.py) accepts one or more group names after the scratch directory. It records each group's exit and continues even if another group fails. For reproduction, inspect nonzero exits before interpreting totals. [compare_suites.py](compare_suites.py) compares failure locations, with TAP numbers as a fallback. [speed_table.py](speed_table.py) compares the omission smoke walks with the first sweep on each unmodified browser profile. The smoke walks have the same screen sizes and inputs with no artificial network or CPU delay. Durations from them are excluded from all speed claims.

For an isolated repeat, use the same command for the single affected pytest identifier or Node script from [suites.py](suites.py). Keep its local arguments and offline guard. Keep a separate log directory for repeats. The layout probe needs the three indicator assets `EURUSD.json`, `SPX.json` and `US10Y.json` as well as the study files. For the FinancePy diagnostic, put 1.1.2, Numba 0.62.1 and llvmlite 0.45.1 ahead of the original directory on `PYTHONPATH`. For the A52 publication probe, [the wrapper](publication_guard.py) expands the generated file names before staging in a disposable repository with no remotes. It leaves both source trees alone.

**Boundary.** The no-SQL rule took precedence. No PostgreSQL, Deno database or SQLite test was run. The exclusions include `tests/a59_shared_fields.py`, `tests/test_a59_review_windows.py`, the third case in `tests/a59_order_timing.mjs`, the two `dash-ingest/*_db.test.ts` files, the weekly review database cases and the shell database harnesses. The weekly review prompt-only check used an inert command. The other Python and Node guards reject SQLite connections and fence normal test requests to loopback. This does not certify a deployment, a private task, a real share or a database migration. Manual comparisons requiring private charts, signed-in pages, external publishers, old captures or a release job are outside the automated test counts.

## Where apparent dead ends lead

1. **Private entry points.** Mark the deployed Edge modules and script entry points CHECK OUTSIDE. A deployment can import a specific commit from raw GitHub. A scheduled job can fetch a file directly or run an older copy. Apps Script names can be installed triggers or manual commands. For instance, `resendSleeve` at [Sleeve.gs line 207](../../scripts/apps_script/Sleeve.gs#L207) has no second name hit in the tree. Ask for a trigger and manual-use inventory before retiring it. The same applies to `modelOfState` in [questions.ts](../../supabase/functions/_shared/questions.ts#L284), an exported helper with no independent token match. A reviewed commit alone would leave old pinned or pasted copies running.
2. **Scheduled data readers.** The registry imports the provider named in each row at [countries/fetch_all.py line 417](../../countries/fetch_all.py#L417). A reader such as `countries/mod/eu35_hmrc.py` with no plain-text call merits a registry and external-reader check. `hybrid/cnh.py:164` (`fetch_cnh`), `vol/source_bars.py:87,224` (`from_hourly`, `cnh_history`) and `flows/sources.py:134` (`ny_rates`) have only definition hits. Confirm the historical refill path and any copied jobs before treating these as redundant. A bad call here risks gaps in the historical series. The two panel builders at `flows/panel.py:12,24` explicitly target a frozen study. Losing reproducibility is the main risk there.
3. **Code assembled from strings.** Keep the seed files under `asiaflows/history_seed` and `nextdays/history`. [One](../../asiaflows/history.py#L98-L103) constructs a CSV name from the series key and [the other](../../nextdays/history.py#L1788) does the same for JSON. The [restore action](../../.github/actions/restore-technical-fx/action.yml) is invoked by directory by Flows, History, Hybrid and Vol. The `.fc-*` rules look unused if one searches for complete selectors. [The element builder](../../site/flowcal.js#L36) supplies that prefix, as [the event renderer](../../site/nextdays.js#L161) does for `.nd-clear`. A missing literal is weak evidence in the dashboard. Retain the historical [HAC calculation](../../hybrid/monitor.py#L14) in the A37 reference tree.
4. **Packages with no import by distribution name.** Installed metadata shows that `exchange-calendars` needs `korean-lunar-calendar`, `pyluach` and `toolz`. Pandas requires `pytz`. Openpyxl needs `et-xmlfile`. [Money due](../../.github/workflows/flowcal.yml#L31-L33) suppresses automatic dependency installation. Its `pycryptodome` is an optional pypdf provider, so check encrypted-source coverage before dropping the pin. Keep package manifests and lockfiles even where no source text opens them. Review the chart distribution and its notices as a unit.
5. **RPCs and migration history.** Keep every migration file and `docs/history.md` as a record. Treat functions inside the migration chain separately. A later version may have superseded one, yet clients, grants, pg_cron, a private schedule or a share link can still reach that name or signature. A dashboard read can go through a share wrapper. No live catalog, scheduler or grants were queried. SQL was parsed strictly as text, including the formatted definition at [052 line 44](../../supabase/migrations/052_positioning_wording.sql#L44). Test-only routines are fixtures.

### Pauses and deliberate stops

[STATUS](../../STATUS.md) contains dated decisions. Use the latest instruction for each path before inferring inactivity.

- Keep the two intraday top-list entry points in view (78–79, 2558) and the earlier paused task copies (131–134). Lines 3295 onward describe deliberate switches during the change of daily format. They do not establish that the files are disposable.
- Account for the standalone edition pause through 30 Dec and the next planned date at [app.js lines 362–365](../../site/app.js#L362-L365). The old edition still has to render. Reconcile subsequent decisions against STATUS 3394, 3444–3457, 3769 and 3878.
- Line 3671 distinguishes pausing a review from freezing the year-end result. The research sweeps around 3908 have explicit restart instructions. No change to any timer, paused item, database routine, private file or trigger follows from this inventory.

### Nine RPC names a search of the web client misses

Across the migrations there are 79 public RPC definitions covering 47 distinct names. All 38 distinct literal web-client names had a corresponding definition in the migration chain. Here is the difference. Each row remains **CHECK OUTSIDE**. A historical definition, grant or branch in a dispatcher is evidence of a possible route. It does not establish what is installed now.

| Absent from the site search | Where to look before considering removal |
|---|---|
| `dash_sleeve_upsert` | The endpoint in [Sleeve.gs](../../scripts/apps_script/Sleeve.gs#L14) is used from Google |
| `dash_trades_mail` | The access mailer in [Access.gs](../../scripts/apps_script/Access.gs#L9) has its own endpoint |
| `dash_drivers` | [030](../../supabase/migrations/030_share_all.sql#L92) includes this name in a share dispatcher. Check deployed versions and older clients |
| `dash_scan_ok` | The permission check in [031](../../supabase/migrations/031_share_scan.sql#L58-L70) has a grant. Verify active devices and any older share page |
| `dash_themes_test` | [055](../../supabase/migrations/055_theme_pages.sql#L3-L7) explicitly describes a transition from this reader. Confirm old clients have retired |
| `dash_themes_test_put` | [055](../../supabase/migrations/055_theme_pages.sql#L21) precedes the newer writer. Check which private publisher contract is in use |
| `dash_theme_page_put` | [056](../../supabase/migrations/056_theme_pages_effort.sql#L32) accepts the added effort field. The caller can live outside this checkout |
| `dash_source_list_put` | Check the private source-list writer against [059](../../supabase/migrations/059_source_lists.sql#L30) |
| `dash_debates_put` | Check the external publication route against [062](../../supabase/migrations/062_debates.sql#L26) |

The other 87 migration definitions are under `dash`. Retain the old records even if an owner later verifies that a deployed version can be retired. The 20 test definitions have no production-retirement implication.

### Reading the CSV

[dead.csv](dead.csv) has one file row per tracked blob at the audit commit, including vendor, data, fixtures, legal notices and generated files. For a large CSV, download the raw file. Filter on `kind` first. A symbol row is one definition or dependency occurrence. Its path, one-based line and column, parser and name distinguish it from another version. The workflow row records the entry point separately from the YAML file. Sizes are bytes. A workflow uses file size. Definitions use source spans, selectors use serialized rules, and package rows use the declaration line, token or import span. Nested definitions and repeated dependency occurrences overlap. Only **file** rows add to the repository total.

- [symbols.py](symbols.py) traverses Python ASTs, JavaScript, Apps Script, TypeScript, C++, Bash, workflow shell blocks and embedded Python heredocs via tree-sitter, and CSS via tinycss2. It counts lambdas, anonymous callbacks, methods, function signatures, inline HTML scripts, literal style blocks and four injected stylesheet templates. A grouped selector is one rule. At-rules and their nested rules count separately. Long selectors are shortened in the display field. SQL definitions are counted per source version and the RPC label covers the public `dash_*` wrappers. Other SQL definitions appear as functions. Five additional SQL test definitions live inside shell and TypeScript. Four further Python routines are embedded in workflow, shell or setup text.
- Dependencies cover the manifests, nonempty lockfile package entries, tracked installed manifests, requirements lists, pip and npm install lines in jobs, bare package imports, npm imports in the Edge files, the CDN client, bundled chart library and optional test CLI. A pin, a direct import and a locked resolution are separate evidence. Python package aliases are mapped to their distribution names. A development dependency in a tracked vendor manifest is metadata of that package and need not be installed.
- [inventory.py](inventory.py) reads the pinned Git objects. The name index checks tracked paths and searchable text, including decompressed gzip, docs, tests, application code, research, SQL, lockfiles, vendor and automation. Binary files have path and blob coverage only. Keys include basenames, stems, terminal identifiers and CSS class or ID tokens. Evidence gives a representative hit with a line and the number of additional files for that token. A same-file count discounts the declaration. Anonymous functions inherit the enclosing expression. Short common names require manual inspection to establish a call. External schedules, dynamic code generation, arbitrary string interpolation, pasted scripts and database consumers cannot be resolved from these objects.
- Last commit date uses Git committer dates. A file or workflow has the last edit of the path. [touch.py](touch.py) supplies per-line dates on paths edited on multiple days. For each symbol the date is the most recent surviving line within its span, falling back to the file date on single-day paths. This misses edits consisting solely of removed lines. It does not imply a deployment date.
- Confidence measures how strongly the cleanup decision is supported. CHECK OUTSIDE is deliberately broad where the brief identifies an external route, even with internal users. KEEP includes historical evidence, known consumers and tests. No item becomes SAFE just because only its own declaration was found. All published conclusions are proposals.

### Reproducing the search

Use Python 3.12 with `tinycss2==1.5.1`, `tree-sitter==0.27.0`, `tree-sitter-javascript==0.25.0`, `tree-sitter-typescript==0.23.2`, `tree-sitter-cpp==0.23.4` and `tree-sitter-bash==0.25.1` in an isolated environment. From the root of the report checkout, use an empty external scratch directory for `$W`. All generated results go there.

```sh
python3 research/c53/touch.py "$W/dates"
python3 research/c53/inventory.py --dates "$W/dates" > "$W/review.csv"
python3 research/c53/similar.py > "$W/copies.md"
git ls-remote --heads origin > "$W/heads"
python3 research/c53/github.py "$W" branches > "$W/branches.md"
```

The inventory command without `--verified` leaves the four generated files for outside review. That switch only records a completed omission check. It never removes files or runs tests. The branch list is a historical observation. A fresh `ls-remote` will include later work. The PR lookup uses the original cut time, reads public metadata only and does not change refs.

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
