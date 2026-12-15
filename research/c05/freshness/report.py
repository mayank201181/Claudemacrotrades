"""Refresh the incident note from saved date-only receipts. No network input."""

from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

from evidence import HERE, by, items, read


def text():
    snap = read(HERE / "receipts.json")
    index = by(items(HERE / "sessions.csv"))
    gaps = by(items(HERE / "fx_gaps.csv"))
    rows = list(index.values())
    tech = snap["release"]["technicals"]
    trend = snap["release"]["trend"]
    at = datetime.fromisoformat(tech["snapshot"])
    expected = at.date().isoformat()
    fri = index["EURUSD"]["A49"]
    counts = Counter(r["A49_status"] for r in rows)
    daily = Counter(r["A49"] for r in rows)
    cards = Counter(r["A51_status"] for r in rows)
    scheduled = [r["asset"] for r in rows if r["A49"] == fri and r["A49_status"] == "fresh"]
    lagged = [r for r in rows if r["A49"] == fri and r["A49_status"] == "stale"]
    assert daily[fri] == len(lagged) + len(scheduled)
    assert not any(r["parents"] for r in (tech, trend))
    assert {r["asset"] for r in rows if r["group"].startswith("FX") and r["replay_status"] == "stale"} == set(gaps)
    assert all(index[k]["SGT_lag"] == "1" for k in scheduled)
    ny = ZoneInfo("America/New_York")
    ts = lambda s: datetime.fromisoformat(s).astimezone(ny).strftime("%H:%M:%S")
    stamp = lambda s: datetime.fromisoformat(s).strftime("%Y-%m-%d %H:%M:%S UTC")
    cursors = snap["probe"]["events"][0]
    old, fix = cursors["desk_cut"], cursors["last_complete"]
    vol = snap["replay"]["counts"]
    covered = sum(x["n"] for x in vol.values())
    corrected = sum(x["after"] for x in vol.values())
    lines = "\n".join(
        f"| {name} | {x['n']} | {x['before']} | {x['after']} | {x['n'] - x['after']} |" for name, x in vol.items()
    )
    quarter = [r["hours"] for r in snap["alternates"] if r["source"] == "quarter_hours"]
    minute = [r["code"] for r in snap["alternates"] if r["source"] == "minutes"]
    assert len(quarter) == len(minute) == len(gaps) and len(set(minute)) == 1
    overnight = [r["bounded"] for r in snap["clock_probe"] if "bounded" in r]
    provisional = ", ".join(r["TL1"] for r in rows if r["TL1_note"].startswith("Provisional"))
    rejected = ", ".join(r["TL1"] for r in rows if r["TL1_note"].startswith("Hourly futures"))
    official = by(snap["official"])
    boe = snap["boe-check"]
    assert boe["comparison"][-1]["missing_joined"] == [0.5]
    sdr = by(items(HERE.parents[2] / "technicals" / "sdr_print_coverage.csv"), "series")["MYRKLIBOR3M"]
    sdr_day = datetime.fromisoformat(index["MYR5YKLIBOR3M"]["expected"])
    jp, eu, au, uk = [index[s] for s in ("JP10Y", "EU10Y", "AU10Y", "UK10Y")]
    de = index["DE10Y"]
    assert index["DE2Y"]["A51"] == de["A51"]
    assert all(official[r["asset"]]["last"] == r["A51"] for r in (jp, eu, au, uk))
    return f"""# C05 freshness incident and source checks

**The Technicals collector excluded the closing Dukascopy hour.** The post-cut run at {stamp(tech["snapshot"])} ({ts(tech["snapshot"])} New York) requested a backward cursor of {ts(old["request"])} NY. This endpoint excludes an hour that starts exactly on the cursor. The [EURUSD probe](receipts.json) ended at {ts(old["end"])} NY with the old cursor. Changing only the cursor to {ts(fix["request"])} returned the required {ts(fix["end"])} hour with positive volume. A warm retry within the hour could reuse the same old file. A later vendor probe verifies cursor behavior. It cannot establish the minute at which each original bar first became available.

## What the two releases actually contained

- [Technicals](https://github.com/mayank201181/Claudemacrotrades/tree/{tech["sha"]}) published at {stamp(tech["publication"])}. Of {len(rows)} A49 rows, **{counts["stale"]} were stale**. **{daily[fri]} ended on Friday {fri}**, including {len(lagged)} stale and {len(scheduled)} current against their source clock. {daily[expected]} ended on Monday, {counts["unavailable"]} were unavailable and {counts["stale"] - len(lagged)} stale rows were older than Friday. A51 retained two German cards, hence {cards["stale"]} stale and {cards["unavailable"]} unavailable.
- [TL1](https://github.com/mayank201181/Claudemacrotrades/tree/{trend["sha"]}) sampled at {stamp(trend["snapshot"])}. It used Yahoo hourly FX and a looser minimum observation rule. Its Monday date does not certify a complete 24-hour path. The [independent session checks](../reconciliation/sessions.csv) count closed-weekend contamination and missing closing hours.
- [All row dates](sessions.csv) keep the source cutoff separate from `freshness.json`'s previous Singapore close, measured on {snap["release"]["sgt_day"]}. The extra session of age applies to {", ".join(scheduled)}. DTCC waits for complete reporting days. MOVE was due at 18:00 NY. The additive `sessions_behind` in the new code counts eligible sessions against each instrument's acquisition deadline. A missing observation receives a null lag.

## Public replay

The [fix](https://github.com/mayank201181/Claudemacrotrades/pull/502) waits until 17:15 NY on an early post-cut live run. It requests the last complete hour with an exclusive endpoint, refreshes the mutable head, discards any cached hour captured before completion and retries delayed cohorts. A remaining wholly late cohort blocks publication. DXY cannot clear a missing spot class, and ETFs cannot clear the front-futures check. Scheduled source delays and incomplete paths remain dated. The calendar tests use the package invocation installed by the Trend workflow. The isolated standard-library command has no local exchange tables.

Reacquired public Technicals inputs, replayed at {stamp(snap["replay"]["as_of"])}, passed the output audit for {covered} affected instruments. {corrected} had the expected session. Blank replay fields in [sessions.csv](sessions.csv) mean outside this check. TL1 ran separately at {stamp(snap["tl1_replay"]["as_of"])} on {snap["tl1_replay"]["n"]} instruments. No data branch was written.

| Technicals cohort | Total | Current before | Current on replay | Still behind |
|---|---:|---:|---:|---:|
{lines}

- **Incomplete FX.** All {len(gaps)} remaining spot rows lacked Sunday 17:00 and 18:00 NY in Yahoo. Explicit null quotes can be carried under the existing quiet-hour rule. Missing timestamps cannot. Dukascopy USDTRY had {gaps["USDTRY"]["duka_n"]}/24 hours. The [slot ledger](fx_gaps.csv) lists every pair. Yahoo quarter-hour data covered {min(quarter)}–{max(quarter)} of 24 distinct hours. The Dukascopy BI5 minute archive returned HTTP {minute[0]}. [FXCM](https://github.com/fxcm/MarketData/blob/master/CandleData/README.md) lists none of these pairs, updates weekly and limits use to personal purposes. `source_blocked` for a complete same-instrument path. No fictitious openings, cross-leg ranges or daily FX candles were used. TL1 still permits a post-noon last print on INR, IDR and BRL and marks the actual hour when early.
- **DXY and futures.** Yahoo's regular period extended beyond the NY cut. Even bounding the daily request at 17:00 NY, {sum(r["close_matches_live"] for r in overnight)}/{len(overnight)} closes matched the later live quote within relative tolerance 10⁻⁵. {sum(r["close_matches_completed"] for r in overnight)} matched the completed hourly close. These are later paired requests, so they cannot establish which quote the original publisher saw. [Delivery checks](../replication/guard.csv) require prior daily high and low agreement and every hourly field to match a named delivery for futures. DXY uses 24 observed hours. Provisional on replay are {provisional}. Withheld until a settled daily bar are {rejected}. The hourly close can differ from settlement.

## Dated inputs still behind

Both public commits have zero parents. Earlier release counts cannot be inferred from these two commits. [STATUS.md](../../../STATUS.md#L343-L355) documents repeated sovereign delays. The dated public responses and exact URLs are in [receipts.json](receipts.json). Here `source_blocked` means the stated same-session instrument had no verified timely public substitute. The reason distinguishes publisher delay from denied access.

| Instrument | Last verified | Evidence and disposition |
|---|---|---|
| DE2Y, DE10Y | {de["A51"]} · {de["SGT_lag"]} behind | Retained A51 only. The native rows report {snap["release"]["de_fallback"]["DE10Y"]}. [BBSSY](https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR.A630.000000WT1010.A?format=csv) is a midday reference. The existing EOD definition excludes it. `source_blocked`. |
| AU10Y | {au["A51"]} · {au["SGT_lag"]} behind | [RBA F2]({official["AU10Y"]["url"]}) series FCMYGBAG10D stopped there. Publication lag, `source_blocked` for a newer matching public close. |
| UK10Y | {uk["A51"]} · {uk["SGT_lag"]} behind | [BoE IUDMNPY]({official["UK10Y"]["url"]}) stopped there. The [nominal curve workbook]({official["UK10Y_book"]["url"]}) reached {boe["candidate"]} but lacked the six-month spot node required by the existing par conversion. No interpolation. `source_blocked`. |
| JP10Y / JGB10Y | {jp["A51"]} · {jp["SGT_lag"]} behind | [Japan MOF]({official["JP10Y"]["url"]}) still ended there at {stamp(official["JP10Y"]["checked_utc"])}. Next-session publication lag, `source_blocked` at the cut. |
| EU2Y, EU10Y / EUR10Y_AAA | {eu["A51"]} · {eu["SGT_lag"]} behind | [ECB YC 2Y]({official["EU2Y"]["url"]}) and [10Y]({official["EU10Y"]["url"]}) agreed on the latest dated observation. Next-session publication lag, `source_blocked` at the cut. |
| MYR5YKLIBOR3M | Unavailable | The release says source request failed. A [DTCC report](https://pddata.dtcc.com/ppd/api/report/cumulative/cftc/CFTC_CUMULATIVE_RATES_{sdr_day:%Y_%m_%d}.zip) probe received a cloud gateway 403. The [frozen audit](../../../technicals/sdr_print_coverage.csv) had {sdr["three_print_days"]}/{sdr["business_days"]} qualifying days through {sdr["window_end"]}, exactly the admission threshold. A depth failure is plausible but unconfirmed. `source_blocked`. |
| COP5YIBR | {index["COP5YIBR"]["A51"]} | DTCC eligibility required at least three qualifying prints on {index["COP5YIBR"]["expected"]}. The public files cannot distinguish low depth from incomplete report coverage. `source_blocked`. |
| KOSPI, NIFTY | {index["KOSPI"]["A51"]} in Technicals | Yahoo's dated cash rows lacked closes. Technicals requires an independent same-date confirmation for that repair. TL1 accepted a same-session regular quote. `source_blocked` for the independently confirmed close at the cut. |
| AS51 and later NKY | {index["ASX200"]["TL1_after"]} on TL1 replay | Yahoo can advance metadata to the next exchange day before finalizing the prior daily close. AS51 was already delayed in the original Trend release. NKY became unavailable for the latest day on re-fetch. Technicals had the dated observation. `source_blocked` for the TL1 daily input at replay. |

## Reproduce

Use [the baseline acquisition steps](../reconciliation/README.md#reproduce) to populate the off-repository cache. Use Python 3.12 with the Technicals and Hybrid requirements. From the relevant checkout set `PYTHONPATH=.`. Point `D` to the pinned data checkouts, `C` to private working storage, `F` to this folder and `L` to a scratch directory. Run `probe.py` and `inspect_vendor.py` on pinned main, `refresh_public.py` and `check_fresh.py` on the audit branch. The [command list](reproduce.md) includes the offline before/after fixtures. Live requests are subject to vendor revision and archive expiry. No bypass was attempted after a refusal.
"""


if __name__ == "__main__":
    (HERE / "README.md").write_text(text())
