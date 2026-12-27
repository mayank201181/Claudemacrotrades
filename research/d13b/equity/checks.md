| 3 | Prior research | done | Five public studies and their limits in [methods](methods.md). No direct validation of the DXY threshold. |
| 3 | D13 replay | done | Rechecked original formation ranks, side membership, local exit dates and 5/20-session returns against the [pinned D13 source](https://github.com/mayank201181/Claudemacrotrades/tree/5205a4d9ca2bd47aacc48511af12c3b03ad902cf/research/d13). |
| 3 | Before 1995 | done | [Early and wider 3-name history](events.csv) keep the original roster wherever available. A [separate available-close test](early_events.csv) restores publisher records, flags [missing dates](early_members.csv) and tests the [Singapore and Jakarta gaps](early_disputed.csv). |
| 3 | USD returns | done | [Dollar ranks and local-session USD endpoints](members.csv) use dated ECB, Fed and BIS fixes up to five calendar days old. |
| 3 | Country ETFs from 1996 | done | [Adjusted-close panel](members.csv) requires two December endpoints and has survivorship risk. |
| 3 | Trade-weighted USD | done | [Fed nominal broad index](dollar.csv), legacy before 2006. No average crosses bases. |
| 3 | Published country momentum | done | [AQR equity terciles, rank and time-series factors](replications.csv) for whole Januaries. |
| 3 | Fixed chance | done | [20,000 shuffles plus identity](stats.json) and a hypergeometric cross-check. Each January counts once. |
| 3 | Search chance | done | [Synchronized year permutations](search.csv) cover both directions, anchors, markets, horizons and conditional splits. Discretionary choices and individual pooled-month masks cannot be recovered. |
| 3 | Matched controls | done | [Distinct controls](matched.csv) by prior MSCI World return, dispersion and VIX with [balance](balance.csv). [Exact mean balance](control_balance.csv) leaves 7.3 effective controls. |
| 3 | Fragility grid | done | [All 80 combinations](fragility.csv) and [each eligible year omitted once](leave_one_out.csv). |
| 3 | Omitted years and January-end | done | [Seven omissions examined](calendar_audit.csv), [comparable January-end samples](calendar_counts.csv) and [open/closed scenarios](calendar_scenarios.csv). Historical archive uncertainty remains. |
| 3 | Path and ranges | partial | [Local closes](paths.csv), [excursions](excursions.csv) and [name-level ranges](leg_excursions.csv). [Eight complete scales and two bounded](range_support.csv) across ten cases. No simultaneous high-low spread. AQR is monthly. |
| 3 | Current leaders and laggards | done | [Full provisional ranking](current.csv) with local endpoints. 31 December formation remains open. |
| 3 | DXY distance and switch | done | [24 December gap, conditional 31 December threshold and flat illustration](stats.json). |
| 3 | Calendar split | done | [Per-name formation and reaction windows](members.csv) split at the last local December close. No contract rolls in the cash index or ETF panels. |
| 3 | Chart and source audit | done | [Chart](equity.png), [dated downloads and hashes](sources.csv), [rebuild and limits](supplements.md). |
| 3 | Published factor rolls | partial | AQR reports monthly equity-index futures performance without individual delivery contracts or roll attribution. Cash and ETF tests have no explicit futures rolls. |
