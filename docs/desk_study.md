# Weekly desk study (AMFX style)

Set up 11 Dec 2026 on the owner's yes ("Yes: weekly Claude, Astra if needed"), after he shared Brent Donnelly's AMFX
note of 10 Dec 2026 ("Cool strategy, bro") as the kind of analysis that adds value.

SCOPE WIDENED the same day (his words): not a copy of AMFX every week and no compulsion to produce something new;
a process of studies, scanning web/GitHub/X for others' studies, analogs, and what can accelerate, exhaust, turn or
break in the coming weeks.

What it does each Sunday: current state of 75 assets (trend in sd, extension, vol percentile) plus the desk's own reads
(extremes_latest, market pack, Gemini gaid_analogs_current); a sweep of the week's published studies, Research Radar
and his "STUDY:" emails; nearest-neighbour analogs for the 4-6 markets that matter, with 2/4/6-week outcomes against
the unconditional base rate; at most one AMFX-style proper test; then a map: ACCELERATE / EXHAUSTING / TURN / NO READ
per market, with catalyst, what is priced, pain trade, what breaks it, candidate expression. Calls are logged and
scored the following weeks. It emails only when something clears the bar (analogs clearly differ from unconditional, a
study survives, or a published finding changes the read); otherwise it logs "no email" and stays silent.

- Task: `trig_0146pwxQhowGrQJZpm2xk5Se`, Sundays 16:43 SGT, fresh session, project default model (Opus 5.5 high).
  Earlier versions `trig_01VbBcUNT3bY82kWiZwskZCw` and `trig_01Pu941C4edezCUgfm9mH8YH` are switched off.
- Each run is a project thread: it also posts the map (or "no desk study this week") in its own thread (his ask, 11 Dec).
  The prompt lives in the task; this file and `scripts/desk_study/` are what it reads.
- Kill tests for the one proper test: years as observations (never only a pooled t), placebo dates, dose-response, split
  halves and last 10 years, by asset class, 2x costs, the following window. Verdict TRADEABLE / WATCH / DEAD.
- Output: email "DESK STUDY — <headline> [Opus 5.5]" to him when it clears the bar; note, charts and `desk_study_log` in the desk Drive folder.
  Analysis only: no trade cards, no database writes.
- Astra only on escalation (data beyond daily Yahoo/FRED or >30 min compute): the note ends with a paste-ready
  ASTRA CANDIDATE prompt, at most one a week. ChatGPT credits are scarce.
- Ask for a specific study by emailing himself with subject starting "STUDY:".
- LOG FORMAT (from 20 Dec 2026, R81 study leads): every call line in `desk_study_log` carries a kill and a one-line
  reason so the daily study-leads file can hand it to both Takeaways as a lead:
  `date | market | call | horizon | level at call | kill: <level or event that breaks the call> | why: <one line> | email line`.
  The call says the direction in words (lower/higher, up/down). When scoring an old call, append a field
  `score: right|wrong|open` to its line; "score: wrong" removes it from the leads. Calls stay leads until their
  longest horizon ends (`docs/study_leads.md`).

Worked example (11 Dec 2026, project files `amfx_style/`): the year-end extrapolation replicated on 75 assets,
2001-2025: +0.23 sd a trade, 63% hit, 18/25 years positive (AMFX: 24/26), t 4.2 with years as observations; December
is the strongest month but June, August and September also show t 2.0-2.6.
