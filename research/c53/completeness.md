# C53 verification ledger

Review of `42c10620dbe162e5213399573bf5bfed21ea9dc8`, fetched from `origin/main` on 27 December 2026. The [task file](../../astra_tasks/C53_repo_cleanup_tests_speed_readme_buttons_2026-12-27.md) matched the supplied SHA-256 `702bf919df71eb287aed8a4ca0d3d92fb99782d3e386474ce15fa9684b27eb45`.

**All three PRs were opened as drafts.** The audit made no ready or merge request. GitHub subsequently recorded merges of [the tests](https://github.com/mayank201181/Claudemacrotrades/pull/1185) at 12:38:05 UTC and [the README](https://github.com/mayank201181/Claudemacrotrades/pull/1187) at 12:38:12 UTC on 27 December, outside this audit. The report stays a draft. No attempt was made to undo or duplicate either merge. [A separate STATUS update](https://github.com/mayank201181/Claudemacrotrades/pull/1194) is outside all three diffs.

A 12:40 UTC fetch found `cdd6cb9` on main, 12 commits and 30 changed paths later. The task digest was unchanged. All six test and documentation files matched the two proposal heads exactly. On a fresh detached checkout of that version the guarded ingest test again gave 18 passes, four executable TODOs and no unexpected failures. The paragraph map, 483 local links, 74 paths and local HTML check passed again. None of the 20 targets of the Markdown patches changed. All three timing diffs and nine interface diffs passed `git apply --check` separately there.

The inventory, browser observations, STATUS line numbers and links to source refer to the starting tree. Later edits to Movers, History, input scripts, styling and STATUS are outside those counts. [The weekly review was deliberately switched off](https://github.com/mayank201181/Claudemacrotrades/pull/1192) after the snapshot. Retain its scripts and record the pause in the handover.

Start with [the four ingest faults](summary.md). Supporting detail is in [the cleanup review](dead.md), [speed measurements](speed.md), [the control ledger](buttons.csv) and [the proposed interface repairs](buttons.md). “Partial” means an observable limit remains, even where the proposed file is complete.

## Scope and handling

| Brief item | Result | Evidence |
|---|---|---|
| Fetch main, verify checksum and read the operating instructions before work | Done | Pinned tree above. STATUS, README, AGENTS, verification and permissions reviewed, including dated pauses |
| Report draft, new files under `research/c53/` only | Done | [#1186](https://github.com/mayank201181/Claudemacrotrades/pull/1186), `astra/c53-report` |
| Open tests draft with only new tests and synthetic fixtures | Done | [#1185](https://github.com/mayank201181/Claudemacrotrades/pull/1185), `astra/c53-tests`, one new file. Later merged outside this audit |
| Open README draft with README and new docs only | Done | [#1187](https://github.com/mayank201181/Claudemacrotrades/pull/1187), `astra/c53-readme`, README and four new documents. Later merged outside this audit |
| All three PRs still drafts at handover | Partial | Only #1186 remains open. GitHub records the other two as merged after the initial draft checks |
| No deletion, move, rename, live edit or STATUS edit by the audit | Done | Explicit path staging and scope checks against the pinned tree. Four paths withheld at checkout in an isolated comparison. No existing files removed |
| No SQL, dispatch, re-run, deployment, credential request, main or data push, ready or merge by the audit | Done | Read-only public metadata. Browser failures and incoming records use local substitutes. Only the three proposal branches were pushed |
| Public content and scratch separation | Done | No private content, installed packages, downloaded editions, screenshots or traces in the three PRs. Names and messages in fixtures are artificial |
| Pilot, widening, early drafts, ≤20 agents, three-hour limit | Done | Four workers including coordinator. Duplicate and stylesheet checks, one forward parser case, one page, a command and link check and the login probe preceded the larger passes. All three drafts were opened before the final measurements |
| Independent checks and differences | Done | Separate reviewer for the cache files, fresh browser harness for the controls, and separately implemented timed tests. See the comparisons below and in [speed.md](speed.md) |

## 1. Repository cleanup

| Brief item | Result | Evidence |
|---|---|---|
| Every tracked file including binaries, generated paths and historic records | Done | 3,697 paths, 78,212,275 bytes, exact path and size reconciliation with Git |
| Functions, CSS, RPC, SQL, workflows and npm or pip uses | Done | 54,721 rows in total. 46,384 function definitions, 2,770 CSS rules, 79 RPC definitions, 29 workflows and 1,762 dependency occurrences. Includes callbacks, dynamic styles and test-only routines. These are static definition counts, not deployed-object counts |
| Size, date, suspicion, searched places, consequences, verdict, confidence | Done | [CSV](dead.csv) also includes source locations, extraction route and a search result. Limits of token matches and surviving-line dates are explained in [dead.md](dead.md) |
| Pinned imports, private copies, manual triggers, dynamic web paths, grants, cron, shares, pauses and records | Done | Outside checks retained. No attempt to infer a running private version or remove an old migration |
| Omission test with matched Python, Node, TypeScript and every tab | Partial | 3,701 passes, 24 failures, 22 skips before. 3,700 passes, 29 failures, 22 skips with four caches withheld. All five extra failures and one extra browser-script timeout passed isolated repeats. 38 of 49 additional scripts passed per tree, with different failures. All 128 paired tab checks matched. SQL checks excluded by instruction. [Details and reruns](dead.md#matched-suites) |
| Tracked mistakes, copies, nearly identical files, repeated code | Done | Investigated the root install, 36 identical blob groups, 49 near pairs and 27,235 source overlaps. No deletion proposal based solely on similarity |
| Branches, list only | Done | 582 non-main heads. 453 linked to merged PRs, 45 closed, 52 open, 32 without a matching PR. No ref was pruned |
| Blind review of all potential SAFE paths | Done | Four caches independently withheld. Every other path matched byte for byte. Module and cookie checks and 30 Attention tests passed on both trees |

## 2. Risk and tests

| Brief item | Result | Evidence |
|---|---|---|
| Rank five with consequences, break history, change counts and measured line and branch coverage | Done | [Ranking](#ranking-before-c53) and links to source and incident records below |
| Choose first feature and pin current successful and defective behaviour | Done | Ingest won on both persistent damage and zero prior handler hits in offline checks |
| Normal, late, duplicate, incomplete, blank, missing fields, order, cross-card levels, Singapore and New York day changes and interrupted write | Done | [Case index](#run-just-the-new-tests) below. Recording driver only, no database rollback claim |
| Real defects remain executable expected failures, findings first | Done | Four separate TODO assertions alongside passing characterizations, listed first in [summary.md](summary.md). No fix applied |
| At least 15 deliberate changes, one per isolated copy, old vs new | Done | [All twenty trials](#deliberate-changes). Six caught before and twenty by the new tests |
| Offline, existing runner, exact command under two minutes | Done | `node --test tests/c53_ingest.test.mjs` in the tests checkout. Each of three time-zone runs finished in under eight seconds. A separate repeat with the network and SQLite guards loaded took 22.99 seconds under contention. Same 18 passes and four expected failures |

## 3. Speed

| Brief item | Result | Evidence |
|---|---|---|
| Local site with invented RPCs and pinned public files | Done | Loopback HTTP/2 and 19 public branches pinned in [snapshot.py](snapshot.py). 17 served the timed default walks |
| First load and each tab × five runs × two devices × cold/warm, medians and ranges for all six measures | Done | 640 validated observations in [four tables](speed.md#measurements-by-tab). Cold and warm at 390 px with 4× CPU slowdown, 10 Mbit/s and 150 ms, plus a 1280 px unthrottled desktop. One incomplete navigation excluded and repeated |
| Fourteen days of public scheduled workflows and responsible steps | Done | 2,549 unique receipts, 630 completed scheduled runs across 20 workflows. Kept missing, pending, cancelled and deliberate waits distinct |
| One slowest wait and exactly three small changes, each with ready diff, measured effect, risk and undo | Done | Seasonality at 5.54 s cold on mobile. [Three changes](speed.md#three-measured-changes), all applied and reversed in scratch. Report diffs reproduced the timed variants byte for byte. Recovery checks passed |
| Independent repetition of the three savings | Done | 30 separate arms in a second harness, five pairs per change. Treatment order, wins and disagreements in [speed.md](speed.md) |

## 4. Documentation

| Brief item | Result | Evidence |
|---|---|---|
| Return guide, picture, locations, daily sequence, local use and tests, safe changes, recovery and pointers | Done | 120 lines in the [new README](https://github.com/mayank201181/Claudemacrotrades/blob/644791486ec557dedef04e347526511f9c51ea78/README.md) |
| Move and map every paragraph, correct stale claims against code | Done | 102 entries, 299 nonblank source lines exactly once. Evidence and external-only claims are identified in the map |
| STATUS proposal within 200 lines, list of moves, no edit | Done | [Line-by-line plan](#bringing-status-back-under-200-lines) below. 4,300 to 182 with 18 spare |
| Execute every README command and check its links and paths | Done | Ten command lines run. All 52 local links, the loopback URL and 74 command path matches checked |
| Live availability of the inherited web references in companion pages | Partial | All six carried forward and compared. Two 503 responses, three proxy refusals and one signed-in view left alone. None appear as web links in README |

## 5. Interface

| Brief item | Result | Evidence |
|---|---|---|
| Walk tabs, subviews, gates and share views at 390 and 1280 px, then match to code | Done | All 31 primary entries, 12 share routes and two signed-in shortcuts. First walks had 237 and 244 checkpoints. See [route counts](#counting-controls) below |
| Catalogue all kinds of control, one row per distinct choice | Partial | [CSV](buttons.csv) covers 584 source sites and 1,538 choices. 54 choices were found only in code. Conditional runtime values can add destinations |
| Verify activation, destination and repeat behaviour for each | Partial | 1,167 direct actions, 329 activated twice in the walks. 76 visible without activation, 50 disabled, 43 with effect unconfirmed. Additional gate checks below |
| Internal, external and robot-blocked targets | Partial | No missing known internal target. One HEAD for each of 104 distinct public links. 15 responded, 89 inconclusive, 4 other destinations unseen. No confirmed 404 or 410, no explicit robots block |
| Failure, timeout, 401, 403, 503, empty, malformed JSON and held read | Partial | Eight conditions on all 31 primary entries, 22 access rows and 14 view URLs at both widths. All 277 rows with recorded requests have a result for every mode and width. Some results use the same handler, request family or parent view. [Counts below](#how-to-read-the-failure-columns) |
| Clear messages, recovery and remaining Loading states | Partial | 26 initial views per width still showed Loading at 31 seconds. Trades hid it. Retry and secondary results vary by control. 89 rows marked message not checked |
| Keyboard access and names | Partial | All 37 shortcut variants tested. 878 direct key trials by control, 866 with an event or change. 20 arrow-only and 18 unnamed rows. Remaining reachability includes focus and code checks |
| Login, creation, name, code, incorrect credentials, no network, expiry and sign-out | Done | 246 primary gate cases, 123 per width. Six missing-key prompts per width. Extra state checks and native double clicks. Synthetic accounts only |
| Worst first, steps, screenshots, messages and ready diffs | Done | [B1 through B9](buttons.md), 19 named screenshots held outside Git. All nine reproduced independently. Trial results and limits below |


### What was not done

| Item | Result | Reason |
|---|---|---|
| Database-backed cases and proof of commit or rollback | Not done | The brief rules out SQL, including local SQLite. [The exclusions](dead.md#replay-the-omission-test) apply on both copies. The ingest tests record requested operations |
| Confirmation of private users of a file or stored function | Not done | A Git checkout cannot observe deployed pins, copied jobs, pasted code, grants or cron. Candidates remain CHECK OUTSIDE where that matters |
| Live authentication, real shares, private captures or external writes | Not done | All access observations are local. No credentials or production data were requested |
| Physical-device gestures or screen-reader announcements | Not done | Both widths used Chromium. Keyboard dispatch and accessible names were inspected. A real device or assistive technology could give a different result |

No requested draft or report file was omitted. The partial rows above identify checks that could not be established for every case. The nine interface diffs and three speed diffs were tried only on throwaway copies. They are proposals in Markdown.

### Counting controls

The [CSV](buttons.csv) uses the source location, area and choice together as the identifier. The same template can generate many controls. Repeated records using the same handler and choice count once. A selector or menu can have several choices and more than one control can link to the same address. The numbers in the two columns below answer different questions.

| Unit | Count | Interpretation |
|---|---:|---|
| Source locations | 584 | Creation sites, handlers for shortcuts, gate checks and routes |
| Source locations seen in the browser | 534 | 50 conditional sites remained unseen |
| Choices at 390 px | 1,466 | 2 seen only on the phone |
| Choices at 1280 px | 1,482 | 18 seen only on desktop |
| Both widths | 1,464 | Same logical choice |
| Either width | 1,484 | Union of the two browser sets |
| Additional code-only choices | 54 | 50 unseen sites and 4 additional variants |
| **Total choices** | **1,538** | 305 reference one or more fault groups, including affected families |

The inventory includes 1,033 buttons, 130 disclosures, 127 links, 72 select choices, 47 inputs, 5 forms and 30 clickable column headings. Chips and toggles are counted by their HTML element. Other rows include shortcuts, gates, rows, cells, charts, text targets and URL views.

| Browser evidence | Phone | Desktop | Either | Both |
|---|---:|---:|---:|---:|
| Clicked, pressed or submitted | 1,111 | 1,164 | 1,167 | 1,108 |
| Actual second activation in the walk | 310 | 325 | 329 | 306 |
| Key sent directly | 824 | 871 | 878 | 817 |
| Key produced an event or a visible change | 812 | 859 | 866 | 805 |
| Keyboard shortcut | 37 | 37 | 37 | 37 |
| Gate or owner list | 22 | 22 | 22 | 22 |
| View URL | 14 | 14 | 14 | 14 |
| Link address inspected | 118 | 118 | 118 | 118 |

These rows overlap. A keypress may also trigger a click. The direct keyboard line excludes checks copied from a representative row, shortcut-only entries and filling a field before submitting. Focus or a tab stop alone does not prove that Enter or Space activates the right action. The repetition check distinguishes a second activation, redraw, disabling, hiding or a still-available control. `second_press` records 107 unexercised entries. An observed change to the page does not establish that a number or external write is correct.

**Destinations.** The external log uses one request per distinct actual public address. 106 link rows shared the 104 public URLs. 15 returned 200. Of the other 89, the proxy rejected 85 CONNECT attempts, one 403 had a transport error, two returned 503 and one 405. None explicitly identified robots or returned 404 or 410. Inconclusive checks remain unverified. The sheet uses the host and a short address hash. 4 conditional link addresses never appeared. No request was made to a fictional link, an object URL or a private share. Internal page and route matches were checked locally.

### How to read the failure columns

A gap means a mode or width says `not exercised`, `no sample` or `not run`. A complete row may contain an explicitly identified same-handler, same-request or parent sample. It does not establish that every button was pressed in every state. Local actions with no observed request have no transport result to check. The counts overlap. The table counts missing evidence by **row**, including a gap at just one width.

| Scope | Rows | Any gap | All eight absent | Offline | Timeout | 401 | 403 | 503 | Empty | Bad JSON | Held |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All rows | 1,538 | 90 | 89 | 89 | 89 | 90 | 90 | 90 | 90 | 90 | 89 |
| Initial views | 31 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Gates and access lists | 22 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| View URLs | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Recorded a request | 277 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Secondary reads | 172 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

**How much was tried on the control itself?** The secondary group includes controls with a mix of direct and parent observations, and templates that use a sample from the same handler. 91 rows have at least one direct observation and 69 have direct observations for both widths in all eight conditions. The remaining entries use other evidence. Expand each of the 172 rows into two widths and eight conditions to see the difference.

| Secondary measurement | Width and condition pairs |
|---|---:|
| Direct on this control | 1,176 |
| Sample of the same handler or the same request family in the same tab | 1,573 |
| Parent view with the relevant calls | 3 |
| Missing | 0 |
| **Total** | **2,752** |

A single sample can give a whole row a sample label. Read the individual cells for the split. Another 2 rows are marked `parent sample, same calls` throughout and sit outside this secondary group. Across the whole inventory 922 actions showed no request, 76 were judged local from code and 84 controls were not activated. The trials do not establish server-side effects, private access rights or the usability of every response.

**What is still untested?** In 89 rows there is no transport evidence in any mode. Of those, 33 were visible without activation, 50 were disabled in the fixture and six appeared only in code. Another code-only control, [Show post](../../site/posts.js#L87), has a [15-second fallback](../../site/posts.js#L9-L46) but lacks the five HTTP and content outcomes. None of these 90 rows recorded a request. Some of the other choices seen only in source have local actions or handlers with sample evidence. A conditional link could resolve differently with a real record.

To check the secondary reads, the fresh-page pass attempted 33 actions in each of 16 width and fault combinations. Of 528 attempts, 491 sent the intended call. A targeted pass sent 70 of 72. The final 17 focused checks all recorded calls, including the 16 Trend refresh conditions. These numbers count attempts. The table above counts the chosen evidence per control, after repeat checks and matching. All 26 distinct missing public fixture paths were eventually served from the pinned cache.

Run `python3 research/c53/control_counts.py` on the report checkout to reproduce these counts without a browser or network. The per-row diagnostics are in [buttons.csv](buttons.csv). All 496 primary tab openings reached the intended view across both widths and eight failure modes. Four Trades opens had not logged a call when first sampled. In those cells the sheet uses the follow-up pass that did record a call. That pass covered all 18 Retry-bearing views per width and condition, with reactivation where a Retry button was visible. Two empty-body dashboard checks raised an uncaught error in Countries, one per width. The empty visitor and access lists also produced errors in the separate state checks, covered by B1.

The 14 route variants include 224 post-entry observations across both widths and eight conditions. The gate and route checks used invented names, wrong codes, a short code, rejected credentials, a locked response, interrupted requests, saved sessions and both accepted and rejected reads. Double pressing Sign in, Create password, the access name and code sent two requests per button. The checks count browser requests, not attempts stored by the server. Revoke, Allow and Sign out each sent one. All 27 selectable destinations on a full share were also checked by the second reviewer. The two extra signed-in entries in the route count are Analogs and History. A saved tab disallowed under a share is the separate B6 case.

### Independent check of B1–B9

A second reviewer reproduced all nine fault groups at **390 × 844 and 1280 × 841**. The two reviewers agreed wherever their checks overlapped. The reviewer received scenarios without findings, used a separate loopback Chromium 156 harness on `42c1062` and froze observations before reading `buttons.md`. Fictional sessions, intercepted replies and public snapshots tested browser behaviour only. Server effects and proposed fixes fall outside this check.

| Fault | Independent observation at both widths | Differences or limits |
|---|---|---|
| B1 | Each Revoke or Allow double click sent one write. Offline, 403 and unchanged readback silently collapsed the list. Empty list reads threw. | Changed readback reversed the action. Phone setup needed a second run. |
| B2 | Name and code sent duplicate calls. Blank names got no feedback. Short codes stopped locally. Mismatch allowed retry. Offline said inactive. Pending access exposed 11 controls. | Both share indexes said inactive on 401, 403 and bad JSON. The reviewer did not test network loss on those indexes or the lock threshold. |
| B3 | Index 401, 403 and offline blamed the allow-list. Empty success reached the feed. Rejected refresh returned to Login. Login buttons duplicated calls. Empty replies exposed parser text. Failed logout reopened the desk. | The reviewer held the index. The repeat omitted held refresh, malformed index JSON and empty error objects. |
| B4 | **26/31** views per width displayed Loading after advancing page timers 31 seconds. Trades hid progress. Health, Movers, Watch and Analogs showed unavailable. | All 62 visits held a read. One page per width took 140 seconds total. |
| B5 | Offline, 401, empty and malformed replies hid Retry on ITD and YTD. Enter retried from the list. | Failed YTD kept ITD highlighted. |
| B6 | Saved `debates` opened a blank full share with no selection. | The reviewer seeded the saved tab and approval. Gate completion was checked separately. |
| B7 | Fifteen targets across the 12 listed tabs required a pointer. The Trades filter and Trend grid row accepted keys. | On desktop the Asia flows row centre opened a nested history dialog. Its label isolated the row action. |
| B8 | One opening brace exposed parser text on all 11 tabs. Hybrid, Vol and Seasonality offered Retry. | Studies and Themes also showed the raw 503 reason. |
| B9 | Both date selectors, three other selectors and four forms lacked names. Previous and next had arrow names. | All five form inputs had names. |

### What happened when the nine drafts were tried together?

Each of the nine diffs in [buttons.md](buttons.md) passed `git apply --check` individually on the pinned tree. They also applied in order in a throwaway copy. The 20 resulting files matched the browser trial byte for byte. All 19 changed scripts parsed, including the History module. The browser used this copy and the same fictional inputs. [Two speed proposals touch the same lines](speed.md#patch-boundaries). None of these changes is in a live file in any of the drafts.

- **B1, B2, B3 and B6.** At 390 px, 38 gate cases and nine additional states finished without uncaught page errors. The four double submissions sent one request apiece. A short code sent none. Incorrect credentials, a rejected index, an unconfirmed change, a failed logout and a stalled read produced distinct messages. A blank or rejected share index stayed out of the desk. A saved owner-only selection fell back to News. The unchanged access readback no longer implied success.
- **B4, B5 and B8.** At 390 px, all 31 initial views selected the correct tab for each of a network failure, malformed JSON and held reads. All 93 left Loading. None showed raw syntax errors in the sampled messages. In each pass, 18 of the 31 exposed a Retry button. Other pages gave different recovery instructions or a status. There were no uncaught page exceptions. This is a check of visible failure handling, not the content of a live response.
- **One slow redraw.** One subsequent change from Trades statistics to the list still showed progress at the first sample of the held-read walk. To isolate it, hold only `dash_trades`. Open Trades, switch to the list, YTD, ITD and the list again. For each action, wait for the request, advance browser time 31 seconds and allow the view to settle. All ten actions across 390 and 1280 px showed progress and then one visible error with Retry. There was one read per action. After restoring the mock, Enter on Retry restored the list at both widths. This repeat does not exclude a race when several reads are pending.
- **B7 and B9.** Enter triggered clicks and changed the visible state in all 29 row, sort and detail samples, 14 at each width plus one phone History curve. Five more phone History shortcuts changed the view. The phone walk across News, YouTube, Countries and Seasonality found names on all 267 observed choices, including both date pickers, both direction buttons, both Countries selectors and the commentary date. The four form names are explicit in the diff. Screen reader announcements, real touch hardware and every conditional state remain unverified.

To repeat the spot checks, use the setup below with `C53_SITE` pointing to the patched scratch copy and a separate `C53_OUT`. Set `RUN=renet ONLY='^(hold|bad|offline)-390'` for the walk, `RUN=rekeys HISTORY_FULL=1 ONLY='^(row-|history-390)'` for the keyboard script and `RUN=relabels ONLY='^ok-390' TABS='themes|youtube|countries|seasonality'` for the name check. The full gate and state scripts include the scenarios above.

### Replaying the controls audit

Use the speed replay's `$W/before`, public cache in `$W/data`, SDK in `$W/supabase.min.js` and the same Node, Playwright, Chromium and Python installations. Use a new output directory outside the checkout. Chromium intercepts every HTTP request, including popups. The SDK hash is checked. No credentials or live dashboard calls are needed. All sessions, names, codes, private replies and History data are invented. Some probes reuse a renderer with fresh navigation, cleared storage, cookies and new route state. The gate and recovery passes can inline local classic scripts. Attribution adds source markers only in the intercepted response. No site file changes.

```sh
B="$PWD/research/c53"
export C53_SITE="$W/before/site" C53_CACHE="$W" C53_OUT="$W/buttons" CHROME=/usr/bin/chromium
mkdir -p "$C53_OUT"
node "$B/button_routes.cjs" >"$C53_OUT/definitions.json"
RUN=walk ONLY='^ok-' node "$B/button_walk.cjs"
RUN=network ONLY='^(?!ok-)' node "$B/button_walk.cjs"
RUN=realgates node "$B/button_gates.cjs"
RUN=gate-extra REUSE=1 ONLY='^(allow-|logout-|revoke-403-1280|session-(ok|offline|timeout|503|bad|empty)-)' node "$B/button_gates.cjs"
RUN=states-extra REUSE=1 BUNDLE=1 node "$B/button_states.cjs"
RUN=keys HISTORY_FULL=1 node "$B/button_keys.cjs"
RUN=keys-check HISTORY_FULL=1 ONLY='^attention-(390|1280)' node "$B/button_keys.cjs"
RUN=press KBD=1 PRESS=1 HISTORY_FULL=1 ONLY='^ok-' node "$B/button_walk.cjs"
RUN=revisit MORE=1 HISTORY_FULL=1 ONLY='^ok-' TABS='themes|attention|deepdive|questions|comparison|positioning|history|technicals|cftc|seasonality' node "$B/button_walk.cjs"
RUN=recovery RETRY=1 REUSE=1 BUNDLE=1 ONLY='^(?!ok-)' TABS='themes|grok|youtube|podcast|substack|voices|review|questions|olderpages|comparison|deepdive|history|hybrid|vol|analogs|technicals|seasonality|trades' node "$B/button_walk.cjs"
RUN=view-content REUSE=1 CONTENT=reselect node "$B/button_gates.cjs"
RUN=gate-check REUSE=1 CONTENT=1 ONLY='^(content-grok-hold-390|content-history-bare-401-1280)$' node "$B/button_gates.cjs"
RUN=reads SAMPLE=1 HISTORY_FULL=1 ONLY='^offline-390' node "$B/button_reads.cjs"
RUN=reads-extra BATCH=1 SAMPLE=2 WIDE=1 HISTORY_FULL=1 node "$B/button_reads.cjs"
RUN=follow MORE=1 REMAIN=1 PRESS=1 KBD=1 HISTORY_FULL=1 ONLY='^ok-' TABS='themes|movers|attention|asiaflows|countries|history|trend|hybrid|analogs|technicals|trades' node "$B/button_walk.cjs"
RUN=focus FOCUSED=1 PRESS=1 KBD=1 ONLY='^ok-' TABS='vol|technicals|movers|podcast|substack' node "$B/button_walk.cjs"
RUN=local FOCUSED=local PRESS=1 KBD=1 ONLY='^ok-' TABS='asiaflows|hybrid|analogs|technicals|seasonality' node "$B/button_walk.cjs"
DETAIL=1 REUSE=1 HISTORY_FULL=1 node "$B/button_reads.cjs"
TARGETED=1 DETAIL=1 REUSE=1 HISTORY_FULL=1 node "$B/button_reads.cjs"
RUN=reads-more BATCH=1 WIDE=1 REFRESH=1 HISTORY_FULL=1 node "$B/button_reads.cjs"
python3 "$B/button_links.py" >"$C53_OUT/candidates.txt"
python3 "$B/button_sheet.py" >"$C53_OUT/buttons.csv"
```

Populate additional public JSON files seen in `miss` arrays with `python3 "$B/snapshot.py" "$W" branch/file.json` and rerun the affected walk. The cache records pinned branch versions. Our initial phone walk had four fixture misses on three files. The expanded phone pass had 28 on 18 files, and each alternate walk missed the same one additional Technicals file. All 22 distinct files were later served from the cache, including the Technicals file on a second phone walk. That phone walk found another seven misses on three files. The final desktop pass served all three but found one more missing Technicals file, which was then cached. A separate desktop picker check served that last file. In total, the browser loaded all 26 distinct files from the cache on subsequent passes. The CSV flags earlier fixture failures on the affected actions. A later response for the same file does not verify each action or both layouts. An issued request proves dispatch only. Fixture 404s are not site defects. Date-sensitive controls, asynchronous navigation, cached data and the time a public file first became available can change observed row counts.

The commands consolidate focused repeats of restore, sign-out and pressing Escape on Watch. One repeat skipped dates already sampled through the same chart handler. The focused pass isolates Movers bands, Vol sorting, Technicals asset groups and in-page jumps on two feeds. A second pass isolates the multi-asset inputs, scenario filters and additional choices in Technicals. Actions from both are matched by control identifier without replacing the initial navigation. The two passes added first activations for 24 previously visible choices and updated the evidence in 40 rows. No new request type or public link was needed. The detail pass attempts 33 actions on a fresh page per width and mode, starting with search scoped to one tab. The shorter targeted pass enters selected tabs before other tabs can populate their caches. Refresh rechecks Trend, retries layout switches that failed to dispatch on the first pass and selects the last missing Technicals asset through the picker. In the batched run, a visible control is exercised again for the next fault until the expected request is absent. Reselected share pages undergo the same gate only once. Fresh navigation covers index-gated routes. The sheet separates hand-picked and batched injections from same-handler, same-request-family and parent samples. A sample cannot prove another control's wording. The secondary warning check looks for newly visible error words. An unchanged message can go undetected, and a common word can match other copy. The hold column advances browser page timers 31 seconds. Timeout is a rejected transport request. Other failure columns mean offline, 401, 403, 503, HTTP 200 with no bytes and malformed HTTP 200. A prompt response can still have progress text at an early sample. Focusability, actual key dispatch, and a witnessed event or DOM change are separate. A DOM change alone cannot prove the result correct.

The address list is offline. On a new audit only, review it for public destinations and run `python3 "$B/button_links.py" --check "$C53_OUT/approved.txt"` before the last command. The local ledger skips previously checked addresses. One HEAD per unique public address, no retries or redirects. The sheet identifies an address by host and a short SHA-256 prefix. A block, timeout, service error or unsupported method does not establish a dead link.

Code counts creation sites in templates and helpers, registered shortcuts, gate checkpoints and URL variants. The browser counts observed choices by handler and context, including stable sort keys and individual public destinations. Repeated data rows using the same handler count once. Code-only paths include transient states, download helpers and conditional choices of a template otherwise seen. The extra conditional variants expand the count without adding new creation sites.

## What can overwrite a good number?

**Test the message and book writer first.** A single accepted copy can change the stored header, cards and marks, or the tested ideas and odds. It changed most often among these five paths. The existing offline tests never entered the handler. New ideas are paused. Corrections and incoming editions still use this code.

### Four faults reproduced with invented inputs

The first probe changed only the placement of a forward label. It changed the parsed prices, so the next checks followed the values through the real handler to the write request. These are possible effects in the checked-in code. No production record was inspected or changed. Each fault has a passing characterization and a separate, runnable expected failure in [the new test](https://github.com/mayank201181/Claudemacrotrades/blob/4ebb4b791ecfc56e99032755f40781576a0267d3/tests/c53_ingest.test.mjs).

| Risk | How to repeat it | Evidence under `supabase/functions/` | Expected failure |
|---|---|---|---|
| Wrong levels under a valid ID | Add a third `#` to the second ledger heading. Its metadata changes the first card's proxy and levels. | `_shared/parse.ts` lines 476–488 keep the last card active when a heading fails to match. Test 19 checks what reaches the writer. | 3 |
| Older mail can close a newer open card | Send an open listing at 59 seconds past the minute, then an earlier closed listing from second 1. Both become the same minute. The older listing takes the update path. | `dash-ingest/index.ts` lines 205–207 discard seconds and accept ties. Lines 232 and 251 allow a change from open to closed. Test 20 also checks the previous minute. | 21 |
| An empty replay can clear a complete edition | Send a full message, then replay the same ID and subject with an empty body. The writer requests a blank parent plus removal of the email lines, odds and scorecard when that ID is current and there is no ledger. | `_shared/parse.ts` lines 213–219 and `dash-ingest/index.ts` lines 43–59, 124–145. | 10 |
| A forward can be marked on the wrong basis | Put the NDF label after a separator with the spot reference present. The parser records the forward flag and the reference but leaves all three levels on the forward. A parenthesized label works. | `_shared/gemini.ts` lines 329–345 use two different tests for the same qualifier. The marker consumes the stored levels directly at `dash-mark/index.ts` lines 304–309. Test 19 checks the outgoing row. | 5 |

### Ranking before C53

I prioritized writes that can persist a bad value and paths that can present it as current. The order weighs impact and recorded failures first, then change volume and coverage. These priorities are judgments. Counts are non-merge commits touching the measured production files through `42c1062`, all time and since 1 December 2026 Singapore time. A commit can touch multiple paths.

| Rank and feature | Damage and evidence | Commits, all / Dec | Lines hit | Branches hit |
|---|---|---:|---:|---:|
| 1. Mail and book ingest | Can replace stored rows. [History lines 170, 185](../../docs/history.md#L170-L185) record adjacent-card leakage and a non-atomic writer. Fixes #715 and #900 address split messages and false closures. | 37 / 20 | 590/940 (62.8%) | 729/1,247 (58.5%) |
| 2. Hourly marks | A missed stop or stale mark can change reported R. [History lines 185–189](../../docs/history.md#L185-L189) record the missed fill hour, wrong session dates and worker timeouts. Commit `ef5b66e` blocks delayed marks. | 21 / 8 | 794/925 (85.8%) | 1,108/1,420 (78.0%) |
| 3. Trend calculation and close selection | A run can look successful with stale prices. [History line 195](../../docs/history.md#L195) records three failed November runs. Commit `998017b` keeps the last usable run and reports gaps. | 11 / 2 | 628/832 (75.5%) | 589/994 (59.3%) |
| 4. Private Technicals charts | Reading a different build or an unauthorized shard can expose the wrong series. Commit `32386ba` checks bar parity and access, `abd9fd0` adjusts the writer identity and #285 adds the scan gate. | 11 / 11 | 204/321 (63.6%) | 227/358 (63.4%) |
| 5. Private History publication and reads | A bad index can displace the last good archive. #429 withholds quarantined observations and #453 applies release clocks. Conditional writes in `site/lib/history-store.mjs` lines 337–375 and broad tests reduce the risk. | 11 / 11 | 354/363 (97.5%) | 657/699 (94.0%) |

The commit totals include new features. A guard in Git history alone does not prove a live incident. The samples cover the writer and parser modules, marking engine, trend engine and private storage routes. Browser-only and upstream collection files fall outside these coverage denominators. [risk_coverage.mjs](risk_coverage.mjs) specifies every file and test. Istanbul counts lines with executable statements and branch alternatives after Node strips types in a scratch copy, including untouched code in the denominator. **213 existing checks passed** across 26 files under `supabase/functions/_shared` and `tests`. The table uses this common baseline. I excluded the two database suites and the SQLite case in `a59_order_timing.mjs`.

The nine direct C06 parser checks lift pre-C53 ingest coverage to 649/940 (69.0%) lines and 779/1,247 (62.5%) branch alternatives. The **handler itself still had zero hits** on all 174 lines and 156 alternatives. Adding C53 brings the handler to **112/174 (64.4%) lines and 71/156 (45.5%) alternatives**. The whole ingest group then reaches 775/940 (82.4%) and 894/1,247 (71.7%). These totals include the executed expected failures.

### Run just the new tests

I ran this at `4ebb4b7` on `astra/c53-tests` with Node 24.22.3. It needs no network, packages, keys or database.

```sh
node --test tests/c53_ingest.test.mjs
```

**22 ran, 18 passed, 4 expected failures, none skipped, exit 0.** The four Node `test.todo` assertions execute. Their failures appear in the output with `# TODO`. The runs took 6.29 s, 7.79 s, 6.21 s under UTC, Asia/Singapore and America/New_York respectively.

- Tests 1–5, 16–17, 19 and 22 cover adjacent cards, a truncated table row, missing levels, out-of-order sections, forward basis and the actual values passed to the driver.
- Tests 6–10, 12–14, 18 and 20–21 cover normal input, older and repeated copies, missing dates and fields, unneeded split tails, empty bodies, the ledger override, and both sides of Singapore and New York midnight in winter and summer.
- Tests 11 and 15 inject an error after the parent operation. They verify rejection, per-message boundaries and that no later writes are requested. Scripted read replies represent the stored winner and clock. No SQL is executed, so these tests cannot prove database rollback, locking under contention or row counts after a conflict. Existing database-only tests cover some of these separately, including `ingest_db.test.ts` lines 38–53 and `gemini_db.test.ts` lines 48–54. They were left unrun.

### Deliberate changes

**New tests caught 20/20 changes. Existing offline checks caught 6/20.** The new tests added 14 catches. Change 6 initially survived both suites. I added test 22 for per-card text and repeated all twenty trials against the final tests. The count applies to these specific changes.

[risk_mutations.py](risk_mutations.py) copies pristine sources into a separate directory for each change, asserts a unique substitution, runs the 85 existing checks in the seven shared TypeScript suites that import the ingest modules and the 22 new checks separately, and rejects changes in test counts. A second pass includes the nine direct parser checks in `research/c06/feeds.test.cjs`. The old column combines those 94 checks. The four expected failures never count as catches. A dash means that suite missed the change. Old failures give file stems under `supabase/functions/_shared/*.test.ts` and line numbers, or the C06 file. New failures give test numbers in declaration order.

P and G refer to lines in `_shared/parse.ts` and `_shared/gemini.ts`. H refers to `dash-ingest/index.ts`. All three paths are under `supabase/functions/`. Changes 10, 15 and 18 test the exact requested operation. They do not model database semantics.

| Break | Change in scratch | Old failures, file and line | New failures, test number |
|---|---|---|---|
| 1 · P221 | Accept part 2 of a split edition | parse 157 | 8 |
| 2 · P143 | Accept dates normalized into another month | — | 8 |
| 3 · P562 | Let an undated book replace a dated one | audit_a14 147 | 13 |
| 4 · P564 | Compare hours without leading zeroes | audit_a14 147 | 13 |
| 5 · P484 | Reverse the order of parsed cards | parse 31, 73, 93 | 1, 22 |
| 6 · P522 | Stop recognizing the thesis field | — | 22 |
| 7 · G155 | Let card text continue into the next row | gemini 46, 269, 354 + C06 feeds 91, 303 | 17 |
| 8 · G331 | Reverse the sign of the spot adjustment | gemini 46, 204, 221 | 4 |
| 9 · H135 | Reverse the current-message ID match | — | 6, 7, 9, 11, 18 |
| 10 · H130 | Reverse the timestamp guard in the outgoing operation | — | 6 |
| 11 · H139 | Ignore higher-priority ledger lines | — | 7 |
| 12 · H139 | Only clear old email rows when a trade block is present | — | 9, 18 |
| 13 · H141 | Swallow a failed child operation | — | 11 |
| 14 · H86 | Share one transaction across a thread | — | 6, 8, 9, 11 |
| 15 · H20 | Drop the per-message advisory lock request | — | 6, 7, 8, 9, 11, 12, 13, 14, 15, 18, 19, 20, 22 |
| 16 · H286 | Use UTC for the book day | — | 14 |
| 17 · H294 | Bypass the older-book guard | — | 13 |
| 18 · H296 | Allow a late mark to replace a stored mark | — | 13 |
| 19 · H207 | Reverse the comparison with the stored feed clock | — | 20 |
| 20 · H26 | Keep the admin block in the raw copy | — | 6 |

In two earlier broad trial runs the unrelated one-second timing check at `_shared/yahoo.test.ts` line 26 failed under contention. It passed in the unmodified baseline and is outside the ingest comparison.

For reproduction from the tests checkout, copy both scripts from the report into a scratch folder. Put `istanbul-lib-instrument@6.0.3` and `istanbul-lib-coverage@3.2.2` beside the coverage script. Run `npm ci --ignore-scripts` in the two scratch folders containing copies of the lockfiles and package manifests under `<deps>/site` and `<deps>/tests`. Run `node <scratch>/risk_coverage.mjs <scratch> <deps>` and `python3 <scratch>/risk_mutations.py <scratch>`. Pass the directory printed by the latter to `python3 <scratch>/risk_mutations.py <run-directory> <deps>`. This audit setup is separate from the single offline test command above.

## Operating guide and verification

[The README in #1187](https://github.com/mayank201181/Claudemacrotrades/pull/1187) has 120 lines. All 299 nonblank lines of the old file occur exactly once in the 102 entries of the [paragraph map](https://github.com/mayank201181/Claudemacrotrades/blob/644791486ec557dedef04e347526511f9c51ea78/docs/readme_map.md). Its evidence column identifies corrections, including News vs Themes, the public data branches and private routes, and where an archive omits an instrument. Historical measurements, installed private copies and third-party terms cannot be proved by the source tree alone. The map flags those boundaries.

All ten shell lines ran in an isolated setup, using the README's commands. The local server returned the exact checked-in index, setup created a working Python environment and both locked Node installs, and the four checks gave the following results.

| Check | Result |
|---|---|
| History accuracy, pytest | 130 passed |
| Shared TypeScript | 147 passed |
| Dashboard, top-level JS glob | 204 passed, one optional contract replay skipped without a data file |
| Movers | Passed at 320, 390 and 1280 px |

[verify_readme.py](verify_readme.py) checks file destinations, line ranges, heading fragments, command paths, map coverage and the actual local URL. Run `python3 research/c53/verify_readme.py /path/to/readme-tree --prepared /path/to/prepared-checkout` with the prepared checkout next to its virtual environment. The checker never executes arbitrary Markdown. Two checks, including a rendered GitHub Markdown heading check, found 52 local links in README and 483 across the five files. All 74 command paths resolved, counting globs. There are no public external links in the new README.

The six inherited web addresses in the longer references match the original. A single HEAD at each public address on 27 Dec, 10:17 UTC, gave 503 from BIS and EIA and proxy refusal before reaching Vercel documentation, EODData and RBNZ. Reachability is unresolved for those five. The signed-in History URL was checked against its route in source only. No production sign-in or retry.

## Bringing STATUS back under 200 lines

Proposal only, based on `42c1062`. Leave `STATUS.md` in place. Its 4,300 lines include 33,854 characters on line 9 alone and 162 entries under Open items, including completed and superseded work. The aim in lines 3–7 is a handover a reader can use today.

| Current lines | Keep in STATUS | Proposed destination for the detail | Illustrative lines kept |
|---|---|---|---:|
| 1–10 | Purpose, last checked time, date of next review | Dated updates from line 9 to `docs/history.md`, matching existing entries by date and PR to avoid repeats | 6 |
| 11–25 | Where the desk runs, what is private and the present operating mode | Retired two-book schedule to `docs/history.md`. Use items 134, 141 and 153 for the current handover | 9 |
| 26–47 | Active services, installed revision, next due time, rollback reference | Deployment history and old pins to a new `docs/deployments.md`. Check manual installs separately | 19 |
| 48–145 | Morning critical path, weekly jobs, explicit pauses and restart dates | Full schedule, task references, backups and one-shots to a new `docs/schedules.md`. Keep sensitive identifiers in the private task inventory. Send concluded experiments to `docs/history.md` | 31 |
| 146–152 | Reminder to compare private copies and check output dates | Script-to-project mapping and verification steps to `docs/feeders.md` | 4 |
| 153–246 | Current rule decision, as-of date, next review and link to the authority | Superseded 9 Dec snapshot and review dates to `docs/history.md`. Item 141 supersedes the counts. Keep proposal text in `supabase/rules/` distinct from the active database record | 6 |
| 247–289 | Current spec version and open discrepancy, if still applicable | Version-by-version narrative to `docs/history.md`. Leave the authoritative document in private storage | 4 |
| 290–4122 | Actionable decisions and deadlines, one line each with owner, next check and link | Split as below. Preserve stable references for every old entry | 78 |
| 4123–4216 | Only decisions still governing a current exception | Link each dated decision to its event in `docs/history.md` or its existing PR | 5 |
| 4217–4226 | Keep the guardrails visible | Cross-link `docs/allowed.md` without changing permissions | 10 |
| 4227–4300 | Essential handover, review and verification links | Operating recipes to a new `docs/operations.md`, verification to `docs/verify.md`, applied migration history to `docs/deployments.md` | 10 |
| **Total** | **182 lines including section headings, leaving 18 for growth** | | **182** |

**Open items.** Preserve a lookup by original id, title and starting line in a new `docs/open_items.md`. Three ids repeat (0c at 291 and 349, 61 at 1781 and 1794, 87 at 2511 and 2531). Distinguish both entries in each pair before updating references. Keep unresolved actions in that register even when the top page links only the nearest decisions.

- 291–1808 cover earlier reviews and builds. Send closed dates to `docs/history.md`, the freshness rule at 357 to `docs/verify.md`, pinning at 483 to the deployment notes and rule questions to the register.
- 1809–3269 cover repairs, coverage and interface work. Route health and dispatch details to `docs/desk_health.md`, shared inputs to `docs/closes.md` and `docs/bundle.md`, research to `docs/codex_research.md` and completed changes to the history log.
- 3270–3914 cover the change of daily format, Movers, alternative runs and experiments. Keep the current pauses and dates visible. Link the scanner and historical work to `docs/movers_scanner.md` and `docs/movers_history.md`. Preserve the trial spend record under item 138 until references from `docs/allowed.md` can be reconciled.
- 3915–4122 cover the latest decisions. Carry forward the rule review, outstanding first-run checks and external dependencies. Route Watch details to `docs/next2days.md` and completed rollout notes to the history log.

**Reconcile before moving.** The plain-text book warning at 32 predates the UTF-8 fallback in `scripts/apps_script/Code.gs` lines 55–63. The 08:20 banner at 38 predates the 10:00 logic and pause exceptions in `site/app.js` lines 358–378. The next migration number at 4298 is stale because the tree already contains 057 through 062. Presence in the tree does not prove installation. Recheck against a fresh main, preserve inbound references from prompts and weekly readers, and compare the old and proposed list of unresolved decisions before any later edit.
