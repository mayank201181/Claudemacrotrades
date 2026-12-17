"""C04 public macro data. No forward calculations.

Use the pinned C01 checkout on sys.path (root and research/c01) and the
repository root for A49. The archive lives outside the repository. With
fetch=False this module verifies receipts and rebuilds solely from disk.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import pandas as pd

from research.c01 import macro as c01

OECD = c01.STES
STES_SUFFIX = "...?format=csvfile&startPeriod=1995-01"
H15 = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip"
LONG_CPI = (c01.OECD + "data/OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,1.0/"
            "USA.M.N.CPI.IX._T.N._Z?format=csvfile")
OECD_INPUTS = {
    "cpi_yoy": ("USA", "CP", "IX", "_Z", "US CPI year-on-year, %"),
    "unemp_gap": ("USA", "UNEMP", "PT_LF", "_T", "US unemployment less trailing 12m low, pp"),
    "ip": ("USA", "PRVM", "IX", "BTE", "US industrial production 3m change, %"),
    "growth_global": ("G7", "LI_AA", "IX", "_T", "G7 amplitude-adjusted CLI 3m change, index points"),
}
H15_IDS = {
    "funds": "RIFSPFF_N.M",
    "paper": "RIFSPPFAAD90_N.M",
    "bill": "RIFSGFSM03_N.M",
    "nominal10": "RIFLGFCY10_N.M",
    "real10": "RIFLGFCY10_XII_N.M",
}
NAMES = {
    "growth_us": "US amplitude-adjusted CLI 3m change, index points",
    "growth_oecd": "OECD total amplitude-adjusted CLI 3m change, index points. Discontinued",
    "inflation": "US CPI NSA YoY 6m change, pp. C01 ledger includes correction events",
    "fed": "FOMC target or upper bound decision change, pp. Rate in %",
    "funds": "Effective fed funds, %",
    "curve": "10Y Treasury CMT less 3m secondary market T-bill, pp",
    "nominal10": "10Y Treasury CMT, %",
    "real10": "10Y TIPS CMT, %",
    "credit": "90D AA financial commercial paper less 3m secondary market T-bill, pp",
    "cpi_long": "US CPI NSA YoY, %. Latest history, descriptive only. Excluded from inference",
    **{name: value[-1] for name, value in OECD_INPUTS.items()},
}
PROBES = {
    "fred_cpi": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCNS",
    "fred_unrate": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=UNRATE",
    "fred_funds": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=FEDFUNDS",
    "fred_baa": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAA10Y",
    "fred_baml": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2",
    "alfred_release_dates": c01.RELEASES,
    "revxml": c01.OECD + "dataflow/OECD.SDD.STES/DSD_STES_REVISIONS@DF_STES_REVISIONS/4.0?references=all",
    "h15info": "https://www.federalreserve.gov/datadownload/Choose.aspx?rel=H15",
    "h15ddp": "https://www.federalreserve.gov/datadownload/Download.aspx?rel=H15",
    "h15full": H15,
    "h15m": ("https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&series="
             "d7e27b7b09a3a7feae95b9c61781fcd8&lastobs=&from=&to=&filetype=csv&label=include&layout=seriescolumn&type=package"),
    "h15package": ("https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&series="
                   "bf17364827e38702b42a58cf8eaa3f78&lastobs=&from=&to=&filetype=csv&label=include&layout=seriescolumn&type=package"),
    "h15zip": "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=sdmx/zip",
    "fed_h15": "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=csv&label=include&layout=seriescolumn",
    "h15all": "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=csv&label=include&layout=seriescolumn&from=01/01/1950",
    "ebp": "https://www.federalreserve.gov/econres/notes/feds-notes/ebp_csv.csv",
    "oecdcpi": LONG_CPI,
    "oecdcp": OECD + "USA.M.CP" + STES_SUFFIX,
    "oecdun": OECD + "USA.M.UNEMP" + STES_SUFFIX,
    "oecdip": OECD + "USA.M.PRVM" + STES_SUFFIX,
    "oecdg7": OECD + "G7+G20.M.LI_AA" + STES_SUFFIX,
}


def read_events(path):
    events = pd.read_csv(path, parse_dates=["reference", "release"], float_precision="round_trip")
    events["available_utc"] = pd.to_datetime(events.available_utc, utc=True)
    assert events.available_utc.is_monotonic_increasing and events.available_utc.is_unique
    assert events.reference.is_monotonic_increasing
    assert (events.available_utc.dt.tz_localize(None) >= events.release).all()
    assert (events.release >= events.reference).all()
    return events


def load_regime(target):
    """Return the unmodified C01 History.regime logic, independent of C01 trading code."""
    from research.c01.features import History, segmented

    class RegimeHistory(History):
        def __init__(self):
            self.events = {n: read_events(Path(target) / 'macro' / f'{n}.csv')
                           for n in ('growth_us', 'growth_oecd', 'inflation', 'fed')}
            for name, market in [('dollar', 'DXY'), ('vix', 'VIX')]:
                path = Path(target) / 'bars' / f'{market}.csv'
                if not path.exists() or not path.stat().st_size:
                    self.events[name] = self.events['fed'].iloc[:0].copy()
                    continue
                rows = pd.read_csv(path, parse_dates=['date'], float_precision='round_trip')
                if rows.empty:
                    self.events[name] = self.events['fed'].iloc[:0].copy()
                    continue
                bound = (rows.date + pd.Timedelta(hours=17)).dt.tz_localize('America/New_York').dt.tz_convert('UTC')
                if 'available_utc' in rows:
                    stamp = pd.to_datetime(rows.available_utc, utc=True, format='mixed')
                    bound = bound.where(stamp.notna() & (bound >= stamp), stamp)
                groups = rows.groupby(segmented(rows.date)).close
                value = (groups.diff(63) if name == 'dollar' else
                         rows.close - groups.transform(lambda x: x.rolling(252).median()))
                rows = rows.assign(value=value, reference=rows.date, release=rows.date,
                                   status='completed_session', source=market, available_utc=bound)
                self.events[name] = rows.dropna(subset=['available_utc']).sort_values('available_utc', kind='stable')

        def regime(self, bars):
            result = bars.copy().reset_index(drop=True)
            result['date'] = pd.to_datetime(result.date)
            result['cut_utc'] = pd.to_datetime(result.cut_utc, utc=True, format='mixed')
            return super().regime(result)
    return RegimeHistory()


def archive(folder, cutoff, fetch):
    """Leave immutable historical statements cached. Refresh changing pages each new UTC day."""
    cache = c01.Raw(folder, 'fetch' if fetch else 'replay')
    if fetch:
        for key, receipt in list(cache.records.items()):
            if (not key.startswith('raw/statement_') and
                    pd.Timestamp(receipt['retrieved_utc']).date() < cutoff.date()):
                del cache.records[key]
    return cache


def h15_monthly(path):
    """Select only official monthly observations. The latest monthly package is a cross-check."""
    series = {}
    with zipfile.ZipFile(path) as z, z.open('H15_data.xml') as stream:
        for _, node in ET.iterparse(stream):
            if not node.tag.endswith('}Series'):
                continue
            code = node.get('SERIES_NAME')
            if code in H15_IDS.values():
                assert node.get('FREQ') == '129' and node.get('UNIT_MULT') == '1'
                assert code not in series
                records = [(i.get('TIME_PERIOD'), float(i.get('OBS_VALUE')) if i.get('OBS_STATUS') == 'A' else np.nan)
                           for i in node.findall('{*}Obs')]
                index = pd.to_datetime([x[0] for x in records])
                assert index.is_month_end.all() and index.is_unique and index.is_monotonic_increasing
                series[code] = pd.Series([x[1] for x in records], index=index.to_period('M'))
            node.clear()
    assert set(series) == set(H15_IDS.values())
    d = pd.DataFrame({name:series[code] for name,code in H15_IDS.items()})
    d['credit'] = (d.paper - d.bill).round(10)
    d['curve'] = (d.nominal10 - d.bill).round(10)
    return d


def monthly(series, source, status, cutoff):
    """Require a complete intervening calendar month before availability."""
    series = series.loc[series.first_valid_index():]
    series = series.reindex(pd.period_range(series.index.min(), series.index.max(), freq='M'))
    table = pd.DataFrame(dict(
        reference=series.index.to_timestamp(), release=(series.index+1).to_timestamp('M'),
        available_utc=(series.index+2).to_timestamp().tz_localize('UTC'),
        value=series.to_numpy(), status=status, source=source,
    ))
    return table.loc[table.available_utc <= cutoff]


def vintages(path, name, cutoff):
    """Latest reference in each snapshot at first appearance. Never use a later backfill."""
    area, measure, unit, sector, _ = OECD_INPUTS[name]
    data = pd.read_csv(path, dtype={'EDITION':str})
    data = data[(data.REF_AREA == area) & (data.ACTIVITY == sector)].copy()
    assert not data.empty and data.MEASURE.eq(measure).all() and data.UNIT_MEASURE.eq(unit).all()
    assert data.OBS_STATUS.isin(['A', 'E', 'B']).all()
    data['reference'] = pd.PeriodIndex(data.TIME_PERIOD, freq='M')
    output, seen = [], set()
    for edition, g in data.groupby('EDITION', sort=True):
        issue = pd.to_datetime(edition, format='%Y%m').to_period('M')
        values = g.set_index('reference').OBS_VALUE
        assert values.index.is_unique
        ref = values.index.max()
        assert ref < issue
        at = max((ref+2).start_time, (issue+1).start_time).tz_localize('UTC')
        if ref in seen or at > cutoff:
            continue
        seen.add(ref)
        current = values[ref]
        prior = lambda i: values.get(ref-i, np.nan)
        if name == 'cpi_yoy':
            value = 100 * (current / prior(12) - 1)
            delta = 100 * (current / prior(12) - prior(6) / prior(18))
        elif name == 'unemp_gap':
            value = round(current - np.min([prior(i) for i in range(12)]), 10)
        else:
            complete = all(np.isfinite(prior(i)) for i in range(4))
            if name == 'ip':
                value = 100 * (current / prior(3) - 1) if complete else np.nan
            else:
                value = round(current - prior(3), 10) if complete else np.nan
        row = dict(reference=ref.start_time, release=issue.end_time.normalize(), available_utc=at,
                   value=value, source=f'OECD STES revisions {area} {measure} {sector}',
                   status='first_edition_month_end_upper_bound' if np.isfinite(value) else 'missing_vintage_leg',
                   edition=str(issue), obs_status=g.loc[g.reference.eq(ref), 'OBS_STATUS'].item())
        if name == 'cpi_yoy':
            row['delta_6m'] = delta
        output.append(row)
    events = pd.DataFrame(output)
    assert events.reference.is_monotonic_increasing and events.reference.is_unique
    return events


def additional(raw, out, cutoff, fetch):
    cache = archive(raw / 'additional', cutoff, fetch)
    try:
        for name, (area, measure, *_) in OECD_INPUTS.items():
            url = OECD + area + '.M.' + measure + STES_SUFFIX
            events = vintages(cache.get(name + '.csv', url), name, cutoff)
            c01.write_events(events, out / (name + '.csv'))
        market = h15_monthly(cache.get('H15.zip', H15))
        for name in ['funds','curve','credit','nominal10','real10']:
            events = monthly(market[name], 'Federal Reserve H.15 monthly', 'market_observations_lagged', cutoff)
            c01.write_events(events, out / (name + '.csv'))
        long = pd.read_csv(cache.get('cpi_long.csv', LONG_CPI))
        assert long.REF_AREA.eq('USA').all() and long.ADJUSTMENT.eq('N').all() and long.MEASURE.eq('CPI').all()
        index = pd.PeriodIndex(long.TIME_PERIOD, freq='M')
        assert index.is_unique and long.BASE_PER.nunique() == 1
        levels = pd.Series(long.OBS_VALUE.to_numpy(), index=index).sort_index()
        levels = levels.reindex(pd.period_range(index.min(), index.max(), freq='M'))
        events = monthly(100 * (levels / levels.shift(12) - 1), 'OECD national CPI NSA',
                         'descriptive_latest_vintage', cutoff)
        c01.write_events(events, out / 'cpi_long.csv')
    finally:
        cache.save()


def c01_events(raw, out, cutoff, fetch):
    cache = archive(raw / 'c01', cutoff, fetch)
    # Separate destination for derived events. Replay never rewrites an input.
    proxy = SimpleNamespace(get=cache.get, root=out, records=cache.records, mode=cache.mode)
    try:
        c01.fed(proxy)
        dated = c01.inflation(proxy)
        c01.growth(proxy, dated)
    finally:
        cache.save()
    # After the published C01 ledger ends, admit only first-edition, lagged
    # OECD NSA comparisons for new reference months. Never overwrite history.
    cpi = read_events(out / 'cpi_yoy.csv')
    prior = read_events(out / 'inflation.csv')
    later = cpi[(cpi.reference > prior.reference.max()) & (cpi.available_utc > prior.available_utc.max())].copy()
    if len(later):
        later['value'] = later.delta_6m
        later['calendar_source'] = 'OECD STES first edition month-end bound'
        later.loc[later.value.isna(), 'status'] = 'missing_CPI_lag'
        prior = pd.concat([prior, later[prior.columns]], ignore_index=True)
    c01.write_events(prior.loc[prior.available_utc <= cutoff], out / 'inflation.csv')


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    raw, target = Path(raw), Path(target)
    cutoff = pd.Timestamp(cutoff).tz_convert('UTC')
    out = target / 'macro'
    out.mkdir(parents=True, exist_ok=True)
    with patch.object(c01, 'CUTOFF', cutoff):
        additional(raw, out, cutoff, fetch)
        c01_events(raw, out, cutoff, fetch)
    coverage = []
    for name, label in NAMES.items():
        events = read_events(out / (name+'.csv'))
        assert events.available_utc.max() <= cutoff
        coverage.append(dict(asset=name, source=events.source.iloc[0],
                             status={'cpi_long':'descriptive_only','growth_oecd':'discontinued'}.get(name, 'available'),
                             detail=label, first=events.available_utc.min().date(), last=events.available_utc.max().date(),
                             n=len(events), missing_values=events.value.isna().sum(),
                             first_reference=events.reference.min().date(), last_reference=events.reference.max().date()))
    pd.DataFrame(coverage).to_csv(target / 'coverage_macro.csv', index=False)
    ledgers = [pd.read_csv(raw / group / 'sources.csv').assign(group=group) for group in ('additional','c01')]
    for name in ['macro_cpi_events.csv','macro_current_dates.csv']:
        ledgers.append(pd.DataFrame([dict(path=name, sha256=c01.sha(c01.HERE / name),
                                          url='research/c01/'+name, retrieved_utc='', group='pinned_c01')]))
    pd.concat(ledgers, ignore_index=True).to_csv(target / 'sources_macro.csv', index=False)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw', type=Path, required=True)
    p.add_argument('--target', type=Path)
    p.add_argument('--cutoff', type=pd.Timestamp, default=pd.Timestamp(datetime.now(timezone.utc)))
    p.add_argument('--fetch', action='store_true')
    p.add_argument('--probe', action='store_true')
    args = p.parse_args()
    if args.probe:
        import sys
        from research.c01 import macro_probe
        words = ['macro_probe', '--root', str(args.raw)]
        for key, url in PROBES.items():
            words.extend(['--target', key, url])
        with patch.object(sys, 'argv', words):
            macro_probe.main()
    elif args.target is not None:
        build(args.raw, args.target, args.cutoff, args.fetch)
    else:
        p.error('--target required for build')
