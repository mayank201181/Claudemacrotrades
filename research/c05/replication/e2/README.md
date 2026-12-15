# E2 · Next-close checks

[Observed moves](next_session.json) passed 10,200 rolling cutoffs across 159 input histories and 11 reconstructed series. The counts include overlapping TL1 and Technicals feeds, repeated yield spreads and a diagnostic VIX input. The release omits VIX flips. 4 files lacked sufficient history and 1 ratio source was unavailable.

- Recompute simple averages on either side of the solved next-close boundary, then append the observed close. Rebuild each channel from the high and low data available at its own cutoff. Checked 51,000 moving average states, 20,400 channel states, 630 reversals on unchanged closes and 6,630 realised delayed momentum signs. The largest percent versus ATR conversion difference was 3.14e-07 ATR.
- [Synthetic cases](anomalies.json) include translated zero spreads and unreachable price boundaries. [Channel transitions](transitions.json) exercise 1,440 appends around an edge with incomplete ranges.
- The [Node comparison](chart.json) calls the chart helper locally on 954 same-history samples. [Assembled replay](assembled.json) checked 128 summary ladders, including 3 too short to plot, plus 21 missing histories and 1 percentile-only row. All 866 plotted boundaries matched model names, order and distances on identical inputs. A different candle history can legitimately give different distances. The helper receives observations over a local pipe and writes aggregate checks to the final report.

## Reproduce

From the E5 checkout, set `R` to the absolute path of `research/c05`, `UI` to the UI checkout, and `C`, `D`, `P` as in the [E5 replay](../../redteam/driver/README.md). Only the final command requires the assembled E5 release. Use Python with the Technicals requirements and Node.

```sh
export PYTHONPATH=".:$R"
E="$R/replication/e2"
python "$E/e2_anomalies.py"
python "$E/e2_transitions.py"
python "$E/e2_next_session.py" "$C"
python "$E/e2_chart.py" "$C" --chart "$UI/site/technical-charts.js"
python "$E/e2_chart.py" "$C" --chart "$UI/site/technical-charts.js" --wire "$P" "$D"
```
