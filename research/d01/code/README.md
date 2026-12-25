# Reproducing the 15 December scan

Run the topic scripts from the repository root with Python 3.12. The scan used pandas 2.2.3, NumPy 2.3.5, matplotlib 3.10.8, requests 2.32.3, lxml 6.1.1, openpyxl 3.1.5, xlrd 2.0.1 and pypdf 6.21.4. Source URLs and observation boundaries are in the scripts and the [source register](../sources.md).

```bash
set -eu
export D01_WORK="${D01_WORK:-/tmp/d01}"
export PYTHONDONTWRITEBYTECODE=1
export MPLBACKEND=Agg
export MPLCONFIGDIR="$D01_WORK/mpl"
for topic in research/d01/code/t[1-9]_*.py
do
  case "$topic" in
    */t7_curve.py) python "$topic" --verify ;;
    *) python "$topic" ;;
  esac
done
python research/d01/code/check_scan.py
```

The numbered scripts retrieve public files into `D01_WORK`, print summary statistics and regenerate the tables and charts. They leave the written interpretation and digest untouched. Use a cache dedicated to this date. Source snapshots with immutable links are pinned where available. Official releases, contract histories and vendor endpoints can be revised or rotate. Keep the retrieval cache for an exact replay. Missing source files or failed checks should be investigated before updating any numbers.

| Script | Main output and dates |
|---|---|
| [t1_yen.py](t1_yen.py) | [Monthly and daily MoF evidence, crossings and decisions](../tables/t1_yen.md) plus [each hike path](../tables/t1_boj_paths.csv). The 1989 start warms up the 200-fixing average. |
| [t2_indonesia.py](t2_indonesia.py) | [BI decisions from 2016 and peer comparisons](../tables/t2_hikes.md). Individual windows use each market’s own dates. |
| [t3_korea.py](t3_korea.py) | [Foreign selling since 2008](../tables/t3_streaks.csv) and [exports from 2017](../tables/t3_exports.csv). It also supplies KOSPI closes to topic 8. |
| [t4_cftc.py](t4_cftc.py) | [CFTC events since 2006](../tables/t4_cftc.csv) with net and gross changes, prior threshold and actual FX dates. |
| [t5_crossasset.py](t5_crossasset.py) | [Daily and weekly joint moves since 2000](../tables/t5_crossasset.csv) and first-session flags. |
| [t6_crude.py](t6_crude.py) | [All position lows from the 2006 archive](../tables/t6_crude.csv). Separate flags identify rolling lows and the stricter net-short cases. |
| [t7_curve.py](t7_curve.py) | [Treasury and futures outcomes](../tables/t7_curve.csv) and [same-speaker comparisons and projections](../tables/t7_sources.md). The optional `--verify` checks each selected passage in the Fed originals. The selections are manual. |
| [t8_divergence.py](t8_divergence.py) | [Common-session crossings from 1990](../tables/t8_divergence.csv). The 2000 subset uses the same historical windows. |
| [t9_australia.py](t9_australia.py) | [Each release since 2015](../tables/t9_australia.csv), including the prior actual, contemporaneous hiring data and daily reactions. |

[prices.py](prices.py) reads the US cash index and unadjusted market series. Four 14 December final bars are recorded there because the five-minute endpoint has limited retention. These values are checked against the downloaded bars when cached. [treasury.py](treasury.py) reads annual US Treasury files. [check_scan.py](check_scan.py) checks the saved outputs locally without downloading anything.
