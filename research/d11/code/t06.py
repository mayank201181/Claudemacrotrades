"""French January supply. D09.08's two official constant-maturity proxies, updated.
Rebuild from research/d11 after markets.py with 'source code/env.sh && python -B code/t06.py'.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import re
from urllib.parse import urlsplit

import exchange_calendars as xc
import numpy as np
import pandas as pd
import requests

from common import BRICK, GREY, chart, finish, fmt, price, record, report_states, states, table
from sources import CODE, END, WORK, verify

SPREAD = 'OAT−Bund 10y'
ASSETS = [SPREAD, 'EURUSD', 'EURCHF']
KEYS = ['Jan15', 'Jan31']
CLOCK = ('Last December close → last close on or before 15 / 31 January, cumulative, '
         '2005–26. Each asset follows its own calendar. The 31 December mark is the '
         'last December close, so the first leg is empty. All Januaries are the split base.')
GOV = 't06_budget_gouv_33772_PAP117_PLF2027.txt'
ARTICLE = 't06_lire-la-dette-souveraine-europeenne.mdx'


def get_receipt(row):
    """Only fetch commit-pinned public GitHub files. Read source code as text only."""
    url = urlsplit(row.url)
    assert url.scheme == 'https' and url.hostname == 'raw.githubusercontent.com'
    assert re.fullmatch('[0-9a-f]{40}', url.path.split('/')[3])
    assert row.file == 't06_' + url.path.split('/')[-1]
    path = WORK / row.file
    if not path.exists():
        r = requests.get(row.url, timeout=60, allow_redirects=False)
        if r.status_code in {502, 503, 504}:
            r = requests.get(row.url, timeout=60, allow_redirects=False)
        r.raise_for_status()
        assert sha256(r.content).hexdigest() == row.sha256
        path.write_bytes(r.content)
    assert sha256(path.read_bytes()).hexdigest() == row.sha256


def programmes(receipts):
    """Compare the nominal annual plans available by each year-end, never ex-post volumes."""
    rows = [dict(year=y, source='No pre-January programme located', amount_eur_bn=np.nan)
            for y in (2004, 2005)]
    law = pd.read_csv(WORK / 't06_sources.csv').set_index('id')
    for f in receipts.file[receipts.file.str.startswith('t06_ta')]:
        figures = pd.read_csv(WORK / f, low_memory=False)
        line, = figures[figures.concept_id == 'LOLF.EMISSIONS_DETTE_MLT_LFI'].itertuples()
        assert line.unite_id == 'MD_EUR' and 'rachats' in line.emplacement
        assert 'loi de finances pour ' + str(line.periode) in law.at[line.source_id, 'titre']
        chamber = 'Assemblée nationale' if line.source_id.startswith('an.') else 'Sénat'
        rows.append(dict(year=line.periode, source=f'{chamber} {line.source_id.split(".")[1]}',
                         amount_eur_bn=float(line.valeur), public_date=line.version,
                         locator=line.emplacement, receipt=f, original_url=law.at[line.source_id, 'url']))

    manifest = pd.read_csv(WORK / 't06_MANIFESTE_A07.csv').set_index('fichier')
    refs = receipts.set_index('file').url
    assert sha256((WORK / GOV).read_bytes()).hexdigest() == manifest.at[GOV[4:], 'sha256']
    assert 'tous les premiers' in (WORK / GOV).read_text()
    # AFT's bulletins name the release date, except the retrospective February 2026 check.
    # For 2026 the dated press-release citation and the bulletin must agree.
    for year in range(2021, 2028):
        y = year - 1
        issue = f'{y}_12' if year <= 2025 else ('2026_02' if year == 2026 else '2026_10')
        f = f't06_AFT_BM_{issue}.txt'
        assert sha256((WORK / f).read_bytes()).hexdigest() == manifest.at[f[4:], 'sha256']
        content = (WORK / f).read_text().replace('\xad\n', '')
        page = ' '.join(content.split('=== PAGE 2 ===')[0].split())
        original = manifest.at[f[4:-3] + 'pdf', 'origine']
        locator = 'AFT Bulletin mensuel ' + issue.replace('_', '-') + ', p. 1'
        if year <= 2025:
            day = int(re.search(r'(\d+) décembre ' + str(y), page)[1])
            date = f'{y}-12-{day:02d}'
            amount = int(re.search(r'(\d{3}) milliards d’euros', page)[1])
            assert 'nettes des rachats' in page and 'programme indicatif de financement' in page
        elif year == 2026:
            source = (WORK / ARTICLE).read_text()
            dated = re.search(r'\((https://www.aft.gouv.fr/[^)]+/(\d{8})-indicative-state-financing-programme-2026)\) : (\d+) milliards', source)
            original, day, qty = dated.groups()
            date = str(pd.to_datetime(day, format='%d%m%Y').date())
            amount = int(qty)
            assert f'{amount} milliards d’euros net de rachats' in page
            locator = 'Dated AFT release cited in ' + ARTICLE + '. Amount verified in ' + locator
        else:
            assert 'Le 29 septembre' in page and '2026, le montant reste inchangé à 310' in page
            amount = int(re.search(r'rachats s’élève à (\d{3}) milliards', page)[1])
            date = '2026-09-29'
            locator += '. September target only, outside the outcome sample'
        rows.append(dict(year=year, amount_eur_bn=amount, public_date=date, source='AFT ' + date,
                         locator=locator, receipt=f, original_url=original))
    p = pd.DataFrame(rows).set_index('year').sort_index()
    assert p.index.to_list() == list(range(2004, 2028))
    p['previous_plan_eur_bn'] = p.amount_eur_bn.shift()
    p['change_eur_bn'] = p.amount_eur_bn.diff()
    p['plan'] = np.sign(p.change_eur_bn).map({1: 'Higher', -1: 'Lower', 0: 'Flat'}).fillna('Unknown')
    p['archive'] = p.receipt.map(refs)
    p.loc[2026, 'citation'] = refs[ARTICLE]
    p.to_csv(CODE / 't06_programmes.csv')
    return p


def markets():
    spec = (WORK / 't06_update_data.py').read_text()
    assert 'FM.D.FR.EUR.FR2.BB.FRMOYTEC10.HSTA' in spec
    assert 'D.I.ZAR.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A' in spec
    snapshot = json.loads((WORK / 't06_meta.json').read_text())
    assert snapshot['mis_a_jour'].startswith('2026-12-25') and not snapshot['echecs']
    raw = pd.read_csv(WORK / 't06_spread_oat_bund.csv', parse_dates=['date'], index_col='date')
    assert raw.index.is_unique and raw.index.is_monotonic_increasing and raw.notna().all().all()
    bp = (100 * (raw.taux_france_10ans_pct - raw.taux_allemagne_10ans_pct)).round(1)
    np.testing.assert_allclose(bp, raw.spread_pb)
    assert bp.loc['2022-06-27':'2022-06-29'].tolist() == [52., 24., 55.]
    # Xetra is only a gap check for the German joint-observation calendar.
    grid = xc.get_calendar('XETR', start=bp.index.min(), end=END).sessions
    assert grid[-1] == bp.index[-1] == pd.Timestamp('2026-12-23')
    assert not len(bp.index.difference(grid))
    gaps = grid.difference(bp.index)
    assert len(gaps) == 5
    data = {SPREAD: bp, **{a: price(a) for a in ASSETS[1:]}}
    tail = pd.concat([raw, pd.DataFrame({a: price(a) for a in ASSETS[1:] + ['US2Y', 'DXY']})],
                     axis=1).reindex(pd.date_range('2026-12-22', END))
    assert tail.iloc[:2].notna().all().all() and tail.iloc[2, :3].isna().all()
    assert tail.iloc[2, 3:].notna().all()
    tail.to_csv(CODE / 't06_closes.csv', index_label='date', float_format='%.12g')
    return data, grid, gaps


def build_windows(data, grid):
    """No session is crossed by dropping a missing mark. Outcomes have fixed calendar cutoffs."""
    months = pd.period_range('2005-01', '2026-11', freq='M')
    out = pd.DataFrame(index=months)
    out['event'] = months.to_timestamp()
    cutoffs = {'entry': (months - 1).to_timestamp('M'),
               'mid': months.to_timestamp() + pd.Timedelta(days=14), 'end': months.to_timestamp('M')}
    for a, x in data.items():
        seq = grid if a == SPREAD else pd.bdate_range('2004-12-01', END)
        for k, cut in cutoffs.items():
            endpoint = seq[seq.get_indexer(cut, method='pad')]
            assert endpoint.isin(x.index).all(), (a, k, endpoint.difference(x.index))
            out[a + '_' + k] = endpoint
            out[a + '_' + k + '_level'] = x.loc[endpoint].to_numpy()
        start = out[a + '_entry_level']
        for h, k in zip(KEYS, ['mid', 'end']):
            finish_px = out[a + '_' + k + '_level']
            out[a + '_' + h] = ((finish_px - start) if a == SPREAD else
                                100 * (finish_px / start - 1)).round(9)
    assert len(out) == 263 and not out.isna().any().any()
    out.rename(columns={a+'_'+h: a+'_'+k for a in ASSETS for h, k in zip(KEYS, ['to15','toEOM'])}).to_csv(
        CODE / 't06_windows.csv', index_label='outcome_month', float_format='%.12g')
    return out


def january(all_months, plans):
    jan = all_months.loc[all_months.index.month == 1].copy()
    jan.index = jan.index.year
    jan = jan.join(plans[['plan', 'public_date', 'source', 'amount_eur_bn']])
    jan['SepClose'] = all_months[SPREAD + '_end'].shift(4).reindex(
        all_months.index[all_months.index.month == 1]).to_numpy()
    jan['SepLevel'] = all_months[SPREAD + '_end_level'].shift(4).reindex(
        all_months.index[all_months.index.month == 1]).to_numpy()
    jan['q4_bp'] = (jan[SPREAD + '_entry_level'] - jan.SepLevel).round(1)
    jan['q4'] = np.sign(jan.q4_bp).map({1: 'Wider', -1: 'Tighter', 0: 'Flat'}).fillna('Unknown')
    assert len(jan) == 22 and jan.SepClose.dropna().dt.month.eq(9).all()
    assert jan.q4.eq('Unknown').sum() == 1 and jan.plan.eq('Unknown').sum() == 2
    assert jan.loc[2006:, 'SepClose'].dt.year.eq(jan.index[1:] - 1).all()
    assert (pd.to_datetime(jan.public_date.dropna()) <= jan.loc[jan.public_date.notna(), SPREAD + '_entry']).all()
    jan.to_csv(CODE / 't06_january.csv', index_label='year', date_format='%Y-%m-%d', float_format='%.12g')
    return jan


def condition(data, grid, gaps, jan):
    for asset, x in data.items():
        is_bp = asset == SPREAD
        z = states(asset, px=x, kind='spread' if is_bp else 'price', local=is_bp)
        if is_bp:
            # The official proxy has no pair on five Xetra dates. Suppress all affected features.
            for width, cols in [(6,['w','w_start']), (22,['m','m_start']), (50,['ma50','mean50']),
                                (200,['ma200','mean200']), (258,['zw']), (274,['zm']), (273,['rv'])]:
                dirty = pd.Series(grid.isin(gaps), index=grid).rolling(width, min_periods=1).max()
                z.loc[dirty.reindex(x.index).eq(1),cols] = np.nan
        pre = jan[asset + '_entry']
        d = z.loc[pre].set_axis(jan.index)
        d['event'] = jan.event
        d['context'] = jan.plan + ' plan, ' + jan.q4.str.lower() + ' Q4'
        for key in ('mid', 'end'):
            d[key] = jan[asset + '_' + key]
        for key in KEYS:
            d[key] = jan[asset + '_' + key]
        window = CLOCK + (' Proxy spread in bp. Reference is 23 December 2026.' if is_bp else
                          ' Simple % return. Reference is 24 December 2026.')
        near = record('06', asset, d, z.iloc[-1], KEYS, window, base=d)
        assert len(near) == 5
        if is_bp:
            jan['week'] = d.w
    report_states('06', 'French January supply')


def pair(row, asset):
    return ' / '.join(fmt(row[asset + '_' + k]) for k in KEYS)


def summary(label, sample):
    up = [str(int((sample[SPREAD + '_' + k] > 0).sum())) for k in KEYS]
    med = sample.median(numeric_only=True)
    return [label, len(sample), ' / '.join(up), *(pair(med, a) for a in ASSETS)]


def comparison(jan, base, detailed=False):
    header = ['Annual plan · Q4 spread', 'n', 'Wider, count', '10y bp', 'EURUSD %', 'EURCHF %']
    rows = [summary('**All months**', base), summary('**All Januaries**', jan)]
    for p in ['Higher', 'Lower', 'Flat', 'Unknown']:
        part = jan[jan.plan == p]
        rows.append(summary(p, part))
        if detailed or p == 'Higher':
            for s in ['Wider', 'Tighter', 'Unknown']:
                group = part[part.q4 == s]
                if len(group):
                    rows.append(summary(p + ' · ' + s.lower(), group))
    if detailed:
        for s in ['Wider', 'Tighter', 'Unknown']:
            rows.append(summary('Any plan · ' + s.lower(), jan[jan.q4 == s]))
    return table(header, rows)


def yearly(jan, base, receipts, gaps):
    links = receipts.set_index('file').url
    source = pd.read_csv(CODE / 't06_programmes.csv', index_col='year')
    rows = []
    for y, r in jan.iterrows():
        archive = source.loc[y, 'archive']
        src = ('Unknown' if pd.isna(archive) else f'[{r.source}]({archive})')
        amount = fmt(r.amount_eur_bn, 1, False)
        rows.append([y, src, amount, r.plan, fmt(r.q4_bp,1), *(pair(r, a) for a in ASSETS)])
    grid = table(['Jan', 'Programme source', '€bn', 'vs prior', 'Q4 bp', '10y bp', 'EURUSD %', 'EURCHF %'], rows)
    text = f"""# France · January funding plans and closes

