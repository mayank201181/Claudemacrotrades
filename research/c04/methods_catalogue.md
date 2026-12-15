# Ways to construct a historical analog

The slate distinguishes the source of similarity from the subsequent return. A date in June can match December except in the two calendar comparisons. **Run** means a pre-registered family or variant. **Idea** means outside the search, with zero forecasts or tests. The detailed algorithms and the exhaustive keys live in [definitions](definitions.md) and [grid](grid.csv.gz).

The last column before risk estimates distinct, spaced opportunities over an ordinary 20–25 year daily history through the snapshot. These are **design expectations**, rounded conservatively for co-movement and repeated states. Event counts refer to independent episodes. They are neither fitted sample sizes nor the number of independent weekly predictions. Daily inputs start at the first usable clean bar in [coverage](coverage.csv). The dates below give source floors, often before the first executable quote or feature warm-up. Approximate dates refer to the retrieved inventory, C01 source notes or the named source series. See the frozen equations for the actual start rule.

|Status and space|What to compare|Alignment|Inputs and earliest relevant vintage|Expected independent opportunities|Principal false positive|
|---|---|---|---|---:|---|
|Run · PATH|Correlation of 20, 60, 120, 250 point paths|Any session ending at same relative origin|Own quotes. Clean SPX from 1962, direct FX from 2003|20–180|Local trend repeated across shifted windows|
|Identity · PATH|Euclidean distance on the same centred, unit variance paths|Same four windows|Same as correlation|Same as above|Exactly the same ranking as correlation. Counting this as a second vote doubles evidence|
|Run · PATH|Constrained dynamic time warping of the 60 point profile, compressed into 12 bins|End anchored, local timing slack|Same cash and FX histories|40–100|Extra flexibility finds noise and suppresses timing mistakes|
|Idea · PATH|Time-warp the uncompressed 20, 120 and 250 point paths|Endpoints fixed|Same instrument histories|20–180|Selecting a band after seeing the path|
|Idea · PATH|Turning-point sequence and swing lengths|Last confirmed reversal|Daily quotes from own start|20–80|Hindsight from a future-confirmed extreme|
|Idea · PATH|Rank-coded up and down runs|End of a run known at t|Daily quotes from own start|60–170|Overweighting low-volatility trends|
|Run · STATE|Own momentum, displacement, relative volatility and drawdown|Any close|Own bars, one year of warm-up|60–160|Several measures of the same move|
|Run · STATE|Own state plus DXY, yield, oil, US stock, VIX and credit|Last published value at the local cut|Credit from 1997, crude contract from 2000, later of remaining histories|40–130|Mixing Asia's close with America's future|
|Run · STATE|M-DESK eight features with extra own weight|Any date from September 2008|Own bars, DXY, US10Y, Brent, SPX|35–120|Outlier neighbours chosen from overlapping cycles|
|Idea · STATE|Balance-sheet stress using bank equity, credit and funding|After the last available publication|CP spread from 1997, bank index needed from same period|15–40|Crisis concentration|
|Run · TAIL|Downside variance fraction, largest absolute daily move and up-day fraction|End of 63 sessions|OHLC or closes, own start|40–100|An isolated jump affects three months of matches|
|Run · CALENDAR|Same-month path correlation|Calendar month of each endpoint|Own 60-session paths|10–30|Calendar sparsity, holiday effects|
|Run · CALENDAR|Same-month state distance|Calendar month of each endpoint|Own state after one year|10–30|Subsampling in rising markets|
|Idea · CALENDAR|Same ISO week with day-count control|ISO week|Same own history|10–25|Week 53 and moving holidays|
|Run · MACRO|US activity, job gap, CPI level and change, policy gap and curve|As-of monthly snapshots, weekly and monthly origins|OECD first editions 1999, US CLI from 2001, H.15 from 1950s|10–50|Revised predictors, broad business cycles|
|Run · MACRO|G7 and US leading indicators, US output, inflation, real yields and short credit|Same publication clock|G7 first CLI February 2001, US real yield March 2003|10–45|Discontinued aggregates and common US loading|
|Run · MACRO|Funds level and changes, slope, long rate and trend|Lagged monthly averages|Federal Reserve H.15 from September 1954 jointly|20–100|Structural decline in nominal rates|
|Idea · MACRO|Survey breadth, inventories and order acceleration|First ISM / PMI releases|Long US manufacturing survey back to late 1940s, no verified first-print feed here|20–80|Backcast survey components and changing weights|
|Idea · MACRO|Growth and inflation forecast surprises|Publication instants|Vintage forecasts and survey medians required from 1990s, unavailable here|30–80|Revisions masquerading as surprises|
|Run · PATH|12-month profile in long equity and rate history|Delayed monthly observations|Shiller joint monthly averages from January 1871|60–140|Monthly averages cannot be entered at their published level|
|Run · MACRO|Long rate, changes and inflation in Shiller history|Lag all series together|Same archive from January 1871|25–90|Retrospective interpolation and changing instruments|
|Run · POLICY|Time since a first hike|Same central bank and event age|RBA 1990, Fed 1994, BoE 1997, BoJ 1998, BoC and ECB 1999 onward|2–10|Mistaking elapsed days for a common causal shock|
|Run · POLICY|Time since last hike confirmed by a subsequent cut|Anchor at hike, admit only after cut|Same official decision series as first hike|1–7|Knowing the top in advance|
|Run · POLICY|Time since first cut|Same bank and age|Same policy sources|2–10|Dividing episodes by a recession dated later|
|Run · POLICY|First cumulative 25 bp increase off a cutting low|Observable crossing date|Same policy sources. Realised policy proxy|1–8|Conflating delivered rates with market repricing|
|Run · POLICY|A cut after a pause|Age since resumed easing|Same policy histories|2–10|Counting multiple actions within one downturn|
|Idea · POLICY|Median dot for a fixed forward year turns up|SEP publication timestamp|Fed projections with a policy path from 2012|1–6|Year roll and small committee sample|
|Idea · POLICY|Market-implied one-year policy path turns|First weekly 25 bp rise after a fall|Matched public forwards required across contracts, start unverified|10–30|Conflating risk premia and policy expectations|
|Run · POLITICAL|First or repeat presidential inaugural address|Same term type and elapsed days|American Presidency Project from 1789, with truncation to traded history|2–10|Policy changes not identified by officeholder|
|Run · POLITICAL|US duty increases on Chinese imports|Age since implementation|Selected PIIE tranches from July 2018|1–4|Clusters and preannouncement|
|Run · SHOCK|Large oil jump|First qualifying shock after cooldown|WTI archive from August 2000|5–25|Mechanical roll gap or pandemic outlier|
|Idea · SHOCK|War and supply disruption|Timestamp of first independently reported outage|Official physical supply record required, possible from 1970s|2–8|Retrospective choice of wars|
|Run · DIVERGENCE|US stocks against EUR, GBP and AUD|Latest common completed session|Direct FX from 2003, SPX earlier|10–100|Calling a daily return an overnight move|
|Run · DIVERGENCE|Same comparison adding KRW|Common session only|Direct KRW 24-hour bars, short rolling history from roughly 2024|0–5|Thin or shut local markets|
|Run · DIVERGENCE|Dollar versus US long yield|Same published day|DXY usable from 1985, US10Y OHLC from 1993|20–120|Signs largely reflect general risk and duration shocks|
|Idea · DIVERGENCE|US equity futures overnight versus contemporaneous FX|Synchronized intraday window|Verified long ES and 17:00 FX intraday panels required, joint start unverified|10–50|Different time zones and partial holidays|
|Run · CORRELATION|20 and 60 day cross-asset correlation geometry|Common dates through cutoff|DXY, SPX, US10Y, Brent from July 2007 jointly|20–90|Shared windows and noisy off-diagonal estimates|
|Run · VOLATILITY|Index option term slope and implied minus realised gap|US closes available locally|Clean VIX from 1992, VIX3M from November 2007|20–100|Volatility persistence mistaken for return predictability|
|Run · VOLATILITY|Joint rates and equity implied volatility|Latest completed releases|Same plus verified MOVE, blocked source. No valid joint start assumed|0–60|Ticker collision or launch backfill|
|Run · POSITIONING|Seven-contract CFTC z vector|Release-lagged weekly states|Legacy futures from 2000 and 156 report weeks of warm-up|15–80|Shutdown catch-up and contract revisions|
|Idea · POSITIONING|Crowded extremes with price disagreement|First release after a positioning turn|Same reports, about 2003 onward|5–30|Reusing a multi-week extreme|
|Run · CURVE|Three components of US curve|Simultaneous Treasury quotes|Common 2/5/10Y from 1976|20–100|Look-ahead from full-sample PCA|
|Run · CURVE|Japanese term structure|Publication-dated MOF nodes|Published history after March 2010 guard|5–45|Binding yield targets and publication lags|
|Run · CURVE|German benchmark curve|Synchronous 2/5/10Y|No jointly verified close in initial audit|0|Euro AAA or a noon print is a different series|
|Run · ENSEMBLE|Agreement of price shape and equity volatility structure|Simultaneous forecasts, recomputed inside walk-forward|VIX3M and own path from 2007 at earliest|10–70|Family dependence and fewer forecasts|
|Idea · ENSEMBLE|Similar minus dissimilar states|End of currently known feature vector|As for STATE, about 2000 onward|30–100|Extreme opposite states need not mean opposite returns|
|Idea · ENSEMBLE|Random projection consensus over economic blocks|Publication clock of slowest component|As for MACRO, 2003 onward|10–45|Implicit search across projection seeds|

The event slate keeps each central bank separate. Calendar twins, redundant windows and ensembles never create extra independent votes in the current screen. Data limits can remove all opportunities in a row. Those keys still consume trials.
