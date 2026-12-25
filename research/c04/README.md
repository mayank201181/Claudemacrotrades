# Historical analogs · C04

Start with [the risk scenarios and what would change the reading](phase5/synthesis.md). [The study](study.md) gives the main conclusions, prior research and missing histories. [The definitions](definitions.md) explain how an episode qualifies.

**[Download the phone edition](phase5/brief.html)** and open the file locally. Tap a scenario count row to see the individual histories. The date picker isolates an episode. The adjacent menu switches between markets, the economic inputs, company spending, policy events and calendar comparisons. [The chart index](phase5/brief_index.csv) traces each line to its full source book.

**[Inspect a particular year](phase1/spx_years.md)** to see how its closest SPX date ranks in the unrestricted search. The [year browser](phase1/spx_years.html) supports every daily length, the latest turn and all three distances.

**[Compare two dates](phase5/companions.html)** in the cross-market book. Tap **Compare two dates**, choose any two SPX dates and select a market with data for both. Use **Hide continuation** to inspect just the lead-in. The indicator panel shows what was measured and when it was available. The opening pair in the [example chart](phase5/two_dates.png) is identified in the synthesis.

**Reading the charts.** The dark line stops at the match point. Coloured lines show earlier paths and what happened next. The legend identifies the first and last dates of each lookback. A match can be distant, and several lenses can lead to the same episode. Counts describe these particular histories. They do not estimate probabilities or test a strategy.

|Question|Start here|Explore the data|
|---|---|---|
|Which market charts looked like this?|[Asset pages](phase1/analogs_now.md) · [Rise and reversal](phase1/swings.md) · [Basket](phase1/basket_now.md) · [Overnight divergence](phase1/divergence_now.md)|[Interactive core atlas](phase1/atlas.html) · [Every length](phase1/wide/analogs_now.md) · [Outcomes](phase1/analogs_now.csv) · [Dispersion](phase1/analogs_spread.csv)|
|What changes over centuries?|[Long histories](phase2/history.md) · [JST annual comparisons](phase2/jst_world.md)|[All windows](phase2/history_paths.html) · [Sources and frequencies](phase2/history_coverage.csv)|
|Which economies looked similar?|[Monthly comparisons](phase3/macro_state.md) · [What differs](phase3/macro_contrast.md)|[Economic inputs](phase3/macro_signatures.html) · [Market outcomes](phase3/macro_paths.html)|
|How far into the investment cycle?|[Issuers](phase4/capex_comparison.md) · [Market stages](phase4/boom_paths.md) · [Spending](phase4/ai_spend.md)|[Dated investment evidence](phase4/capex_charts.md) · [Policy and political events](phase4/event_time.md) · [Timing limits](phase4/event_cautions.md)|
|What separated recoveries from deeper declines?|[First week](phase5/early.md) · [Desk indicators](phase5/desk_balance.md) · [Calendar effects](phase5/seasonal.md)|[Individual cases](phase5/case_paths.html) · [All daily references](phase5/daily_evidence.md) · [Monthly evidence](phase5/monthly_evidence.md) · [Other markets](phase5/companions.md)|

GitHub displays the Markdown and PNGs directly. For an interactive chart, download the HTML file and open it locally. The data are embedded. A fragment after `#` identifies a particular panel. The [window reader](code/read_windows.py) also extracts daily matches from the compact tables.

[Coverage](coverage.csv) · [Requested files and blocked sources](sources_wanted.md) · [Checks](checks.csv) · [SHA-256 inventory](manifest.json) · [Other analog ideas](methods_catalogue.md)

## Weekly refresh

Use Python 3.12 from this repository checkout. Only derived outputs belong in the public tree. Use a new private working directory for a new cutoff. Keep it for replay. No login or key is needed.

```bash
cd research/c04
python -m pip install -r requirements.txt
work=$(mktemp -d)
python code/run_current.py --work "$work" --all --verify
python code/release.py --root "$work/release"
```

- The full build writes all five folders to `$work/release`. Use `--output` for another clean destination. The script checks the pinned C01 dependencies by digest and reads the public history branch. See the [input register](sources_wanted.md) for exact publisher files, staging names and restricted series. A required live input that cannot be retrieved or verified can stop the affected build. The market scan finishes before the additional economic exports are requested.
- A full or wide build also writes the **private** credit overlays to `$work/local_credit/overlays.html`. Both bp and volatility views use the ranked spread dates. The [credit terms](credit_notes.md) restrict circulation. Keep this entire folder outside the repository. Only the equity comparisons on those dates are public.
- The default cutoff is the current UTC second. `--as-of` accepts an ISO timestamp or the end of a UTC date, capped at runtime. Market sessions, release dates, audited statements, desk publications and long historical averages have different clocks. A new download can revise the past. A date argument does not reconstruct the vintage available on that date.
- A fresh run can use `--prior /path/to/older-work` for verified closed histories and the dated UK rate archive. It still requires the current economic exports. New corporate filings, milestones and political dates need verified additions to the evidence register. Market prices can advance independently.
- For the daily scan alone, omit `--all --verify`. The output is `$work/daily`. Add `--wide --verify-wide` for every daily tenor in `$work/daily_wide`. A new cutoff requires a fresh destination. The weekly run leaves the published release intact by default.
- The root source notes record the original capture. For a later run use that run’s `coverage.csv`, dated evidence tables and source receipts to check start dates, failures, conventions and age.
- On the original workspace `--render-only` reuses constructed panels. `--replay` rebuilds the panels from archived responses with the original clock. Neither obtains new prices. To check a second build, run the commands below after a verified full build. The final command without a work argument checks published hashes only.

```bash
python code/run_current.py --work "$work" --all --verify --replay --output "$work/second"
python code/release.py --work "$work" --root "$work/release" --twin "$work/second"
python code/release.py --root "$work/release"
```

### Check the original capture

The original release also ran `code/check_capture.py` through `code/release.py --capture-checks` with the original work and twin folders. It uses saved source responses and isolated test fixtures. These checks cover failures, publication calendars and shortened month-end windows. They cannot establish whether a live URL will respond. The checks are specific to those receipts and are omitted from future updates.
