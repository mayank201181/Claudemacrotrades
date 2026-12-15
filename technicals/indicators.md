# A51 · Indicator definitions

The same rules run on completed daily and weekly A49 bars. Close, high and low refer to the quoted instrument or yield in bp. Bull means upward in that quote, including higher yields. The state describes the current observation. It has no associated return forecast.

## Reading the catalogue

A cross up requires the previous difference to be at or below zero and the current difference above zero. A cross down mirrors this. A boundary touch is inside a channel and neutral for strict thresholds. A new stretch of history starts only when the required inputs exist. Missing candle fields are never manufactured. Nonzero denominators and the requisite lookback are required to sort a reading. A close-only series can therefore have a valid moving-average state and crossover with a missing ATR-normalized reading. Distances in ATR use Wilder ATR(14) unless specified. Return series, price levels and private component lines stay out of the publication.

Wilder smoothing uses alpha 1/N and an initial N-value arithmetic mean. ATR starts with N valid true ranges, each using the previous close. True range is the greatest of H−L, abs(H−previous C) and abs(L−previous C). Ordinary EMA uses alpha 2/(N+1) and an N-value simple-mean seed. SMA means an unweighted mean. ADX and MACD follow the separate TA-Lib initialization conventions below. Empirical squeeze ranks count less-than-or-equal observations in a full 250-bar window including today, with average ranks for ties. Published readings are rounded to six decimal places. Sort the published value and then the asset ID. Private calculations and comparisons use full precision.

Flags record events on the most recent completed bar. Consecutive record breaks and distinct contraction candles can flag on consecutive bars. Every flag kind has an age in completed native bars since its last occurrence: zero means this bar, and null means no occurrence in the supplied history. Duration counts the consecutive bars in the current state, including this bar. State can be unavailable while an independently measurable flag fires. Null readings and unavailable states sort outside the numeric rankings. An unbounded derived magnitude beyond one million is withheld as a data quality limit. Gaps and observation dates follow the A49 data contract.

## Confluence

Each family gets at most one vote per side from the current state and flags on this bar. A family with conflicting evidence can vote on both sides. Net equals bull families minus bear families. The five families are trend, momentum, channels, bar patterns and exhaustion. The 5/35, 50/200, price-versus-200 and other trend studies share one vote. Study names record all supporting evidence. The separate fresh count covers this bar and the preceding bar by default. The one-bar and three-bar variants are fresh1 and fresh3. An earlier directional flag drops out when the latest bar has an opposing state or flag. Neutral flags count throughout the chosen window. Stale and unavailable timeframes are excluded from the live leaderboards.

## Studies

### rsi | RSI (14)
Family: momentum
Unit: RSI
Bounds: 0,100
Reading: Wilder's 14-bar gains divided by total smoothed gains and losses, times 100. TA-Lib's zero-total convention is zero.
State: Bull above 70, bear below 30, neutral otherwise. These are momentum extremes.
Events: First close strictly beyond the upper or lower threshold following a reading outside that extreme.
Help: RSI measures momentum from 0 to 100. Above 70 and below 30 mark upper and lower extremes.
- above70 [bull] Crossed above 70
- below30 [bear] Crossed below 30

### macd | MACD (12,26,9)
Family: momentum
Unit: ATR
Bounds: *,*
Reading: MACD is EMA12 minus EMA26. Its signal is EMA9 of that difference. Sort by (MACD−signal)/ATR14. As in TA-Lib MACD, seed fast EMA12 using the 12 closes ending on the initial slow-EMA seed bar; output the joint lines once the 9-bar signal is ready.
State: Bull for positive histogram, bear for negative, neutral at zero.
Events: MACD crosses its signal line, or MACD itself crosses zero.
Help: Histogram in ATR units measures the gap between MACD and its signal. Zero-line flags use MACD itself.
- signal_up [bull] Signal-line cross up
- signal_down [bear] Signal-line cross down
- zero_up [bull] Zero-line cross up
- zero_down [bear] Zero-line cross down

