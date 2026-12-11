# Desk study scripts

Used by the weekly DESK STUDY task (`docs/desk_study.md`).

- `universe.csv`: 75 macro assets (G10/Asia/EM FX, UST yields and ZN/TLT, energy, metals, grains, global and APAC
  indices, US sector ETFs, credit ETFs, BTC/ETH) with Yahoo symbols. `unit` = `yld_bp` (changes in bp) or `log`.
- `fetch.py <universe.csv> <out_dir>`: daily closes from 2000 plus `_meta.csv` with first/last dates and pull time.
- `example_yearend_extrapolation.py <data_dir>`: the 11 Dec 2026 worked example (AMFX year-end extrapolation
  replication). Copy its shape: events table, then years-as-observations t, placebo months, dose-response, split
  halves, asset classes, follow-through, today's list.

Gotchas: Yahoo answers 429 to any User-Agent fuller than "Mozilla/5.0"; Yahoo daily FX bars are not 17:00 New York
closes (up to ~1% apart on big days); continuous futures are not roll-adjusted; US ETF bars can lag a day in the
Asia morning. No results, levels or lists in this repo.