[Scan](../stands_out.md) · [Exact dates and levels](t06_january.csv) · [All monthly cutoffs](t06_windows.csv) · [Plans and publication dates](t06_programmes.csv) · [Receipts](t06_sources.csv) · [Prior states and five neighbours](t06_states.md)

{CLOCK} The monthly base runs from the prior month’s final close through the 15th / final close of every complete month in January 2005–November 2026. Cells show the median change at each cutoff, except for the count of strictly positive spread changes. Within each row both counts use the displayed n. Q4 means the change from the final September to the final December joint mark, measured before January begins.

{comparison(jan, base, True)}

## Individual observations

Last December close → last mark by 15 / 31 January, cumulative bp or simple %. Issuance is the full-year nominal medium- and long-term target net of buybacks, in €bn. A dash means an unavailable input.

{grid}

## Source notes

- **Initial plans.** The December [parliamentary tables]({links['t06_sources.csv']}) provide the announced funding line for 2006–20. The exact table and row accompany each amount in the [plan ledger](t06_programmes.csv). Those are initial budget figures and can differ from AFT’s later revisions. AFT December bulletins give the next-year programme for 2021–25. For 2026 the [dated release citation]({links[ARTICLE]}) identifies the amount and date, and [AFT No. 429, p. 1]({links['t06_AFT_BM_2026_02.txt']}) corroborates the amount. Each comparison uses the two initial plans. For example, 2021’s €260bn is compared with the original €205bn for 2020, even though AFT described the volume as flat against the revised 2020 programme.
- **Next January.** [AFT No. 437, p. 1]({links['t06_AFT_BM_2026_10.txt']}) records the 29 September 2026 target and flags details to follow in December. [Budget 2027, Programme 117, printed p. 21]({links[GOV]}) describes the usual first-Thursday long-dated auction and the optional December sale. The [archive manifest]({links['t06_MANIFESTE_A07.csv']}) maps each text to the official publication.
- **Yields.** [Vigie Dette France]({links['t06_spread_oat_bund.csv']}) reproduces Banque de France TEC10 less the Bundesbank 10-year par curve. [Series IDs and pairing]({links['t06_update_data.py']}) are checked against [its 25 December snapshot]({links['t06_meta.json']}). Different fixes and rounding can separate these levels from on-the-run quotes. Xetra sessions only audit the calendar. Every selected spread endpoint is present. Missing pairs on {', '.join(gaps.strftime('%Y-%m-%d'))} invalidate overlapping state lookbacks. The isolated 24 bp observation on 28 June 2022, between 52 and 55 bp, remains in the source and does not set a January endpoint.
- **FX.** OANDA 17:00 New York bars use the closing date. From 1 December 2026 the 16:00–17:00 New York Yahoo hourly bar supplies the close. The proxy spread closes before FX, so returns need not be synchronous. [22–24 December checks](t06_closes.csv). Only EURUSD has a directly corresponding CFTC leveraged-funds series here. The 2y control is the US Treasury yield.
"""
    (CODE / 't06_years.md').write_text(text)


def draw(jan, mask):
    fig, blank = chart('French 10y spread after the December close',
                       'OAT−Bund change in bp to the last joint mark by each date. Positive bars mean wider spreads.', 5.4)
    blank.remove()
    fig.subplots_adjust(left=.08, right=.975, bottom=.20, top=.78, hspace=.39)
    positions = np.arange(len(jan))
    colors = np.where(mask, BRICK, '#91a9b7')
    for ax, k, end in zip(fig.subplots(2, 1), KEYS, [15, 31]):
        values = jan[SPREAD + '_' + k]
        ax.grid(axis='y')
        ax.axhline(0, color=GREY, linewidth=.8)
        ax.bar(positions, values, color=colors, width=.69)
        # Zero changes need a visible mark in the relevant series colour.
        flat = values.eq(0).to_numpy()
        ax.scatter(positions[flat], np.zeros(sum(flat)), marker='_', s=90, color=colors[flat], linewidths=2.5)
        ax.set_xlim(-.7, len(jan) - .3)
        ax.set_xticks(positions, [str(y)[2:] for y in jan.index])
        ax.set_title(f'Last December close → {end} January', fontsize=10, pad=6)
        ax.tick_params(axis='both', labelsize=8.5)
    fig.text(.037, .855, f'■  Higher plan and wider Sep–Dec spread  (n={int(mask.sum())})', color=BRICK, weight='bold')
    fig.text(.51, .855, f'■  Other or unclassified years  (n={int((~mask).sum())})', color=GREY)
    fig.text(.08, .097, 'January year, 2005–2026    ·    short horizontal bars denote zero change', color=GREY, fontsize=8.5)
    finish(fig, '06', 'Source  ·  Vigie Dette France, TEC10 less Bundesbank par yield. Initial French budget and AFT programmes net of buybacks.')


def describe(jan, base, data, plans):
    sel = jan.plan.eq('Higher') & jan.q4.eq('Wider')
    sample = jan[sel]
    raised = jan[jan.plan == 'Higher']
    first = SPREAD + '_Jan15'

    def stat(frame):
        vals = frame[first]
        return f'{(vals > 0).sum()}/{len(vals)}', fmt(vals.median(),1)

    hit, mid = stat(sample)
    rate, med = stat(jan)
    weekly = []
    for label, mask in [('widening', jan.week > 0), ('tightening', jan.week < 0), ('flat', jan.week == 0)]:
        v = jan.loc[mask, first]
        weekly.append(f'{label} {fmt(v.median(), 1)} ({len(v)})')
    assert sample.index.tolist() == [2008, 2009, 2011, 2019, 2025]
    assert len(jan) == 22 and len(base) == 263
    assert (sample[first] < 0).sum() == 3 and (sample[first] == 0).sum() == 1
    title = 'France · January supply and the 10y OAT−Bund spread'
    headline = (f'With a larger annual plan and a wider Q4 spread, the 10y OAT−Bund proxy widened in {hit} '
                f'Januaries from the last December close to the last mark by 15 January '
                f'(median {mid} bp).')
    benchmark = (f'{rate} wider, median {med} bp across all Januaries 2005–26 on the same dates. '
                 f'All complete months from January 2005 to November 2026, prior month-end to the '
                 f'last mark by the 15th, showed {stat(base)[0]} wider and a {stat(base)[1]} bp median.')
    caveat = ('Five joint cases. Annual plans can change, 2005–06 lack a year-on-year comparison '
              'and the spread uses constant-maturity proxies. December 2026 is incomplete.')
    rejected = (f'More issuance might imply widening, but larger plans alone saw '
                f'{stat(raised)[0]} widenings by 15 January versus {rate} in all Januaries '
                'from the final December close.')
    spread = data[SPREAD]
    latest = spread.iloc[-1]
    q4 = latest - spread.loc['2026-09'].iloc[-1]
    plan = plans.loc[2027, 'amount_eur_bn']
    old = plans.loc[2026, 'amount_eur_bn']
    text = f"""## 6. {title}

