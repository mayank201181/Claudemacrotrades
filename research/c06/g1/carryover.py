"""Rebuild C05 coverage, source links and dispositions from the C06 pinned main commit."""
import csv
import io
import subprocess
from collections import Counter
from functools import cache
from pathlib import Path

BASE = "6ca027bde8cb4d2ed9a12dcd4545f297efb6fb85"
HERE = Path(__file__).resolve().parent
TL = "scripts/trendlabels/trendlabels.py"
UI = "site/technicals.js"
TR = "site/trend.js"
CH = "site/technical-charts.js"
FE = "technicals/feeds.py"
DA = "technicals/data.py"
PUB = "scripts/trendlabels/test_publication_clock.py"
POST = "tests/technicals/test_post_cut_refresh.py"

@cache
def source(path):
    return subprocess.check_output(["git","show",f"{BASE}:{path}"],text=True)

def location(path,term):
    line=next(i for i,s in enumerate(source(path).splitlines(),1) if term in s)
    return f"{path}:{line}"

# Tests run on the pinned base. C06 output references are relative to research/c06/g1.
entries = {
"F01":(FE,'cut = int(now.floor','Warm refresh bypasses the old head and ends one second before the next hourly boundary.',POST+' test_exclusive_cursor_retries_a_warm_head_in_the_same_hour'),
"F02":('technicals/daily.py','def retry_late','Both jobs retry missing cohorts. Final #502 deliberately publishes with late dates after the bounded retry. The earlier report described an obsolete hard stop.',POST+' test_late_futures_cohort_is_retried_then_published_as_late and '+PUB+' test_no_current_fx_cohort_cannot_be_hidden_by_dxy'),
"F03":(TL,'def _observed_hours','DXY and futures use completed validated hours until a settled daily observation replaces them.',PUB+' test_yahoo_reopening_live_price_never_becomes_last_close'),
"F04":(TL,'        if d.weekday() >= 5:',"TL1 excludes Friday post-close through Sunday pre-open. C06 G1-01 covers the separate, later H4 publisher.",PUB+' test_observed_fx_cut_does_not_include_the_closed_weekend_or_the_next_hour'),
"F07":(TL,'bars = [bar for bar in bars if bar[0] <= expected]','The acquisition clock bounds rates. MOF accepts the caller’s cutoff.',PUB+' test_a_delayed_class_reloads_the_response_and_exposes_only_final_bars'),
"R01":(TL,'hi5, lo5 = max(H','Momentum derives extrema per historical bar without selecting mode from a future tail.','scripts/trendlabels/test_trendlabels.py test_close_only_tail_never_rewrites_earlier_momentum'),
"TA01":('technicals/audit.py','and completed_week','Holiday Friday labels pass only after the actual preceding exchange close.','tests/technicals/test_release_clock.py test_clocks_and_short_exchange_week'),
"TA02":(DA,'eligible = close_known','An incomplete OHLC week stays excluded after a later close-only fixing.','tests/technicals/test_candle_sessions.py test_later_fixing_cannot_rewrite_an_incomplete_native_week'),
"TA03":(TL,'def checked_overnight','Require dated-contract and prior-session checks before accepting a generic overnight print.',PUB+' test_yahoo_reopening_live_price_never_becomes_last_close and test_no_inferred_delivery_or_exchange'),
"C05-TUI1":(UI,'const pickerStatus','Stale and unavailable flags are visible in the picker and coverage precedes ranking sections.','ui_main.json daily_visible and site/technicals.js coverage()'),
"C05-TUI2":(UI,'function own(','A build-matched companion supplies continuous-study percentiles and sample counts.','ui_main.json comparison_warning and public.json technicals'),
"CH01":(CH,"'Δ vs '",'Candle fields compare with the prior valid observation. Study values use the prior bar.','site/technical-chart-studies.js:204 and legacy_ui.json'),
"CH02":(CH,'const lastBar = bars.at','The last valid print supplies the date. Both frames use the market lag callback.','legacy_ui.json and site/technicals.js chartOptions'),
"F05":(TL,'thin FX, last observed bar','Only the three specified thin pairs admit an earlier observed hour. The clock note is retained.',PUB+' test_observed_fx_cut_does_not_include_the_closed_weekend_or_the_next_hour'),
"F06":(TL,'return freshness.is_session','Package execution uses venue calendars. The documented stdlib fallback remains separate.',PUB+' test_calendar_cut_and_equity_exception'),
"F08":(TL,'def expected_session','Eligibility follows the bell. The acquisition delay is separate.',PUB+' test_calendar_cut_and_equity_exception and '+POST+' test_acquisition_grace_is_local_and_bounded_across_dst'),
"F09":(FE,'one = one.loc[one.index + pd.Timedelta','Retrieval-time filtering excludes a cached forming hour.','legacy_checks.json cached_hour'),
"F10":(TL,'errors[symbol] = "source_blocked"','TL1 emits failure classes only. The separate new H4 path was checked independently.','legacy_checks.json provider_text_absent'),
"F11":('technicals/indicator_publish.py','meta["id"]: row_clock','Indicator clocks follow the actual card, including retained sovereign cards.','public.json technicals.shard_clock_comparisons and tests/technicals/test_release_clock.py'),
"F13":(FE,'def _absent_session_hours','PR #555 adds omitted weekday-session slots before the approved bounded quiet carry. Weekend gaps stay absent. A carried hour is still not an observed quote.','tests/technicals/test_quiet_hours.py test_absent_sunday_open_rows_are_added_and_carried'),
"F14":(FE,'def previous_cash_bar','Only a previously verified matching same-session candle can repair blank revisions.',POST+' test_cash_index_blank_revision_never_erases_a_proven_close'),
"F15":(TL,'MOF history unavailable','A lost MOF archive issues a diagnostic. Malformed modern dates fail explicitly.',PUB+' test_mof_history_warning_and_unparseable_modern_date'),
"F16":(UI,'due = Math.min(due, nyClose','SGT midnight cannot advance the New York cut. The published lag is a floor.','tests/c05_market_clocks.test.cjs summer and winter on both tabs'),
"R02":(TL,'0: "is now flat"','TL1 announces a tie as flat. The later statistics logic needed a separate fix.','scripts/trendlabels/test_trendlabels.py test_flat_primary_never_reported_as_down'),
"R04":(TR,'bond price direction, up means yield down','The hover note separates TM1’s bond direction and ETF proxies from TL1.','legacy_ui.json'),
"R05":('supabase/functions/dash-trend/index.ts','const NY_CLOSE_KEEP_DAILY','Protected TM1 still has three exceptions and a daily fallback. C06 adds a display note only. No live service checked.','README.md Trend Monitor and TM1 source lines 25–28, 51–55'),
"TA04":(UI,'has not since reversed','The C05 family guide and reference are correct. The later overview again suggests permanent cancellation and calls neutral flags flips. C06 corrects this wording.','technicals/indicators.md and ui_main.json neutral_only_contraction'),
"TA07":('technicals/publish.py','def load_frames','A public build ID and observation date cannot identify the entire mixed sovereign input vintage. No current error inferred.','research/c05/replication/direction_exceptions.csv and public.json technicals'),
"TR01":(TR,'!x.r.stale && x.c[n - 1].score','TL1 displays dates and removes delayed rows from notices. C06 separately corrects the notice count.','ui_main.json trend_labels_with_date and tests/c05_trend.test.cjs'),
"TR02":(TR,'of prior range','TM1 detail places the close against its 200-session average and prior annual range.','legacy_ui.json'),
"C05-TUI3":('site/style.css','.ti .ti-rail button { white-space:normal','The later specific rule wraps study chips. Both tested widths fit.','mobile_main.json study_chip_overflow'),
"CH03":(CH,'data.frame !== query.frame','Wrong build, asset or frame fails before painting candles.','legacy_ui.json'),
"F12":(DA,'; daily chart rejected','Private coverage records rejected daily, hourly and Dukascopy parsers by exception class.','legacy_checks.json rejected_feed_diagnostics'),
"Q01":('technicals/costs.py','import pandas as pd','No NumPy import remains.','legacy_checks.json costs_unused_numpy_absent'),
"R03":(TL,'er_med = sorted(win)','Even samples retain the upper middle observation as specified. C06 makes the convention visible.','legacy_checks.json upper_middle'),
"TA05":('technicals/signals.py','On whole-bp Treasury spreads','Whole-bp bandwidth ties use the equivalent squared ranking quantity.','tests/technicals/test_bp_bandwidth.py test_bp_bandwidth_ranks_ties_causally'),
"TA06":(DA,'BZ=F is the NYMEX','Brent’s NYMEX contract uses the CME calendar.','tests/technicals/test_bp_bandwidth.py test_brent_is_a_cme_group_financial_future'),
"TR03":('site/style.css','.dr-stored .tablewrap .grid td {','Legacy TM1 fits at 390px. The newer TL1 statistics and overview require a different mobile fix.','mobile_main.json tm1_wrapper_overflow'),
}
statuses={"TA04":"partial_regression","R05":"protected_convention","R03":"preserved_convention",
          "TA07":"vintage_unresolved","F13":"mitigated_quiet_carry"}
if __name__=='__main__':
    old=list(csv.DictReader(io.StringIO(source('research/c05/audit_findings.csv'))))
    assert set(r['id'] for r in old)==entries.keys() and len(old)==len(entries)
    with (HERE/'carryover.csv').open('w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['c05_id','severity','main_status','main_file:line','assessment','check'])
        for r in old:
            key=r['id']
            path,needle,message,check=entries[key]
            out.writerow([key,r['severity'],statuses.get(key,'fixed'),location(path,needle),message,check])
    print(Counter(statuses.get(k,'fixed') for k in entries))
