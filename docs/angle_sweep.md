# Angle sweep and the moves nobody explained (R94)

Owner, 17 Dec 2026 (thread "Add macro angle sweep and blind-spot check"): more macro angles for trade ideas, e.g.
memory prices, AI stock earnings forecasts, rate sensitivity by economy and what it does to curves, KBWB falling, the
Fed on AI inflation while AI deflation is in play. His "Yes" (01:09 SGT 17 Dec) to: one targeted sweep keyed to a fixed,
editable angle list, plus a check of big moves no digest or theme explained; output feeds the books as leads, never
signals. Rule R94, both books, in force 17 Dec (his standing rule: agreed rules start the same day).

## Pieces

| Piece | Where | What |
|---|---|---|
| Angle list | project files `angle_sweep/angles.txt` (live) = `scripts/angle_sweep/angles.txt` | one line per angle: id, angle, search hints, desk link. Edit freely; the next run reads it. |
| Moves check | `scripts/angle_sweep/moves.py` (project copy `angle_sweep/moves.py`, keep identical) | `rank`: the last session's moves from `closes_latest` plus ~25 angle tickers (KBWB, KRE, HYG, LQD, Micron, Samsung, SK hynix, TSMC, hyperscalers...) ranked by z = 1d change / sd of the previous 60 daily changes; prints a coverage SQL. `report`: marks each big move ON DESK (a Takeaways edition named it in 30 h), FEEDS ONLY (only a digest feed, Grok console or top list did) or OFF DESK. |
| Sweep | task `trig_01BLxeMZw7XNYkcHjuDN7dee`, 06:11 SGT, fresh project thread, loader for project files `angle_sweep/sweep_prompt.txt` (= `scripts/angle_sweep/sweep_prompt.txt`) | runs the moves check, explains up to 6 blind spots (wire + X searches), sweeps each angle on X (via Exa, which reaches X posts through mirror sites) and the web, writes up to 5 `AS-<date>-<n>` leads. Drive `angle_sweep_latest`, project files `angle_sweep/sweeps/angle_sweep_<date>.txt`. Posts nothing, resolves its own thread. |
| Readers | input bundle section 3l (all five Takeaways), R94 (Fable and Opus) | completeness gate requires the footer line "Angle sweep:" (both books). |

## Why not Grok or more general digests

The limit was assignment, not volume: the desk already reads 20+ tabs and five digests, and the 9 Dec review and 14 Dec
input audit found duplicates and unread inputs. Grok Bot routines need the owner to set them up in his xAI app (no
cloud route from a thread); Exa already returns X posts with handle, time and engagement, so the sweep runs fully in the
cloud with no visit. A Grok routine for the same angle list can be added later if Exa's X coverage proves thin.

## Checks

- 17 Dec: first scheduled run 06:11 SGT; bundle 3l carries it at 06:46; both footers print "Angle sweep:".
- Review 15 Jan 2027 (R94 revert_if: no lead carded and no blind-spot line changing a theme over three weeks).
- Coverage is a text match (market name or alias in the last 30 h of `dash.digests` and `dash.feeds`): a mention is
  not an explanation, so ON DESK is generous; FEEDS ONLY counts as a blind spot.
