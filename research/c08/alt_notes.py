"""Write C08 tab data notes and the section imported into definitions.md."""
from __future__ import annotations

import json
from collections import Counter
import pandas as pd

from alt_claims import labor_documents
from alt_inputs import records
from alt_sources import BASE
from snapshots import CACHE, END, ROOT, REFS


def build():
    inputs = pd.read_csv(CACHE / "alt.csv")
    links = pd.read_csv(ROOT / "alt_map.csv", keep_default_na=False)
    cross = pd.read_csv(ROOT / "alt_crosscheck.csv")
    issues = pd.read_csv(ROOT / "alt_issues.csv")
    orig = links[links.assignment == "A69"]
    methods = Counter(r["method"] for r in records())
    assert cross.revised_differ.fillna(0).eq(0).all()
    assert all(k.startswith("indeed_") or k in ("claims","wei") for k in cross[cross.differ != 0].series)
    refs = json.loads(REFS.read_text())
    prior = [name for name in sorted(refs) if name.startswith("astra/a69-")]
    first = inputs[inputs.vintage == "first"]
    claims = first[first.series == "claims"]
    wei = first[first.series == "wei"]
    eia = first[first.series == "jet"]
    n = links.drop_duplicates("series").set_index("series")
    documents = labor_documents().astype({"date":str,"available":str})
    weekly = pd.read_csv(BASE / "weekly_audit.csv")
    both = documents.merge(weekly, on=["series","date","available"])
    assert (both.value_x == both.value_y).all()
    kr = issues[issues.country == "KOR"]
    cn = issues[issues.country == "CHN"]
    report = f"""# C08 alternative inputs and release evidence

**DESCRIPTIVE input audit through {END.date()}.** The panel covers {inputs.series.nunique()} registry series in {inputs.economy.nunique()} economies including World. A row's `date` is the activity date. `available` is the release, dated archive or conservative proxy clock. Only dated first prints and dated observations have `eligible=1`. The lead code handles the dates required to finish each aggregation and confirm each extremum. Retrospective comparisons can span earlier back histories.

## What survives from A69

The [main snapshot](https://github.com/mayank201181/Claudemacrotrades/blob/{refs['main']}/site/altdata.js) and the {len(prior)} A69 refs pinned in [revisions.json](revisions.json) expose selected aggregates. The full candidate panel and raw study archive were absent. [A69's reading guide](../../docs/altdata.md) describes selection over inputs and shifts. This leaves selection bias even when no historical coefficient or lag is carried forward.

- [alt_map.csv](alt_map.csv) preserves every published series, economy and indicator link, the registry's group, publisher and market text, including empty tags. There are {len(orig)} exact links for {orig.series.nunique()} ids. For the other ids, {len(links)-len(orig)} rows explicitly labelled C08 analogue reuse local IP for WEI and Taiwan peak demand, local imports for the Korean ten-day cut and the Hormuz world comparators for the remaining six chokepoints.
- [alt_crosscheck.csv](alt_crosscheck.csv) compares raw histories against the [pinned tab](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/{refs['alt-data']}/alt.json) wherever dates overlap. This checks units and dates before study transforms. It uses the tab's holiday-adjusted 28-day or four-week comparison for flows and the tab's level otherwise. {int(cross.differ.eq(0).sum())} series match directly on all common values. The other {int(cross.differ.ne(0).sum())} differ because they use first or archived observations. Substituting the latest histories only for this input check matches all {int(cross.revised_common.sum()):,} common chart values for those series.

## Release evidence and gaps

- **US weekly claims.** [Labor Department release archive](https://oui.doleta.gov/press/) and [ALFRED release 180](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=180). Validate each dated headline against the reference Saturday, one week earlier for continued claims. A subsequent revision cannot fill a missing initial print. The {len(both)} document and vintage overlaps agree. Initial claims have {len(claims):,} first prints from {claims.date.min()} to {claims.date.max()}. Retain the earlier revised FRED prefix with a twelve-day delay. The late-2025 reporting hiatus stays unfilled. CCSA enters through the classic panel.
- **WEI.** [ALFRED release 465](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=465) supplies {len(wei)} release-week values. Exclude subsequent updates. The [New York Fed announcement]({(BASE / "wei_launch.txt.url").read_text()}) sets {n.at['wei','launch']} as the availability floor for the earlier FRED back history.
- **US jet and gasoline.** Read Table 1 in the [EIA weekly release archive](https://www.eia.gov/petroleum/supply/weekly/archive/), including the later combined overview. Extract the current-week product supplied line in thousand barrels per day, checking the printed Friday against the release date. Each series has {len(eia)} such observations from {eia.date.min()} to {eia.date.max()}. Two absent reference Fridays stay absent. Earlier weekly workbooks have a fourteen-day delay. Monthly EIA comparators share the underlying agency and measurement process.
- **Korean Customs.** The [KCS board](https://www.customs.go.kr/kcs/na/ntt/selectNttList.do?mi=2891&bbsId=1362) timestamps the pinned flash windows. [alt_issues.csv](alt_issues.csv) lists the {len(kr)} additional earlier windows, with {int(kr.source_priority.le(1).sum())} from KCS or a government or KDI abstract and the rest from contemporaneous reports quoting Customs. Require the appropriate period and both gross USD totals. Reject daily averages. A conflict above USD 100 million requires agreement among at least three publishers, with no arithmetic interpolation. Early coverage is uneven. Combined with the tab this gives {n.at['kr_exp10','n']} ten-day and {n.at['kr_exp20','n']} twenty-day observations for each direction. KCS and some reprints round amounts to USD 100 million. Use the later supported stamp, adding a day to secondary news metadata. The {int(kr.vintage.eq('lagged').sum())} secondary windows without a matched board timestamp have a fourteen-day allowance and no strict eligibility. The twenty-day print contains the ten-day print. KOGL Type 1.
- **China logistics.** [Ministry reports](https://www.mot.gov.cn/zhuanti/wuliubtbc/qingkuangtongbao_wuliu/) or dated reprints cover {len(cn)} complete Monday–Sunday pairs from {cn.date.min()} to {cn.date.max()}. Two missing weekly reports interrupt the span. Extract monitored-port TEU and collected parcels, excluding delivered items. Validate dates and units before applying the tab's holiday logic in a separate check. Every overlapping four- and thirteen-week chart value matches. The study uses the underlying weekly levels. Source priority in [alt_issues.csv](alt_issues.csv) runs from zero for the originating agency through government and institutional copies to attributed secondary coverage. Use the later of the article date and the identified board date.
- **Indeed Hiring Lab.** [CC BY 4.0 repository](https://github.com/hiring-lab/job_postings_tracker) at the pinned commit in `alt_sources.py`. Sample the first repository update each month plus the most recent eligible update. Use the first sampled release containing each SA total. Convert the earlier explicitly seasonally adjusted percentage change from February 2020 into the publisher's base-100 index. Exclude unlabeled older formats. A missing sample delays availability to the next actual file. The archive clock is the UTC commit date plus one day. This sacrifices timeliness. Prelaunch means before the first sampled SA file for each country, including Italy, Spain and the Netherlands, whose files start much later.
- **PortWatch.** [IMF launch]({(BASE / 'pw_launch.txt.url').read_text()}) on {n.at['pw_exp_chn','launch']}. Same ArcGIS services and country and passage filters as the registry. Tonnes and ships are distinct. AIS records starting {n.at['pw_exp_chn','first']} are revised and get fourteen days plus the launch floor. Traffic can rise on diversion. It need not imply stronger demand.
- **Destatis truck toll.** Use the daily adjusted KSB column in the [official workbook]({(BASE / 'destatis.txt.url').read_text()}). Exclude the centred trend. The [announcement]({(BASE / 'de_launch.txt.url').read_text()}) starts daily publication on {n.at['de_truck','launch']}. Apply a twelve-day delay and this floor. Adjustments can be revised.
- **Other daily and weekly levels.** TSA annual passenger tables can include later crew and flight corrections. TSA and Hong Kong Immigration mainland arrivals get four days. Hong Kong sums all reporting control points. Treasury withholding gets seven days. Use the tab's workweek completeness filter and the February 2023 table splice. [AEMO NSW1 mirror](https://github.com/sweetluvz/Collectdata) uses the pinned interval archive in `alt_sources.py`. Attribute each interval to its start in fixed AEST. Require a complete day of positive observations and allow two days. Taiwan peak power uses the tab's Taipower reserve calculation with a two-day allowance. Taiwan MOEA nominal USD export orders receive thirty days from the reference month end. Both Taiwan sources are adapted under OGDL Taiwan 1.0. None of these extra delays establishes a historical vintage.

## Official comparisons

{links.official.nunique()} distinct labels have monthly or quarterly comparators. Employment and all positive levels use exact prior-year ratios in percent. Annual changes in unemployment are in points. The NBS manufacturing PMI and new orders retain diffusion-index levels. The IP and survey rows come from the macro panel. Payrolls use the classic ALFRED release and the prior-year level available in that vintage. Revised comparison histories receive ninety days for a month and 120 for a quarter, also 120 for US passenger enplanements. Their role is reference-period association.

The full Korean month uses OECD merchandise data via FRED. WTO quarterly export and import volumes are goods only. They come through DBnomics, as do Vietnam exports, IMF world trade and Hong Kong CPI. OECD KEI supplies most remaining trade values, inflation, output and labour statistics. The [Countries branch](https://github.com/mayank201181/Claudemacrotrades/tree/{refs['countries-data']}/hist) and official-source mirrors in [alt_map.csv](alt_map.csv) cover additional Asian data. AsiaDecoded supplies the Hong Kong, Philippine and Thai trade series. Eastmoney carries the monthly Chinese retail release. A missing single month does not inherit a two-month total. UK ONS employment uses the end of each three-month period. The Australia industry and retail comparators are quarterly and India's industry comparator is monthly. The world GDP and industry labels use the G20 and OECD respectively. Differences in price adjustment, unit and coverage limit cross-country comparisons.

## Acquisition and replay

Direct shell access to St Louis, the trade portals, several Asian government sites and a number of publisher pages was blocked or failed. Public Exa text retrieval supplied publisher responses and original dated releases. Secondary sources are named above or in the linked maps. No sign-in or key was used. The ignored cache contains no distributed vendor feed.

[alt_inputs.csv.gz](alt_inputs.csv.gz) records {sum(methods.values()):,} input requests, relative cache paths and hashes. The {methods['http']:,} HTTP rows store downloaded bytes. The {methods['public_text']:,} public-text rows store clean publisher text from Exa without its URL header or continuation footer. The {methods['public_search']:,} search rows preserve returned title, date, URL and excerpts for release discovery. Search ranking, live releases and website formats change. Exact reconstruction of the historical bytes needs matching cached responses. The digests detect drift. For each non-search file, keep its request in a sibling file named with an additional `.url` suffix.

Use `alt_inputs.py http`, `public_text` or `public_search` to list the respective URL or Exa argument plans under `.cache/alt/`. With the recorded inputs, the classic first-vintage panel and macro files in place, run from the repository root with `PYTHONPATH=.` and the project Python environment. EIA table extraction also requires Poppler's `pdftotext`.

```sh
python research/c08/alt_inputs.py check
python research/c08/alt_claims.py
python research/c08/alt_eia.py
python research/c08/alt.py
python research/c08/alt_official.py
python research/c08/alt_audit.py
python research/c08/alt_notes.py
```

The `index` option on `alt_inputs.py` records a new manifest only when intentionally rebuilding a different snapshot. The study uses the supplied manifest.
"""
    (ROOT / "alt_notes.md").write_text(report)
    section = f"""### Tab inputs and matched official series

- [alt_map.csv](alt_map.csv) contains all {inputs.series.nunique()} registry ids, their groups, orientation, original market labels, source clocks and reference-period comparators. The A69 snapshot on main exposes {len(orig)} selected economy/target links for {orig.series.nunique()} ids. Reuse the links only. The selected correlation, sign and lag never enter this study. Selection can still bias the comparisons. The other six chokepoints inherit Hormuz's World export, import and IP labels. The remaining analogues match WEI and Taiwan peak power with local IP and Korean first-ten-day imports with full-month imports. These {len(links)-len(orig)} extra links have a separate C08 label.
- Use daily, weekly or monthly levels in the registry's units. The monthly frequency flag on Korean first-ten and first-twenty windows refers to one observation per month at the actual cutoff. Use the WEI in levels. Transform the others to year-over-year percentage changes of monthly means under the lead filter. More claims indicates weaker activity. Chokepoint sign refers only to traffic. Daily Taiwan peak power is reported reserve MW divided by reserve share. NSW requires every positive interval in its fixed AEST day. Treasury deposits use complete reporting weeks and the tab's February 2023 table splice.
- Each row has a reference date and a separate earliest usable date. First-print rows use dated agency releases or release-week ALFRED vintages. Dated KCS and MoT reprints use the later verified date. Indeed uses the earliest sampled archive containing that SA observation, available the day after its UTC commit. Revised and lag-only histories stay outside the strict replay. No historical PortWatch, Destatis daily, WEI or Indeed observation can be used ahead of the relevant launch or first sampled SA archive. [alt_notes.md](alt_notes.md) records the clocks, revisions and incomplete archives. [alt_issues.csv](alt_issues.csv) maps historical Korean and Chinese release lookups to dated public evidence.
- Official values are already year-over-year percentages, except for annual percentage-point changes in unemployment and levels of Chinese PMI and its orders component. Use only exact prior-year matches. Monthly and quarterly revised comparisons carry 90- and 120-day allowances respectively, with 120 days for passenger enplanements. Macro and first-print payroll clocks come from their vintage panels. The official series are retrospective benchmarks. Use [alt_map.csv](alt_map.csv) for actual frequencies and proxies. The India IP comparison is monthly. Australia IP and retail are quarterly. World GDP stands for the G20 and world IP for the OECD area.
"""
    destination = CACHE / "alt_def.md"
    if not destination.exists():
        destination.write_text(section)
    elif destination.read_text() != section:
        raise ValueError("Existing definitions fragment differs. Retain the recorded study freeze.")


if __name__ == "__main__":
    build()
