# Which readings describe one market?

Of **621,865** C13 outcomes from 2005 scoring at least 60, **455,458** map to an individual
market on the six requested tabs. **340,905** have a local CPI jurisdiction before checking
publication history. These counts overlap. They measure potential coverage before filtering
timeframes, matching dates or combining tabs.

| Source | Outcomes ≥60 | Individual market on six tabs | Local CPI jurisdiction |
| --- | ---: | ---: | ---: |
| Analogs | 42,625 | 42,625 | 34,361 |
| CFTC | 4,580 | 4,580 | 3,070 |
| Countries | 73,341 | 73,341 | 73,341 |
| Hybrid | 460,640 | 307,243 | 204,367 |
| Moves | 6,849 | 0 | 5,685 |
| Scanner | 6,161 | 0 | 4,427 |
| Technicals | 21,788 | 21,788 | 11,570 |
| Trend | 5,881 | 5,881 | 4,084 |

The 641,781 archived two-session outcomes at 60+ include 19,916 entries before 2005.
The table counts parallel Countries outcomes and both individual and joint Hybrid outcomes.
The additional C14 change cohort is separate. Of the 340,905 mapped local observations,
100,041 use US CPI and 240,864 use another economy.
The local and US cuts share observations. A country code does not guarantee a usable release
on that observation date. See the [inflation sources](inflation.md).

## Common instruments and signs

- Join [C13 mapping.csv](https://github.com/mayank201181/Claudemacrotrades/blob/4098b52c62c35eb563b091765a79fe5a522ab437/research/c13/mapping.csv)
  by integer `map`. The `asset` key links the actual priced instrument across source tapes.
  An empty key keeps the outcome outside the combined score. The original `outcome` identifies
  the price series for C13 paths and controls. A common key cannot synchronise two clocks.
- Use `direction × orientation` for a tab's vote. [C13](../c13/prices.py) built 15 reciprocal
  FX quotes as 1 divided by the price at each endpoint. The 19,397 inverse observations in
  the table above comprise 18,767 Countries and 630 CFTC outcomes. A positive JPY/USD vote
  points down in USD/JPY. Simply negating a percentage return would give the wrong reciprocal
  magnitude. A direction of zero stays zero.
- USD pairs follow the usual market quote. CNH and CNY remain distinct. The same pair can have
  different observation clocks, including the Fed H.10 noon fix, ECB cross fix and 17:00 New York
  close. [Hybrid](../c13/hybrid.py) also uses synchronous H.10 crosses for EUR/BRL, EUR/INR and
  EUR/KRW. Direction follows each recorded leg's strike side. A joint payoff gets no extra vote.
- Technicals N225 and RTY match Nikkei and Russell cash indices. The Trend CSI 300 proxy matches
  510300.SS, separately from the cash index. CFTC SPY, QQQ, VIXY and Treasury futures remain
  distinct from cash indices, VIX and government yields. US 2s10s and 5s30s use long minus short
  throughout. TM1 already reports the yield direction in C13.
- Hybrid's copper outcome is CPER. HG futures, spot metals, metal ETFs and the PHLX Gold and
  Silver equity index each keep their own key. WTI and gas linked through expiry retain separate
  keys from front futures with roll gaps. Brent and gold front futures match by the contract series.

### Does changing the tape matter?

On **22,074** coincident tab pairs, the five-session move had opposite signs 16 times.
In 128 cases the two moves differed by over 0.10σ. All discrepancies at those thresholds
involved different C13 tapes. The 12,855 comparisons on identical tapes had none.

For this diagnostic only, take non-intraday 60+ observations since 2005, including weekly
readings. Match the instrument, public date and entry date. Keep each tab's highest score,
breaking ties by lowest event ID, then require both five-session endpoints. Compare every
unordered tab pair on that date. Align the two native risk-unit moves by quote direction.
Different fixing times, session calendars and risk histories can all change the answer.
These comparisons precede the combined-score filters and count the same date more than once.

## Local inflation

- For Countries, use the reporting economy from the C13 ID. French, German, Italian and Spanish
  readings keep national CPI even for EUR/USD outcomes. Other EUR/USD readings use the euro area.
- USD pairs use the other currency's jurisdiction. DXY uses the US. Leave non-USD crosses,
  cross-country spreads, multinational baskets and commodity exposures blank.
- Use the index, bond or issuer market. Country ETFs follow the underlying exposure. The HSI and
  Hang Seng Tech use Hong Kong and HSCEI uses mainland China. US equity sectors, dollar credit,
  Treasury and US equity volatility series use US CPI. KRX here is the KBW Nasdaq Regional Banking
  index. A Hybrid joint gets a local label only if both priced legs identify the same economy
  (6,953 of 153,397 joint outcomes).

## Audit

[The builder](crosswalk.py) preserves all 23,700 mapping keys. Its `reason` field distinguishes
18,399 eligible mappings (17,244 direct and 1,155 inverse), 4,470 joint payoffs, 674 unavailable
mappings on the six tabs and 157 Scanner or Moves mappings. The eligible catalog has 286 distinct
instruments, 137 with more than one tab, before imposing date overlap. Run from the repository root
with `ROOT` pointing to the extracted archives. This reproduces the two-session counts above.

```sh
python -m research.c15.crosswalk "$ROOT/c13" "$ROOT/crosswalk.csv" --tags "$ROOT/c14/tags.csv.gz"
python -m pytest --import-mode=importlib -q research/c15/test_crosswalk.py
python - "$ROOT" <<'PY'
from pathlib import Path
import sys
import pandas as pd
root = Path(sys.argv[1])
cross = pd.read_csv(root / "crosswalk.csv", keep_default_na=False)
events = pd.read_csv(root / "c13/events.csv", usecols=["map", "score", "entry_date"])
sample = events[(events.score >= 60) & (events.entry_date >= "2005-01-01")]
rows = sample.merge(cross, on="map", validate="m:1")
assert len(rows) == len(sample)
print(rows.assign(market=rows.asset.ne(""), local=rows.country.ne(""))
      .groupby("tab").agg(n=("map", "size"), market=("market", "sum"), local=("local", "sum")))
PY
```
