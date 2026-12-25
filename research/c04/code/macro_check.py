"""Audit public source snapshots and calendar edges without opening any market outcome."""
from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd
from macro_source import NAMES, OECD_INPUTS, H15_IDS, c01, build, load_regime, read_events


def check_oecd(raw, out):
    series = {**OECD_INPUTS, 'growth_us':('USA','LI_AA'), 'growth_oecd':('OECD','LI_AA')}
    results = []
    for name, (area, measure, *fields) in series.items():
        p = (raw / 'additional' / 'raw' / (name+'.csv') if name in OECD_INPUTS
             else raw / 'c01' / 'raw' / 'cli_vintage.csv')
        d = pd.read_csv(p, dtype={'EDITION': str})
        d = d[d.REF_AREA.eq(area) & d.MEASURE.eq(measure)]
        if name == 'ip':
            d = d[d.ACTIVITY.eq('BTE')]
        pivot = d.pivot(index='EDITION', columns='TIME_PERIOD', values='OBS_VALUE')
        newest = pivot.apply(pd.Series.last_valid_index, axis=1).drop_duplicates(keep='first')
        rows = read_events(out / (name+'.csv'))
        for event in rows.itertuples():
            edition = event.edition.replace('-', '')
            m = event.reference.to_period('M')
            assert newest.at[edition] == str(m)
            assert event.available_utc.date() > (m+1).end_time.date()
            assert event.available_utc.date() > pd.Period(event.edition).end_time.date()
            row = pivot.loc[edition]
            if measure == 'CP':
                x = 100 * (row[str(m)] / row.get(str(m-12), np.nan) - 1)
            else:
                n = 12 if measure == 'UNEMP' else 4
                window = row.reindex(pd.period_range(m-(n-1), m, freq='M').astype(str))
                if window.isna().any():
                    x = np.nan
                elif measure == 'LI_AA':
                    x = window.iloc[-1] - window.iloc[0]
                elif measure == 'PRVM':
                    x = 100*(window.iloc[-1]/window.iloc[0]-1)
                elif measure == 'UNEMP':
                    x = window.iloc[-1] - window.min()
                else:
                    raise AssertionError(name)
            assert np.isclose(x, event.value, atol=1e-9, rtol=0, equal_nan=True)
        results.append((name, len(rows)))
    print('OECD first editions and release lags checked', dict(results))


def check_fed(raw, out):
    path = raw / 'probes' / 'h15m'
    if path.exists():
        # Independently retrieved H.15 monthly package, dated at the probe snapshot.
        assert c01.sha(path) == path.with_suffix('.info').read_text().splitlines()[2]
        pkg = pd.read_csv(path, skiprows=5, index_col=0).apply(pd.to_numeric, errors='coerce')
        h = pd.DataFrame({name:pkg[series] for name,series in H15_IDS.items()})
        h['curve'] = h.nominal10 - h.bill
        h['credit'] = h.paper - h.bill
        for name in ['curve', 'credit', 'funds', 'nominal10', 'real10']:
            rows = read_events(out/(name+'.csv'))
            dates = rows.reference.dt.strftime('%Y-%m')
            np.testing.assert_allclose(rows.value, h.loc[dates, name], rtol=0, atol=1e-9, equal_nan=True)
            assert (rows.available_utc.dt.tz_localize(None) == rows.reference + pd.DateOffset(months=2)).all()
        print('H.15 SDMX and monthly CSV match')
    fed = read_events(out / 'fed.csv')
    assert (fed.rate.diff().iloc[1:] == fed.value.iloc[1:]).all()
    assert (fed.effective_date.notna() == fed.value.ne(0)).all()
    assert (fed.available_utc.dt.tz_convert('America/New_York').dt.date == fed.release.dt.date).all()
    print('Fed announcements checked', len(fed), fed.status.value_counts().to_dict())


def check_rebuild(raw, dst, cutoff):
    with TemporaryDirectory(dir=dst.parent) as temp, patch('requests.sessions.Session.request', side_effect=AssertionError('network')):
        build(raw, Path(temp), cutoff, False)
        outputs = [Path('macro')/(n+'.csv') for n in NAMES] + [Path('coverage_macro.csv'), Path('sources_macro.csv')]
        for rel in outputs:
            assert c01.sha(Path(temp)/rel) == c01.sha(dst/rel), rel
        # All timestamp boundaries, before the release and at the release.
        regimes = load_regime(Path(temp))
        for name in ('growth_us','growth_oecd','inflation','fed'):
            times = regimes.events[name].available_utc
            before = times-pd.Timedelta(seconds=1)
            test = pd.DataFrame({'cut_utc':pd.concat([times,before]).sort_values(ignore_index=True)})
            test['date'] = test.cut_utc.dt.tz_localize(None).dt.normalize()
            checked = regimes.regime(test)
            snapshots = checked[name+'_available_utc']
            pd.testing.assert_series_equal(snapshots.iloc[1::2].reset_index(drop=True), times, check_names=False)
            pd.testing.assert_series_equal(snapshots.iloc[0::2].reset_index(drop=True), times.shift(1), check_names=False)
        print('Network-free byte rebuild and release boundary tests passed')


