# Calendar windows and breadth

Use the dashboard Python environment with holidays 0.111 and jsdom installed under tests.
The review used the public seasonality-data commit e24a849a113fccc015479feafc791a21d14889ac.
Set C07_CACHE to the parent of a seasonality/ directory with that snapshot. The optional
C06_CACHE contains public_treasury/YYYY.csv. The command-line replay can also download those
Treasury CSVs directly into memory. Only derived data go into the example folder.

```sh
python -m pytest -q research/c07/g2
node --test research/c07/g2/seasonality.test.cjs research/c06/seasonality.test.cjs
python -m research.c07.g2.test_alignment --out /tmp/example
node research/c07/g2/phone.cjs /tmp/example /tmp
python -m research.c07.g2.verify_calendars
```

- The sign test holds the date grid and filters fixed, then searches that grid again inside
  each draw. Years come from historical entry closes. On 1–6 January a bit per year records
  which entries rolled into December under the existing six-day slack rule. Repeated calendar
  years share a sign. Inverting every sign preserves absolute medians and two-sided filters.
  Up to 11 distinct years use every reversal pair. Larger samples use 512 distinct pairs
  seeded with 20261217. The distribution describes breadth under sign symmetry.
- Fixed blocks preserve missing slots. Omissions use the selected complete lookback.
- The month-end panel shows only paired scheduled closes. For every horizon it requires all
  intervening sessions and agreement with the existing calendar window. Unsupported exchange
  years, incomplete QuantLib annual holiday tables, unverified MNB years and missing sessions
  are withheld. The calendar's own local dates apply. Scheduled sessions can differ from
  vendor print dates. No private price path is published.
- For Bangkok the 2025–27 annual announcements and three amendments supplement the pinned
  calendar. Run the last command above with a folder containing the six public text receipts
  to regenerate seasonality/bot_holidays.json on stdout and verify the QuantLib source years.
  This affects the comparison only. The scanner, freshness process and schedules are unchanged.
