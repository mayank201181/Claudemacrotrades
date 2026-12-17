# G6 verification

Run at the repository root with the dashboard Python dependencies and jsdom in `tests/node_modules`.

```sh
python -m pytest -q --import-mode=importlib research/c07/g6
node --test research/c07/g6/views.test.cjs
C07_PHONE=1 node --test research/c07/g6/views.test.cjs  # also run Chromium via Playwright
python -m research.c07.g6.spot  # explicit network check, public sources only
```

The fixture uses seed 20261217. It exercises the publishers, old and new audit paths, the Drivers details, the laggard and flow tables and the digests. Desk pack D passes through bundle 2g. Section 2f picks one current peer comparison, prioritising changes in classification.

- **G6-16.** Each move uses adjacent scheduled closes on its own venue. Rank absolute correlations on the same 60 Tokyo sessions and link the last 21 matched changes. A missing scheduled observation breaks that return. The prior US session precedes the Tokyo date. Later same-date moves were unavailable at the Tokyo close. These are associations using the current data vintage.
- **G6-17.** The pre-period fit ends at the base close of the measured period. Both fits use the same 21 joint moves and linking weights. The intercept remains in the residual. The largest slope change is shown in its original units and after scaling by each driver's prior standard deviation. Missing scheduled joint dates and substitutions suppress the comparison.
- **G6-18.** Each refit requires at least three peers per date, 30 paired non-overlapping weeks and 30 paired horizon moves. Each contributing peer needs at least 30 observations for both volatility estimates. The observed-only refit excludes thin peers. The omit-largest refit is withheld if a remaining contributor lacks support. Observed FX excludes next-open proxies and the CNH splice. The live native sample can initially be too short. The real check uses a longer, fully observed Dukascopy sample.
- **G6-19.** Each origin uses a constant unhedged US basket across eight complete Friday weeks. Translate opening assets on the actual opening valuation date. Cash changes reconcile to reported amounts after whole-week event exclusions. A missing opening value outside the basket suppresses asset coverage. Hedged and global amounts stay separate.

The real check uses the two pinned public archives in [flows methods](../../../flows/methods.md), Dukascopy hourly BID closes ending at 17:00 New York, and two pinned public flow receipts. It checks all nine Tokyo pairs, both sets of linked effects, SPX frozen slopes and effects, and six FX markets across all three horizons. These are independent inputs and can differ from production marks.

For Japan and Europe the public weekly cash differences are checked against 40 daily observations. The adjacent snapshots also permit a one-day aggregate opening-asset ratio check. The public files omit class histories, so the full eight-week membership and valuation tests use synthetic data. The publisher uses its existing in-memory inputs. No private book or DTCC cache is needed for the tests.
