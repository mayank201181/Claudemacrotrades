# Morning input bundle (`input_bundle_latest`)

Owner, 15 Dec 2026: the five Macro Takeaways (Fable, Opus, Gemini Carbon, Gemini Neon, Pipeline Neon) should see the
same facts and differ only in macro and trading judgment. Step 2 of the input streamlining (audit: project files
`input_audit/duplication_audit_14dec2026.md`; step 1 was the closes snapshot, `docs/closes.md`).

- Writer: `scripts/bundle/bundle.py`, run by the feeder thread (`feeder.py bundle`) at 06:46 SGT, after the market
  pack. Drive `input_bundle_latest` in the Daily Digest Handoff folder. About 100 KB.
- Sections: 0 how to use; 1 READ LIST (every input of the desk, its one writer, where it lives, when it lands, and the
  local copy's write time where the script can see it, flagged OLDER THAN 26 H); 2 DASHBOARD TABS from the public data
  branches (Trend TL1 labels and turn flags, Technicals signals that turned on the last bar, Vol, Hybrid, correlation
  shifts, Laggards, and the desk pack's Countries/Vol/Astra-reference sections), each with as-of and a STALE label when
  older than the previous weekday; 3 small Claude scans inline (study leads, papers radar, extremes scanner, odds,
  GDELT, latest deep dive, Codex verified findings log `codex/findings_log.md`, Codex daily scan
  `codex/daily/latest.json`, C03 reaction table `codex/c03/upcoming.json` + `codex/c03/reaction_table.csv`
  (written by the "Move quant research to Codex" thread; project-file copies of research/dNN and research/c03),
  C04 analogs synthesis `analogs_c04/phase*/synthesis.md` (full Doc analogs_latest, weekly, listed in section 1)).
- Not inlined (read by Drive title, listed in section 1): market pack, closes, Exa, Bloomberg, inbox, Slack, Asia
  sweep, macro sleeve, every Gemini Doc (GFEED, AI insights, GAID, macro scout, book state) and the email inputs.
- A failed data-branch section prints its own FAILED line; the file still builds. Test: `python3 -I
  scripts/bundle/test_bundle.py`.
- Adding a new input: add a row to `READ_LIST` (and an `inline` line if it is small and in project files), and a row in
  `docs/input_map.md`. Never write into the bundle from anywhere else: one writer.
