"""Render C05 audit and CSV from checked-in evidence. No network, price history or private data."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
from zoneinfo import ZoneInfo

from findings import HERE, LEVELS, combine, load, table


def utc(x):
    return datetime.fromisoformat(x).strftime("%Y-%m-%d %H:%M:%S UTC")


def ny(x):
    return datetime.fromisoformat(x).astimezone(ZoneInfo("America/New_York")).strftime("%H:%M:%S")


def total(records, key):
    return sum(int(x[key] or 0) for x in records)


def pair(q):
    return f"{int(q['different']):,}/{int(q['common_dates']):,} ({float(q['disagreement_pct']):.2f}%)"


def main():
    counts = combine()
    ledger = table("audit_findings.csv")
    for r in ledger:
        if r["severity"] in ("critical", "high"):
            assert "#502" in r["fix PR"]
    fixes = sum("#502" in r["fix PR"] or "#509" in r["fix PR"] for r in ledger)
    findings = ", ".join(f"{counts[level]} {level}" for level in LEVELS)
    rr = load("freshness/receipts.json")
    early, trend = (rr["release"][k] for k in ("technicals", "trend"))
    later = load("reconciliation/later/receipt.json")
    snap = later["snapshots"]
    assert early["snapshot"] == snap["early"] and trend["snapshot"] == later["clock"]
    probe = next(r for r in rr["probe"]["events"] if r["source"] == "duka")
    date_rows = table("freshness/sessions.csv")
    by_name = {r["asset"]:r for r in date_rows}
    dates = Counter(r["A49"] for r in date_rows)
    fri, mon = [v for v, _ in dates.most_common(2)]
    assert datetime.fromisoformat(fri).weekday() == 4 and datetime.fromisoformat(mon).weekday() == 0
    stale = [r for r in date_rows if r["A49_status"] == "stale"]
    stale_fri = sum(r["A49"] == fri for r in stale)
    lag51 = sum(r["A51_status"] == "stale" for r in date_rows)
    old = load("feed_review/releases.json")["groups"]
    groups = rr["replay"]["counts"]
    stat = table("feed_review/dates.csv")
    regressions = ", ".join(x["asset"] for x in stat if x["change"] == "regressed")
    replay_n, replay_after = (total(groups.values(), k) for k in ("n", "after"))
    cohort_lines = []
    for group in ("FX G10", "FX Asia/EM", "Commodities"):
        row = groups[group]
        name = group if group != "Commodities" else "Front futures"
        original = old[group] if group != "Commodities" else old["Subset · front futures"]
        assert row["n"] == original["n"] and row["before"] == original["fresh_early"]
        cohort_lines.append(f"| {name} | {row['n']} | {row['before']} | {original['fresh_late']} | {row['after']} |")
    cohorts = "\n".join(cohort_lines)
    accepted = table("replication/guard.csv")
    withheld = ", ".join(r["asset"] for r in accepted if r["accepted"] == "False")
    fx_gaps = table("freshness/fx_gaps.csv")
    mof = load("freshness/mof-followup.json")
    earlier_mof = next(r for r in rr["official"] if r["asset"] == "JP10Y")
    assert all(mof["later_body"][s]["sessions_behind"] == 0 for s in ("US_JP_2Y","US_JP_10Y"))
    official = {r["asset"]:r for r in load("freshness/official-followup.json")}
    s = load("replication/summary.json")
    rep, meta = s["totals"], s["static_checks"]
    coverage = table("replication/coverage.csv")
    rolls = table("replication/futures_rolls.csv")
    opposite = ", ".join(r["asset"] for r in rolls if r["sign_changed"] == "True")
    outgoing = ", ".join(r["asset"] for r in rolls if r["outgoing"] != "unverified")
    g = {row["group"]:row for row in table("replication/by_group.csv")}
    daily_state, weekly_state = (g[f"{frame}_snapshot.A51.state"]["different"] for frame in ("D","W"))
    net = next(r for r in table("replication/max_diffs.csv") if r["field"] == "confluence.net")
    highest = max(int(net[k+"_snapshot_max_abs"]) for k in ("D","W"))
    same = [r for r in table("reconciliation/tl1_diffs.csv") if r["scope"] == "prefix"]
    published = [r for r in table("reconciliation/tl1_diffs.csv") if r["scope"] == "published"]
    assert not total(same, "different")
    tl_days = int(next(r["n"] for r in same if r["field"]=="row.primary"))
    tl_snap = int(next(r["n"] for r in published if r["field"]=="rows.history.d"))
    tl_assets = int(next(r["n"] for r in published if r["field"]=="rows.primary"))
    tl_err = max(float(r["max_abs_diff"] or 0) for r in same)
    tm = load("reconciliation/tm1_coverage.json")
    stats = {r["pair"]:r for r in table("reconciliation/later/totals.csv")}
    states = table("reconciliation/later/states.csv")
    attr = table("reconciliation/later/attribution.csv")
    hist_dates, bartype, both, offset = (total(attr,k) for k in ("hysteresis_only","bars_only","both","offset"))
    assert hist_dates + bartype + both == int(stats["SF"]["different"])
    table_rows = "\n".join(f"| {name} | {stats[k]['assets']} | {pair(stats[k])} |" for k, name in (
        ("SF", "TL1 short / A51 5/35"), ("FA", "A51 5/35 / A58 formula"),
        ("MP", "TM1 / TL1 primary"), ("MS", "TM1 / TL1 short"),
        ("PS", "TL1 primary / TL1 short"), ("FL", "A51 5/35 / A51 50/200")))
    replay = load("verification/receipt.json")
    b, a, run = (replay[k] for k in ("before","after","replay"))
    freeze = load("definitions.sha256.json")
    assert sha256((HERE / "definitions.md").read_bytes()).hexdigest() == freeze["sha256"]
    assert s["seed"] == replay["seed"] == freeze["seed"]
    c = load("redteam/context.json")["real"]
    assert c["definitions_sha256"] == freeze["sha256"] and c["wire_parity"]
    assert c["wire_sha256"] == run["files"]["ta_context.json"]["sha256"]
    r, amounts = run["rows"], run["summary_status"]
    e1 = load("redteam/lineage/wire.json")
    exact_metrics = load("redteam/lineage/ties.json")["totals"]
    e2 = load("replication/e2/next_session.json")["stats"]
    js = load("replication/e2/assembled.json")["tests"]
    e3 = load("verification/breadth.json")
    e4 = load("verification/ratios.json")
    e5 = load("redteam/driver/wire.json")
    e7 = load("verification/changes.json")
    study = load("verification/study_ranks.json")
    assert not study["differences"] and run["as_of"] == study["as_of"] == e1["as_of"] == c["as_of"] == e5["as_of"]
    ranks = study["checks"]
    band = load("verification/band_ties.json")["totals"]
    dev = load("verification/band_ties_before.json")["endpoint_exceptions"]
    bp = load("feed_review/checks.json")["totals"]
    eligible = c["checks"]["class.ok"] + c["checks"]["asset.ok"]
    too_few = c["checks"]["class.too few"] + c["checks"]["asset.too few"]
    assert eligible + too_few == c["n_cells"]
    browser = [next(r for r in load(f"ui/trend_{phase}.json") if r["width"]==390)
               for phase in ("before", "after")]
    was, now = browser
    assert (now["strips"], now["events"], now["lastDates"]) == (r["summary"],r["changes"],r["labels"])
    cap = a["cap_mismatch"]
    assert b["cap_mismatch"] == cap
    timing = f"{utc(early['snapshot'])} · {utc(snap['late'])} · TL1 {utc(later['clock'])}"
    base = later["checkouts"]["main"]
    url = "https://github.com/mayank201181/Claudemacrotrades"
    t = f"""# C05 · Technicals and Trend audit