### bollinger | Bollinger Bands (20,2)
Family: channels
Unit: %B
Bounds: *,*
Reading: Midline SMA20, bands two population standard deviations above and below it. %B=(C−lower)/(upper−lower), with 0 and 1 at the bands. Bandwidth=(upper−lower)/abs(midline) for nonzero midline.
State: Bull above the upper band, bear below the lower band, otherwise neutral.
Events: Fresh outside close on entry into either extreme; re-entry from a prior outside close into the inclusive band. Squeeze begins on entering the lowest 10% of 250 observed bandwidths; release is the first known bar outside that squeeze.
Help: %B is zero at the lower band and one at the upper. Compression and release use 250 bars of bandwidth.
- upper_break [bull] Closed above upper band
- lower_break [bear] Closed below lower band
- reenter_lower [bull] Re-entered from below
- reenter_upper [bear] Re-entered from above
- squeeze_on [neutral] Squeeze began
- squeeze_off [neutral] Squeeze released

### donchian20 | Donchian (20)
Family: channels
Unit: Channel %
Bounds: 0,100
Reading: 100×(C−lowest L)/(highest H−lowest L) across the preceding 20 bars excluding today, clipped to [0,100] for ranking.
State: Bull above channel midpoint, bear below, neutral at the midpoint.
Events: Today's high exceeds the previous 20 highs or today's low falls below the previous 20 lows; the comparison window excludes today. Both can fire on a broad bar.
Help: The reading locates the close within the 20-bar channel. Flags compare today's extremes with the prior channel.
- new_high [bull] New 20-bar high
- new_low [bear] New 20-bar low

### donchian55 | Donchian (55)
Family: channels
Unit: Channel %
Bounds: 0,100
Reading: Same method as Donchian 20 using 55 bars.
State: Bull above channel midpoint, bear below, neutral at the midpoint.
Events: Today's high exceeds the preceding 55 highs or low falls below the preceding 55 lows.
Help: The close's position in the 55-bar channel and fresh breaks of the prior range.
- new_high [bull] New 55-bar high
- new_low [bear] New 55-bar low

### sma50200 | SMA 50/200
Family: trend
Unit: ATR
Bounds: *,*
Reading: (SMA50−SMA200)/ATR14.
State: Bull if the 50-bar SMA is above the 200, bear below, neutral on equality.
Events: A 50/200 cross or the closing price crossing its 200-bar SMA.
Help: The 50/200 spread in ATR units. Golden and death crosses are distinct from price crossing its 200-bar average.
- golden [bull] Golden cross
- death [bear] Death cross
- price_up [bull] Close crossed above SMA200
- price_down [bear] Close crossed below SMA200

### sma535 | SMA 5/35
Family: trend
Unit: ATR
Bounds: *,*
Reading: (SMA5−SMA35)/ATR14.
State: Bull when SMA5 exceeds SMA35, bear below, neutral on equality.
Events: Fast average crosses the slow average.
Help: Short-term moving-average spread in ATR units, with fresh crossover direction.
- cross_up [bull] 5/35 cross up
- cross_down [bear] 5/35 cross down

### ichimoku | Ichimoku (9,26,52)
Family: trend
Unit: ATR
Bounds: *,*
Reading: Tenkan and Kijun are midpoints of 9- and 26-bar extreme ranges. Leading A=(Tenkan+Kijun)/2. Leading B is the 52-bar range midpoint. The cloud visible at t uses A and B computed at t−26. Reading is (C−upper)/ATR above cloud, (C−lower)/ATR below it, and zero inside. An inside reading also requires positive ATR.
State: Bull only when C is above both plotted spans, Tenkan>Kijun, and today's C is above C[t−26] (the Chikou comparison). Bear mirrors all three. Otherwise neutral once all inputs exist.
Events: Tenkan/Kijun crossings; entering above/below the current plotted cloud; bullish/bearish Kumo twist between today's newly calculated leading spans, plotted 26 bars ahead and known now. A current-price cloud break and a forward-cloud twist have different dates of construction.
Help: Distance from the cloud plotted today, in ATR. A strong state also needs Tenkan/Kijun and lagging-price confirmation. A twist refers to the newly projected cloud.
- tk_up [bull] Tenkan crossed above Kijun
- tk_down [bear] Tenkan crossed below Kijun
- cloud_up [bull] Close broke above cloud
- cloud_down [bear] Close broke below cloud
- twist_up [bull] Forward Kumo twist up
- twist_down [bear] Forward Kumo twist down

