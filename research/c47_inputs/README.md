# Inputs for C47 (Watch: past releases and what the markets did)

- `events.csv`: 15,851 past releases of the 92 kinds in `nextdays/study.json`, 2010 to 24 Dec 2026, UTC. Dates only.
- The scripts of the 26 December 2026 study that made `study.json`. They are for reading: their `/tmp` and `/home` paths do not exist here.
  `types_.py` names the calendar rows behind each kind and its candidate markets (`CAND`), `ev.py` builds the dates,
  `hourly.py` fetches prices, `study.py` cleans them and defines the moves, `run2y.py` does the hourly window, `long.py` the daily one,
  `yields.py` the government yields.
- `ev.py` read ForexFactory's history from
  `https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/master/forex_factory_history.csv` (time, currency, impact, name, actual, forecast, previous).
