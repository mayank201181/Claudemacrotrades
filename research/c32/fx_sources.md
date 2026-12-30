# FX clocks and the one-day label check

Every FX observation admitted to the market panel ends at **17:00 New York**. The last eligible session is Thursday 24 December 2026. A Sunday evening observation goes into Monday. A Friday 16:00–17:00 bar belongs to Friday. The New York end is 21:00 UTC in summer and 22:00 UTC in winter. The local date is fixed before assigning the next day.

## Sources

| Pairs | First eligible source | Extension and limitations |
|---|---|---|
| EURUSD, USDJPY | MT5 minute archive from 2000, using the C12/C18 broker wall clock | First eligible OANDA session, then Yahoo hourly in December 2026 |
| GBPUSD, USDCHF, AUDUSD, NZDUSD, USDCAD, USDSEK, USDNOK | FXCM minute archive from 2000 where genuinely intraday | Same OANDA and Yahoo sequence. Discard isolated historical daily proxies |
| USDCNH, USDTHB, USDSGD, USDMXN, USDZAR | OANDA 17:00 New York daily starts | Yahoo hourly in December 2026 |
| USDKRW, USDINR, USDIDR, USDTWD, USDMYR, USDPHP, USDBRL | Yahoo hourly, 730 trading days requested | Short histories. An offshore or indicative mark can move after the local market closes. Quiet or missing hours leave gaps |

- [C18’s source catalogue](https://github.com/mayank201181/Claudemacrotrades/blob/5ebdd803ee0c5f39d6aea6764f5180e471320acc/research/c18/tables/sources.csv) pins the OANDA, MT5 and FXCM files and the FXCM storage dictionary. We verify the catalogue and its file digests. Two more OANDA archives use pinned [MXN](https://github.com/bunqii/OANDA_USDMXN_USDMXN/tree/bd8f7e3ddfd35a6db5bb918e64cf37663c28d53c/D) and [ZAR](https://github.com/bunqii/OANDA_USDZAR_USDZAR/tree/03b2ab93582b9fd395e7335fe1068962b21bf928/D) revisions. All source requests and response digests are recorded in the external cache.
- [C18’s decoders](https://github.com/mayank201181/Claudemacrotrades/blob/5ebdd803ee0c5f39d6aea6764f5180e471320acc/research/c18/code/feeds.py) supply the archive layout and time rules. MT5 seconds encode local wall time seven hours ahead of New York. FXCM minute records carry UTC stamps. OANDA timestamps mark the **opening** 17:00. We add one local calendar day and require positive volume and coherent, positive OHLC with a nonzero range. The historical OANDA cut is 30 November, before the partial final month of archived quotes.
- We discard weekends, 1 January, 25 December and the three C18 broker-wide closures on 26 December 2016, 2 January 2017 and 26 December 2022. A missing session stays missing. No interpolation, no carry from another day, no intraday extrema manufactured from crosses.
- For minute data, the last observed minute must begin in the final New York hour. For hourly data, require an exact 16:00 New York start, coherent OHLC and a completed bar before the cut. The terminal bar must have a range or a changed single print versus the immediately preceding hourly close. [C13’s final-hour check](../c13/technical_prices.py) also suppresses gross level breaks. A terminal observation can give a close with an incomplete day. The open and both extrema need all 24 hours represented. As in [C23](https://github.com/mayank201181/Claudemacrotrades/blob/b4c4555ac7683de6496729f564091696234231bc/research/c23/code/sources.py), an isolated hourly wick beyond both 2% of the open/close envelope and 25 bp beyond the prior hourly extreme invalidates the range. These are observed feed marks. A qualifying hour does not establish a fresh transaction in the final minute.

## Date test

Yahoo **daily** FX bars never enter the market panel. We independently test the calendar date printed in the provider’s exchange time zone, then move that label by one weekday each way. Within each period through 2018 and from 2019 onward, compute adjacent-weekday log changes without filling holidays or gaps. Use exactly the common return dates across all three relabels and the independent source.

- For the 14 OANDA pairs, compare with OANDA alone. For KRW, INR, TWD, MYR and BRL, use [Federal Reserve H.10](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip) noon New York. For IDR and PHP, divide local currency per EUR by USD per EUR at the same [ECB fixing](https://data-api.ecb.europa.eu/service/data/EXR/D.USD+IDR+PHP.EUR.SP00.A?startPeriod=2000-01-01&endPeriod=2026-12-24&format=csvdata). A noon or European comparison can expose a label problem but cannot certify a New York close. No fixing fills an FX input.
- `minus1` assigns Yahoo’s observation to the **previous** weekday, `plus1` to the following weekday. Report sample, dates, Pearson correlation and median absolute return difference in bp for all three alignments. Label the maximum correlation only with at least 30 complete observations and variation on both sides. The test never moves a market input. The exercise concerns timestamps only.
- USDCNH returned daily metadata without history. Its daily row remains untestable. A separate hourly check compares the reconstructed Yahoo New York cut with independent OANDA closes on their overlapping dates. There is no substitution of onshore yuan.

## Reproduction

From the repository root with the project’s Python dependencies plus pyarrow 27.0.0 and zstandard 0.26.0, fetch the pinned C18 object if absent. Keep `WORK` outside the checkout. The hourly vendor window rolls, so an exact later replay requires the original cache.

```bash
git fetch --no-tags --depth=1 origin 5ebdd803ee0c5f39d6aea6764f5180e471320acc
python -m research.c32.fx --work "$WORK"
python -m pytest -q research/c32/test_fx.py
```

The module entry point downloads only. `fx.load(work)` verifies digests, builds the NY frames and writes per-source dates and coverage to `WORK/fx/coverage.csv`. `fx.diagnostic(work)` independently constructs the comparison table. Neither routine returns a forward payoff.