### outside | Outside reversal bar
Family: bar patterns
Unit: Pattern
Bounds: -1,1
Reading: +1 when L<prior L and C>prior H, −1 when H>prior H and C<prior L, otherwise 0.
State: Bull on the bullish reversal bar, bear on the bearish reversal bar, otherwise neutral.
Events: Each qualifying outside reversal fires on its own bar. D means outside day and W means outside week.
Help: Bullish sweeps the prior low and closes above the prior high. Bearish sweeps the prior high and closes below the prior low.
- outside_up [bull] Bullish outside bar
- outside_down [bear] Bearish outside bar

### stochastic | Slow Stochastic (14,3,3)
Family: momentum
Unit: %K
Bounds: 0,100
Reading: FastK=100×(C−lowest L14)/(highest H14−lowest L14), zero in a flat range. Slow %K=SMA3(FastK), %D=SMA3(%K). Sort by slow %K once both lines exist.
State: Bull when %K>80, bear when %K<20, otherwise neutral, describing momentum near the range extremes.
Events: Bullish %K/%D cross if both prior values were at or below 20; bearish cross if both prior values were at or above 80.
Help: Slow %K shows range position. A reversal flag needs a K/D cross out of the prior extreme zone.
- k_up [bull] K/D cross from oversold
- k_down [bear] K/D cross from overbought

### adx | ADX / DMI (14)
Family: trend
Unit: ADX
Bounds: 0,100
Reading: Up move=H−prior H, down move=prior L−L. Only the larger strictly positive move contributes to +DM or −DM; ties contribute zero. Wilder TR and directional sums seed with 13 valid one-step changes and apply X−X/14+today from the 14th change. ±DI=100×smoothed DM/smoothed TR, DX=100×abs(+DI−−DI)/(+DI+−DI), and ADX is Wilder's mean of DX over 14. Zero denominators yield zero.
State: With ADX>25, bull when +DI>−DI, bear when −DI>+DI. Otherwise neutral.
Events: Directional lines cross, irrespective of whether ADX exceeds 25.
Help: ADX measures trend strength. Direction comes from +DI and −DI when ADX exceeds 25.
- di_up [bull] Positive DI crossed above negative DI
- di_down [bear] Negative DI crossed above positive DI

### td | DeMark Setup 9 / Countdown 13
Family: exhaustion
Unit: Count
Bounds: -13,13
Reading: Positive for a developing buy setup/countdown (downward run), negative for sell. A live countdown takes precedence over a new setup, otherwise use the setup count capped at 9. Zero when neither is active. Public Sequential rules are implemented here as specified, without proprietary vendor overlays.
State: Bull on completed buy 9 or 13, bear on completed sell 9 or 13, otherwise neutral. Intermediate counts never take a directional vote.
Events: Buy setup starts at a bearish flip (C<C[t−4] after C[t−1]>C[t−5]); sell mirrors. Nine consecutive strict comparisons complete; interrupted counts reset. Buy countdown qualifies nonconsecutively on C<=L[t−2] from setup bar 9 inclusive, sell on C>=H[t−2]. A candidate buy 13 additionally needs L<=close of countdown 8; sell needs H>=that close, otherwise keep 12. Cancel incomplete countdown on an opposing setup 9 or on a breach of its TDST: today's true low strictly above highest true high of buy setup, or true high below lowest true low of sell setup. True high/low include the prior close. While still counting, a new same-direction setup 9 restarts countdown when its true-range span is between 100% and 200% inclusive of the active setup span. An uninterrupted same-direction setup reaching 22 restarts its unfinished countdown using the most recent nine bars to set TDST. Process cancellation/recycling before testing today's count. No 8-vs-5 option, perfection overlay, Combo counts, risk target or commercial feed parity claim.
Help: Signed exhaustion count: buy positive, sell negative. A 9 completes a consecutive setup; a qualified 13 completes a nonconsecutive countdown.
- buy9 [bull] Buy setup 9
- sell9 [bear] Sell setup 9
- buy13 [bull] Buy countdown 13
- sell13 [bear] Sell countdown 13

