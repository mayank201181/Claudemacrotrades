# D10 · Rules for later confirmation

[Scan](stands_out.md) · [Clocks and data](code/README.md)

The rules below freeze one outcome and one comparator per question. These are descriptive results through the 23 Dec 2026 close. No confirmation test was run.

## 1. USDCNH · lower 0.5% touch over the turn

- **Start and end.** Take the 17:00 New York close on 23 Dec. Observe daily lows from the next session through the 17:00 New York close on 8 Jan, inclusive. Move a weekend boundary back to Friday. Omit 25 Dec, 1 Jan and documented broker closures. Require both endpoint closes and every intervening range.
- **Measure.** Score one hit if any subsequent low is at or below 0.995 times the start close. Compare the hit fraction with all other complete starts in each eligible calendar year over that year's exact number of quoted sessions. Pool those controls. Apply no volatility filter.
- **Observed.** [11/15 turns starting in 2011–25 vs 1,532/3,779 other starts](code/t06_touches.csv). Windows span 8–11 sessions. Controls overlap. Whether thin-market lows were executable remains unknown.

## 2. BoJ · first-hour USDJPY movement after a hike

- **Start and end.** Take each official Summary of Opinions following a policy-rate increase at the meeting it covers. Start at the last completed minute before publication and end 60 minutes later. Use 08:50 Tokyo or the dated exception, 09:00 on 8 Jan 2016. Allow a mark up to one minute early. Exclude missing pairs.
- **Measure.** Compare the median absolute simple USDJPY return with all eligible Tokyo trading days at that clock, including Summary days. Keep simultaneous data releases. Use the same instrument and bar convention on both sides.
- **Observed.** [0.145% in six cases vs 0.064% on 2,662 starts](code/t07_states.md), 4 Jan 2016–23 Dec 2026. All six followed hikes in 2024–26. Three shared the minute with other releases. The 28 Dec observation is pending.

## 3. KOSPI · five-session outcome after foreign selling ends

- **Start and end.** On KRX only, use the first strictly positive net foreign purchase after at least ten consecutive strictly negative sessions. Include both foreign categories 9000 and 9001. Require a positive KOSPI return from six sessions before the buy to one session before it. Start at the buy-day close and end at the fifth subsequent KRX close.
- **Measure.** Compare the fraction of positive KOSPI price returns with all net-buy days preceded by the same positive five-session return. Require a complete five-close window. A flat return is not a gain.
- **Observed.** [4/18 vs 1,000/1,740 eligible net-buy starts](code/t11_counts.csv), 3 Jan 2005–23 Dec 2026. The 23 Dec buy has no outcome yet. The collector waits until after the close. This is a descriptive close-to-close comparison. The five-session result is background, not caused by the event.
