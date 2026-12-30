| 4 | WTI, US 10y, 10y breakeven, 60-session standardized changes | partial | [History](../data/t04_sources.csv) covers nominal 1990–24 Dec 2026. Treasury real yields allow BE from 2003. Missing WTI marks censor windows. |
| 4 | One case per episode | done | [Triggers](../data/t04_episodes.csv) cross 1.5, rearm at 0.75 and require over 60 joint sessions between selections. 63 nominal and 34 BE. |
| 4 | D0, +1, +2 and price changes | done | [Short windows](../data/t04_short.csv) compare pre-close to trigger, then trigger to +1 and +2. |
| 4 | Closure by +20 and +60, oil or yield contribution | done | [Paths](../data/t04_paths.csv) use first full crossing at frozen scale. Incomplete windows stay out. |
| 4 | Year-turn legs | done | [Forward paths](../data/t04_paths.csv) and [formation](../data/t04_formation.csv) split at the last joint close on or before 31 Dec. Second-leg closure requires an open gap. |
| 4 | Supply versus demand | done | [Odds](../data/t04_odds.csv) split by WTI versus S&P sign over the five joint sessions ending at the trigger, a proxy only. |
| 4 | Linked 2y, BE, CAD, NOK and energy shares, first mover | done | [Timing](../data/t04_leaders.csv) and [dates](../data/t04_leaders_by_date.csv) use seven complete markets, first daily half-SD move. XLE proxies shares. |
| 4 | Seven regime flags and post-2015 layer changes | done | [Layer counts](../detail/t04_extra.md) and [odds](../data/t04_odds.csv) give same-sample sequences, one-at-a-time splits, 2016 onward. Missing MOVE excludes affected windows. |
| 4 | Prior week, month, 50/200 trend, US 2y, RV, CFTC | done | [Pre-close splits](../data/t04_odds.csv) use C12 logic, TFF 043602 where published. No direct leveraged-funds category on WTI or cash BE. |
| 4 | Nearest five prior setups and subsequent path | done | [Nearest](../data/t04_nearest.csv) ranks separately by asset as of 24 Dec and the prior close of the most recent respective trigger. |
| 4 | Base rates, thin counts, dates and chance | done | All eligible dates and all wide dates beside episode frequencies. [Odds](../data/t04_odds.csv) give thin closure dates and illustrative binomial tails. |
| 4 | 22–25 Dec series checks, provenance, stale ends | done | [Audit](../data/t04_sources.csv), [receipts](../data/t04_receipts.csv) and [holes](../data/t04_holes.csv). ECB supplements lagged H.10. |
| 4 | Chart and latest 12-session reconciliation | done | [Chart](../charts/t04.png) and [daily bridge](../data/t04_december.csv) separate new market moves, start-date shift and rescaling. |