### sar | Parabolic SAR
Family: trend
Unit: ATR
Bounds: *,*
Reading: (C−SAR)/ATR14. Wilder's extreme-point recursion uses initial step 0.02, step 0.02 and cap 0.20. TA-Lib's SAR seed assumes long on a tie between the first two directional moves; otherwise short only when down DM exceeds up DM and is positive. The first stop is the opposite extreme of the first bar. Each new same-trend extreme increases acceleration, with the next stop clamped to the two latest adverse extremes. A touch reverses at the previous extreme point clamped to the current/prior bar, resets the acceleration and seeds the new extreme.
State: Bull in the upward SAR regime, bear in the downward regime.
Events: Change of SAR regime after initialization, determined by the bar extreme touching the stop.
Help: Close minus the parabolic stop, in ATR units. A fresh flip is a change of SAR regime.
- flip_up [bull] SAR flipped up
- flip_down [bear] SAR flipped down

### supertrend | Supertrend (10,3)
Family: trend
Unit: ATR
Bounds: *,*
Reading: Center=(H+L)/2. Basic bands=center±3×ATR10. A final upper band resets to the basic upper if it is lower or prior close exceeded prior final upper; otherwise carry it. Final lower resets to basic lower if higher or prior close fell below prior final lower; otherwise carry it. Start bearish at first ATR10. If previously bearish, cross strictly above today's final upper to turn bullish. If previously bullish, cross strictly below today's final lower to turn bearish. Reading=(C−active band)/ATR14. A fresh start after unavailable inputs seeds a new regime.
State: Bull on active lower band, bear on active upper band.
Events: First bar switching to the opposite regime; initialization is silent.
Help: An ATR10×3 trailing band determines direction. The distance shown uses ATR14 for comparison.
- flip_up [bull] Supertrend flipped up
- flip_down [bear] Supertrend flipped down

### ema2050 | EMA 20/50
Family: trend
Unit: ATR
Bounds: *,*
Reading: (EMA20−EMA50)/ATR14 using arithmetic-mean seeds and ordinary EMA updates.
State: Bull if the faster EMA exceeds the slower EMA, bear below, neutral on equality.
Events: EMA20 crosses EMA50.
Help: Medium-term exponential moving-average spread, measured in ATR units.
- cross_up [bull] 20/50 EMA cross up
- cross_down [bear] 20/50 EMA cross down

### stretch200 | Price versus SMA 200
Family: trend
Unit: ATR
Bounds: *,*
Reading: (C−SMA200)/ATR14.
State: Bull above SMA200, bear below, neutral at the mean.
Events: Fresh price crossover of the 200-bar SMA.
Help: Distance to the 200-bar average in ATR units. Shares its trend vote with the moving-average crosses.
- cross_up [bull] Close crossed above SMA200
- cross_down [bear] Close crossed below SMA200

