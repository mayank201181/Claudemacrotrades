# Use your own daily data

Point the dashboard at a directory of CSV or Apache Parquet files. For each asset, supply the local session date and closing level. Optional daily highs and lows pass through to Python callers. Terminal-expiry scanners use closes. Install pandas and NumPy; for Parquet, also install `pyarrow`. The same feed can be read by both scanners without a network connection.

## Directory contract

For example, `EURUSD.csv` may contain:

```csv
date,close,high,low
2024-01-02,1.0953,1.1020,1.0930
2024-01-03,1.0921,1.0980,1.0890
```

`EURUSD.parquet` can carry identical columns. For multi-asset files include an `asset` column. Disjoint shards for the same asset are allowed. Sessions must be unique per asset. ISO dates or timezone-free midnight datetimes are accepted. Translate timestamped source bars to the appropriate local session date before export. Supply the price **as quoted**, e.g. JPY per USD for USDJPY. Include contract/session identifiers in metadata when the same label could refer to different histories. The reader sorts dates, preserves missing observations, and rejects duplicate sessions, infinite prices, inverted high/low data and inconsistent derivations. You can use blank close rows for missing observations.

An optional `metadata.csv` or `metadata.parquet` describes the symbols. For example:

```csv
asset,asset_class,fixing,base,quote,unit,provider,operation,left,right
EURUSD,fx,WM_LONDON_1600,EUR,USD,price,desk_csv,,,
USDJPY,fx,WM_LONDON_1600,USD,JPY,price,desk_csv,,,
EURJPY,fx,,EUR,JPY,price,synthetic,multiply,EURUSD,USDJPY
MYLONG,rates,US_TREASURY,,,bp,desk_csv,,,
MYSHORT,rates,US_TREASURY,,,decimal,desk_csv,,,
MYSLOPE,rates,,,,percent,synthetic,spread,MYLONG,MYSHORT
MYINDEX,equities,HK_INDEX_CLOSE,,,price,desk_csv,,,
```

- `asset_class` follows the engine categories `fx`, `rates`, `equities`, `commodities` and `other`. Known IDs inherit the public asset catalog's class. An unrecognized symbol gets `other` and percent-move treatment. Explicitly specify `rates` for any custom yield/spread; enter levels in `percent` (3.5), `decimal` (0.035) or `bp` (350). All become 3.5 percent internally, including high/low. An absolute rate strike of 25 is 25 bp, regardless of input level units.
- `fixing` identifies an actual common clock, venue and fixing convention. Identical nonempty values assert aligned prices. Use distinct labels for NY noon spot, London afternoon fix and US equity close. A missing fixing stays unverified. Currency pair `base` and `quote` default from ordinary six-letter FX IDs. Supply both for aliases such as `MY_YEN_RATE` and keep the native quote orientation.
- `multiply`, `divide` and `spread` use the given left and right operands, in that order, on exact common observed dates. To derive CADJPY from these dollar quotes specify `divide,USDJPY,USDCAD`. A slope is the long yield minus the short yield. Operands can themselves be derived. Common leg fixings propagate; a mixed or unknown fixing stays blank. Derived bars contain only close, since two separate daily highs/lows do not determine synchronized intraday extrema.
- An input symbol may have native prices or a derivation. If you supply both, loading stops and identifies the symbol. A terminal-window data directory contains price files and one optional metadata file. Keep dashboards, funding inputs and generated reports outside this directory.

## Python API

```python
from hps.sources import DirectorySource, load_source
from hps.legacy import Leg, dual_period_scan

market = load_source(DirectorySource("my_prices"))
cutoff = "2025-12-31"
result = dual_period_scan(
    market.prices, Leg("EURUSD", "below", 2), tenor=63, years=5,
    as_of=cutoff, rate_assets=market.rate_assets,
)
print(result["table1"])
```

To supply another database or API, implement `read() -> SourceInputs`. Map each symbol to a pandas DataFrame with `date` and `close` (plus optional `high`, `low`), and optionally supply a metadata frame. The adapter validates both custom and on-disk sources with the same code.

```python
from hps.sources import SourceInputs, load_source

class MyFeed:
    def read(self) -> SourceInputs:
        return SourceInputs({"EURUSD": eurusd_frame, "USDJPY": usdjpy_frame}, metadata_frame)

market = load_source(MyFeed())
```

## Frozen public feed as an example

From the ZIP root run `python scripts/export_frozen.py /tmp/hps-demo --derive --format parquet`. Choose a new or empty output directory. For a dependency-light CSV version use `--format csv`. The script exports native daily closes and lists derived crosses/curves in metadata. It imports them again and checks every reconstructed entry, including all missing values, against the frozen panel. Without `--derive`, all observed series are written as native close files. The packaged public panel is sufficient for either conversion. Use `python -m pytest -q tests/test_sources.py` for direct CSV, Parquet, custom-provider and invalid-input tests.
