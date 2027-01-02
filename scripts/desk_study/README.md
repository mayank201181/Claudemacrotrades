# Desk study scripts

Used by the weekly DESK STUDY task (`docs/desk_study.md`).

- `universe.csv`: 75 macro assets (G10/Asia/EM FX, UST yields and ZN/TLT, energy, metals, grains, global and APAC
  indices, US sector ETFs, credit ETFs, BTC/ETH) with Yahoo symbols. `unit` = `yld_bp` (changes in bp) or `log`.
- `fetch.py <universe.csv> <out_dir>`: daily closes from 2000 plus `_meta.csv` with first/last dates and pull time.
- `example_yearend_extrapolation.py <data_dir>`: the 11 Dec 2026 worked example (AMFX year-end extrapolation
  replication). Copy its shape: events table, then years-as-observations t, placebo months, dose-response, split
  halves, asset classes, follow-through, today's list.

Gotchas: Yahoo answers 429 to any User-Agent fuller than "Mozilla/5.0"; Yahoo's own daily FX close is a day late since
about 2010, so since 2 Jan 2027 `fetch.py` writes 17:00 New York closes for currencies (hourly bars for two years, the
next bar's open before that, where a Friday carries the weekend gap); a currency it cannot build prints FAIL and is
left out, never filled with the raw close. Studies before that date mixed a day-late currency with other markets, and
had futures and DXY a day early in summer. Continuous futures are not roll-adjusted; US ETF bars can lag a day in the
Asia morning. No results, levels or lists in this repo.