**The post-close scanner missed the FX roll across both FX groups.** The collector excluded its final required hour, the warm cache could preserve that omission, and a single fresh market cleared the release. In a later public-input replay with the fixes, **{replay_after}/{replay_n}** affected markets had the expected session. The others lacked verified observations. Read the actual bar date before treating two labels as independent confirmation.

**{len(ledger)} baseline findings** · {findings}. [Issue ledger with locations, evidence and PRs](audit_findings.csv). {fixes} items have code or display changes. The other {len(ledger)-fixes} cover incomplete FX hours, a protected TM1 convention, the preserved ER median and unresolved source vintages. High severity means a path to publishing an incorrect, future or stale observation or preventing a valid release. Some paths required a controlled fixture.

- **Proposal only.** Use TL1 20/100 for the primary regime and its buffered 5/35 for the short regime once the close is verified. Keep A51 raw 5/35 for an unbuffered cross and 50/200 for the slow horizon. A58 adds no separate fast vote. TM1 stays on its existing mandate and consumers.
- **Source cuts** · {timing}. [Pinned inputs and clock ledger](reconciliation/later/receipt.json). Code references in the CSV use [original main]({url}/tree/{base}). The [assembled test receipt](verification/receipt.json) records its own base and replay cutoff. Seed `{s['seed']}`.
- **Scope.** Derived comparisons only, with public observations and offline service fixtures. No claim of an edge. No changes to live TM1, other digest jobs, private services or data branches. [Prior art](prior_art.md) · [Reproduction](verification/README.md) · [Frozen grid](definitions.md).

