# C06 verification record

**The raw starting point was not green.** At `6ca027b` the main Python run returned 1,351 passes, 19 subtests and four failures. Three History tests still expected the previous workflow layout and upload rule. The PSE weekly test requested XPHS, absent in the general environment’s holidays 0.110. The Hybrid renderer separately targeted a retired disclosure element.

The baseline replay used the following corrections with application code unchanged.

- [History fixture](https://github.com/mayank201181/Claudemacrotrades/commit/6e34a04) isolates the receipt shell. The test still forbids generic exports and allows one explicit success-only Seasonality path. This does not dispatch the workflow.
- [Hybrid renderer](https://github.com/mayank201181/Claudemacrotrades/pull/605) exercises the sortable rows, expansion and mobile states on the real published edition. The old disclosure selector cannot exercise that view.
- The Asia workflow pins holidays 0.111. The separate Asia test run uses the same package version. No production dependency, job or schedule changed.

[Baseline results](baseline_tests.csv) and [combined results before A69](integration_tests.csv) cover the same application suites and include the individual public renderers. These runs passed 1,338 general Python cases plus 19 subtests, 17 separate Asia tests, six bundle tests, the standalone pack, 313 Node tests, nine share checks, six Trades checks, generated Analogs, public Hybrid and Vol. The latter two covered 111 and 136 assets. The earlier combined tree also passed 133 new Python tests and 70 new Node tests. Group totals overlap with these runs. Do not sum them.

**Latest compatibility run.** [Main with the fixture corrections](main_tests.csv) and [all eleven code drafts](combined_tests.csv) each passed 1,350 general Python cases and 19 subtests, 17 Asia cases, six bundle tests, the standalone pack, 313 Node tests, nine share checks and six Trades checks. The additional C06 suites passed 149 Python cases and 75 Node cases. Alt economy and study filters also passed. The [CFTC boundary tests](follow/cot_clock.json) used both public editions on a 390 px phone and the actual first release time. All 12 cases passed their expected original and corrected states. [The tested revisions](changes.csv) identify each incremental diff. [The evidence index](evidence.csv) links each register ID to its scripts and results, including tests in the corresponding draft and the separate C04 study branch.

**Workbook isolation.** An initial concurrent LibreOffice process exceeded the test timeout. Rerunning that suite alone on the baseline and the combined tree passed without extending it. Each XLSX reader checked 5,135 cells in the year fixture and 91,406 in the long fixture. CSV comparisons covered 4,035 and 65,290 cells. The data is generated locally.

**History at 390 px.** The existing `tests/history_mobile.py --registry` passed before and after with 719 catalogue identifiers. For the acquisition universe, [full_mobile.py](g9/full_mobile.py) substitutes `extensions.universe` and the C06 seed in the same fixture. Of 933 active series, 680 overlap the catalogue and 253 are additional. The two lists omit different series. [Main](g9/mobile_main.json) and [combined](g9/mobile_combined.json) pass in both mobile themes plus desktop with 13,045 simulated dates. Checks include touch gestures, nine chart horizons, source links, CSV and an XLSX containing three instruments. One concurrent replay exceeded the two-second chart or table budget. Both sequential runs passed the unmodified time limits. Treat the timings as local tests only. Run `python /path/to/research/c06/g9/full_mobile.py /output/outside/git` from each application checkout.

**Integration.** A disposable detached checkout received only the code diffs, in order G1, G2, digest, G3 through G10, using `git apply --3way`. The test checkout contained the actual shared files, including both changes to each pack reader and both sets of `site/app.js` changes. It excluded this research tree. No PR or branch was merged. The first combined review used main at `9a73870`. The latest one uses `5acdcf8`, including the separately published A69 work in #611. The [Alt compatibility receipt](g8/compatibility.json) identifies the second public edition. The four-hour Technicals sample and weekly Analogs public replay use pinned source revisions. No mark in the gated site was requested.

## Reproduce

Use the repository’s test dependencies, Python 3.12, Node 24, Chromium with Playwright, jsdom under `tests` and LibreOffice. Keep all public caches and logs outside the checkout. Downloading the publisher checks in the group pages requires public access. Replaying a later revision can yield a different vintage. The main [snapshot](snapshot.py) fetches the shared inputs. Some groups also populate extra files, as described in the ten pages and the [Countries notes](g4/README.md).

```sh
# Run from the research checkout. Use absolute paths for caches and checkouts.
export C06_CACHE="$PWD/../data"
export C06_G4_CACHE="$PWD/../c06-g4-cache"
export C06_ASIA_LIB="$PWD/../asia-deps"
python research/c06/snapshot.py
python research/c06/consistency.py
python research/c06/assemble.py
python research/c06/suites.py "$BEFORE" "$LOGS/before" --only 0 1 2 3 4 5 6 8 9 10
python research/c06/suites.py "$BEFORE" "$LOGS/before" --only 7
python research/c06/suites.py "$AFTER" "$LOGS/after" --with-fixes --spot --only 0 1 2 3 4 5 6 8 9 10 11 12 13 14 15 16 17 18
python research/c06/suites.py "$AFTER" "$LOGS/after" --only 7
python research/c06/validation.py "$LOGS/before"
python research/c06/validation.py "$LOGS/after" --fixes
python research/c06/ui/report.py "$PINNED" "$AFTER"
```

For the A69 base run `node tests/altdata_ui.js` in both trees and retain each stdout as `19.log` in the corresponding log directory. Pass `--a69` to [validation.py](validation.py). The new test file is absent at the original pin. The [UI review](ui/README.md) explains the separate 390 px cases and the 70 public files they exercise.

## Verify the review tree

[verify_delivery.py](verify_delivery.py) checks the task hash, issue and proposal ordering, required draft coverage, cited files, internal links and code scope. It also checks the exact Git index of the tested combined checkout when supplied. Fetch the study and named revisions in [changes.csv](changes.csv) first. Use a new `AFTER` folder. All diffs apply locally and no worktree is pushed.

```sh
git fetch origin astra/c04-analogs
git worktree add --detach "$AFTER" 5acdcf8128934337caf1587f83e8bf33e3eba2ce
tail -n +2 research/c06/changes.csv | while IFS=, read -r pr branch head base files added removed
do
  git fetch origin "$branch" || exit 1
  git diff --binary "$base" "$head" | git -C "$AFTER" apply --3way || exit 1
done
python research/c06/verify_delivery.py --combined "$AFTER"
```

For independent review, `python research/c06/verify_delivery.py` omits only the combined checkout check. The source locations refer to the pinned checkout. Use the original audit branch and a full Git history. In a later merged checkout the scope test would also encounter unrelated changes.

## Boundary checks

- The [C05 ledger](g1/carryover.csv) tests the existing 38 decisions. G1 only reopens changes since the specified cutoff.
- [G1 and G6](challenge/g1g6/README.md), [G2 and G5](challenge/g2g5/README.md), [G3 and G7](challenge/g3g7/README.md), [Countries](challenge/g4/README.md), [Alt and Asia](challenge/g8/README.md) and [G9 and G10](challenge/g9g10/README.md) describe independent challenges and counterexamples. Cases that survived only as conventions have presentation remedies.
- The public [trade-card and feed probe](g10/probe.cjs) uses the existing source parsers, local examples and synthetic input only. Its counts cannot establish live incidence. Existing stored records are unchanged.
- The [register](findings.csv) uses full links. The per-group inputs use `FIX` for that group’s draft, `DIGEST` for #601, `#599` for independent work and blanks for open items or proposals. File locations refer to the pin unless the entry identifies a later change. All evidence paths are repository-relative or relative to the corresponding group or challenge directory.
