"""November Malaysian CPI bridge. Run offline from two CSVs, or --fetch to rebuild them."""
import argparse
import json

import numpy as np
import pandas as pd

from common import appendix, fmt, table
from public_us import CUT, ROOT
from t08_chart import PATH, chart
from t08_sources import DOSM, EXPECTATIONS, MONTHS, OUT, RELEASE, TARGET, build, link


def fit():
    panel = pd.read_csv(ROOT / 'code/t08_bridge.csv', parse_dates=['month'], index_col='month')
    assert panel.index.equals(MONTHS)
    assert panel.index[-1] == TARGET and panel.index[:-1].month.to_list().count(11) == 4
    assert panel.wsj_median.count() == 1 and panel.at[TARGET, 'wsj_median'] == 2
    assert panel.wsj_n.count() == 1 and panel.at[TARGET, 'wsj_n'] == 10
    assert panel.reported_expectation.dropna().index.strftime('%Y-%m').tolist() == list(EXPECTATIONS)
    # Monthly changes, never YoY levels, are the dependent variables.
    # Treat subsidised and posted fuel separately. The single policy transition
    # is only an adjustment for the launch, not a structural elasticity.
    variables = {'headline': ['market', 'eligible', 'fresh_dry', 'packed', 'usdmyr_3m'],
                 'core': ['packed', 'usdmyr_3m']}
    month = pd.get_dummies(panel.index.strftime('%b'), dtype=float)
    month.index = panel.index
    terms = {}
    for name, drivers in variables.items():
        x = panel[drivers].join(month)
        y = panel[f'{name}_mom']
        assert np.isfinite(x).all().all() and y.iloc[:-1].notna().all()
        assert pd.isna(y.iloc[-1]) and pd.isna(panel[f'{name}_yoy'].iloc[-1])
        beta, _, rank, _ = np.linalg.lstsq(x.iloc[:-1], y.iloc[:-1], rcond=None)
        assert rank == x.shape[1]
        panel[f'{name}_change'] = x @ beta
        carry = panel[f'{name}_carry']
        panel[f'{name}_fit'] = carry + (1 + carry / 100) * panel[f'{name}_change']
        terms[name] = x.iloc[-1] * beta
        assert np.isclose(terms[name].sum(), panel[f'{name}_change'].iloc[-1])
        published = carry + (1 + carry / 100) * y
        assert published.iloc[:-1].round(1).eq(panel[f'{name}_yoy'].iloc[:-1]).all()
    assert panel.eligible.ne(0).sum() == 2 and panel.eligible.iloc[-1] == 0
    return panel, terms


def release_context():
    events = pd.read_csv(ROOT / 'code/t08_releases.csv', index_col='release',
                         parse_dates=['release', 'trade_headline', 'pre_date', 'y2_date', 'end0', 'end1', 'end5'])
    h, t = events.iloc[:-1], events.iloc[-1]
    assert t.name == RELEASE == t.trade_headline and t.pre_date == CUT
    assert len(h) == 52 and events.index.is_monotonic_increasing and events.index.is_unique
    assert h.end0.eq(h.index).all() and h.end5.le(CUT).all() and h.end5.gt(h.end1).all()
    assert events.pre_date.lt(events.index).all() and not events.y2_date.gt(events.pre_date).any()
    assert (h.y2_5_bp.count(), h.y2_21_bp.count()) == (36, 35)
    assert (h.pre_date - h.y2_date).dt.days.dropna().value_counts().to_dict() == {0: 35, 3: 1}
    assert t.y2_date == pd.Timestamp('2026-12-15')
    labels = {'fx0': 'USD/MYR 0 %', 'fx1': 'USD/MYR +1 %', 'fx5': 'USD/MYR +5 %'}
    assert t[list(labels)].isna().all() and h[list(labels)].notna().all().all()
    events.attrs.update(rate='MGS 2y', unit='%')
    note = appendix(events, h, RELEASE, labels,
                    title='USD/MYR ahead of Malaysian CPI releases, 29 Aug 2022 to 19 Nov 2026')
    note = note.replace('from day 0 close', 'from the previous 17:00 Kuala Lumpur mid to release day, '
                        'one and five subsequent BNM sessions')
    assert 'previous 17:00 Kuala Lumpur' in note
    dated = h.dropna(subset=['trade_headline'])
    shared = dated.trade_headline.eq(dated.index)
    same, separate = dated.loc[shared], dated.loc[~shared]
    assert (len(same), len(separate)) == (5, 18)
    return same, separate, note


