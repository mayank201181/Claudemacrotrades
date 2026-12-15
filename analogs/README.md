# Macro Desk · Analogs

The weekly edition shows how earlier paths unfolded. The matches describe one reference close. Counts and ranges have no measured forecast accuracy.

## Reading the tab

- Open `?view=analogs` while signed in, or choose **Analogs** on the approved dashboard. Standalone links with an explicit key go through the same server-side access and device checks as the full dashboard. **The credential still grants full-dashboard access.** Only use it with an existing full-dashboard reader. There is no new scoped key. The chart renderer receives public JSON only.
- The **Weekly** card compares SPX with earlier selloffs through the last NYSE close of the following month. A joint match must equal or exceed both the five-session and 20-session losses, in percent and in units of prior daily volatility. It retains the first qualifying close at least 60 sessions after each prior selection. If the screen is empty or one trailing move is nonnegative, it switches to the five closest 120-session SPX paths and says so.
- Flat or higher endings fall in the first group. The second group lost less than one horizon standard deviation. The third lost at least that much. This threshold uses each episode’s own 60-session standard deviation multiplied by the square root of the horizon. The low is the worst close relative to the match. Tells compare **remaining** SPX moves after close five. Counts vary by indicator. The VIX-era comparison starts with the first VIX observation in the input history.
- The dated December brief preserves the original loss screen, three groups, checkpoint and all its SPX overlays. Selecting a group opens its closest five paths. The selector reaches the rest.
- In **Asset**, use **Find** or the grouped list. In **Basket**, changing the leg holds all match dates fixed. Open the six-leg table for native moves. Switch to **Macro** for state matches, or **Capex** for boom comparisons and dated accounts. Tap any legend row to hide or restore that path. This never changes the sample behind the figures.
- Drag across the chart for point values. Zoom with the buttons, a pinch or Ctrl/Command plus the wheel. Drag to pan once zoomed. Arrow keys step the cursor. Escape or Reset restores the view. Each legend gives the start and match date. “Through” gives the last displayed historical observation.
- Below the monthly charts, **Changes from match** shows one, three and six months for macro states and annual intervals for dated booms. **Reported levels** shows the ratio or indexed value for the fixed company comparisons. The cursor moves in full reporting years on those charts. Missing observations appear as dashes.

## Daily comparison rules

Each candidate ends at an observed close in any calendar month. Gaps over 14 days break the tape. A price path is the signed change from its match close divided by the absolute match quote, in percent. Yields and curve moves are differences in bp. Divide each path by its own trailing 60-change sample standard deviation at the match. These are daily volatility units, with no horizon adjustment on the plotted line.

| Selector | Comparison |
|---|---|
| Vol-scaled | RMS gap across all displayed lead-in points including the zero endpoint |
| Shape | One minus the correlation of the two paths, averaged across legs. Same ordering as Euclidean distance on standardised univariate paths |
| DTW | Root mean squared alignment cost using a common path across legs. The band is 10% of the lookback rounded down, bounded to 1–5 sessions. Charts retain unwarped time |
| Since turn | Most recent 21-close high or low within 504 sessions with a move of at least three daily volatility units on both sides. Ten closes must have elapsed. SPX determines the basket turn |
| Basket | Equal-weight distances for SPX, DXY, US 10Y, Brent, gold and VIX on common session dates |

Take the five smallest distances with 60 observations between match dates, breaking ties chronologically. The next 60 closes must end strictly before both the reference lookback and the reference volatility sample. Changing the forward window preserves these ranks. The continuation stops before a data break or overlap with the reference. Partial lines have no full-horizon move. **Require full** uses the same distances and selects only episodes with enough dates for the longer horizon. Longer continuations can overlap one another. No future return enters matching.

## Inputs and limitations