## Incident and freshness

At {ny(early['snapshot'])} New York, **{len(stale)} of {len(date_rows)} A49 rows were stale**. Friday {fri} actually appears on **{dates[fri]}** rows. Of those, {stale_fri} were behind and {dates[fri]-stale_fri} were current on their source clocks. Another {len(stale)-stale_fri} were older, {dates['']} unavailable and {dates[mon]} dated {mon}. The public commit followed at {utc(early['publication'])}. A51 retained the two German cards and counted {lag51} stale.

The [cursor probe](freshness/receipts.json) requested the same instrument with two end times. The {ny(probe['desk_cut']['request'])} NY backward cursor stopped at the hour beginning {ny(probe['desk_cut']['end'])}. Moving it to {ny(probe['last_complete']['request'])} returned the hour beginning {ny(probe['last_complete']['end'])} with positive volume. The endpoint is exclusive. This later probe proves the boundary behavior. It cannot identify the instant when the original provider first offered every bar. TL1 used a different hourly feed and coverage rule. A later date alone does not establish identical candles.

| Cohort | Roster | Original current | Later unpatched current | Patched replay current |
|---|---:|---:|---:|---:|
{cohorts}

The [second unpatched release](feed_review/README.md) advanced {old['All']['date_changes']['advanced']} dates and regressed {old['All']['date_changes']['regressed']} ({regressions}). It left DXY and all front futures behind. Replaying later blank-field masks reproduced both cash-index reversals. A warm repair now requires a verified candle with the same instrument, source, date and nonblank fields. A complete revision still replaces it.

