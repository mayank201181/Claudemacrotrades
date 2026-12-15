# Independent summary and breadth checks

The assembled public-input replay at `2026-12-15T00:21:00.297263+00:00` passed **3,548 comparisons**.
The separate whole-bp study matched all **79,298** eligible historical ranks after preserving exact ties.

## Reproduce

Run after [the combined replay](../../verify_pipeline.py) with `--fixed`. Use its same
cache, replay output directory and pinned data branch checkouts. Run from the
integrated checkout with `PYTHONPATH=.` and normal Python assertions enabled.

```bash
python research/c05/redteam/lineage/wire.py CACHE/tl1-fixed-v2 REPLAY SNAPSHOTS
python research/c05/redteam/lineage/ties.py CACHE/tl1-fixed-v2 REPLAY
```

The scripts produce [wire.json](wire.json) and [ties.json](ties.json) on stdout.
Keep the input histories outside the checkout. Neither script contacts a provider.

## Method

- `wire.py` reads the native files, rechecks alias coverage for 142 Technicals IDs
  and reconstructs the non-ratio histories using the reported origin. Its 3,066 E1
  comparisons cover 118 available histories, including 115 with a short state.
  These include TL1 label parity, independently reconstructed episode lengths
  and midranks, MA distances, RSI, realized volatility, 52-week extremes and
  completed weekly and monthly periods. It uses the shared exchange calendars.
- The 482 E3 comparisons use observed terminal dates, a separate FX roll calendar,
  signed counterparty returns, a fixed set of peers for each z-score, intersected
  names for each breadth change and the same weekday for week-to-date ranks.
  All 6 classes and 42 currency windows are covered.
- Additional assertions check 28 CFTC contract mappings and 21 Drivers peer
  rows against their source IDs, directional signs and dates. Member and
  coverage checks are separate from the field comparison count.
- `ties.py` uses integer cross-products to order the four US par yields
  and three domestic Treasury slopes. It compares the first C05 proposal's
  rolling floating-point calculation with the series reaching the revised
  rank function. Each eligible endpoint has at least 252 valid prior
  observations. These differences concern the new C05 fields.

| Measure | Eligible | Different before | Of which in last 60 | Max difference, pp | Different p5/p95 classification | Different after |
|---|---:|---:|---:|---:|---:|---:|
| rv20 | 20,276 | 6,326 | 127 | 0.6192 | 12 | 0 |
| extension | 59,022 | 1,588 | 21 | 0.5455 | 0 | 0 |

All current endpoint ranks stayed unchanged. The previous MA20 extension
percentile on UST5Y changed, without a tail entry. E6 retains the frozen
native-unit arithmetic. See [the context check](../context.json) for historical
tercile differences. These are measurements of the supplied vintages and
coverage, including any source gaps.
