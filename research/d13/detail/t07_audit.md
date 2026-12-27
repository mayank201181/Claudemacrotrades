| 7 | Dated manufacturing prints and consensus since 2012 | done | [180 dates](../data/t07_calendar.csv) to Nov 2026 from ForexFactoryScraper, plus the 31 Dec calendar entry in the text. Earlier expanding history starts in 2009. |
| 7 | Services and forecast | partial | The 180 official non-manufacturing prints include construction. 105 have forecasts from Mar 2018. No pure services survey. |
| 7 | Surprise and own prior standard deviation | done | Actual less same-vendor forecast, standardized on earlier observations only after 12 prior surprises. No z-score for unforecast releases. |
| 7 | AUDUSD and USDCNH at 30 and 60 min and on the close | partial | [Pre-minute endpoints and daily fallback](../detail/t07_marks.csv). Missing pre-tick, stale quotes and market closures remain unknown. |
| 7 | HSCEI, copper and ore intraday | partial | Short Shanghai and Dalian intraday archives, opening proxies for Hong Kong, limited COMEX minutes, no matching CME ore intraday. |
| 7 | Five markets on release date, D0 and next session | done | [Window tables](../detail/t07_tables.md) for both surveys, both local and US metals, cutoff two calendar days after publication. |
| 7 | 30–31 Dec, and manufacturing beats below vs above 50 | done | Each indicator and venue shown with n. Actual exactly 50 excluded from the two threshold groups. [Paired copper](../detail/t07_copper.csv) also requires matching closing dates. |
| 7 | Pre-event state splits | done | [C12 splits](../detail/t07_splits.csv), including disclosed AUD TFF, no assumed proxies for the other series. |
| 7 | Nearest five | done | [Five per survey and instrument](../detail/t07_nearest.csv), scored forecasts and observed D0 and next close, provisional as of 24–25 Dec. |
| 7 | Ordinary releases, base and thin cells | done | Counts, signed and absolute medians vs ordinary and all. THIN counts, dates and directional reference probabilities in split file. |
| 7 | Year-end legs | done | December boundary and separate legs in marks and split comparisons for crossing paths. |
| 7 | Chart | done | [Beat thresholds versus ordinary and all releases](../charts/t07.png). |
