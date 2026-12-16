# Countries page data (28 Nov 2026)

Twenty-four economies (twenty plus Germany, France, Italy and Spain from A30), free official sources only, for the app's Countries page (top-down view, not a trade signal).
Source map, parsers and fetch program are from the Astra A29 study (ChatGPT, 28 Nov 2026), checked by us:
22 endpoints re-fetched by hand and the full fetch re-run from the cloud matched Astra's snapshot on all 526 lines
both runs returned.

- `source_map.csv`: 809 requested lines, 567 PASS (the fetch reads PASS rows only).
- `fetch_all.py`: refreshes every PASS row; a failed line keeps its last good value (`retained`).
  Our changes: FRED limited to two requests at a time and sent the default User-Agent (its CSV endpoint stalls
  any other); modules live in `mod/`.
- `slim.py`: cuts the snapshot to `countries.json` for the page.
- `seed_snapshot.json`: the first `--previous` when the data branch does not exist yet.
- Schedule: `.github/workflows/countries.yml`, 05:40 SGT daily and on demand; output on branch `countries-data`.

Local run: `python3 countries/fetch_all.py --out /tmp/snap.json --previous countries/seed_snapshot.json`
(about 80 s from a cloud container; RBNZ, the Philippine statistics site, StatCan's advance GDP page and CBO answer 403 there).

Added 28 Nov 2026 evening (owner's ask): block `credit` (Credit and housing), 7 BIS quarterly lines per economy
(private and household credit % GDP, private credit growth y/y, credit-to-GDP gap, debt service ratio, real and nominal
house prices y/y; 125 PASS, Taiwan and some others not published by BIS), module `mod/bis_credit.py`. Percentiles for
1, 2, 5 and 10 years (`percentile` in the snapshot, `pcts` in countries.json); the page has a window switch.

Merged 29 Nov 2026 night (Astra A30, expanded dashboard v2): `source_map.csv` is Astra's `source_map_v2.csv` (4,256
rows, 37 audit columns added) plus our `port_cargo_yoy` rows; where our line passed and Astra's failed from its cloud,
ours is kept (Korea KOSPI and foreign equity flow). `fetch_all.py` is Astra's v2 with our `derive` hooks and unit
retention; `--map` picks another map. Lines that repeat others (`rates_curve_*`, `slope_2s10s`) are hidden on the page.

Added 16 Dec 2026 (stale India lines, a friend of the owner): BIS policy rates lag decisions by days to weeks (India
showed 5.50 after the 4 Dec MPC hike to 6.00; Canada 2.50 after the 9 Dec hike to 2.75). Publisher feeds now splice
onto BIS: India (RBI home page + MPC resolution, `mod/rbi_live.py`), Canada (Valet V39079), Australia (RBA F1
FIRMMCRTD), euro area (ECB DFR from 18 Sep 2024) and Brazil (SGS 432); `follow_rate_changes` moves last_rate_change
with them; a splice ignores mismatches within 3 days of a rate change. India overnight = RBI WACR (call money, the
operating target) and TREPS from the daily Money Market Operations release (T-1; history `mod/rbi_mmo_history.json`
from the RBI archive since 2016, each run adds the newer releases). India FX = RBI/FBIL reference rate from the RBI
archive since 2004 (July 2018 to early 2022 missing there, filled with the ECB cross). New derived line
`overnight_less_policy` (bp). `slim.py` sets `pending` on a daily policy line when a scheduled decision in
`cb_meetings.csv` has passed but the source has not printed it; the page shows "decision of ... not in source yet".
