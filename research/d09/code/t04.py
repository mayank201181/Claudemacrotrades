"""US constant maturities across the year turn, from the 1986 to 2026 December anchors."""
import pandas as pd
from bs4 import BeautifulSoup

from common import BRICK, GREY, TEAL, chart, finish, fmt, price, publish, record, states, table
from sources import CACHE, CODE, END, fetch, verify

ID = '04'
TENORS = {'US2Y': '2y', 'US5Y': '5y', 'US10Y': '10y'}
HORIZONS = ['Dec end', 'Jan session 10']
WINDOW = ('Yield changes in bp from the 23 Dec close (preceding close on weekends) to the '
          'last December close and, separately, to the tenth January session. '
          'Base covers the 40 completed turns starting in 1986–2025. '
          'Prior state ends one session before entry. A hike is any Fed target midpoint '
          'increase from 23 Sep through that prior close.')


def policy():
    verify()
    receipts = pd.read_csv(CODE / 't04_sources.csv')
    for r in receipts.itertuples():
        fetch((r.file, r.url, r.sha256))
    raw = pd.read_csv(CACHE / 't04_fed.csv', parse_dates=['TIME_PERIOD'])
    assert raw.REF_AREA.eq('US').all() and raw.COMPILATION.str.contains(
        'From 19 Dec 1985 onwards: mid-point of the Federal Reserve target rate').all()
    rate = raw.set_index('TIME_PERIOD').OBS_VALUE.loc['1985-12-19':]
    assert rate.index.equals(pd.date_range('1985-12-19', '2026-12-15')) and rate.notna().all()
    change = (rate.diff() * 100).round(5)
    # The Fed's own effective-date table starts in 2003. Compare every increase.
    fed = BeautifulSoup((CACHE / 't04_openmarket.html').read_bytes(), 'lxml')
    hikes = {}
    for grid in fed.find_all('table'):
        year = grid.find_previous('h4').get_text(strip=True)
        for tr in grid.find_all('tr')[1:]:
            day, increase, *_ = [td.get_text(strip=True) for td in tr.find_all('td')]
            if increase.isdigit() and int(increase) > 0:
                hikes[pd.Timestamp(f'{day} {year}')] = float(increase)
    up = change.loc['2003':]
    assert hikes == up[up.gt(0)].to_dict() and hikes[pd.Timestamp('2026-12-10')] == 25
    assert change.loc['1987-11-04'] < 0
    story = BeautifulSoup((CACHE / 't04_funding.html').read_bytes(), 'lxml')
    text = ' '.join(story.stripped_strings)
    assert '05 March 2019' in text and 'dealers are reluctant to expand their balance sheets' in text
    return change, receipts.set_index('file').url


def study(asset, change):
    p = price(asset)
    z = states(asset, kind='yield')
    rows = []
    for year in range(1986, END.year + 1):
        pending = year == END.year
        planned = pd.Timestamp(year, 12, 23)
        if pending:
            assert p.index[-1] == END and planned == END + pd.Timedelta(days=1)
            pre, entry = END, planned
        else:
            idx = p.index.searchsorted(planned, side='right') - 1
            pre, entry = p.index[idx - 1:idx + 1]
            assert entry == planned - pd.Timedelta(days=max(0, planned.weekday() - 4))
        begin = planned - pd.DateOffset(months=3)
        window = change.loc[begin:pre]
        hikes = window[window.gt(0)]
        nov = p.loc[f'{year}-11'].index[-1]
        row = dict(year=year, planned=planned, pre=pre, event=entry, nov_end=nov,
                   nov_yield=p.at[nov], december_bp=round((p.at[pre] - p.at[nov]) * 100, 6),
                   policy_start=begin, policy_through=window.index[-1],
                   hike_dates=' / '.join(hikes.index.strftime('%Y-%m-%d')),
                   hike_count=len(hikes), hike=bool(len(hikes)),
                   context='Hike' if len(hikes) else 'No hike')
        if not pending:
            assert window.index[-1] == pre
            last_dec = p.loc[f'{year}-12'].index[-1]
            jan10 = p.loc[f'{year + 1}-01'].index[9]
            row.update(entry_yield=p.at[entry], end_dec=last_dec, end_jan=jan10,
                       dec_yield=p.at[last_dec], jan_yield=p.at[jan10])
            for label, end in zip(HORIZONS, [last_dec, jan10]):
                row[label] = round((p.at[end] - p.at[entry]) * 100, 6)
        rows.append(row)
    dates = pd.DataFrame(rows)
    d = dates.join(z.drop(columns='pre'), on='pre', validate='one_to_one')
    hist, target = d.iloc[:-1], d.iloc[-1]
    assert hist[HORIZONS].notna().all().all() and target[HORIZONS].isna().all()
    assert target.hike and hist.hike.sum() == 11 and (hist.event < hist.planned).sum() == 11
    for label, sample in [('After a hike', hist[hist.hike]), ('All turns', hist)]:
        record(ID, asset, sample, target, HORIZONS, WINDOW, label=TENORS[asset] + ' · ' + label, base=hist)
    return hist, target


def subset(hist, direction):
    if direction == 'Up':
        return hist[hist.december_bp > 0]
    if direction == 'Flat or down':
        return hist[hist.december_bp <= 0]
    assert direction == 'Any'
    return hist


def med(values):
    return f'{fmt(values.median(), 1)} ({values.count()})'


