# Papers radar (PAPERS RADAR, R88)

Built 14 Dec 2026 on the owner's yes: capture new staff and research publications from central banks, the BIS, IMF,
OECD, regional Feds and macro think tanks that rarely make headlines at once, and carry the material ones in the Fable
and Opus Takeaways.

## Why

Two Fed Board FEDS Notes of 11 Dec 2026 (residual seasonality in core PCE; how much higher refined product prices add
to core inflation) reached no Takeaways edition. No input read staff research feeds: Gemini CBWATCH covers speeches and
decisions, the Exa sweep official announcements, Research Radar is the owner's own evening email.

## What runs

| Piece | Where | When |
|---|---|---|
| `scripts/papers_radar/pubs_feeds.py` (copy in project files `papers_radar/`, keep byte-identical) | standard library; 28 official feeds (Fed Board FEDS Notes, FEDS, IFDP; NY Fed Liberty Street and Staff Reports; Richmond, SF, Dallas, Atlanta Feds; ECB blog, working papers, publications; BoE; BoJ; RBA; BoC; SNB; Danmarks Nationalbank; BIS; RBI; HKMA; BoK); window 30 h (78 h on a Monday SGT); undated listings dated by first sight in `papers_radar/seen.json` (project files) | run by the task |
| Task "Papers radar" `trig_01PAx6Ha1ZN3vWhV7SfefUbZ` (fresh session, project default model, prompt `scripts/papers_radar/papers_radar_prompt.txt`) | runs the script, up to 8 Exa searches (IMF, NBER, CEPR, Brookings/PIIE, OECD, other Feds, BoE Bank Underground/RBNZ/MAS/PBoC/BoT/BI/BSP, one open query), grades every item H/M/L by reading it, uploads Drive `papers_scan_latest` (folder `1LLeu…`, new file each run), copies to project files `papers_radar/scans/` | 05:40 SGT Mon-Fri |
| R88 PAPERS RADAR (both Takeaways) | reads the newest `papers_scan_latest` if built today; PAPERS RADAR block after ASIA RADAR; [H] one line each, [M] on one "Also:" line; an [H] item on a meeting within 10 days or an open card gets a 60-seconds bullet; findings are the authors', never "the Fed says"; footer "Papers radar: ..." | in force early 14 Dec 18:23 SGT; first editions Tue 15 Dec |
| Completeness gate | `scripts/fable_gate/completeness_check.py` requires the "Papers radar:" footer line in both books ("stale" or "missing" pass; a skip does not) | from Tue 15 Dec |

Backtest 1-14 Dec (by the owner's agent): 24/24 feeds, 47 items, both 11 Dec notes caught; H 9, M 11, L 27 from feeds,
H 2, M 8 from searches. Test file `papers_scan_test_20261201_20261214` on Drive (no rule reads it).

## Checks

- Tue 15 Dec: `papers_scan_latest` built about 05:45 SGT; both footers print "Papers radar:".
- Review 11 Jan 2027: revert if no [H] item reached the email that another input had not already carried, or if a
  research finding was written as official policy.

## 23 Dec 2026 (owner shared two papers he had seen on X)

- Atlanta Fed working paper 2026-21 (immigration and labour shortages, 17 Dec) was found by a search on 18 Dec and graded L. Danmarks Nationalbank
  Working Paper 226 (currencies of world reserves, 3 Nov) came out before the radar was built.
- Added: four feeds (Atlanta Fed working papers and Macroblog, Danmarks Nationalbank working papers and analyses), and the grading rule that a paper on wages, inflation,
  labour supply or reserve currencies is at least M.
- Repaired: from 21 to 23 Dec both ECB paper feeds were lost, because one bare "&" in an abstract made the whole feed unreadable. The script now
  mends such characters and reads on.
