"""USDJPY date-label checks. No intervention data required or used."""
import json
import lzma
import struct
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd

from fetch import CACHE, ROOT, CUT, LAST, YAHOO, fetch


def hourly_url():
    start = pd.Timestamp(CUT).floor('h')-pd.Timedelta(days=30)
    end = pd.Timestamp(CUT).floor('D')
    return YAHOO + f'period1={int(start.timestamp())}&period2={int(end.timestamp())}&interval=1h'


def yahoo(name='yahoo.json'):
    source = json.loads((CACHE/name).read_text())['chart']['result'][0]
    index = pd.to_datetime(source['timestamp'], unit='s', utc=True)
    return pd.DataFrame(source['indicators']['quote'][0], index=index)


def yahoo_date():
    raw = yahoo()
    raw.index = raw.index.tz_convert('Europe/London').normalize().tz_localize(None)
    raw = raw.loc[raw.index <= pd.Timestamp(LAST)]
    assert raw.index.is_unique
    return raw


def h10():
    with ZipFile(CACHE/'h10.zip') as archive:
        body = archive.read('H10_data.xml').decode('utf-8')
    series = body.split('FX="JPY"')[1].split('</kf:Series>')[0]
    assert 'RXI_N.B.JA' in series
    observations = re.findall(r'OBS_STATUS="A" OBS_VALUE="([\d.]+)" TIME_PERIOD="([\d-]+)"', series)
    data = pd.Series({pd.Timestamp(date): float(spot) for spot,date in observations})
    return data.sort_index().loc[:str(LAST)]


def compare(frame, clock, offset, span):
    error = (frame.close - frame.benchmark).abs()
    returns = np.log(frame[['close', 'benchmark']]).diff()
    sane = (frame.high >= frame.low) & (frame.low > 0)
    inside = frame.benchmark.between(frame.low, frame.high) & sane
    return dict(benchmark=clock, daily_label_minus_benchmark_sessions=offset,
                first=frame.index.min().date(), last=frame.index.max().date(), span=span,
                pairs=len(frame), median_abs_jpy=error.median(), mean_abs_jpy=error.mean(),
                return_corr=returns.close.corr(returns.benchmark), valid_ranges=int(sane.sum()),
                inside=int(inside.sum()), inside_rate=inside[sane].mean(),
                use='date alignment only, no episode inference')


def check_close(ny):
    """Verify the last pre-cutoff NY close against independent Dukascopy files."""
    def source(name):
        return json.loads((CACHE/f'{name}.meta').read_text())['url']

    def read(name, fmt):
        raw = lzma.decompress((CACHE/name).read_bytes())
        return list(struct.iter_unpack(fmt, raw))

    minute, ticks = 'duka1m.bi5', 'dukaNY.bi5'
    cutoff = (pd.Timestamp(LAST).tz_localize('America/New_York')+pd.Timedelta(hours=17)).tz_convert('UTC')
    prev = cutoff - pd.Timedelta(hours=1)
    prefix = f'USDJPY/{prev.year}/{prev.month-1:02d}/{prev.day:02d}/'
    assert prefix+f'{prev.hour:02d}h_ticks.bi5' in source(ticks)
    assert prefix+'BID_candles_min_1.bi5' in source(minute)
    ms, ask, bid, _, _ = read(ticks, '>IIIff')[-1]
    stamp = prev + pd.Timedelta(milliseconds=ms)
    # USDJPY integer point is one thousandth of a yen.
    last_min = int((cutoff-prev.normalize()).total_seconds()) - 60
    minute_data = [r for r in read(minute, '>IIIIIf') if r[0]==last_min]
    assert cutoff - pd.Timedelta(minutes=1) <= stamp < cutoff <= pd.Timestamp(CUT)
    assert len(minute_data)==1 and minute_data[0][2]==bid<=ask
    yahoo_last = ny.loc[pd.Timestamp(LAST)]
    close = dict(close_utc=cutoff, last_tick_utc=stamp, bid=bid/1000, ask=ask/1000,
                 minute_bid=minute_data[0][2]/1000, yahoo_hourly=yahoo_last,
                 tick_url=source(ticks), minute_url=source(minute), yahoo_url=source('redteam_fixed.json'),
                 use='last close cross-check, no episode inference')
    pd.DataFrame([close]).to_csv(ROOT/'redteam_close_check.csv',index=False,float_format='%.6f')


