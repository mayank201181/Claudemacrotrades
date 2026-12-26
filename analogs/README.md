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

## Multi and Portfolio

Choose **Multi**, then a preset or two or three different daily markets. Tap a ticker to search, use **×** to remove the third market and **+ Add leg** to bring it back. A missing leg is identified on screen. The app never substitutes an FX fixing or silently reduces a trio to a pair. AI capex uses SOX when available and NDX otherwise. Presets start long each named market. Long a bond means long duration.

**Results** switches between the signed leg overlays and the combined **Portfolio**. They share one set of dates. For the original six markets use **Basket**. For another selection, the browser fetches just the chosen daily books and sends their derived histories to a local Web Worker. The worker does not receive portfolio sizes or access credentials.

- **Calendar.** Intersect the observed session dates and recompute every return, correlation and volatility on that clock. No holiday fills. Local closes on the same date happen at different times. The common reference can precede the last close on any one market. Open **Common close** to see each source and its last date. Staleness for the comparison is measured from the common reference against each leg’s expected close.
- **Matching.** Each market gets equal weight under the daily rules below. The first selected market sets **Since turn** on common dates. **Path + co-movement** adds a multiple of the RMS difference between the distinct off-diagonal entries of the two 60-return correlation matrices to the vol-scaled distance. The multiplier defaults to 0.5. Other choices are 0.25, 1 and 2. With two legs the default penalty is half the absolute correlation gap. Flipping a direction on both paths leaves their distance unchanged. Portfolio weights and durations do not affect the dates.
- **Correlations.** The table always compares long against long, including bond price returns for outright yields. A sign reversal from the reference is shaded. **Market moves** shows the original quotes, including yield and spread changes in bp. Volatility indices, skew, slopes and flies can select dates but cannot enter a portfolio. Credit spreads whose publication is limited to selecting SPX dates remain available under **Asset** only.
- **Returns.** Price legs use percentage changes. For an outright yield, the return in percentage points is `−duration × change in bp / 100`. Default durations for 2Y, 5Y, 10Y and 30Y are 1.9, 4.5, 8.5 and 17 years. Edit them in the sizing table. This is a linear approximation without convexity or carry.
- **Sizing.** Equal-vol starts with signed inverse standard deviations over the last 60 common returns. Scale the whole vector to the annual target (initially 10%) using the reference sample covariance and 252 sessions a year. Custom accepts signed % of starting NAV and can produce a net short or a gross exposure above 100%. The 60/40 preset uses custom weights of +60% equity and +40% bonds. Replacing or removing a leg resets sizing to equal-vol. Risk shares are `wᵢ (Σw)ᵢ / (wᵀΣw)`. They can be negative and are undefined at zero risk.
- **Paths.** Historical % applies the reference notionals to the actual moves on either side of each match. Rescaling also multiplies each leg by its reference daily vol divided by its own daily vol at the match. Sum the contributions without rebalancing, financing, trading costs or an FX overlay. Lead-ins are rebased to zero at the match. Drawdown is the largest percentage decline from the running high of a book starting at 100 on the match date through the last displayed close. The linear approximation can show losses greater than starting NAV.
- **Missing tails.** The band and median at each offset include only paths that reach it. Tap a date to hide a line without changing the figures. Contribution tables cover +20, +60, +120 and +250 where available. Select **Require full** to rerank by continuation availability.

**Copy view** creates a signed-in link to the same settings on the latest edition. The URL fragment includes the selected legs, directions, sizing and edited durations. Anyone holding the link can read those inputs. No access key is copied. The app stores no weights in local storage and sends no weights to the data branch. It also accepts a simple query such as `?view=analogs&legs=SPX:L,US10Y:L,DXY:L&w=eqvol`. Use the generated fragment form for custom sizing so the weights stay out of HTTP requests.

## Reading repeated dates, volatility and block effects

- **G3-08 · Asset, Basket and Multi.** Open the date count above the chart. In Multi, first choose **Compare dates across searches** to run the other searches locally. Each date counts once across the available methods and lookbacks at the selected horizon and completeness setting. A turn equal to a fixed lookback is one search. A star marks shared close-to-close returns on the original calendar. Two continuations that meet only at a close share no return. The summary counts distinct overlapping date pairs and also gives the adjacent count. Each rank links to its own original path. Credit uses date-only additions to future weekly books, since the displayed SPX date can be earlier.
- **G3-09 · Multi → Portfolio → Ex-ante volatility.** Hold signed notionals and edited durations fixed. Compare annualised volatility from the 60 common returns ending at the match, the same sample with leg volatilities reset to the reference, and the reference sample itself. With signed reference leg risks `u`, each pair contributes `2 uᵢ uⱼ (ρᵢⱼ,match − ρᵢⱼ,ref) / (σrescaled + σref)` percentage points to the rescaled gap. The largest absolute term can exceed the net gap. Incomplete, singular or zero-risk comparisons are withheld. Changing the plotted path scale leaves these three readings unchanged.
- **G3-10 · Macro → What drove the match.** A block contributes its mean squared field gap divided by the block count. Removing one block keeps the eligible months, transforms, chronological tie break and 12-month spacing fixed. The panel shows the largest move in pool rank among original matches and the largest selected-list move among retained dates. The selected chart and missing-overlay flags remain tied to the original ranking. The currently available releases include revisions and use the stated publication lags.