### highlow52 | 52-week high / low
Family: channels
Unit: ATR
Bounds: *,*
Reading: (C−prior 52-week high)/ATR14; zero is the prior high and a positive value has cleared it. For D use A49's preceding 364 calendar days requiring a full span; for W use 52 preceding completed weeks. High and low refer to the extrema of preceding highs/lows.
State: Bull when the close is above the preceding range midpoint, bear below, neutral at the midpoint.
Events: Strict new high or low against the preceding range. Both may fire.
Help: Signed distance from the prior 52-week high in ATR units. A new high or a new low is flagged separately.
- new_high [bull] New 52-week high
- new_low [bear] New 52-week low

### keltner | Keltner Channels (20,10,2)
Family: channels
Unit: ATR10
Bounds: *,*
Reading: Raschke-style center EMA20; channels at EMA20±2×ATR10. Reading=(C−EMA20)/ATR10, so ±2 marks the boundary.
State: Bull above upper, bear below lower, otherwise neutral.
Events: First close outside either band on entry.
Help: Distance to EMA20 in ATR10 units. ±2 are the upper and lower channel edges.
- break_up [bull] Upper Keltner break
- break_down [bear] Lower Keltner break

### cci | CCI (20)
Family: momentum
Unit: CCI
Bounds: *,*
Reading: Typical price TP=(H+L+C)/3. CCI=(TP−SMA20(TP))/(0.015×mean absolute deviation of the current 20 TP values from their mean). Flat inputs yield zero.
State: Bull above +100, bear below −100, otherwise neutral.
Events: Cross above +100 or +200, or below −100 or −200.
Help: Typical-price deviation from its mean. ±100 and ±200 identify increasingly extreme readings.
- above100 [bull] Crossed above +100
- above200 [bull] Crossed above +200
- below100 [bear] Crossed below −100
- below200 [bear] Crossed below −200

### willr | Williams %R (14)
Family: momentum
Unit: %R
Bounds: -100,0
Reading: −100×(highest H14−C)/(highest H14−lowest L14), zero for a flat range.
State: Bull above −20, bear below −80, otherwise neutral.
Events: Cross above −20 or below −80.
Help: Close relative to the 14-bar high and low on a −100 to 0 scale. Extreme zones describe momentum.
- above20 [bull] Crossed above −20
- below80 [bear] Crossed below −80

### contraction | Inside bar / NR4 / NR7
Family: bar patterns
Unit: Range / ATR
Bounds: 0,*
Reading: Today's range (H−L) divided by ATR14. The smaller the reading, the tighter the bar.
State: Neutral when today's and the preceding candle's extrema exist. Compression has no inherent direction.
Events: Strict inside bar (H<previous H and L>previous L). NR4 and NR7 require today's range to be strictly less than each of the previous 3 and 6 ranges respectively, excluding ties.
Help: Inside, NR4 and NR7 describe contraction. They can flag together and contribute one fresh family, with no direction.
- inside_bar [neutral] Inside bar
- nr4 [neutral] Narrowest of 4
- nr7 [neutral] Narrowest of 7

### reversal | Key reversal
Family: bar patterns
Unit: Pattern
Bounds: -1,1
Reading: +1 when L<previous L and C>previous C; −1 when H>previous H and C<previous C; 0 otherwise. This is A49's fixed definition.
State: Bull on bullish reversal, bear on bearish reversal, otherwise neutral.
Events: Each qualifying reversal bar.
Help: A new one-bar low with a higher close or a new one-bar high with a lower close.
- reversal_up [bull] Bullish key reversal
- reversal_down [bear] Bearish key reversal

### momentum12 | 12-month momentum
Family: momentum
Unit: Direction
Bounds: -1,1
Reading: Sign of C−C[t−252] on D or C−C[t−52] on W. Count native observed sessions or weeks.
State: Bull for a rise, bear for a fall, neutral for equal levels.
Events: Momentum turns positive or negative through zero. Only a sign is published.
Help: Is the close above or below its level 252 sessions or 52 completed weeks ago?
- positive [bull] Momentum turned positive
- negative [bear] Momentum turned negative
