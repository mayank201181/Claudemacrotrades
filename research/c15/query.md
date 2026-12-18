# Read one C15 series offline

Choose the unique `series` in `cells.csv` and a `cut` in `cuts.csv`. The original
`cell` number can refer to multiple samples. Set `ROOT` to the directory
containing those two files and `grid/` from `astra/c15-regimes-data`.
The [reader](query.py) uses only the Python standard library.

```sh
python -m research.c15.query "$ROOT" --series 11326 --cut 63 --test i2 --h 5
python -m research.c15.query "$ROOT" --series 11326 --output sample.csv
```

The first command prints one comparison. The second creates a new CSV with
every populated cut (including archive windows), supported test and horizon
(2, 5 and 10 sessions).
Request a specific cut to recover an empty sample. In Python,
`research.c15.query.extract(root, 11326, cut=63, test="i2", h=5)` yields
the same rows as dictionaries of strings.

## Select a test

- `all` selects the unconditional sample. Native C13 sub-60 readings
  (`cohort=low`) have only this test.
- `i2` allows other catalysts. `i1+2` requires both, `i3+` at least three.
- `e2` and `e1+2` require only the named catalysts. `e3+` requires at least
  three. All `e` tests require seven observed flags.
- [C14 numbering](../c14/conditions.py) is 1 meeting or speech, 2 policy
  data, 3 seasonal shift, 4 MA5 turn, 5 peer turn, 6 change into event,
  7 pre-event run-up. Write pairs in ascending order.

## Audit the row

`with_` and `without_` come from `arm` and `other` in the selected series and
cut. ID 0 gives zero counts, blank medians and a thin read. `all_` includes
both samples plus `unknown_n`, including excluded supersets in exact tests.
For a pair the comparison group lacks at least one named catalyst.
Use both arms' sample sizes and distinct dates before interpreting a split.
Returns and up/down counts follow quote direction. Hit rate and excursions
follow signal direction. The `base_` columns give the matched daily reference.

`shuffle_pct` is 100 × `beats` / `draws` for the **with** sample's common
three-horizon displacement. `horizon_pct` uses `beats2`, `beats5` or `beats10`.
Both count strictly smaller simulated displacements. `null_consistent`
counts draws with one direction across all horizons and `null_as_strong`
counts those also reaching the observed displacement. Percentiles stay
blank for untested or unavailable draws. See [design](design.md) for the
chronological halves, equal-date medians and interpretation.

The reader joins `keys.csv.gz`, `arms.csv.gz` or all `arms-*.csv.xz` shards,
`base.csv.gz` and `null.csv.gz` in `grid/<part>/`. `review.csv.gz` omits
thin two-session samples and is unnecessary for extraction.

The read uses full precision. CSV statistics use ten significant digits.
An apparent tie can hide a small strict crossing. For example, series 11288,
cut 66, `e3+`, clears the 2d upper quartile by about 10⁻¹¹σ before rounding.
Its three-horizon result is mixed and chance level.