- `markets.py` lists each public ticker, instrument type and market clock. US equities include predecessor history where labelled. ETF returns are price changes. NYMEX crude and gas use linked EIA curves, then omit roll gaps when linking the later history. Other futures retain front-series rolls. Early Nikkei weekday quotes conflict with the Saturday-inclusive source. The daily tab starts after that transition. No change to the original research history.
- When a successful exchange response still lacks a verified index or ETF close, the collector can check the same intraday fields once more after the batch. It can only append the due close, preserving all earlier values. The previous edition guard still rejects receding dates. Three mainland ETF feeds omit the closing auction on prior-day intraday charts. For those, require the next trading session’s prior close to match the change calculation and lie within the observed range on both one- and five-minute feeds ending within five minutes of the auction. Both resolutions come from the same provider.
- `fx.py` uses the existing Technicals hourly feeds. It checks native bid data against the independent hourly source and requires observed complete 17:00 New York rolls. No daily vendor FX bars, invented crosses or imputed inactive hours. DXY is an exchange index.
- `rates.py` reads Treasury, Federal Reserve, Japan MoF, RBA and Bank of England series. Later publication cutoffs can make the last released observation stale. Long minus short for slopes, twice the belly less both wings for flies. Missing tenors stay unavailable. UK par and zero yields are separate.
- `credit.py` uses ICE Data Indices and Moody’s public FRED tables and H.15. These five searches select dates only. The chart shows SPX on or before those dates, with an extra no-overlap constraint on its display clock. Projected SPX paths may overlap each other even at 60 sessions. The output contains no spread estimates, distances, quotes or paths. HYG and LQD are separate traded funds.
- `macro.py` uses the public Countries release, Federal Reserve, OECD and the Shiller public mirror. It compares complete monthly states using equal blocks and either robust scales (IQR/1.349) or midranks. The broad panel has up to 16 fields. The long panel uses inflation, its change, a real-rate proxy, CAPE and earnings growth. The available overlap and any omissions appear on each chart. Current market months can be partial. Missing historical outcomes leave holes in the ranks. The source histories include revisions and use publication-lag assumptions. They differ from the original research panel, especially the shorter country history and quarterly GDP denominator.
- `capex.py` compares trailing 12-month paths within fixed boom periods and shows the nearest month alongside a dated marker. Issuer figures and the Saturday-inclusive Japanese comparison are fixed exhibits. The other market comparisons refresh. The BoE archive comes from a pinned public history input. The closed US rail reference is a rebased NBER series. The package contains the dates, provenance and rebuild instructions for the fixed inputs. `baseline.json` contains just the derived historical SPX brief. The weekly job never imports research code.

## Refresh and validation

From the repository root with Python 3.12, the following checks use generated data and the dated exhibits. The optional browser test uses Node and Playwright with Chromium installed. All browser traffic in the test is stubbed locally.

```sh
python -m pip install -r analogs/requirements.txt
python -m pytest -q --import-mode=importlib tests/test_analogs_*.py
node tests/analogs_render.cjs
```

For a local public capture, keep the private cache and the new output in separate paths outside the checkout.

```sh
work=$(mktemp -d)
python -m analogs.daily --cache "$work/input" --out "$work/edition"
ANALOGS_DIR="$work/edition" node tests/analogs_render.cjs
cutoff=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["cutoff"])' "$work/edition/index.json")
python -m analogs.daily --cache "$work/input" --out "$work/replay" --offline --as-of "$cutoff"
```

The Sunday 10:37 SGT workflow and manual dispatch run on trusted main only. A cold run needs no private archive. The ephemeral repository token is used only in the publication step. The first successful dispatch creates `analogs-data`. Each later publication checks the prior index and uses a lease on that branch. Failed checks leave the existing publication in place.

- `index.json` contains the Singapore build date, UTC cutoff, asset availability, expected closing calendars, per-file hashes and SPX summaries. Session labels are local exchange dates. The client advances freshness with the expected closes for 35 days and explicitly flags expired schedules.
- `assets/<symbol>.json` contains date gaps and selected display strips. The same endpoint may serve several windows. Each reference carries its own ceiling. The drawing uses signed 16-bit coordinates and a per-strip multiplier. Native endpoint figures are calculated independently of drawing quantisation. The client verifies each book's SHA-256 and edition before display.
- `macro.json`, `capex.json` and `cases.json` hold dated overlay pages. `site/vercel.json` disables deployments on the data branch.
- The builder rejects mixed versions, invalid or overlapping windows, unlisted files, a missing core, a stale SPX endpoint, an older cutoff, receding dates or a publication of 20,000,000 bytes or more. Isolated missing instruments have a reason in the index. Raw receipts stay outside Git.
