# Asia sweep (ASIA RADAR, R77)

Built 12 Dec 2026 on the owner's ask (thread "Improve Asia coverage in Takeaways"): Asia macro, data, politics,
companies, markets, monetary policy and central bank speakers were thin in the Fable and Opus Takeaways.

## Why (diagnosis, 12 Dec 2026)

Checked in `dash.digests` and `dash.feeds` for 5 to 12 Dec 2026.

- Thai PM Anutin survived the no-confidence vote 346-148 on Fri 11 Dec (about 11:00 SGT). The 12 Dec Carbon, Neon
  and Pipeline Neon editions carried it; Fable carried it only as a trailing clause in a list, sourced to the
  Pipeline Neon edition; Opus did not carry it. Our own Bloomberg pull (05:56 SGT) had the headline in its ASIA bucket.
  Cause: a drop, not a fetch gap. R48 point 1 gives an event its own 60-seconds line only when 3+ independent
  sources carry it, and Asia political news rarely reaches three of our inputs.
- Dropped although in an input: Indonesia's new vice president Amran (Bloomberg, 11 Dec; no edition at all, Gemini
  included), the PBoC Party Committee's "moderately loose" line (Exa sweep, 12 Dec).
- Never fetched by a Claude input: Japan CGPI +7.7% (10 Dec), PBoC 25th month of gold buying (10 Dec), China margin
  debt record (6 Dec). The Exa sweep skips statistical releases by design; nothing else reads Asia data or regional press.

## What runs

| Piece | Where | When |
|---|---|---|
| `scripts/asia_sweep/asia_feeds.py` (copy in project files `asia_sweep/`, keep byte-identical) | about 50 RSS and Google News search feeds: Nikkei Asia, SCMP, Caixin, Zaobao, Global Times, Xinhua, NHK, Japan Times, Kyodo, Yonhap, Korea Herald, Focus Taiwan, Business Times, Straits Times, CNA, Mint, Economic Times, Antara, Jakarta Post, Bangkok Post, The Nation, The Star, The Edge, Inquirer, Philstar, VnExpress, ABC, AFR, RNZ, plus per-country policy/politics searches. Standard library, about 3 s, macro title filter, de-duplicated, 40 a country | run by the task |
| Task "Asia sweep: Asia-Pacific macro, politics, data, markets" `trig_01GMh9LvJE8sLGMeoHxqhNxu` (fresh session, project default model, prompt `scripts/asia_sweep/asia_sweep_prompt.txt`) | runs the script, 12 Exa searches for official data and remarks (+6 confirm calls), grades H/M/L with "touch" and "why", uploads Drive `asia_sweep_latest` and `asia_headlines_raw_latest` (folder `1LLeu…`), copies to project files `asia_sweep/sweeps/` | 06:13 SGT daily |
| R77 ASIA RADAR (both Takeaways) | reads `asia_sweep_latest`; ASIA RADAR block after the 60 seconds; Asian change-of-government, policy, data-surprise and 2-sigma items get their own 60-seconds line (replaces R48's three-source test for Asia); footer "Asia radar: ..." | in force early 12 Dec 21:28 SGT on the owner's card yes; first editions Sun 13 Dec |
| Gemini Carbon prompt | "ASIA RADAR" paragraph appended 12 Dec (built-in browser, read back after reload): reads the same Drive file, same block and 60-seconds rule | from Sun 13 Dec 07:05 SGT |

Neon and Pipeline Neon were not changed (owner approved the Carbon change only).

## Checks

- First scheduled run Sun 13 Dec 06:13 SGT: `asia_sweep/sweeps/asia_sweep_2026-12-13.txt` exists and carries all 15
  country sections; Carbon's 13 Dec edition prints ASIA RADAR.
- From Sun 13 Dec: both footers print "Asia radar:"; an [H] item has its own 60-seconds bullet.
- Review 10 Jan 2027: revert if the radar adds no Asia item the other inputs and Gemini copies did not already carry.