- [#502]({url}/pull/502) waits for the post-cut quote window, requests the complete hour, refreshes mutable heads, excludes unfinished cached hours and retries missing cohorts. An entirely late cohort stops the release. A lone index or ETF cannot clear the spot or front-contract gate. A49 and A51 carry row dates and session ages. Their existing desk date and UTC capture remain distinct.
- At {utc(rr['replay']['as_of'])}, the {len(fx_gaps)} [incomplete FX paths](freshness/fx_gaps.csv) still lacked part of the Sunday opening. TL1 preserves the stated thin-pair convention and discloses the last observed hour. The summary excludes those early closes from same-session driver flags. Verified hourly futures remain provisional until settlement. {withheld} were withheld. [Session ledger](freshness/sessions.csv) · [Full source review](freshness/README.md).
- **Japan follow-up.** The MOF file ended on {mof['earlier_body']['JGB10Y']} at {utc(earlier_mof['checked_utc'])}. It reached {mof['later_body']['JGB10Y']} by {utc(official['JP10Y']['checked_utc'])}. Replacing just that file in the [matched-leg check](freshness/mof-followup.json) advanced both US–Japan spreads from {mof['earlier_body']['US_JP_2Y']['sessions_behind']} session behind to {mof['later_body']['US_JP_2Y']['sessions_behind']}. The earlier replay keeps its original vintage. [#506]({url}/pull/506) adds paired weekday catch-ups after late Japanese releases and after the Asia cash run.

| Instrument | Last verified at the incident | Cause and disposition |
|---|---|---|
| DE2Y and DE10Y | {by_name['DE10Y']['A51']} retained | Native request refused. Midday BBSSY has a different fixing. `source_blocked`. US–DE unavailable. |
| MYR5Y | {by_name['MYR5YKLIBOR3M']['A49_status']} | DTCC request failed. The cloud probe was refused. Insufficient depth is possible and unconfirmed. `source_blocked`. |
| AU10Y | {by_name['AU10Y']['A49']} | RBA F2 stopped there. `source_blocked` for a later matching observation. |
| UK10Y | {by_name['UK10Y']['A49']} | BoE series lag. The newer workbook lacks the required short node for an exact par conversion. `source_blocked`. |
| JGB10Y | {by_name['JP10Y']['A49']} | Later official file verified, as above. |
| EUR AAA 2Y and 10Y | {by_name['EU10Y']['A49']} | ECB zero-coupon curve lag. `source_blocked` at the [last check](freshness/official-followup.json). |

## Independent replication

The public snapshots have no parent history. Each historical calculation below uses a truncated set of re-acquired observations. Only the separate snapshot checks compare directly with published fields. Missing source history, holiday assumptions, vendor revisions and retained bars matter. [Methods and limitations](replication/README.md).

| Check | Coverage | Result |
|---|---|---|
| A49 and A51 on identical bars | {meta['signal_rows_per_asset']} rule-direction-timeframe rows and {meta['studies']} studies. {rep['D_assets']} daily and {rep['W_assets']} weekly series × {s['inputs']['steps']} observations across {len(set(row['group'] for row in coverage))} groups | {rep['replay_different']:,}/{rep['replay_checked']:,} checks differed, all in A49 tie handling. {rep['replay_missing_mismatch']} missingness differences. [Per-field maxima](replication/max_diffs.csv). |
| Direct A49/A51 snapshot | {rep['D_snapshot_assets']} daily and {rep['W_snapshot_assets']} weekly histories with matching dates | {rep['snapshot_different']:,}/{rep['snapshot_checked']:,} differences including {rep['snapshot_missing_mismatch']} missingness differences. [By field type](replication/by_group.csv). |
| Shards, mirrors, frozen statistics, units and suppression | {meta['assets']} assets | {rep['static_different']}/{rep['static_checked']:,} differences. [Breakdown](replication/static_checks.csv). |
| TL1 prefix replay | {tl_assets} markets, {tl_days:,} session cutoffs | All labels matched. Maximum numeric error {tl_err:.3g}. [Per-field maxima](reconciliation/tl1_diffs.csv). |
| Direct TL1 release | {tl_snap:,} dated state entries plus the last rows, reversals and report | No directional difference. {total(published,'different')} differences in ER, ER history length or spread in ATR. [Exceptions](reconciliation/tl1_exceptions.csv). |
| TM1 public-input kernel | {tm['n_assets']} markets, {tm['n_runs']} dated runs | {tm['mismatches']}/{tm['n_checked']:,} field mismatches at {tm['tolerance']:.0e} tolerance. [Maxima](reconciliation/tm1_fields.csv) · [missing areas](reconciliation/tm1_coverage.json). Private production rows are unobserved. |

**Direct exceptions.** A51 state differences ({daily_state} daily, {weekly_state} weekly), current flag and net differences were confined to AU10Y and JP10Y. Maximum net gap was {highest} family. A49 marker, age or transition discrepancies affected the four US par yields. The recovered histories are official close-only series. A retained mixed history could explain the differences. The available releases cannot prove the cause. [Directional exceptions](replication/direction_exceptions.csv). Counts include dependent fields and missingness, so they do not measure a frequency of incorrect market calls.

- [Source reconstruction](replication/sources.json) checked {rep['D_cuts']:,} daily observations. [Weekly reconstruction](replication/coverage.csv) matched {total(coverage,'W_observed'):,} dated candles. Synthetic [holiday and later close-only cases](replication/calendar_fixed.json) exposed a valid Friday label rejected on Thursday and an incomplete historical week reappearing after a later close-only bar. Both have regression tests.
- An up quote means base appreciation. A higher yield is positive in TL1 and Technicals. Reverse the TM1 rate sign because it models the bond direction. TL1 par yields use percentage points, Technicals uses basis points. The A49 Wilder ATR20, study-specific A51 Wilder measures and arithmetic TL1 ATR20 differ by design. Close-only TL1 ranges use absolute changes. [Scale, inversion and daylight saving probes](replication/calendar.json).
- [Futures roll checks](replication/futures_rolls.csv) covered {len(rolls)} contracts × {min(int(x['checked']) for x in rolls)} sessions. Strip and incoming-leg signs differed on {opposite}. Only {outgoing} had a confirmed outgoing delivery. Keep the unadjusted series marked roll-sensitive. A generic daily timestamp cannot establish contract identity. [Hourly overlap](replication/overlap.csv) · [delivery guard](replication/guard.csv).
- [No silent history rewrite](reconciliation/stress.json). TL1 now chooses a range or close-only rule at each bar. The published upper-middle ER convention for even samples is preserved. Archive failures produce diagnostics, malformed modern MOF dates fail validation, and public failures omit provider text. [Treasury bandwidth check](feed_review/checks.json) found {bp['exact_mismatches_early']} differing whole-bp ranks across {bp['exact_windows']:,} windows before correction, {bp['exact_mismatches_patched']} after, with {bp['cutoff_crossings']} squeeze threshold changes.

## Reconciliation

At the later cutoff, TL1 short and A51 fast disagreed on **{later['mapped_sign_diffs']}/{later['mapped']}** latest signs. The dates differed on {later['mapped_date_diffs']} and only **{later['fresh_common_dates']}** pairs were both current and on the same date. [Each asset's state](reconciliation/later/states.csv) · [pairwise disagreement by asset](reconciliation/later/disagreement.csv) · [observed inputs](reconciliation/later/inputs.csv) · [all pairs](reconciliation/later/totals.csv).

Use the interval ({later['session_window'][0]}, {later['session_window'][1]}] and intersect exact session dates after warm-up. Counts are pooled matched asset-days. Effective overlap can be shorter than two years. Neutral versus directional counts as a difference.

| Pair | Matched markets | Disagreements / common dates |
|---|---:|---:|
{table_rows}

- Of the TL1 short versus A51 fast differences, {hist_dates:,} were due to the ATR buffer alone, {bartype} to bars alone and {both} to both. These effects offset on {offset} other dates. Both use arithmetic averages. [Attribution](reconciliation/later/attribution.csv).
- TM1 adds a neutral band, log averaging, time-series momentum and channels. It can use different hours, ETFs in place of futures, alternative source tickers and bond-price direction. The comparison normalizes signs. The protected production clock and fallback overrides cannot be inferred from public observations. [Model and data counterfactuals](reconciliation/README.md#where-disagreements-come-from) · [second cutoff](reconciliation/later/README.md).
- A58 is a reconstruction of the requested SMA rule. The historical run archive is unavailable. {sum(not x['A58_fast'] for x in states)} rows lack enough recoverable history and DAX stops earlier. A formula implied by A51 is identified separately and excluded from historical counts.

## Release checks

At **{utc(run['as_of'])}**, the replay emitted {r['summary']} unique rows, comprising **{amounts['fresh']} fresh**, {amounts['partial']} partial, {amounts['stale']} stale and {amounts['unavailable']} unavailable. Of the fresh dates, {run['n_fresh_thin']} mark an early thin FX print. Public re-acquisition lacks part of the normal sealed history. These counts describe the test capture. A stale, missing or unmatched observation never receives a fabricated comparison.

| Area | Independent checks on the assembled output |
|---|---|
| Shared input | {r['A51']} A51 identities, {r['labels']} Trend labels and {r['summary']} rows. {run['confluence_matched']} current confluence joins. [Lineage](redteam/lineage/README.md) checked {e1['e1']:,} fields, {e1['overlay_rows']['cftc']} contract signs and {e1['overlay_rows']['laggard']} peer mappings. All {sum(x['eligible'] for x in exact_metrics.values()):,} whole-bp extension and volatility ranks matched the integer reference. |
| Flip proxy | [Next-close verification](replication/e2/README.md) used {e2['cuts']:,} cutoffs and {js['rungs']} chart boundaries. The skipped month in 12–1 delays the effect of the next close. Only distances are exposed. No inference of actual holdings. |
| Breadth and currencies | {r['breadth']} groups, {r['strength']} currencies. [Checks](verification/breadth.json) cover {sum(e3['current']['checks'].values())} current and {sum(e3['common_fx_date']['checks'].values())} common-date fields, with signed crosses and matched members. |
| Ratio rows | [Public-source checks](verification/ratios.json) reproduced {sum(v['status']=='checked' for v in e4.values())}/{len(e4)} inputs. The two existing slopes and VIX keep their identities. US–DE is blocked. SPX/UTEN uses adjusted ETF returns. Cross-market ratios align by session date and retain local close-time differences. |
| Driver residuals | [Independent QR replay](redteam/driver/README.md) checked {e5['n']} FX and index targets. {e5['statuses']['ok']} had both horizons. The captured Drivers release predates the new fit archive. All {sum(e5['published_horizons'].values())} shown observations use **labelled pre-window refits**, with {sum(e5['masked_horizons'].values())} more masked for early closes. Missing histories and stale drivers produce no flag. |
| Context only | [SHA-256 receipt](definitions.sha256.json) frozen at {utc(freeze['frozen_utc'])}. [Replication](redteam/context.json) checked {c['n_cells']:,} cells, {eligible} eligible and {too_few:,} marked *too few*, with {c['n_bootstrap_draws']:,} resamples. [Exact ties](redteam/context_ties.json) explain {sum(c['e1_vs_tl1_tercile_differences'].values())} historical tercile changes between native TL1 arithmetic and whole-bp E1, {len(c['current_tercile_differences'])} current. No selection by outcome. **A58/C01 found no tradable edge.** |
| Changes | [Event replay](verification/changes.json) checked {len(e7['event_checks'])} event types over {e7['assets']} × {e7['sessions']} sessions. The text held {run['events_in_text']}/{r['changes']} events and all asset rows in **{run['files']['ta_summary.txt']['bytes']:,} UTF-8 bytes**. When crowded, the count identifies any omitted tail. JSON keeps the full list. |
| Technicals studies | [Independent ranks](verification/study_ranks.json) matched {ranks['ranks']:,} percentiles within display precision and {ranks['new_flags']} new study flags. Exact rational ranks identified split ties on {', '.join(x['asset'] for x in dev)}. [Correction](verification/band_ties.json) reduced {band['different_before']} disagreements in {band['eligible']:,} windows to {band['different_after']}, with {band['tail_changed_before']} tail-class changes. Original A51 cells stay unchanged. |

### Readability and tests

- [Phone and desktop checks](ui/README.md) used local Chromium, simulated service responses and public-derived data. At {now['width']} px, the largest Trend table overflow dropped from {max(was['widestTables'])} to {max(now['widestTables'])} px. Visible TL1 dates rose from {was['lastDates']}/{was['labels']} to {now['lastDates']}/{now['labels']}. Delayed names in current notices fell from {was['staleNotices']} to {now['staleNotices']}. The [Singapore-midnight check](ui/ny_clocks.json) covers US winter and summer closes. The private chart comparison rejects wrong build or timeframe and measures the last valid print. No authenticated integration was exercised.
- [Verified suites](verification/receipt.json) · focused Technicals/TL1 plus related timing tests **{b['focus']['passed']} → {a['focus']['passed']}**. Broader Python checks **{b['all']['passed']:,} → {a['all']['passed']:,}**, plus {a['all']['subtests']} subtests each. Node **{b['node_passed']+b['supplemental_node']} → {a['node_passed']+a['supplemental_node']}** plus {a['standalone_js']} standalone runs per checkout. The focused tests are a subset. No SQL or authenticated tests ran.
- **Unrelated failure preserved.** `scripts/exa_sweep/tests/test_cb_feeds.py:{cap['line']}` expects a {cap['expected']}-call cap. The existing prompt allows {cap['prompt']}. It failed in both checkouts. The other {sum(v==0 for v in a['standalone_python_exit'].values())} assembled standalone Python files exited successfully.
- [Reproduction and review order](verification/README.md). The [workflow checks](verification/jobs.json) cover only the two authorized jobs. The [unchanged bundle and deskpack readers](verification/consumers.json) accepted both file sets. The local build used a matching, locally generated Technicals companion because the captured data branch predates it. Nothing was published to a live data branch. The five downstream readers can consume the same artifact after deployment. Editing those consumers was outside scope.
"""
    path = HERE / "audit.md"
    path.write_text(t, encoding="utf-8")
    print(path.name, len(ledger), findings)


if __name__ == "__main__":
    main()
