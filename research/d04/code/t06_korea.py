"""Replay D04 Korea from dated, derived events. Use --fetch for a source rebuild.

All dates are local session labels. The two FX cuts are screened separately.
Only the prior FX mark, never KOSPI's prior date, sets the +1% KRW hurdle.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from common import appendix, fmt, table
from public_us import CUT
from t06_chart import draw
from t06_sources import DIR, FEATURES, NEW, OLD, RATES, URL, derive, episodes, feature

EVENTS = Path(__file__).with_name('t06_events.csv')
LABELS = {'fx5': 'USD/KRW +5 %', 'fx20': 'USD/KRW +20 %',
          'ko5': 'KOSPI +5 %', 'ko20': 'KOSPI +20 %'}


def github(pin, path, kind='blob'):
    repo, ref = pin.rsplit('/', 1)
    return f'https://github.com/{repo}/{kind}/{ref}/{path}'


def load(rebuild):
    if rebuild:
        data = derive().to_csv(index=False, date_format='%Y-%m-%d',
                               float_format='%.9f', lineterminator='\n')
        if EVENTS.exists() and EVENTS.read_text() != data:
            raise ValueError('Rebuilt events differ from the D04 vintage')
        if not EVENTS.exists():
            EVENTS.write_text(data)
    frame = pd.read_csv(EVENTS)
    for col in frame.columns:
        if col in ('date', 'start', 'next_krx') or col.endswith(('_date', '_start')):
            frame[col] = pd.to_datetime(frame[col], format='%Y-%m-%d')
    return frame


def check(p):
    # A zero resets the streak. Appending tomorrow's trade can settle today's
    # terminal status, but cannot alter the number of consecutive sales today.
    series = pd.Series([-1.] * 8 + [0.] + [-1.] * 10, index=pd.bdate_range('2000-01-03', periods=19))
    now, then = episodes(series), episodes(series.iloc[:8])
    assert now.streak.iloc[[7, 8, -1]].tolist() == [8, 0, 10]
    assert then.status.iloc[-1] == 'unconfirmed' and now.status.iloc[7] == 'ended'
    assert then.streak.equals(now.streak.iloc[:8]) and now.status.iloc[-1] == 'unconfirmed'
    assert not p.duplicated(['date', 'clock']).any()
    assert p.krw_pct.ge(1).all() and p.streak.ge(8).all() and p.start.lt(p.date).all()
    assert p.clock.value_counts().to_dict() == {'H10': 19, '17h': 3, '12h': 1}
    live = p.date.eq(CUT)
    assert live.sum() == 2 and p.status.eq('unconfirmed').equals(live)
    assert p.loc[live, 'streak'].eq(10).all() and p.next_krx.isna().equals(live)
    assert p.loc[live, list(LABELS)].isna().all().all()
    completed = p.loc[~live]
    assert completed.date.lt(CUT).all() and completed[list(LABELS)].notna().all().all()
    for a in ('fx', 'ko'):
        assert p[a + '_pre_date'].lt(p.date).all()
        assert p[a + '_21d_start'].lt(p[a + '_5d_start']).all()
        assert p[a + '_5d_start'].lt(p[a + '_pre_date']).all()
        assert (p[a + '_y2_date'].isna() | p[a + '_y2_date'].le(p[a + '_pre_date'])).all()
        assert completed.date.lt(completed[a + '1_date']).all()
        assert completed[a + '1_date'].lt(completed[a + '5_date']).all()
        assert completed[a + '5_date'].lt(completed[a + '20_date']).all()
        assert completed[a + '20_date'].le(CUT).all()
        for horizon in [5, 20]:
            ratio = (100 + completed[f'{a}{horizon}']) / (100 + completed[a + '1'])
            assert np.allclose((ratio - 1) * 100, completed[f'{a}1to{horizon}'], atol=3e-9, rtol=0)
    last = completed[completed.status.eq('ended')]
    assert last.next_krx.eq(last.fx1_date).all() and last.next_krx.eq(last.ko1_date).all()
    assert last.clock.value_counts().to_dict() == {'H10': 6, '17h': 1}
    hit = last.loc[last.clock.eq('H10')]
    assert hit.fx5.lt(0).sum() == 5 and hit.fx1to5.lt(0).sum() == 2
    assert p.loc[p.clock.eq('H10'), 'fx_rv_ratio'].gt(1).all()


def state_table(history, marker, asset, title):
    # A separate target row keeps Yahoo noon out of every Fed series,
    # historical distribution, event return and volatility estimate.
    joined = pd.concat([history, marker])
    state_cols = {feature(asset, name): name for name in FEATURES}
    x = joined[list(state_cols)].rename(columns=state_cols)
    x.attrs.update(unit='%', rate='KTB 2y')
    ends = history[['fx20_date', 'ko20_date']].max(axis=1)
    text = appendix(x, history, CUT, LABELS, n=7, ends=ends, title=title)
    return text.replace('from day 0 close', 'from day 0 at the Fed noon fix or KOSPI close')


def direct_table(ny):
    def pair(r, a, names, digits=2):
        return ' / '.join(fmt(r[f'{a}_{k}'], digits) for k in names)

    def trend(r, a):
        return ' / '.join('—' if pd.isna(v) else '↑' if v else '↓'
                          for v in (r[a + '_above_50'], r[a + '_above_200']))
    rows = []
    for date, r in ny.iterrows():
        for a, name in [('fx', 'USD/KRW'), ('ko', 'KOSPI')]:
            rows.append([f'{date:%Y-%m-%d}', name, r.status, '1' if date < CUT else 'live',
                         pair(r, a, ['5d_pct', '21d_pct']), pair(r, a, ['z_5d', 'z_21d']),
                         trend(r, a), pair(r, a, ['y2_5_bp', 'y2_21_bp'], 1),
                         fmt(r[a + '_rv_ratio'], signed=False),
                         f'{fmt(r[a+"5"])} / {fmt(r[a+"20"])}'])
    return table(['Day 0', 'Asset', 'Run', 'n', '1w / 1m %', 'z 1w / 1m', '50 / 200',
                  'KTB 2y 1w / 1m bp', 'RV ×', 'Own +5 / +20 %'], rows)


def report(frame):
    ny = frame[frame.clock == '17h'].set_index('date').sort_index()
    noon = frame[frame.clock == 'H10'].set_index('date').sort_index()
    ref = frame[frame.clock == '12h'].set_index('date')
    past = ny.loc[ny.index < CUT]
    strict = past[past.status == 'ended']
    end, more = noon[noon.status == 'ended'], noon[noon.status == 'continued']
    first = noon.drop_duplicates('start')
    last = ny.loc[CUT]
    assert len(first) == 13 and len(more) == 13 and more.fx5.lt(0).sum() == 6
    draw(end, strict)
    rows = []
    for name, sample in [('17:00 · 9 Apr 2025 · ended', strict),
                         ('17:00 · 8 Jun 2026 · continued', past[past.status == 'continued']),
                         ('Fed noon · ended', end), ('Fed noon · continued', more),
                         ('Fed noon · all qualifying days', noon),
                         ('Fed noon · first per run', first)]:
        cells = [fmt(sample[key].median()) for key in LABELS]
        rows.append([name, len(sample), f'{sample.fx5.lt(0).sum()}/{len(sample)}', *cells])
    summary = table(['NY cut and next KRX print', 'n', 'USD/KRW down at +5', *LABELS.values()], rows)
    h = (f'From the final sell day’s Fed noon NY fix to +5, USD/KRW fell in '
         f'{end.fx5.lt(0).sum()}/{len(end)} cases (median {fmt(end.fx5.median())}%). '
         f'From the first fix after confirmation (+1) to that same +5, it fell in '
         f'{end.fx1to5.lt(0).sum()}/{len(end)} (median {fmt(end.fx1to5.median())}%).')
    digest = dict(topic='Won strength while foreigners sell KOSPI',
                  headline=('When KRW rose ≥1% on the last of ≥8 foreign KOSPI sell days, '
                            f'USD/KRW fell 5/6 from the Fed noon NY fix to +5 '
                            f'(median {fmt(end.fx5.median())}%) vs 2/6 from the confirming +1 '
                            f'fix to +5 ({fmt(end.fx1to5.median())}%).'), n=len(end),
                  caveat='The last sale is only identifiable the following session. '
                         'One prior match at 17:00 NY. The 17 Dec run remains open.',
                  assets=['USDKRW', 'KOSPI'], as_of=str(CUT.date()))
    flows_link = github(NEW, 'data/ledger/daum_investor_kospi.json')
    index_link = github(NEW, 'data/ledger/daum_index.json')
    workbook = github(OLD, 'data', 'tree')
    rates_link = github(RATES, 'data/rates.csv')
    section = f"""## 6. Won strength while foreigners sell KOSPI