The daily TIPS yield and CP spread enter the state through the Treasury session preceding the latest scheduled [H.15](https://www.federalreserve.gov/releases/h15/) release. The model uses 16:15 New York on US federal business days, consistent with the [one-day CP lag](https://www.federalreserve.gov/releases/cp/about.htm). Missing observations stay missing. Their displayed ages still compare with the latest completed Treasury session. The slope uses the Treasury publication cutoff and oil and DXY use their exchange clocks. These cutoffs restrict observation dates. They cannot recover historical release vintages.

The weekly index adds `analog_context` for a single dated line in the desk pack and bundle. It compares Basket +60 appearances and overlaps, plus the range of retained Broad dates across omissions when available. Portfolio inputs and results stay in the browser.

## After each match

Open **MAE / MFE and regimes** below the chart. The daily reader uses the selected
+20, +60, +120 or +250 observed closes. Changing the plot scale or hiding a line
leaves the calculation alone. A shorter path contributes nothing to that horizon.
The reference, lead-in and any continuation beyond the selected horizon stay out.

- **MAE** is the minimum and **MFE** the maximum change from the match, including
  zero and the terminal close. The date beneath each is the first occurrence.
  These are close observations, so intraday highs and lows are outside the measure.
  Price moves use % of the absolute match quote. Yield and spread moves use bp.
  An increase in the quote counts as favourable, even for a yield. For Multi and
  Portfolio use the signed leg or portfolio return, including the chosen bond
  duration, direction and rescaling. Portfolio inputs and outputs stay local.
- Daily σ divides each move by that path’s 60-return sample SD at the match times
  √h. Portfolio uses ex-ante portfolio risk on the same basis where measurable.
  The int16 Basket and projected-credit strips preserve independently measured
  extremes. Older strips have display precision only. The projected path and
  its date belong to SPX. The credit spread only selects the episode.
- The weekly SPX cases show the displayed group, which **already conditions on
  the ending move**. Months-from-match overlays use their own monthly points
  and units. Unscaled monthly panels use the sample SD of changes over the
  lead-in in those same chart units. Gaps prevent a complete path. Fixed company
  accounts have reporting periods and levels, so they keep their separate
  reported-level table.
- **Calm, mid, stress** split the same complete cases twice, by VIX and by
  21-session realised volatility of the US 10y Treasury yield. Each bucket shows
  the median finish and n. An unclassified case stays in the full sample. Counts
  are small, observations can overlap and there is no directional score.

The [shared calculation](regimes.py) reads only the two rebased, verified books
already used by the atlas. VIX ordering survives a common positive rescaling.
The rate measure uses the sample SD of 21 daily **bp changes**, following
[C15](../research/c15/markets.md). This is realised risk and says nothing about
the level of implied premium. The [C13 inventory](../research/c13/README.md)
records the missing verified long public ICE MOVE history.

For each match use the scheduled US session strictly before its date, at most
four calendar days earlier. Use XNYS for VIX and SIFMA for Treasuries, with the
US federal holiday calendar before SIFMA coverage. A missed session stays blank
and a gap in yields restarts the 21-change window. Compare each observation
with the 1/3 and 2/3 quantiles of the preceding three calendar years, excluding
that observation. Require three years and 660 valid observations. Ties go to mid.
The Treasury calculation starts with the Treasury par segment. Earlier H.15
publication times are uncertain. Historical inputs can include revisions and
reconstructed index history.

The optional index field `regimes` carries one byte per calendar day from
`first` through `through`. Low and high nibbles refer to VIX and US 10y RV.
Zero means unavailable. Otherwise the value is four times the zero-based
tercile plus age in days (1–4). This contains no prices. The publisher
recomputes it and the dated **P2 ANALOGS** comparison from the same books
before publication. P2 uses the Basket’s SPX leg, 120-session vol-scaled
selection and +60 common-session return in horizon σ. The pack withholds it
on a missing axis or a lag over seven days. The same line reaches bundle 2g.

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

### Attention on Asset matches

The weekly strip uses **Asset → 120 sessions → Vol-scaled → +60**. It keeps each unrestricted market's strongest unusual comparison. The five matches are the ones on the chart.

- **Match distance** measures the gap to the closest path. A smaller value means a closer historical match.
- **Episode turnover** counts new episodes among the five versus one calendar week earlier. To allow a match to move forward with the reference, dates less than 30 sessions apart count as one episode. Half of the 60-session spacing keeps this pairing unique. The file also gives the number of exact date changes and the new episode dates.
- **Path disagreement** takes the root mean square of the cross-sectional standard deviation of the five historical paths from +1 through +60, in each path's daily volatility units. It catches differences along the way even if the paths end together. A wider spread means less agreement.
- **Past paths agree** (owner's yes, 26 Dec 2026) appears when all five periods moved the same way over the 60 sessions and their spread is below the median of the prior weeks. It then stands for that market in place of the three readings above. It ranks on the size of the average 60-session move divided by that spread, against the same measure in the prior weeks. The reason gives how often any 60-session spell of that market went the same way, because five rises mean less in a market that usually rises.

The main Attention list takes no Path disagreement rows, and Match distance rows only when the closest match is better than the market's median week (owner, 26 Dec 2026). The others stay in this strip.

The baseline repeats the search on the previous 156 weekly cutoffs using each market's latest available close within that week. The display uses at least 52 prior comparisons. Missing weeks remain empty. The histories use today's rebased chart data, with small rounding differences possible near ties. Each search limits the comparison sample to what had finished before the start of that reference path. The 1w and 4w changes use the earlier changes at the same horizon. The comparisons describe historical resemblance only.

The optional job reads the verified edition and adds `attention.json` to a separate copy. Its SHA-256 is `index.attention`. The publication check reranks all eligible assets to verify the count and the exact top ten. A failure leaves the original edition available. To replay an edition built below and recheck the displayed rows against the original chart engine, run

```sh
python -m analogs.attention --edition "$work/edition" --out "$work/with-attention"
python -m research.c11.check_analogs --edition "$work/with-attention" --full
```

## Inputs and limitations

- `markets.py` lists each public ticker, instrument type and market clock. US equities include predecessor history where labelled. ETF returns are price changes. NYMEX crude and gas use linked EIA curves, then omit roll gaps when linking the later history. Other futures retain front-series rolls. Early Nikkei weekday quotes conflict with the Saturday-inclusive source. The daily tab starts after that transition. No change to the original research history.
- When a successful exchange response still lacks a verified index or ETF close, the collector can check the same intraday fields once more after the batch. It can only append the due close, preserving all earlier values. If a source later loses a close already published, that market is withheld with the reason in the index until the source catches up, and the others still refresh. The six basket markets still fail closed. Three mainland ETF feeds omit the closing auction on prior-day intraday charts. For those, require the next trading session’s prior close to match the change calculation and lie within the observed range on both one- and five-minute feeds ending within five minutes of the auction. Both resolutions come from the same provider.
- `fx.py` uses the existing Technicals hourly feeds. It checks native bid data against the independent hourly source and requires observed complete 17:00 New York rolls. No daily vendor FX bars, invented crosses or imputed inactive hours. DXY is an exchange index.
- `reference.py` supplies ten pairs whose free hourly bars are too patchy for a 17:00 New York close: USD against KRW, CNY, INR, IDR, MYR, PHP and BRL, and EUR against KRW, INR and BRL. It uses the ECB daily reference rates (about 14:10 Frankfurt, same-day publication) and, before them, the Federal Reserve H.10 noon New York rates, joined on a date where the two agree within 0.5%. These closes are earlier in the day than the other FX pairs. The pages name the source on each market.
  - When Dukascopy is over seven calendar days behind, the builder can append Yahoo closes strictly after the last native date. A continuous join requires the same complete roll on both feeds within the desk’s 1% instrument tolerance. Without that check the native endpoint stays visible as stale. Gaps over 14 days already split the two histories into independent segments.
  - The weekly job passes the previous index to the collector. Both native endpoints and the observation count inside the old interval must survive, even when the new last date advances. A shorter native history stops the build before any derived views. The index stores `native_last` and `native_n` separately so the rolling Yahoo window can change length. For older mixed editions the first check uses both endpoints and a lower bound on the native count based on the maximum possible weekdays in the backup. An initial build or a previously Yahoo-only pair has no prior native depth to check.
- `rates.py` reads Treasury, Federal Reserve, Japan MoF, RBA and Bank of England series. Later publication cutoffs can make the last released observation stale. Long minus short for slopes, twice the belly less both wings for flies. Missing tenors stay unavailable. UK par and zero yields are separate. UK curves come from the Bank of England spot-curve files, and the UK 10Y par yield is calculated from them. German yields are the Bundesbank's fitted spot curve, not a benchmark bond.
- `credit.py` uses ICE Data Indices and Moody’s public FRED tables and H.15. These five searches select dates only. The chart shows SPX on or before those dates, with an extra no-overlap constraint on its display clock. Projected SPX paths may overlap each other even at 60 sessions. The output contains no spread estimates, distances, quotes or paths. HYG and LQD are separate traded funds.
- `macro.py` uses the public Countries release, Federal Reserve, OECD and the Shiller public mirror. It compares complete monthly states using equal blocks and either robust scales (IQR/1.349) or midranks. The broad panel has up to 16 fields. The long panel uses inflation, its change, a real-rate proxy, CAPE and earnings growth. The available overlap and any omissions appear on each chart. Current market months can be partial. Missing historical outcomes leave holes in the ranks. The source histories include revisions and use publication-lag assumptions. They differ from the original research panel, especially the shorter country history and quarterly GDP denominator.
- `capex.py` compares trailing 12-month paths within fixed boom periods and shows the nearest month alongside a dated marker. Issuer figures and the Saturday-inclusive Japanese comparison are fixed exhibits. The other market comparisons refresh. The BoE archive comes from a pinned public history input. The closed US rail reference is a rebased NBER series. The package contains the dates, provenance and rebuild instructions for the fixed inputs. `baseline.json` contains just the derived historical SPX brief. The weekly job never imports research code.

## Refresh and validation

From the repository root with Python 3.12, the following checks use generated data and the dated exhibits. The optional browser test uses Node and Playwright with Chromium installed. All browser traffic in the test is stubbed locally.

```sh
python -m pip install -r analogs/requirements.txt
python -m pytest -q --import-mode=importlib tests/test_analogs_*.py
node tests/analogs_worker.cjs
node tests/analogs_portfolio.cjs
node tests/analogs_render.cjs
```

The optional read-only command `python -m research.c17.check_analog_fx` checks representative public books and simulates a truncated native interval on their published dates.

The worker test compares every eligible distance, rank, date and path to Python on generated histories with different calendars. The absolute tolerance is 1e−9 for floating-point summation order. The portfolio tests include hand-calculated examples. The render test uses a real browser worker and mocked access checks at 320, 390 and 1,280 px. Set `PYTHON` or `CHROMIUM` to select another interpreter or installed browser.

The C07 fixtures use the same dependencies plus jsdom from `tests/`. The optional public replay below reads the 15 Dec 2026 edition. Keep its files and source cache outside the checkout.

```sh
python -m pytest -q --import-mode=importlib research/c07/g3 scripts/bundle/test_analogs.py
node --test research/c07/g3/*.test.cjs
work=$(mktemp -d)
git archive 4866f55022cd7a2a725ebf8080a0cc8ec16080cc | tar -x -C "$work" --one-top-level=edition
node research/c07/g3/books.cjs "$work/edition"
python -m research.c07.g3.spot --edition "$work/edition" --macro-cache "$work/src" --refresh --preview "$work/check"
node research/c07/g3/phone.cjs "$work/check" "$work/screens"
```

Fetch `analogs-data` first if the edition commit is missing locally. Omit `--refresh` to use a captured macro cache. Omit all options after `--edition` and its directory for the offline Basket and Multi checks alone. The macro replay checks published dates and displayed distances, then independently recomputes contributions and omissions. For this older edition the H.15 dates are inferred only when a single observation matches each published monthly change. October US IP comes from the dated public Countries seed. The sources can revise again, and complete vintages are unavailable. The phone check uses a local derived copy with the replayed macro panels and updated hashes.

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
- `assets/<symbol>.json` holds date gaps and the original daily ranks, volatility and endpoint marks. For unrestricted singles the index signals `packed: true`. One base64 array of little-endian signed 32-bit integers supplies all their charts. Store log absolute price relative to the final observation at 1e−8 resolution, or the change from the final observation in units of 1e−6 bp. Preserve negative WTI positions separately. Independent rounding at each date avoids accumulated drift. Very close ties can change order at packed precision. The original single-asset ranks and marks are still calculated before compression.
- The basket and restricted projections retain their 16-bit display strips. The client verifies each book’s SHA-256 and edition before use. It continues to read the previous weekly format while the first packed edition is pending. The existing workflow already publishes the verified `assets/` directory. No separate bundle or precomputed combinations are required.
- `macro.json`, `capex.json` and `cases.json` hold dated overlay pages. `site/vercel.json` disables deployments on the data branch.
- The builder rejects mixed versions, invalid or overlapping windows, unlisted files, a missing core, a stale SPX endpoint, an older cutoff, receding dates or a publication of 20,000,000 bytes or more. Isolated missing instruments have a reason in the index. Raw receipts stay outside Git.