def display(hist, direction, horizon):
    dates = subset(hist, direction)
    return f'{med(dates.loc[dates.hike, horizon])} / {med(dates[horizon])}'


def plot(data):
    fig, ax = chart('After hikes, the 2y and 10y January medians flip when December yields rise',
                    '23 Dec close or preceding session to January session 10   ·   Median yield change in bp   ·   1986–2025 turns', 4.65)
    fig.subplots_adjust(left=.216, right=.655)
    ax.grid(False)
    ax.grid(axis='x')
    ax.axvline(0, color=GREY, lw=1)
    ax.axhline(3, color='#dce4e9', lw=1)
    labels, yy = [], []
    for x, title, color in [(1.09, 'Hike (n)', TEAL), (1.43, 'All (n)', BRICK)]:
        ax.text(x, 6.85, title, color=color, weight='bold', transform=ax.get_yaxis_transform())
    for start, direction in [(6, 'Any'), (2, 'Up')]:
        for i, (asset, tenor) in enumerate(TENORS.items()):
            y = start - i
            h = subset(data[asset][0], direction)
            a, b = h.loc[h.hike, 'Jan session 10'], h['Jan session 10']
            ax.hlines(y, a.median(), b.median(), color='#b8c8d3', lw=2.5)
            for values, color, marker, x in [(a, TEAL, 'o', 1.09), (b, BRICK, 'D', 1.43)]:
                ax.scatter(values.median(), y, s=54, color=color, marker=marker, zorder=4)
                ax.text(x, y, med(values), color=color, va='center', transform=ax.get_yaxis_transform())
            labels.append(('All moves' if direction == 'Any' else 'Yield up') + '   ·   ' + tenor)
            yy.append(y)
    ax.set_yticks(yy, labels)
    ax.set_ylim(-.65, 7.1)
    ax.set_xlim(-20, 6)
    finish(fig, ID, 'Circle = Fed hike from 23 Sep through the pre-entry close. Diamond = all turns in the row. Yield up compares November-end with the close '
           'just before entry for each tenor. The three higher-yield groups contain different years.')


def main():
    delta, urls = policy()
    data = {k: study(k, delta) for k in TENORS}
    plot(data)
    rows = [[h, direction, *[display(hist, direction, h) for hist, _ in data.values()]]
            for h in HORIZONS for direction in ['Any', 'Up', 'Flat or down']]
    year_table = table(['End', 'Dec move', '2y', '5y', '10y'], rows)
    moves = ' / '.join(fmt(now.december_bp, 0) for _, now in data.values())
    ranks = ' / '.join(fmt(now.pctile, 0, False) for _, now in data.values())
    ten = data['US10Y'][0]
    by_hike = ten[ten.hike]
    def value(x):
        return fmt(x['Jan session 10'].median(), 1)

    prior_week = ten[ten.w.gt(0)]
    assert by_hike.pctile.dropna().le(50).all() and by_hike.pctile.count() == 5
    headline = ('After a Fed hike in the prior three months, the median 2y and 10y yield changes '
                'from the 23 Dec close (preceding close on weekends) were both zero at year-end '
                'and −5 and −7 bp by January session 10.')
    base = ('All 40 completed turns, same dates and order. Median changes were −2 and 0 bp '
            'at year-end and −7.5 and −2.5 bp by January session 10.')
    caveat = ('With each yield already up in December, the January medians turn positive in separate small '
              'samples. The 1987 hike was followed by a cut before entry.')
    assert [value(v[0].loc[v[0].hike]) for v in data.values()] == ['−5.0', '−11.0', '−7.0']
    assert [value(v[0]) for v in data.values()] == ['−7.5', '−4.5', '−2.5']
    assert [v[0].loc[v[0].hike, 'Dec end'].median() for v in data.values()] == [0, 2, 0]
    assert [v[0]['Dec end'].median() for v in data.values()] == [-2, -2.5, 0]
    body = f"""**The 2y and 10y agreed.** After a hike both median yields were flat at December-end and lower by January session 10. With December yields already up, both January medians turned positive while the 5y fell. Each tenor selects different years.

**Median bp (n), after a hike / all years with that December move.** {WINDOW} The December move runs from the last November mark through the prior close, separately by tenor.

{year_table}

The [Fed]({urls['t04_openmarket.html']}) raised its range 25 bp effective 10 Dec 2026. [BIS midpoints]({urls['t04_fed.csv']}) run through 15 Dec. The rule counts 1987 despite a subsequent cut. The 2026 window has yet to open.

From 30 Nov to 22 Dec, 2y / 5y / 10y rose {moves} bp. Leveraged-fund net percentiles on those futures were {ranks} on 16 Dec, released 18 Dec. All five hike years with 10y ranks were in the lower half. When the 10y rose in the prior five sessions, as now, its median move to January session 10 was {med(prior_week.loc[prior_week.hike, 'Jan session 10'])} bp after hikes vs {med(prior_week['Jan session 10'])} bp across all such turns.

**Mechanism.** [BIS, 5 Mar 2019]({urls['t04_funding.html']}) documents dealers limiting balance sheets at year-end. Easing repo pressure in January could reduce the cost of holding Treasuries."""
    publish(ID, 'US Treasury yields across the year turn', body, headline, len(by_hike), caveat, list(TENORS),
            wanted=['The BIS link at qtrpdf/r_qt1912v.htm returned HTTP 301. The March 2019 BIS study documents year-end constraints directly.'],
            base_rate=base)


if __name__ == '__main__':
    main()