**No clean case to chase the won.** {h} When foreigners sold again, USD/KRW fell in {more.fx5.lt(0).sum()}/{len(more)} from day 0 to +5.

**17 Dec 2026** · [Foreigners sold KOSPI]({flows_link}) for a tenth session, 4–17 Dec. [KRW]({URL['fx.json']}) rose {fmt(last.krw_pct, signed=False)}% from 16 to 17 Dec at 17:00 NY. The next Seoul print decides whether the run ended. USD/KRW had risen {fmt(last.fx_5d_pct, signed=False)}% over five sessions from 9 to 16 Dec at the NY close. On 16 Dec, 20-day FX vol was {fmt(last.fx_rv_ratio, signed=False)}× its one-year median, below all {len(noon)} noon cases.

Day 0 requires ≥8 straight foreign net sales and ≥1% KRW appreciation from the previous FX mark. Medians run from that day’s FX mark or KOSPI close through the next 5 or 20 observed sessions of each. **Ended** requires net buying or zero next session.

{summary}

The 19 noon dates span 13 distinct runs and overlap the 17:00 sample. [Event dates, windows and prior conditions](code/t06_events.csv)

![USD/KRW returns from the last foreign sell day and from the confirming session to the same fifth and twentieth fixings](charts/t06_korea.png)