def write_notes(raw, target, destination):
    from protocol import C01
    ref = f'https://github.com/mayank201181/Claudemacrotrades/blob/{C01}/research/c01/'
    coverage = pd.read_csv(target / 'coverage_macro.csv').set_index('asset')
    feeds = pd.read_csv(target / 'sources_macro.csv')
    links = {Path(a.path).name:a.url for a in feeds.itertuples()}
    files = {'growth_us':'cli_vintage.csv','growth_oecd':'cli_vintage.csv',
             **{k:k+'.csv' for k in tuple(OECD_INPUTS)+('cpi_long',)}}
    table = []
    for name, row in coverage.iterrows():
        url = {'inflation':ref+'macro_cpi_events.csv', 'fed':links['fomccalendars.htm']}.get(
            name, links[files.get(name, 'H15.zip')])
        table.append(f'| [{name}]({url}) | {row.detail} | {row.n} | {row.missing_values} | {row["first"]} | {row["last"]} |')
    t = '\n'.join(table)
    fed = read_events(target/'macro'/'fed.csv')
    count = int(fed.status.eq('official_day_16ET_proxy').sum())
    cpi = read_events(target/'macro'/'inflation.csv')
    gap = read_events(target/'macro'/'credit.csv')
    gap = ', '.join(gap.loc[gap.value.isna(),'reference'].dt.strftime('%Y-%m'))
    probe_files = sorted((raw/'probes').glob('*fred*.info'))
    errors = {int(p.read_text().splitlines()[1]) for p in probe_files}
    missing = ('HTTP '+str(next(iter(errors))) if len(errors)==1 else 'no direct, complete vintage panel')
    text = f"""# Macro information available at the forecast close

Inputs join backward on the UTC availability timestamp, including equality. Monthly reference dates are period starts. The table describes admissible release records, including warm-up and explicit missing events. It gives the first and last **availability dates**, which can differ from reference months. See [coverage](coverage.csv) for the broader universe.

| Tape | Definition | Events | Missing | First UTC | Last UTC |
|---|---|---:|---:|---|---|
{t}

## Provenance and limits

- [C01’s release rules]({ref}macro_notes.md) and [regime builder]({ref}features.py) are pinned. The US growth and inflation states, the Fed decision, the dollar and the volatility state use their own clocks. The discontinued OECD total is kept separate from the G7. No later composition is joined onto the earlier OECD total.
- For each [OECD revisions archive]({links['growth_global.csv']}) edition, take its latest reference month only when first seen. Calculate each change from the same edition. Wait until the start of the month after both the edition and the month following the reference. Repeated editions cannot revise a prior signal. A gap leaves no event or, if a required leg is missing, explicitly clears the signal. These are first available OECD snapshots. Domestic releases can be earlier. OECD estimates carry their publication status.
- The CLIs use all four monthly observations through the latest, subtracting the first level from the last. Industrial production uses a three-month percentage change. The CPI level calculation needs the latest and the exact year-ago index. The unemployment gap requires all twelve calendar months. No nearest-month substitution. No directly verified vintage ISM or S&P PMI tape was available.
- The C01 CPI indicator uses the [BLS release and correction record]({ref}macro_evidence.csv). Its last reference month is {cpi.reference.max():%Y-%m}. The underlying unadjusted CPI is normally final on release. C01 accounts for a documented correction and clears missing comparisons. Its public release ledger is the reproducible input. Subsequent weekly refreshes admit new months on the lagged OECD first-edition clock, applying the same change in year-on-year inflation to the four exact CPI indices in that edition. Rounding and release timing may differ from a domestic CPI announcement. The broader national CPI history is a descriptive latest-vintage archive only.
- The FOMC tape reconciles target changes and unchanged decisions to public statements. {count} of {len(fed)} statements give a day without an explicit release time. C01 assigns 16:00 New York on those days. This is a timing proxy. The effective date of a change can follow its announcement. Monthly effective fed funds and the FOMC target are separate inputs.
- The [Board’s H.15 archive]({links['H15.zip']}) contains observed monthly market rates. Allow one full intervening calendar month. The month-end release field is a conservative availability bound. Historical correction vintages were unavailable. The credit proxy measures short financial paper funding conditions. The term spread uses the 10-year investment-basis yield and the bill’s quoted discount rate. Missing paper observations ({gap}) remain blank. No spread estimation or forward fill across a missing release.
- FRED and ALFRED probes returned {missing}. The Board, OECD and the pinned C01 ledger supply the usable series. [Probe and reconstruction code](code/macro_source.py) saves URL, UTC retrieval time and SHA-256 receipts with the private archive. [Audit code](code/macro_check.py) checks original edition membership, exact calendar lags, announcement boundaries, the alternate H.15 monthly package where captured, and a network-disabled rebuild from archived bytes.
"""
    destination.write_text(text)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw', type=Path, required=True)
    p.add_argument('--target', type=Path, required=True)
    p.add_argument('--cutoff', type=pd.Timestamp, required=True)
    p.add_argument('--notes', type=Path)
    a = p.parse_args()
    check_oecd(a.raw, a.target/'macro')
    check_fed(a.raw, a.target/'macro')
    check_rebuild(a.raw, a.target, a.cutoff)
    if a.notes:
        write_notes(a.raw, a.target, a.notes)