def clock_note(table):
    """Record data-only findings even before the separate outcome audit."""
    line=table.loc[(table.span=='through last available') & table['first'].astype(str).str.startswith('2022')]
    def by(label,lag):
        return line.loc[(line.benchmark==label)&(line.daily_label_minus_benchmark_sessions==lag)].iloc[0]
    hour0,hour1=by('Dukascopy NY 17',0),by('Dukascopy NY 17',1)
    noon0,noon1=by('H10 NY noon',0),by('H10 NY noon',1)
    yearly=table.loc[table.span=='calendar year'].copy()
    yearly['year']=yearly['first'].map(lambda v:v.year)
    check=yearly.pivot(index='year',columns='daily_label_minus_benchmark_sessions',values='return_corr')
    same=check.index[check[0]>check[1]]
    next_day=check.index[check[0]<check[1]]
    final=pd.read_csv(ROOT/'redteam_close_check.csv').iloc[0]
    dates=pd.read_csv(ROOT/'redteam_disclosures.csv')
    last=dates.loc[dates.zero_month==0].iloc[-1]
    month=dates.loc[dates.zero_month==1].iloc[-1]
    return f"""# Source timing checks

**Keep the Yahoo calendar date for the range. Its close is a poor same-day NY mark.** Across 2022 onward, close-to-close returns versus the independent Dukascopy 17 NY series correlate {hour0.return_corr:.3f} for the same date and {hour1.return_corr:.3f} for the following weekday’s Yahoo bar. Using that following bar at the prior close would introduce hindsight.

- Against Fed H.10 noon the correlations are {noon0.return_corr:.3f} and {noon1.return_corr:.3f}. Same-date alignment wins each calendar year from {same.min()} through {same.max()}, then the next weekday wins each year from {next_day.min()} through {next_day.max()}. The same-label Yahoo high–low range contains {noon0.inside:,}/{noon0.valid_ranges:,} noon marks versus {noon1.inside_rate:.1%} one day forward. See the [clock audit](redteam_alignment.csv).
- At {final.close_utc}, the last Dukascopy tick was {final.bid:.3f}/{final.ask:.3f}. The one-minute bid candle closed at {final.minute_bid:.3f}. The independent Yahoo hourly observation was {final.yahoo_hourly:.3f}. See the [quote check](redteam_close_check.csv).
- Quarterly dates and monthly zeros answer different questions. Daily detail through {last.period_end} was published {last.date}. The latest zero aggregate covers through {month.period_end}, published {month.date}. Later dates are unverified. See [release windows](redteam_disclosures.csv).
- [Takagi (2014), introductory note 1](https://doi.org/10.6000/1929-7092.2014.03.07) dates the initial quarterly disclosure to August 2000 and the 1991–March 2000 backfill to July 2001. A reaction function using those earlier dated interventions retrospectively assumes contemporaneous recognition. [Official notices](redteam_announcements.txt) establish two cases in which an acknowledgment preceded the quarterly record.

These checks concern source timing. They do not estimate intervention probabilities or establish an out-of-sample level effect.
"""


def main():
    prices = yahoo_date()
    fed = h10()
    assert fetch('redteam_fixed.json', hourly_url()) is not None
    hours = yahoo('redteam_fixed.json')
    hours = hours.loc[(hours.index + pd.Timedelta(hours=1)) <= pd.Timestamp(CUT)]
    hours.index = hours.index.tz_convert('America/New_York')
    # Timestamp t labels [t,t+1h), so the 16:00 bar closes at 17:00 NY.
    ny = hours.loc[hours.index.hour == 16,'close'].copy()
    ny.index = ny.index.normalize().tz_localize(None)
    check_close(ny)
    idx = pd.bdate_range(prices.index.min(), pd.Timestamp(LAST))
    rows = []
    targets=[(fed,'H10 NY noon'), (ny,'Yahoo hourly NY 17')]
    path=ROOT/'work'/'redteam'/'ny.csv'
    if path.exists():
        reference=pd.read_csv(path,parse_dates=['date'],index_col='date')
    else:
        from redteam_ny import replay_marks
        reference=replay_marks()
    dukas=reference.loc[reference.source.fillna('').str.startswith('Dukascopy'),'close']
    targets.append((dukas,'Dukascopy NY 17'))
    for benchmark,name in targets:
        for start in ([1997,2002,2011,2022] if benchmark is fed else [2022]):
            daily = prices.reindex(idx).loc[str(start):][['close','low','high']]
            for lag in [-1,0,1]:
                frame = pd.concat([daily.shift(-lag),benchmark.rename('benchmark')],axis=1)
                frame = frame.dropna(subset=['close','benchmark'])
                rows.append(compare(frame,name,lag,'through last available'))
                if start==1997 and benchmark is fed:
                    for _,group in frame.groupby(frame.index.year):
                        rows.append(compare(group,name,lag,'calendar year'))
    table = pd.DataFrame(rows)
    table.to_csv(ROOT/'redteam_alignment.csv',index=False,float_format='%.8f')
    if not (ROOT/'redteam_scores.csv').exists():
        (ROOT/'redteam.md').write_text(clock_note(table))
    print(table.loc[table.span!='calendar year'].drop(columns='use').to_string(index=False))
    print('Final confirmed hourly 17NY mark',ny.tail(1).to_dict())


if __name__=='__main__':
    main()