def rms(s):
    return np.sqrt((s ** 2).mean())


def report():
    OUT.mkdir(parents=True, exist_ok=True)
    panel, terms = fit()
    h, t = panel.iloc[:-1], panel.iloc[-1]
    same, separate, note = release_context()
    chart(panel, terms['headline'])
    poll = f'[{t.wsj_median:.1f}% · WSJ, n={int(t.wsj_n)}]({link("poll.json")})'
    rows = []
    for name in ['headline', 'core']:
        error = h[f'{name}_fit'] - h[f'{name}_yoy']
        rows.append([name.title(), f'{h[f"{name}_yoy"].iloc[-1]:.1f}%', f'{fmt(t[f"{name}_change"])}%',
                     f'**{t[f"{name}_fit"]:.1f}%**', poll if name == 'headline' else 'Unavailable',
                     f'{error.abs().mean():.2f} / {rms(error):.2f}'])
    main = table(['CPI', 'Oct YoY', 'Nov MoM est.', 'Nov YoY est.', 'Public poll median',
                  f'Fit MAE / RMSE, pp (n={len(h)})'], rows)
    q = h.dropna(subset=['reported_expectation'])
    proxy = q.reported_expectation
    gap = q.headline_fit - proxy
    rows = []
    for stamp, r in q.iterrows():
        key = stamp.strftime('%Y-%m')
        source, date, timing, _ = EXPECTATIONS[key]
        rows.append([key, f'[{source} · {date}]({link(key)})', timing, f'{r.reported_expectation:.1f}',
                     f'{r.headline_fit:.2f}', fmt(gap.at[stamp]), f'{r.headline_yoy:.1f}'])
    comparison = table(['Month', 'Report', 'Basis', 'Expected %', 'Fitted %', 'Gap pp', 'DOSM %'], rows)
    no_pass = t.headline_fit - (1 + t.headline_carry / 100) * terms['headline'].market
    original = f'https://github.com/data-gov-my/datagovmy-meta/tree/{DOSM}/pub-dosm/publications'
    title = 'Malaysia CPI'
    parts = [
        f'## 8. {title}',
        f'**A {abs(t.wsj_median - t.headline_fit):.1f}pp miss on fuel alone would leave me flat USD/MYR.** '
        f'[Fri 18 Dec, 12:00 SGT]({link("calendar.csv")}) '
        'also brings November trade. From the prior to the release-day 17:00 Kuala Lumpur mid, '
        f'median absolute USD/MYR moves were **{same.fx0.abs().median():.2f}%** on shared dates '
        f'(n={len(same)}) versus **{separate.fx0.abs().median():.2f}%** on separate dates '
        f'(n={len(separate)}), Dec 2024 to Oct 2026 reference months. '
        'I’d consider buying USD/MYR only with soft core and weak exports. The sample cannot isolate either release.',
        main,
        f'October → November market RON95 fell {abs(t.ron95):.1f}% on daily averages. '
        f'BUDI95 held at RM1.99/litre. Removing the estimated {abs(terms["headline"].market):.2f}pp '
        f'market-fuel drag lifts headline to {no_pass:.1f}% YoY. '
        'A 17 Dec public recap quotes the WSJ median. Historical WSJ tracking error is unavailable. '
        f'Fitted minus reported expectation had a {gap.std():.2f}pp sample SD across {len(q)} other comparisons.',
        f'![Malaysia CPI, fitted changes and contribution of fuel and groceries]({PATH})',
        '<details>\n<summary>Bridge, sources and historical expectations</summary>',
        f'**Fit.** Regress [DOSM]({link("cpi.csv")}) monthly index changes in percent on calendar-month '
        f'indicators and the inputs below, Feb 2022 through Oct 2026 (n={len(h)}, four Novembers). '
        'Apply the fitted November change to the October index and divide by November 2025 for YoY. '
        f'Flat prices imply {t.headline_carry:.2f}% headline and {t.core_carry:.2f}% core. '
        'Errors compare the full-sample fit to published YoY rounded to one decimal. They understate forecast uncertainty.',
        f'- [MoF fuel]({link("fuel.csv")}) uses effective daily prices, weighting RON95, RON97 '
        f'({fmt(t.ron97, 1)}%) and diesel ({fmt(t.diesel, 1)}%) monthly changes equally. '
        'The separate eligible-price input switches from universal RON95 to BUDI95 on 30 Sep 2025. '
        f'The [quota]({link("policy.md")}) fell to 200 litres/month on 1 Apr 2026 and '
        f'[returned to 300]({link("quota.md")}) on 1 Sep. One transition and unknown take-up limit the fit. '
        'No separate quota shock enters November.\n'
        f'- [KPDN PriceCatcher]({link("grocery.csv")}) fresh and dry groceries '
        f'{fmt(t.fresh_dry)}% (n={int(t.fresh_dry_n)}), packaged {fmt(t.packed)}% (n={int(t.packed_n)}). '
        'October → November mean log changes across matched items. Each monthly price averages national weekly '
        'medians for Monday–Sunday windows entirely inside the month with ≥100 shops. '
        f'[Item groups]({link("items.csv")}) use equal item weights. [October coverage]({link("coverage.csv")}) begins 10 Oct.\n'
        f'- [BNM USD/MYR]({link("fx.csv")}) monthly mean [17:00 KL mid]({link("clock.txt")}) {fmt(t.usdmyr_3m)}% '
        f'August → November ({fmt(t.usdmyr_1m)}% October → November). Core uses packaged food and the '
        'three-month FX move only, alongside seasonality.',
        '**Reported expectations, headline YoY only.** No earlier verified WSJ medians (n=0). '
        'One recap specifies a median without naming its pollster. Another cites Reuters without naming the statistic. '
        f'These dated numerical reports (n={len(q)}) give a separate comparison. Fitted minus reported expectation has '
        f'sample SD {gap.std():.2f}pp and RMSE {rms(gap):.2f}pp. Against DOSM on those months, fitted RMSE '
        f'is {rms(q.headline_fit - q.headline_yoy):.2f}pp and reported expectations RMSE '
        f'{rms(proxy - q.headline_yoy):.2f}pp. The selection, timing and in-sample fit preclude ranking accuracy.',
        comparison,
        f'[Monthly inputs](code/t08_bridge.csv) · [Release dates and reactions](code/t08_releases.csv) · '
        f'[DOSM release archive]({original}). Same day means matching dates for headline trade and CPI. '
        'Historical clock times are unverified. The '
        f'[BNM MGS curve]({link("mgs.json")}) starts 14 Dec 2023. Its 2y is two days stale at the 17 Dec FX close. '
        'Of 36 past marks, 35 align and one is three days stale. No matching CFTC leveraged-funds MYR series. '
        'Malaysian open data © DOSM, MoF, KPDN and BNM, '
        '[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), calculations here.',
        '</details>',
        note,
    ]
    digest = dict(topic=title,
                  headline=f'November CPI bridge {t.headline_fit:.1f}% YoY versus reported WSJ {t.wsj_median:.1f}% '
                           f'(n={int(t.wsj_n)}), core {t.core_fit:.1f}%. Trade also due 18 Dec at 12:00 SGT.',
                  n=len(h), caveat='Feb 2022–Oct 2026 fit, four Novembers. Secondary poll citation, no WSJ history.',
                  assets=['USD/MYR', 'Malaysia CPI'], as_of=CUT.date().isoformat())
    (OUT / 'digest.json').write_text(json.dumps(digest, ensure_ascii=False, indent=2) + '\n')
    (OUT / 'section.md').write_text('\n\n'.join(parts) + '\n')
    (OUT / 'wanted.md').write_text(
        'Malaysia · Original WSJ poll, core median, historical pre-release medians, pump-grade consumption shares '
        'and the 16–17 Dec MGS 2y curve. Reuters and direct Malaysian hosts are outside the allowlist. '
        'Yahoo calendar returned 429, Stooq 404 and FRED 503 on supplementary series.\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='Rebuild the derived CSVs using pinned public data.')
    if parser.parse_args().fetch:
        build()
    report()
