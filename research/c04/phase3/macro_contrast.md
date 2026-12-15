# How close are the two nearest macro states?

**[2023-10](macro_paths.html#FULL-SPX) is closer in 7 of 9 FULL blocks**, led by rates and prices. [2018-09](macro_paths.html#FULL-SPX) is closer on valuation and labour. On the squared distance used for ranking, those differences offset 79% of the first date’s advantage elsewhere.

Both match the current six-month Fed move of +50.0 bp. The upper bounds were 5.50% and 2.25%, against 4.25% now.

- For [2023-10](macro_paths.html#FULL-SPX), the **valuation** block accounts for 81.2% of the squared mismatch.
- For [2018-09](macro_paths.html#FULL-SPX), the **rates** block accounts for 25.7% of the squared mismatch.
- Current readings above all 5 FULL matches include [US 10Y TIPS yield](macro_signatures.html#FULL-tips) by 33.0 bp, [Federal deficit / GDP](macro_signatures.html#FULL-fiscal) by 0.29 pp, [CAPE](macro_signatures.html#FULL-cape) by 5.98 turns and [DXY change, 6m](macro_signatures.html#FULL-usd) by 0.59 pp.

## The gaps in economic units

Gaps are **earlier minus current**. Dates are observation references, including the last effective Fed change. Monthly labels can fall on the first or last day. The [level table](macro_contrast.csv) separates those dates from the available release times or timing proxies.

|FULL input|Current|[2023-10](macro_paths.html#FULL-SPX) gap|[2018-09](macro_paths.html#FULL-SPX) gap|
|---|---:|---:|---:|
|[Industrial output YoY](macro_signatures.html#FULL-ip)|1.66% · 2026-10-31|−1.74 pp · 2023-08-31|+1.58 pp · 2018-07-31|
|[US CLI change, 3m](macro_signatures.html#FULL-us_cli)|0.14 pts · 2026-10-01|+0.22 pts · 2023-08-01|−0.31 pts · 2018-06-01|
|[G7 CLI change, 3m](macro_signatures.html#FULL-g7_cli)|0.17 pts · 2026-10-01|+0.02 pts · 2023-08-01|−0.40 pts · 2018-06-01|
|[CPI-U NSA YoY](macro_signatures.html#FULL-cpi)|3.68% · 2026-11-30|+0.02 pp · 2023-09-30|−0.98 pp · 2018-08-31|
|[Change in CPI YoY, 6m](macro_signatures.html#FULL-delta_cpi)|−0.57 pp · 2026-11-30|−0.71 pp · 2023-09-30|+1.06 pp · 2018-08-31|
|[Unemployment](macro_signatures.html#FULL-jobless)|4.00% · 2026-11-30|−0.30 pp · 2023-09-30|−0.20 pp · 2018-08-31|
|[Fed target upper bound](macro_signatures.html#FULL-fed)|4.25% · 2026-12-10|+125.0 bp · 2023-07-27|−200.0 bp · 2018-09-27|
|[Fed change, 6m](macro_signatures.html#FULL-delta_fed)|0.50 pp · 2026-12-10|0.0 bp · 2023-07-27|0.0 bp · 2018-09-27|
|[US 10Y TIPS yield](macro_signatures.html#FULL-tips)|2.79% · 2026-12-11|−33.0 bp · 2023-10-31|−188.0 bp · 2018-09-28|
|[US 10Y less 2Y](macro_signatures.html#FULL-slope)|14.0 bp · 2026-12-14|−33.0 bp · 2023-10-31|+10.0 bp · 2018-09-28|
|[AA financial CP less bill](macro_signatures.html#FULL-paper)|12.0 bp · 2026-12-11|−2.0 bp · 2023-10-31|+6.0 bp · 2018-09-28|
|[Federal deficit / GDP](macro_signatures.html#FULL-fiscal)|6.58% · 2026-11-30|−0.29 pp · 2023-09-30|−2.16 pp · 2018-08-31|
|[CAPE](macro_signatures.html#FULL-cape)|38.37× · 2026-11-30|−8.57 turns · 2023-09-30|−5.98 turns · 2018-08-31|
|[Earnings YoY](macro_signatures.html#FULL-eps)|25.62% · 2026-09-30|−30.08 pp · 2023-07-31|−7.87 pp · 2018-06-30|
|[DXY change, 6m](macro_signatures.html#FULL-usd)|6.18% · 2026-12-14|−1.28 pp · 2023-10-31|−0.59 pp · 2018-09-28|
|[WTI change, 6m](macro_signatures.html#FULL-oil)|3.01% · 2026-12-14|+3.84 pp · 2023-10-31|+17.69 pp · 2018-09-28|

## Where the SPX paths separated

The two SPX returns were **15.86 pp apart at one month** and **29.51 pp apart at three months**. The other 3 observed FULL moves at three months ranged from −0.83% to +6.30%.

In both episodes the nominal 10Y yield fell and trailing earnings rose over three months. By month one the GZ spread and VIX had already fallen alongside the SPX gain and risen alongside the loss. The split persisted at month three. Small caps moved with SPX at both horizons. CAPE followed SPX too. Its price numerator makes that link partly mechanical. Concurrent moves do not establish what caused the equity gap.

|Cumulative move · +1m → +3m|2023-10|2018-09|
|---|---:|---:|
|[SPX](macro_paths.html#FULL-SPX)|+8.92% → +15.54%|−6.94% → −13.97%|
|[Russell 2000](macro_paths.html#FULL-RUT)|+8.83% → +17.15%|−10.91% → −20.51%|
|[US 10Y nominal yield](macro_paths.html#FULL-US10Y)|−51.0 bp → −89.0 bp|+10.0 bp → −36.0 bp|
|[GZ corporate spread](macro_paths.html#FULL-GZ_SPREAD)|−23.5 bp → −32.4 bp|+15.2 bp → +64.6 bp|
|[VIX](macro_paths.html#FULL-VIX)|−5.22 vol pts → −3.79 vol pts|+9.11 vol pts → +13.30 vol pts|
|[Trailing earnings](macro_paths.html#FULL-EARN)|+1.46% → +2.73%|+0.51% → +1.53%|
|[CAPE](macro_paths.html#FULL-CAPE)|+1.24 turns → +3.28 turns|−1.58 turns → −4.33 turns|

Dates run from match to +1m and +3m. GZ, CAPE and earnings use monthly references. Earnings moves use Shiller’s trailing levels. The initial state uses lagged annual growth.

- SPX, Russell 2000, US 10Y nominal yield and VIX · 2023-10-31 → 2023-11-30 → 2024-01-31 / 2018-09-28 → 2018-10-31 → 2018-12-31
- GZ corporate spread, Trailing earnings and CAPE · 2023-10-31 → 2023-11-30 → 2024-01-31 / 2018-09-30 → 2018-10-31 → 2018-12-31

## Does the ordering survive a different lens?

Compare ranks and distances within each row only. The last column uses the full selected set with available SPX paths.

|Lens|[2023-10](macro_paths.html#FULL-SPX) in set|[2018-09](macro_paths.html#FULL-SPX) in set|Shared with FULL|SPX +3m · higher · range|
|---|---:|---:|---:|---:|
|[FULL](macro_paths.html#FULL-SPX)|#1 · 0.696|#2 · 0.749|5/5|3/5 · −13.97% to +15.54%|
|[EX_VAL](macro_paths.html#EX_VAL-SPX)|#1 · 0.320|#2 · 0.716|5/5|3/5 · −13.97% to +15.54%|
|[RANK](macro_paths.html#RANK-SPX)|#1 · 0.171|#3 · 0.214|3/5|3/5 · −13.97% to +15.54%|
|[RELEASE](macro_paths.html#RELEASE-SPX)|Outside set · 1.118|#1 · 0.686|2/5|4/5 · −13.97% to +9.66%|

The 20 selections cover 10 distinct months. EX_VAL removes earnings and CAPE. RANK compares percentiles of the FULL fields. RELEASE uses OECD first editions for production, prices and labour. It also omits fiscal and valuation data, switches production to a three-month change and measures unemployment relative to its 12-month low. These changes prevent isolating a vintage effect.

**Six-month change in inflation for 2018-09.** [FULL](macro_signatures.html#FULL-delta_cpi) uses −0.57 pp (2026-11-30) now and +0.49 pp (2018-08-31) then, a +1.06 pp gap. [RELEASE](macro_signatures.html#RELEASE-vintage_delta) uses +0.48 pp (2026-09-01) now and +0.75 pp (2018-06-01) then, a +0.27 pp gap.

Cutoff 14 December 2026, 23:53 UTC. [Method](macro_state.md) · [Original selections](months.csv) · [Field contributions](differences.csv) · [Inputs and dates](state_now.csv) · [Forward observations](outcomes.csv) · [Search coverage](search.csv.gz)