<details>
<summary>17:00 NY cases, coverage and source checks</summary>

Only 9 Apr 2025 was a final sale at this cut. USD/KRW still fell {fmt(abs(strict.fx1to5.iloc[0]), signed=False)}% from the confirming +1 close to +5. Arrows show the prior close above or at/below each mean. The early FX record lacks a full year of realised volatility.

{direct_table(ny)}

- [KOSPI workbook]({workbook}) through 29 Oct 2025 and [Daum’s KRX/Koscom mirror]({flows_link}) thereafter. All 260 overlapping dates agree on the [index]({index_link}) and foreign net value. Use the foreign category alone, excluding “other foreign”. Net selling totals KRW 11.87tn over 4–17 Dec 2026. The index closes before the FX signal, so KOSPI day 0 is a retrospective mark.
- From 4 May 2000 to 17 Dec 2026 the 6,563 observed KOSPI sessions contain 82 finished runs of ≥8 sales. [Yahoo USD/KRW]({URL['fx.json']}) has 504 weekday bars ending 17:00 NY from 25 Dec 2024 through 17 Dec 2026. Seven of eight run ends have that mark. The missing 2 Apr 2026 is excluded. Only 9 Apr 2025 clears the hurdle, with KRW up {fmt(strict.krw_pct.iloc[0], signed=False)}% at 17:00 vs 0.35% at Fed noon.
- [Fed H.10]({URL['h10.html']}) ends 11 Dec, six calendar days before the cut. It covers 78 of 82 run ends and 377 of 391 selling days at streak ≥8. The 17 Dec noon marker uses Yahoo’s hour ending at noon NY (KRW {fmt(ref.krw_pct.iloc[0])}% vs 16 Dec). Its median absolute difference from H.10 was 0.81bp over 485 shared dates. Historical noon cases use only the Fed series.
- All six noon matches have a +1 fix on the next KRX date. H.10 publishes later. On the other 72 run ends with a won gain below 1% or a loss, USD/KRW fell 46/72 from the day 0 noon fix to +5 (median −0.28%) and 44/72 to +20 (−0.36%).
- Fed’s 23 Dec 2015 won gain of 2.51% disagrees with the earlier [ECB KRW]({URL['KRW.csv']}) / [USD]({URL['USD.csv']}) cross (−0.22%). Dropping that date leaves {more.drop(pd.Timestamp('2015-12-23')).fx5.lt(0).sum()}/{len(more)-1} declines from day 0 to +5 among ongoing runs. The six final days are unchanged.
- [Bank of Korea ECOS 817Y002, 010195000]({rates_link}) starts 10 Mar 2021. KTB 2y changes exist for two of the six noon endings. The sparse rate history can push those two cases down the proximity ranking. The [CFTC TFF futures archives](https://www.cftc.gov/files/dea/history/fut_fin_txt_2026.zip) contain no separate KRW or KOSPI series.

</details>"""
    additions = [state_table(end, ref, 'fx', 'Final sell days · USD/KRW at Fed noon NY'),
                 state_table(end, ref, 'ko', 'Final sell days · KOSPI close with Fed noon FX'),
                 state_table(noon, ref, 'fx', 'All qualifying days before flow confirmation · USD/KRW at Fed noon NY')]
    wanted = ('- **Korea** · Longer 17:00 NY USD/KRW history and the missing 2 Apr 2026 cut. '
              'Yahoo rejected history beyond 730 days. Dukascopy hourly files and the OANDA GitHub path '
              'returned 404, Dukascopy’s instrument list 403, FRED DEXKOUS 503. Stooq KOSPI served a browser challenge. '
              'Direct KRX, Daum, Naver and Bank of Korea sites fall outside the allowlist.')
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / 'section.md').write_text('\n\n'.join([section, *additions]) + '\n')
    (DIR / 'digest.json').write_text(json.dumps(digest, ensure_ascii=False, indent=2) + '\n')
    (DIR / 'wanted.md').write_text(wanted + '\n')
    print(h)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--fetch', action='store_true', help='Rebuild and compare to the dated ledger')
    panel = load(parser.parse_args().fetch)
    check(panel)
    report(panel)
