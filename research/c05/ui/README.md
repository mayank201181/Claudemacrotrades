# C05 browser checks

The public scanner was exercised in offline Chromium. The stored service and chart responses were local fixtures. The saved measurements contain layout, counts, availability flags and dates. No private candle, login or live service was used.

- **Trend** [Before](trend_before.json) and [after](trend_after.json). On the phone, TL1 showed zero dates across 42 rows. All 53 labels in the replay show dates. No stale row appears in the fresh notice. The fixtures also verify every event line, all filters, sort order, the two 12-cell grids, lazy loading, delayed data, archive isolation and missing or mismatched releases.
- **Technicals** [Before](before.json) and [after](after.json). The original picker concealed unavailable and stale instruments. The updated renderer exposes both the symbol and age, ranks continuous readings, and independently verifies daily and weekly sorts. The older snapshot lacks the new comparison file.
- **Charts** [Before](before-audit.json) and [after](after-audit.json). Deliberately wrong build and timeframe responses now fail. Quote, average and study readouts include comparisons. A final blank print session no longer obscures the last valid observation.
- See [the supplemental checks](../ancillary/README.md) for existing share routes and the chart identity tests. See [the independent ladder comparison](../replication/e2/README.md) for browser arithmetic against normalized Python results.

Run from the assembled checkout with Playwright Chromium, the project dependencies and `PYTHONPATH=.`. `BASE` is the unmodified main checkout, `S` the pinned snapshots, `R` the output of `verify_pipeline.py --fixed` and `T` a temporary directory outside Git. Redirect JSON stdout to scratch. The chart script writes comparison receipts to its own directory.

```sh
U=research/c05/ui
python "$U/c05_trend_ui.py" "$S/trend-data" "$T/trend-before" --baseline --site "$BASE/site"
python "$U/c05_trend_ui.py" "$R/trend-data" "$T/trend-after"
python "$U/c05_technicals_ui.py" --baseline --sample "$S/technicals-data" --site "$BASE/site"
python "$U/c05_technicals_ui.py" --sample "$R/technicals-data" --screens "$T/tech-after"
python "$U/baseline_audit.py" "$BASE"
ABS_U="$(pwd)/$U"
(cd "$BASE" && python "$ABS_U/audit_chart.py" before)
python "$U/audit_chart.py" after
python tests/technicals/c05_chart_overlay.py --cache "$CACHE/tech"
node tests/technicals_render.cjs "$R/technicals-data"
node --test tests/c05_trend.test.cjs
```
