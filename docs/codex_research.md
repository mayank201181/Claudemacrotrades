# Codex for quant research (proposal, 14 Dec 2026)

Owner's ask (14 Dec 2026): move quant, research and backtesting work from ChatGPT Work ("Astra" chats) to Codex.
Status: pilot C01 approved 14 Dec 2026 (his yes, caps above); running in Codex cloud (STATUS Open items 78).

## What was checked (14 Dec 2026, through the built-in browser on the owner's Mac; nothing ran there)

- Claude can open and drive Codex in the owner's signed-in ChatGPT (Pro plan) at https://chatgpt.com/codex/cloud,
  the same way it drives the Astra chats. No sign-in or Mac visit was needed.
- Persistent mode: the web composer offers it (the infinity end of the effort slider, labelled "Persistent"), so it
  works in Codex cloud, not only the desktop app.
- GitHub: the owner's GitHub is linked; `mayank201181/Claudemacrotrades` appears in "Create a cloud environment".
  No environment exists yet (only "Default environment"); creating one is the one setting to change.
- 128 subagents: not a documented Codex cloud setting. The number comes from a post by an OpenAI Codex lead, who
  told users to raise the local `config.toml` agent cap and then warned it would ruin their usage. The documented
  setting (`agents.max_concurrent_threads_per_session`, legacy `agents.max_threads`) is for the app, CLI and IDE;
  the docs say nothing about cloud tasks. ChatGPT's own answer to the owner also said the setting does not carry
  over to Codex cloud. So in cloud the cap is whatever the platform allows; we set the cap in the prompt.
- Usage: Work and Codex share the plan's allowance. Read 14 Dec: weekly limit 86% left, 1,719 credits.

## Allocation

| Work type (past examples) | Where | Why |
|---|---|---|
| Backtests and studies on public data (A47, A49, A56, A58, A61, A63) | Codex cloud | runs code in a repo environment, long runs, parallel agents |
| Dashboard builds and fix PRs (A43, A45, A51, A52, A59, A64 follow-ups) | Codex cloud | native GitHub, draft PRs on `astra/*` |
| Code audits (A14, A16, A57) | Codex cloud | whole-repo read, tests run in the environment |
| Data engineering of public sources (A41 market database, A36 national feeds) | Codex cloud | same |
| Source maps and web lookups with no code (A29, A32, A35, A60 calendar fill) | Work | browsing-heavy, little code |
| Anything that needs his Gmail or Drive | Work | its connectors are already set up |
| Digest judgment, theme and trade discussion | Claude (Fable/Opus) and Work | unchanged |

Guardrails stay as for Astra: draft PRs on `astra/*` branches only, never ready/merge/main/workflows/SQL/logins;
`prior_research.csv` first; Claude verifies every result independently and runs `@codex review` on live-code PRs
(on a Codex-written PR Claude stays the independent reviewer, since Codex reviewing Codex is not a second opinion);
Claude merges; Claude logs each study verdict in `dash.tested_ideas`. No trade, theme or digest data ever goes into a
Codex prompt or environment, because the repo is public and the environment is OpenAI's.

## Data-mining risk and the gates every Codex study must carry

Recent desk studies found thin or no edge (A49 zero PASS, A50 failed out of sample, A47 none, A56 thin, A58 no
tradable edge, A61 null, A63 data too short). Many agents searching a wide space raise false positives fast: with
1,000 cells at 5% you expect 50 "significant" ones by chance. So every Codex study prompt must have:

1. A frozen grid in `definitions.md`, hashed before the first outcome is computed; no widening to use spare time.
2. A locked holdout (latest years) that no agent touches until the candidate list is hashed; run once.
3. Two placebos: random matched entry dates, and (for regime work) block-permuted regime labels.
4. Corrections over every cell run: Romano-Wolf, Hansen SPA, Benjamini-Hochberg, deflated Sharpe with trials = all
   cells; the total cell count printed.
5. An independent replicator agent writing its own code from the definitions, and a red-team agent.
6. Labels PASS / WATCH / REGIME-ONLY / ISOLATED / NO EDGE; only PASS can become a rule proposal, and only through
   the usual `dash.propose_rule` route.

## Rule for every study of a data release (owner, 23 Dec 2026)

1. An outlier is a surprise against consensus, never the change from the previous month. Standardise it by its own past
   surprises and name the consensus source. With no consensus history, say so and do not call it an outlier.
2. Measure the reaction intraday from just before the release (first 30 to 60 minutes, then to the close) where minute or
   hourly data exists. Otherwise use the day's close against the prior close, then the next day, two days at most.
3. Do not read 5, 20 or 60 session moves as a reaction to a print. Other news drives them.
4. Compare direction and size with ordinary release days.

For other dated shocks (policy, politics, incidents), lead with the same short windows. Longer ones are background only.

## Budget

- Owner's caps (14 Dec, his words, for the C01 pilot): up to 120 concurrent subagents, Persistent on, 12 hours wall
  clock; Claude checks the usage meter during the run and stops the task if the weekly limit falls more than 30 points
  below where it started. One study at a time until the pilot shows what a run costs.
- More agents buy speed and checking (replicators, red team), never a wider grid.

## Pilot

`astra_tasks/C01_regime_conditioned_signals.md`: regime-conditioned base rates for five simple signal families
(TSMOM, short reversal, the A58 headline trend/momentum state, FX carry, CFTC positioning) across FX, indices,
yields and commodities, with a 2022-to-date locked holdout and a regime-label placebo. It also writes today's regime
and today's signal states with their frozen base rates, which is what the R85 judgment books can use.
