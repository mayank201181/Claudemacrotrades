TASK C16 (CODEX): ATTENTION AS A SUB-TAB ON TECHNICALS (AND A SHARED HELPER FOR TREND), PLUS A VOL ATTENTION SCANNER
(VEGA = IV AT OWN-HISTORY EXTREMES, GAMMA = STRADDLE COST VS DELIVERED RANGE) FED INTO THE DESK ATTENTION LIST.

Runs in Codex cloud, environment "Claudemacrotrades", Persistent mode. Written 18 Dec 2026 by the PM's supervisor (Claude), who
verifies, reviews and merges everything you deliver. The PM asked for this on 18 Dec. Public data only; never type a price, date
or result from memory; keep every script. Seed 20261218. Deliver as draft PRs on branches astra/c16-*.

READ FIRST
- astra_tasks/C11_attention_scanner_across_tabs.md (the shared attention score, row schema, strips, desk list) and the code it
  produced: attention/score.py, attention/desk.py, site/attention-strip.js, site/attention.js.
- site/hybrid.js: the Evolving view already has the layout the PM wants: a segmented control
  ("Rankings" / "Attention Scanner" / "Daily ρ shifts", class hy-seg, around line 202). Copy that pattern and styling.
- vol/engine.py (_snapshot, _ratios: "ratio" = ATM straddle at current IV ÷ range over the last t sessions, with its own-history
  percentile; "ratio_now" = older A45 reading), vol/publish.py, vol/views.py, .github/workflows/vol.yml, site/vol.js (views
  Gamma / Vega / 1W-2W read term/*.json; snapshot rows read snap/<t>.json on branch vol-data).

PART 1. ATTENTION AS A SUB-TAB, NOT A STRIP ON TOP
Today the C11 attention strip renders ABOVE the main view on Trend and Technicals, so the PM scrolls past it to reach the main
table. He wants it like Hybrid Evolving: a sub-tab toggle beside the main view.
  a. Add a small shared helper to site/attention-strip.js, e.g. window.MacroDeskAttention.subtabs(host, {mainLabel, mount}) that
     draws a two-button segmented control ("<Main view name>" | "Attention"), shows one pane at a time, remembers the choice per
     tab in localStorage (default = main view), and supports a deep link (?view=<tab>&sub=attention). Clicking an attention row
     that jumps to an item must switch back to the main pane and then reveal the item (keep the current reveal behaviour).
     Same look as hy-seg; usable at 390 px.
  b. Technicals (site/technicals.js): replace the strip-on-top with this sub-tab. Main pane = everything the tab shows today.
  c. TREND: DO NOT EDIT site/trend.js. Another session is rewriting that file right now; Claude will wire Trend to your helper
     after that work merges. Make the helper easy to call from trend.js (document the call in the PR body, two or three lines).
  d. Do not change the strips on CFTC, Countries and Analogs unless the helper makes that a one-line change; if so, do the same
     there (the PM's logic applies to every tab) but keep each tab's change minimal.
  e. jsdom render tests for the helper (toggle, persistence, deep link, jump-back) and for Technicals.

PART 2. VOL ATTENTION SCANNER (a sub-tab "Attention" on the Vol tab, using the Part 1 helper)
The PM's definition:
  - VEGA: implied vol at percentile extremes versus its own history. Per asset and tenor (at least 1W, 1M, 3M; add 6M/1Y if the
    data is there), IV percentile vs own history (use the vol tab's existing percentile histories, full and the PM-selectable
    lookbacks), plus the 1w/1m change in own-sd units from attention/score.py.
  - GAMMA: compare the 1W ATM straddle cost with the spot range delivered over the LAST WEEK, and the 1M straddle with the range
    over the LAST MONTH. Rank on the straddle ÷ range ratio and its percentile vs own history. The engine already computes this
    ratio ("ratio", with "ratio_p"); reuse it, do not invent a second definition. Show the ratio, its percentile, the straddle
    (in the asset's units), the delivered range, and the fair reference (a driftless path's expected range is about twice the
    straddle, so ~0.5 is "fair"; check this constant in vol.js/engine.py and state it in the reason text).
  - Rank: one list, scored with attention/score.py (same 35/30/20/15 weights, same row schema, same signal vocabulary:
    EXTREME HIGH / EXTREME LOW / SURGE / DROP / FLIP / NEW). Reason strings in plain English, e.g.
    "1W straddle 0.31x last week's range (4th pctl of 10y; ~0.5 fair)" or "USDJPY 1M IV 97th pctl of 5y, +1.9 sd in a month".
    Descriptive only: no buy/sell/cheap/rich trade labels; a score says "unusual", never "trade".
  - Filters on the sub-tab: Vega / Gamma / All; tenor; the vol tab's existing asset groups. Top 50 kept, show 20 + "Show all"
    (same as the other attention lists). Each row: signal chip, asset, tenor, kind (vega/gamma), value, pctl, score, reason,
    obs date, stale greyed with age (respect the engine's IV status / stale flags; an IV that is stale or carried must say so).
  - Data job: vol.yml (via vol/publish.py or a new vol/attention.py) writes attention.json on vol-data beside the current outputs,
    in the C11 row schema (tab "vol", link "?view=vol&sub=attention"). Optional in the job: if attention fails, the normal vol
    outputs still publish. Derived stats only on the public branch (no raw vendor price series), as the vol branch does now.

PART 3. FEED THE DESK LIST
  - attention/desk.py: add "vol" to SOURCES and to the per-tab seat rule (FLOOR_TABS, best 2 rows in the desk top 20; scores
    unchanged). Same per-tab caps as the other tabs. The Attention dashboard tab (site/attention.js) shows vol rows with their link.
  - attention/forward.py / attention_forward.yml (monthly forward returns, C13): vol rows must not break it. Either map them to
    the underlying's forward returns (and label them as underlying returns) or skip them cleanly; the job must not count vol rows
    toward its "unmapped rows" failure threshold.
  - The desk text (desk_attention.txt) and deskpack section B / bundle line pick up vol rows with no other change; confirm.

RULES
- Add fields only; never rename or change the meaning of existing published fields (other readers depend on them).
- Every number has a comparison and an observation date; staleness visible.
- No supabase/ changes, no SQL, no migrations. Do not touch site/trend.js.
- Keep jobs within their current timeouts.
- Tests: existing suites green before and after (pip holidays==0.111; jsdom for site render tests). Add unit tests for the vol
  attention rows with synthetic fixtures (ties, short history, stale IV, NaN, zero range) and one real-data spot check (state the
  date and the top 5 rows it produced in the PR body).
- PR body: what changed, how to call the sub-tab helper from trend.js, screenshots at 390 px and desktop if you can render them,
  anything you could not do.