**{headline}** Three tightened and one was flat. The base was {rate} wider, median {med} bp. AFT’s 29 September target was €{plan:.0f}bn for 2027 versus €{old:.0f}bn for 2026. From 30 September to 23 December, the proxy widened {q4:.1f} bp to {latest:.1f} bp. The 24 December pair is missing and Q4 remains open.

Last December close → last mark by **15 / 31 January**, 2005–26. Each pair shows cumulative medians, except the count of wider spreads. Each asset starts at its own 31 December mark or last close before it, leaving no pre-turn leg. All months use the previous month-end → 15th / month-end, Jan 2005–Nov 2026. Q4 runs from the last September to last December joint mark.

{comparison(jan, base)}

**Prior five sessions.** Median spread change from the last December close to 15 January in bp (n) after {', '.join(weekly)}, versus {med} ({len(jan)}) overall.

**Mechanism.** Long OAT auctions usually resume on January’s first Thursday after an optional December sale. The full-year target leaves January’s size open. [Budget 2027, Programme 117, p. 21 and yearly sources](code/t06_years.md).

[Initial plans](code/t06_programmes.csv) use December budget tables in 2006–20 and AFT thereafter, net of buybacks. TEC10 less the German par curve is a proxy. [Prior states and five nearest](code/t06_states.md) · [Closes](code/t06_closes.csv) · [Dated inputs](code/t06_sources.csv).

![French 10-year spread by January and horizon](charts/t06.png)

**Sources wanted** — AFT’s direct archive outside the allowlist, especially the 2004–05 plans and December 2026 update, and matched on-the-run closes. Stooq required browser verification. The spread starts in November 2004, leaving Q4 2004 unknown.
"""
    (WORK / 't06.md').write_text(text)
    digest = dict(topic=title, headline=headline, n=len(sample), base_rate=benchmark,
                  caveat=caveat, assets=ASSETS, as_of='2026-12-24', why_rejected=rejected)
    (WORK / 't06.json').write_text(json.dumps(digest, indent=2, ensure_ascii=False) + '\n')
    draw(jan, sel)


def main():
    verify()
    receipts = pd.read_csv(CODE / 't06_sources.csv')
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(get_receipt, receipts.itertuples()))
    plans = programmes(receipts)
    data, grid, gaps = markets()
    base = build_windows(data, grid)
    jan = january(base, plans)
    condition(data, grid, gaps, jan)
    yearly(jan, base, receipts, gaps)
    describe(jan, base, data, plans)


if __name__ == '__main__':
    main()
