# Where the old README went

This is a reading guide for the 27 December 2026 snapshot. The first column gives inclusive
line numbers in the **old** README at `42c10620dbe162e5213399573bf5bfed21ea9dc8`.
Every nonblank source line appears once. Some long paragraphs have several entries so that a
reader can find a precise rule or an exception. Follow the middle link for the current guide.

**Corrected** marks a claim that was outdated, too broad or incomplete. The evidence links
are to the implementation at the time of review. Schedules in code describe intended times.
Private installs, current permissions, third-party terms and old benchmark measurements require
separate evidence. **External** marks those limits. No production access is implied.

## Desk and daily inputs

| Old lines | Where to read it now | Check against the repository |
| --- | --- | --- |
| 1 | [Desk name](desk_components.md) | The [page](../site/index.html) uses the short name Macro Desk. |
| 3–8 | [Pages, books and scoring](desk_components.md#what-the-reader-sees) | **Corrected.** [Navigation](../site/index.html#L57-L112) separates News from Themes and gives Grok its own tab. [STATUS](../STATUS.md#L83-L87) marks the old jobs off. [R112](../supabase/rules/R112_new_trades_paused.sql) pauses new trades. |
| 10 | [Access and storage](desk_components.md#access-and-storage) | **Corrected.** Alongside Supabase calls the site reads [branch files](../site/attention-strip.js#L252) and [private routes](../site/api/history/read.mjs). **External.** The project name is from the handover. |
| 11–12 | [Parser and scrub](desk_components.md#from-mail-and-drive-to-the-dashboard) | **Corrected.** [parse.ts](../supabase/functions/_shared/parse.ts) defines sanitize, scrubPersonal, parseDigest and parseTradeBook. It cannot establish a scrub across every independent screen. |
| 13–14 | [Email families](desk_components.md#from-mail-and-drive-to-the-dashboard) | [parseFeed and privacyFilter](../supabase/functions/_shared/feeds.ts#L146-L192) select Substack sections. [Ingest](../supabase/functions/dash-ingest/index.ts#L90-L110) skips raw storage for this family. |
| 15–16 | [Questions and brief](desk_components.md#from-mail-and-drive-to-the-dashboard) | [parseYellowTag](../supabase/functions/_shared/questions.ts#L117), [extractQuestions and parseBriefState](../supabase/functions/_shared/questions.ts#L208-L284) handle the tags, scenario blocks and state file. |
| 17 | [Ingest and retention](desk_components.md#from-mail-and-drive-to-the-dashboard) | **Corrected.** [Raw-copy policy](../supabase/functions/dash-ingest/index.ts#L16-L31) omits fields. [Family exceptions](../supabase/functions/dash-ingest/index.ts#L90-L110) include daytime Grok. [Older books](../supabase/functions/dash-ingest/index.ts#L282-L299) have separate handling. |
| 18–19 | [Marks](desk_components.md#marks-scores-and-rules) | **Corrected.** The [mark query](../supabase/functions/dash-mark/index.ts#L136-L138) selects only recent tested ideas with direction and proxy. See [hourly cron](../supabase/migrations/002_cron.sql). |
| 20–26 | [TM1 inputs and outputs](desk_components.md#the-two-trend-readings) | [Parameters and universe](../supabase/functions/_shared/trend.ts#L99-L114), [provider and run logic](../supabase/functions/dash-trend/index.ts) and [cron and tables](../supabase/migrations/010_trend.sql) specify the targets. Eight years is a request, subject to provider history. |
| 27–29 | [Stored closes and symbols](desk_components.md#the-two-trend-readings) | [Symbols](../supabase/migrations/011_trend_symbols.sql) and [CNH hourly override](../supabase/migrations/012_trend_cnh_hourly.sql) explain the exceptions. |
| 30–33 | [Replay and reading a run](desk_components.md#the-two-trend-readings) | **Corrected.** Only a [non-empty selection](../supabase/functions/dash-trend/index.ts#L437-L442) forces a dry main run. [The handler](../supabase/functions/dash-trend/index.ts#L672-L677) checks its own token. **External.** The deployed JWT setting cannot be inferred from the handler. |
| 34–39 | [FX cuts and shadow](desk_components.md#the-two-trend-readings) | [Main run and shadow](../supabase/functions/dash-trend/index.ts) implement different replay paths. **Corrected.** [Shadow dry mode](../supabase/functions/dash-trend/index.ts#L594) is explicit. [Migration 013](../supabase/migrations/013_trend_shadow.sql) records the original schedule. Today's installation requires a separate check. |
| 40–42 | [Proposals and decisions](desk_components.md#marks-scores-and-rules) | **Corrected.** [The window](../supabase/migrations/006_scores.sql#L379-L387) must be at least 24 hours away. [The revised functions](../supabase/migrations/007_scores_v2.sql#L553-L584) accept a pipeline and allow a later date. |
| 43–49 | [Voices and weekly review](desk_components.md#marks-scores-and-rules) | **Corrected.** [Version 2](../supabase/migrations/007_scores_v2.sql) and the [later scoring definitions](../supabase/migrations/020_audit_a14.sql#L124-L319) together define scopes, eligibility, episode clocks, grading and crowding. |
| 50–53 | [Media attention](desk_components.md#companion-inputs-and-research) | **Corrected.** [The baseline](../scripts/gdelt/attention.py#L404-L445) separates weekdays and weekends. The GKG and DOC clocks differ. **External.** Private cache placement follows the task instructions. |
| 54–55 | [Forecasts](desk_components.md#the-two-trend-readings) | [Forecasts](../supabase/functions/_shared/forecast.ts) and [the report](../supabase/functions/dash-trend/index.ts) give the scales, carry, separator and main-run scope. |
| 56–58 | [FX options](desk_components.md#companion-inputs-and-research) | [Pricer](../scripts/fxopt/fxopt.py), [comparison tests](../scripts/fxopt/test_fxopt.py) and [loader](../scripts/fxopt/fxopt_loader.py) identify the payoffs, reference library and hash pin. **External.** Check the Drive copy separately. |
| 59–62 | [Market, prediction and fundamentals packs](desk_components.md#companion-inputs-and-research) | [Market pack](../scripts/marketpack/), [prediction markets](../scripts/predmkt/) and [fundamentals](../scripts/fundpack/) contain the source jobs. **External.** The private copies need byte comparisons. |
| 63 | [Press conference study](desk_components.md#companion-inputs-and-research) | [Study](../scripts/fomc_presser/README.md) and [R11](../supabase/rules/R11_fomc_presser_exit.sql) record the link. |
| 64 | [Event library](desk_components.md#companion-inputs-and-research) | [Converter](../scripts/event_library/to_sql.py) generates the load file. [Migration 016](../supabase/migrations/016_event_library.sql) defines the receiving functions. |
| 65 | [Rule files](desk_components.md#marks-scores-and-rules) | [R06](../supabase/rules/R06_pboc_fix_gap.sql) starts the files. Confirm decisions in the active record. |
| 66 | [Schema boundary](desk_components.md#access-and-storage) | **Corrected.** [Voices](../supabase/migrations/020_audit_a14.sql#L124-L319) reads another schema. Separate tables do not imply isolation. |
| 67–69 | [Google trigger and configuration](desk_components.md#from-mail-and-drive-to-the-dashboard) | **Corrected.** [Book reads](../scripts/apps_script/Code.gs#L48-L86) accept Docs and text. Config supplies searches. A new family may also need [classification](../supabase/functions/_shared/feeds.ts) and [routing](../site/app.js). |
| 70–71 | [Spec edits](desk_components.md#from-mail-and-drive-to-the-dashboard) | [Spec.gs](../scripts/apps_script/Spec.gs) checks unique matches and archives the previous document. |
| 72–73 | [Handover and dated record](desk_components.md) | [STATUS](../STATUS.md#L1-L7) describes the handover and [history](history.md) keeps the dated narrative. Compare current items before using an older snapshot. |
| 75 | [Private records](desk_components.md#access-and-storage) | **Corrected.** [Google inputs](../scripts/apps_script/Code.gs) and [private market files](../site/lib/history-store.mjs) also exist. The repository's [privacy rules](../AGENTS.md) apply throughout. |

## Watch, Movers and charting

| Old lines | Where to read it now | Check against the repository |
| --- | --- | --- |
| 77 | [Attention](watch_and_movers.md#attention-on-each-tab) | [Navigation](../site/index.html#L57-L112) uses Watch on the main row. |
| 79–84 | [Scoring and pane selection](watch_and_movers.md#attention-on-each-tab) | **Corrected.** [Pane handling](../site/attention-strip.js#L379-L448) also reaches [live Trend](../site/trend.js#L806). The [score study](../research/c11/README.md) gives the rank basis. |
| 86–91 | [Vol](watch_and_movers.md#attention-on-each-tab) | [Vol ranking](../vol/attention.py), [forward coverage](../attention/forward.py), [catalysts](../attention/catalysts.py) and [replay](../research/c16/spot.py) separate IV and range comparisons from directional calls. |
| 93–96 | [Dispatch and wait](watch_and_movers.md#how-the-desk-list-is-built) | **Corrected.** [The collector](../attention/morning.py) also caps the wait at 27 minutes from start. [The trigger](../.github/workflows/desk-jobs-trigger.yml) passes the start time. |
| 98–102 | [Desk seats](watch_and_movers.md#how-the-desk-list-is-built) | **Corrected.** [Eligible tabs](../attention/desk.py#L31-L35) exclude Countries. [Analogs](../attention/desk.py#L136-L140) have a filter before [floor and cap selection](../attention/desk.py#L262-L298). |
| 103–107 | [Notes, fallback and bundle](watch_and_movers.md#how-the-desk-list-is-built) | [Publication](../.github/workflows/attention.yml), [desk pack](../scripts/deskpack/deskpack.py) and [bundle](../scripts/bundle/bundle.py) implement the age and delivery checks. **External.** Verify both private copies. |
| 109–115 | [Interpreting an extreme](watch_and_movers.md#which-end-of-the-range) | [Signal counts](../technicals/attention.py), [display](../site/attention-strip.js#L521) and [range placement](../attention/place.py) distinguish rank from price location. |
| 117–124 | [Rare stays](watch_and_movers.md#rare-stays-near-an-extreme) | **Corrected.** [Sentence order](../site/attention.js#L283) allows another lead. [Rule](../attention/stays.py), [frozen history](../attention/stays_history.json.gz) and [update reader](../attention/stays_feed.py) set the count, exclusions and coverage. |
| 126 | [Next 2 days](watch_and_movers.md#next-2-days) | The [Watch renderer](../site/attention.js) opens the calendar first. |
| 128–129 | [Release selection](watch_and_movers.md#next-2-days) | [Job](../nextdays/) and [conventions](next2days.md) define release history, number of markets and horizon. |
| 131 | [Movers](watch_and_movers.md#movers) | [Top-level button](../site/index.html#L60) replaces the old Moves location. |
| 133–136 | [Publication and scale](watch_and_movers.md#movers) | **Corrected.** [The calculation](../seasonality/moves.py#L1-L21) uses a horizon-specific scale. [History](../.github/workflows/history.yml) builds the artifact and [Seasonality](../.github/workflows/seasonality.yml) publishes it. The count is approximate. |
| 137–141 | [Official feeds](watch_and_movers.md#movers) | **Corrected.** [Feed limits](../seasonality/moves_feeds.py) include a 24-call Eurex cap and allowances for gaps. Eight minutes was an estimate. |
| 142–146 | [Swaps, additions and checks](watch_and_movers.md#movers) | **Corrected.** [Movers](../seasonality/moves_swaps.py) and [History](../history/swap_curves.py#L136-L145) now use [late prints](../technicals/sdr_prints.py). The [browser check](../tests/moves_browser.cjs) exercises three widths. |
| 148 | [Technicals charts](watch_and_movers.md#technicals-asset-charts) | [The chart module](../site/technical-charts.js) handles study selection. |
| 150 | [Library choice](watch_and_movers.md#technicals-asset-charts) | [Vendored bundle](../site/vendor/lightweight-charts-5.3.0/) and [licence](../site/vendor/lightweight-charts-5.3.0/LICENSE) checked. Gzip level 9 reproduced 62,346 bytes. **External.** The competitor results are historical. |
| 151 | [Candle access](watch_and_movers.md#technicals-asset-charts) | **Corrected.** [Reader checks](../site/lib/chart-read.mjs#L86-L115) include approved scan devices as well as desk sessions and whole-dashboard devices. |
| 153 | [Opening a chart](watch_and_movers.md#technicals-asset-charts) | **Corrected.** The label is [Newly flagged](../site/technicals.js#L473-L476). The [chart](../site/technicals.js#L878-L883) inherits a study only when one is selected. [The crosshair](../site/technical-charts.js#L139) depends on available readings. |

## Historical data and sources

| Old lines | Where to read it now | Check against the repository |
| --- | --- | --- |
| 155 | [History (A64)](historical_data.md) | The [Analytics menu](../site/index.html#L84-L87) uses the label Historical data. |
| 157–159 | [Access and storage](historical_data.md) | **Corrected.** The view is grouped under Sources, Analytics. [Private reads](../site/api/history/read.mjs#L34-L65) check a session and membership. Data lives in [Blob](../site/lib/history-store.mjs). **External.** The signed-in URL is retained from the old guide. |
| 161 | [Trace a reading](historical_data.md#trace-a-reading) | [History view](../site/history.js) presents instrument and source details. |
| 163–168 | [Search, dates and sources](historical_data.md#trace-a-reading) | [Default range](../site/history.js#L783), [publisher directory](../history/publishers_reference.csv) and [export metadata](../site/history-export.js#L113-L165) identify what is shown and where to compare it. |
| 170–172 | [FX cut](historical_data.md#trace-a-reading) | [Source readers](../history/sources.py) and [triangle checks](../history/accuracy_fx.py#L108-L174) separate same-cut prices from earlier fixes. |
| 173–175 | [Rates, swaps and volatility](historical_data.md#trace-a-reading) | **Corrected.** The [swap reader](../history/swap_curves.py#L136-L145) uses a late-session observation. [Tape inputs](../history/feed_tapes.py) distinguish the ATM pool and depth checks. |
| 176–177 | [Cash, futures and funds](historical_data.md#trace-a-reading) | [Source logic](../history/sources.py) and [the futures test](../history/accuracy_relative.py#L136-L165) preserve contract and roll distinctions. |
| 178–180 | [Comparison](historical_data.md#trace-a-reading) | [Overlap audit](../history/engine.py#L120-L145) applies all three thresholds. The FX badge has additional same-cut and date conditions. |
| 181–185 | [Age and lag](historical_data.md#when-a-reading-is-late) | [Cutoffs](../history/engine.py#L42-L69), [publisher policy](../history/publication.py#L30-L49) and [release clock](../history/release_clock.py) distinguish age, allowed lag and the next deadline. |
| 186–189 | [Monthly and weekly releases](historical_data.md#when-a-reading-is-late) | [Policy and exceptions](../history/publication.py#L21-L71) implement the calendar. **External.** Recheck the EIA publication schedule annually. |
| 190–195 | [Prints and failures](historical_data.md#when-a-reading-is-late) | **Corrected.** [Print sources](../history/publication.py#L12-L32) also include TPEx. [Age and warnings](../site/history.js#L493-L553) distinguish sparse rows. [Writer](../history/run.py#L219-L248) counts blocked active sources. |
| 196–197 | [Reader first](historical_data.md#when-a-reading-is-late) | [Reader compatibility tests](../tests/history_release_clock.mjs) and [rollout notes](../history/accuracy_review.md) describe the transition. |
| 199–203 | [Charting and export](historical_data.md#reading-charting-and-exporting) | **Corrected.** [Chart resolution](../site/history-chart.js#L44) follows the actual span. [The workbook](../site/history-export.js#L231) retains daily closes. [Sign-out](../site/app.js#L350-L354) reloads the page. |
| 205 | [Former Investing sources](historical_data.md#former-investing-sources) | [Resolution rules](../history/replacements.py) explain the replacement of the old primary feeds. |
| 207–212 | [Catalogue and local comparison](historical_data.md#former-investing-sources) | [Offline inventory](../history/check_investing.py) counted 102 slots, split 39, 28 and 35. [The local switch](../history/replacements.py#L33-L39) excludes CI. |
| 214–218 | [Retirement and search keys](historical_data.md#former-investing-sources) | [Storage checks](../site/lib/history-store.mjs#L260-L292) and [retirement tests](../tests/history_retire.mjs) limit removal to mapped empty slots with retained keys. |
| 220–221 | [Former slots table](historical_data.md#former-investing-sources) | The table groups [aliases and dedicated routes](../history/replacements.py). |
| 222 | [Government tenors](historical_data.md#former-investing-sources) | [Alias map](../history/replacements.py#L9-L29) retains the official convention. |
| 223 | [European benchmarks](historical_data.md#former-investing-sources) | [Country routes](../history/europe_benchmarks.py#L15-L83) and [publication policy](../history/publication.py#L37-L71) specify the three groups and lags. |
| 224 | [Asian benchmarks](historical_data.md#former-investing-sources) | [Hong Kong](../history/asia_benchmarks.py), [Malaysia](../history/malaysia_benchmarks.py) and [Taiwan](../history/em_benchmarks.py) supply one, three and four routes respectively. |
| 225 | [Cash indices](historical_data.md#former-investing-sources) | [Listed routes](../history/listed_replacements.py#L35-L89) distinguish snapshots and series with daily history. |
| 226 | [Spot metals](historical_data.md#former-investing-sources) | [BID sampling](../history/listed_replacements.py#L243-L276) determines the last active quote. |
| 228–232 | [Taiwan archive](historical_data.md#former-investing-sources) | [Refresh periods and budgets](../history/em_benchmarks.py#L25-L35), [intersection and panel reads](../history/em_benchmarks.py#L137-L215) and [offline tests](../tests/test_history_em_benchmarks.py) cover progress and failure handling. |
| 234–237 | [SET and FTXIN9](historical_data.md#former-investing-sources) | [Snapshot reader](../history/listed_replacements.py#L101-L151) and [clock tests](../tests/test_history_snapshot_clock.py) explain shallow coverage. **External.** The old EODData terms reference is a review prompt. |
| 239–242 | [NZON](historical_data.md#former-investing-sources) | [Publisher directory](../history/publishers_reference.csv#L311) identifies the interbank quote. [Writer](../history/run.py#L219-L225) preserves the access failure. **External.** The BIS start date is a prior source observation. |
| 244–247 | [Remaining exclusions](historical_data.md#former-investing-sources) | [Replacement rules](../history/replacements.py) and [writer](../history/run.py#L116-L122) distinguish permanent exclusions from failed active sources. |
| 249–255 | [Summary and joins](historical_data.md#review-a-publication) | [Public output](../history/diagnostics.py) reports the counts. [Hong Kong overlap](../history/asia_benchmarks.py#L141-L169) tests the boundary before an extension. |
| 256–259 | [H.15 and archive budgets](historical_data.md#review-a-publication) | **Corrected.** [TOPIX](../history/listed_replacements.py#L204-L233) can extend the six-minute allowance to one hour. [Metals](../history/listed_replacements.py#L300-L309) retain their own budgets. **External.** Commercial terms require separate confirmation. |

## History publication, accuracy and permissions

| Old lines | Where to read it now | Check against the repository |
| --- | --- | --- |
| 261 | [Private publication](historical_data.md#private-publication) | [Ingest route](../site/api/history/ingest.mjs) and [workflow](../.github/workflows/history.yml) define who can write. |
| 263–266 | [Registry and privacy](historical_data.md#private-publication) | [Base registry](../history/catalog.py), [extensions](../history/extensions.py) and [workflow](../.github/workflows/history.yml) link sources and publication guards. |
| 268–271 | [Workflow triggers](historical_data.md#private-publication) | **Corrected.** [History](../.github/workflows/history.yml) also watches Seasonality changes and can delay an append until 17:50 New York. [Dispatch](../.github/workflows/desk-jobs-trigger.yml) requests append. |
| 272–274 | [Revision window and input handling](historical_data.md#private-publication) | **Corrected.** [Merge rules](../history/engine.py#L296-L316) permit specific full-run repairs. [Quarantine](../history/quarantine.py) has a distinct correction path. [Writer](../history/run.py) retains good files on failure. |
| 276–282 | [Blob, checks and rollout](historical_data.md#private-publication) | **Corrected.** A file exists only for an instrument with observations. [Store limits](../site/lib/history-store.mjs#L15) and [commit and cleanup](../site/lib/history-store.mjs#L324-L375) protect the current index. **External.** Check actual usage and deployment order separately. |
| 284 | [Accuracy](historical_data.md#accuracy-and-review) | [Audit](../history/accuracy.py) lists the checks. |
| 286–290 | [Private and public results](historical_data.md#accuracy-and-review) | [Ranking](../history/accuracy.py#L154), [public allow-list](../history/accuracy.py#L237-L256) and [private checks](../tests/history_accuracy_private.mjs) distinguish report contents. |
| 292–296 | [Audit windows](historical_data.md#accuracy-and-review) | **Corrected.** [Window selection](../history/accuracy.py#L79-L108) and [the writer](../history/run.py#L256-L318) handle earlier findings and quarantined dates. [Private reads](../site/api/history/read.mjs#L17-L30) mask withheld observations. |
| 297–300 | [Retention](historical_data.md#accuracy-and-review) | **Corrected.** [Earlier breaches](../history/accuracy.py#L173-L214) survive a clean tail. [Writer error handling](../history/run.py#L288-L318) can publish without accuracy. Check the report itself. |
| 301–302 | [Suspect FX leg](historical_data.md#accuracy-and-review) | [Diagnosis](../history/accuracy_fx.py#L77-L107) requires the other venue's triangle, two agreements and a material difference. |
| 304–305 | [Trigger table](historical_data.md#accuracy-and-review) | [Dispatcher](../history/accuracy.py#L272-L288) identifies the check families. |
| 306 | [FX](historical_data.md#accuracy-and-review) | [Allowances and rounding](../history/accuracy_fx.py#L55-L68) and [triangle inputs](../history/accuracy_fx.py#L108-L174) specify date, cut and tolerances. |
| 307 | [Identities](historical_data.md#accuracy-and-review) | [Inverses and duplicates](../history/accuracy_fx.py#L175-L240) and [rate identities](../history/accuracy_rates.py#L60-L86) require matched inputs. |
| 308 | [Integrity](historical_data.md#accuracy-and-review) | [Date, scale and bounds checks](../history/accuracy_bars.py#L18-L95) and [intraday checks](../history/accuracy_bars.py#L218-L287) handle signed prices and rolls. |
| 309 | [Jumps](historical_data.md#accuracy-and-review) | [Units and fixed limits](../history/accuracy_bars.py#L38-L55) and [rolling threshold](../history/accuracy_bars.py#L192-L203) specify the tests. |
| 310 | [Confirmation](historical_data.md#accuracy-and-review) | [Comparability](../history/accuracy_bars.py#L56-L72) and [jump confirmation](../history/accuracy_bars.py#L204-L217) require both endpoints. |
| 311 | [Fresh reread](historical_data.md#accuracy-and-review) | [Sampling constants and allowed routes](../history/accuracy_sample.py#L31-L55) and [sample tests](../tests/test_history_accuracy_sample.py) cover draw limits, matching and tolerance. |
| 312 | [Rates](historical_data.md#accuracy-and-review) | [Benchmark, swap and curve tests](../history/accuracy_rates.py#L87-L167) separate tolerance, spread and shape. |
| 313 | [Forwards](historical_data.md#accuracy-and-review) | [Parity and tenor tests](../history/accuracy_relative.py#L42-L135) require eligible funding inputs and a consistent source. |
| 314 | [Futures](historical_data.md#accuracy-and-review) | [Basis comparison](../history/accuracy_relative.py#L136-L165) filters incompatible units and rolls. |
| 315 | [ETFs](historical_data.md#accuracy-and-review) | [Common return endpoints](../history/accuracy_relative.py#L166-L223) and [distributions](../history/accuracy_dividends.py) constrain explanations for tracking differences. |
| 316 | [Volatility](historical_data.md#accuracy-and-review) | [Scale and implied correlation](../history/accuracy_fx.py#L241-L283) compare matched observations. |
| 317 | [Coverage](historical_data.md#accuracy-and-review) | [Session and gap checks](../history/accuracy_bars.py#L114-L191) use the venue calendar. |
| 319–322 | [Basis and swap bands](historical_data.md#accuracy-and-review) | [Relative bands](../history/accuracy_relative.py#L35-L41) and [swap bands](../history/accuracy_rates.py#L102-L128) specify lookback, minimum sample, scale and floors. |
| 324–327 | [Supplemental references](historical_data.md#accuracy-and-review) | [Reference routes](../history/accuracy_sample.py#L37-L53) and [H.15 handling](../history/accuracy_sample.py#L171-L204) identify the publishers. **External.** Check permissions and availability before widening use. |
| 328 | [Accuracy regression](historical_data.md#local-checks) | [History tests](../tests/test_history_accuracy.py) and the five companion accuracy modules match the focused command. |
| 330 | [Permissions](historical_data.md#permissions) | [Repository rules](../AGENTS.md) cover privacy. Publisher rights are separate. |
| 332–339 | [Attribution and reuse](historical_data.md#permissions) | [Catalogue](../history/catalog.py) records the identifier source. No investpy runtime import is required. **External.** The provider list names rights to check before use. |
| 341–342 | [Broader checks](historical_data.md#local-checks) | **Corrected.** The broad suite includes [SQLite tests](../tests/test_a59_review_windows.py). The [private-route harness](../tests/history_private.mjs) covers fixture sessions. |
| 343–344 | [Export and mobile checks](historical_data.md#local-checks) | **Corrected.** [Export](../tests/history_export.py) and [mobile](../tests/history_mobile.py) generate records. Registry mode also uses public metadata. |
