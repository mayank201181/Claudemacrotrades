# Verify: what every live change and morning run must pass

Owner's yes, 24 Dec 2026. One page that points to the checks we already have and adds the ones that were missing.
Say what you checked and what failed. "Done" without the check is not done. A check that cannot run is reported as
not run, never as passed.

## Every morning run (digest, Themes page, feeder, Gemini edition)

1. **No missing close.** Every market has the session it should have. Read the header of `closes_latest` ("58/60
   markets"), its NOT IN THIS FILE list, and any row marked MISMATCH, STALE, PROXY or WEEKEND. A blank from Yahoo is
   filled from a second source or printed as missing, with the date of the last close. It is never dropped quietly.
2. **A one-day move covers one day.** Compare the `session` and `prior session` columns. If a session in between is
   missing, find it, or label the move with its start date ("vs Mon 21 Dec"). A market holiday in between is fine.
   This prints the rows to look at (no output means none):

   ```
   python3 -I - closes_latest.txt <<'PY'
   import sys, datetime as d
   for line in open(sys.argv[1], encoding="utf-8"):
       c = [x.strip() for x in line.split("|")]
       try: a, b = d.date.fromisoformat(c[5]), d.date.fromisoformat(c[2])
       except (IndexError, ValueError): continue
       gap = sum((a + d.timedelta(i)).weekday() < 5 for i in range(1, (b - a).days + 1))
       if gap > 1: print(f"{c[0]}: {c[5]} to {c[2]} is {gap} weekdays, shown as 1d {c[6]}")
   PY
   ```
3. **"Everything read" is a count, not a sentence.** For each source: items available, items opened to the end, items
   not read and why. Take "available" from the source's own index (`transcripts_index_latest`, the inbox sweep, the
   feed list), not from the run's own report. The numbers must add up. An edition that prints "not read: none" is
   checked like any other: on 24 Dec one did so with transcript files set aside.
4. **Every feeder wrote something today.** A run marked "succeeded" proves nothing. Open its output and check the date
   or run key inside, the size against yesterday's, and the end marker where there is one. Empty, unchanged or cut
   short counts as failed: re-run it, or name the gap in the edition.
5. **The code gates passed on the final file**, after the last edit: `scripts/fable_gate/completeness_check.py`, and
   `fact_check.py gate` for the Opus edition. These cover the old Takeaways; the Themes page uses its own
   `themes_new/tools/mail.py` check (project files).
6. **It arrived.** Open the sent email or the dashboard page and compare it with the file. Once, not twice.
7. **Links of the News pages.** After both pages are up, every link is tapped in a phone-size browser: `scripts/link_check/README.md`.

## Every live change (code, page, workflow, prompt)

1. Tests for the part you touched pass, and Codex has cleared the pull request (`CLAUDE.md`).
2. The live thing was run once after the merge and its output opened: correct date, sensible row count, no blanks.
3. Two or three printed numbers match a source that is not the one the code reads.
4. For anything on the dashboard: open the page at phone size (390 px wide) and at desktop size, and look at the
   picture. Nothing cut off, no sideways scroll of the page, headers readable, dates shown, no "NaN" or empty box.
5. `health-data/health.json` is no worse than before for the tabs you touched (`docs/desk_health.md`).
6. What is live is on `main`, and `STATUS.md` says so.

## When something fails

Fix it and run that check again. If it cannot be fixed in time, publish with the gap named where the reader will see
it. If the same fault comes back, turn the check into code and add the line here.
