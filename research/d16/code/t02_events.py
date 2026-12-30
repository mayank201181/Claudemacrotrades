"""Freeze ISM source alignment and scan cells before loading market outcomes."""
from io import StringIO

import numpy as np
import pandas as pd

from t02_inputs import NY, WORK, DETAIL, TV, readgit

C58 = 'c3ae427be5ee379b78ad69f7af66540829126ee5'
CUTOFF = pd.Timestamp('2026-12-29')
RAISING = (2017, 2018, 2022, 2023, 2026)
HEAD = 'ISM Manufacturing PMI'
PRICES = 'ISM Manufacturing Prices'
EXCEPTIONS = {'2014-06-02': 'correction during session', '2015-08-03': 'early, clock disputed'}


def event_list():
    ff = pd.read_csv(WORK/'ff.csv',header=None,
                     names=['utc','ccy','impact','series','actual','poll','previous'])
    ff = ff.loc[ff.ccy.eq('USD')].copy()
    ff['time'] = pd.to_datetime(ff.utc, utc=True).dt.tz_convert(NY)
    ff['date'] = ff.time.dt.tz_localize(None).dt.normalize()
    ff = ff.loc[ff.date.between('2007-01-01', CUTOFF)]
    month = pd.period_range('2007-01', '2026-12', freq='M')
    assert set(ff.loc[ff.series.str.startswith('ISM Manufacturing',na=False),'series']) == {HEAD,PRICES}
    archive = pd.read_csv(StringIO(readgit(C58+':research/c58/tables/events.csv')))
    archive = archive[archive.year.between(2007, 2026)]
    archive.index = pd.to_datetime(archive.day)
    panel = pd.DataFrame()
    for key, series, label in [('headline',HEAD,'M'), ('prices',PRICES,'M_prices')]:
        x = ff[ff.series.eq(series)].set_index('date').sort_index()
        assert x.index.to_period('M').equals(month)
        assert x.index.is_unique and x[['actual','poll']].notna().all().all()
        if key == 'headline':
            panel['ff_utc'] = x.utc
            panel['period'] = (month - 1).astype(str)
        assert x.utc.equals(panel.ff_utc)
        fx = archive[archive.release.eq(label)].sort_index()
        assert x.index.equals(fx.index)
        assert (fx.period==panel.period).all()
        panel[key+'_actual'] = x.actual.astype(float)
        panel[key+'_poll'] = x.poll.astype(float)
        mismatch = fx.actual.ne(panel[key+'_actual']) | fx.consensus.ne(panel[key+'_poll'])
        assert list(fx.index[mismatch].strftime('%F')) == [list(EXCEPTIONS)[int(key=='prices')]]
    panel['ff_raw_headline'] = panel.headline_actual
    panel.loc['2014-06-02','headline_actual'] = archive.loc[archive.release.eq('M'),'actual'].loc['2014-06-02']
    assert panel.loc['2014-06-02','headline_actual'] == 53.2
    emp = archive[archive.release.eq('M_employment')]
    assert emp.index.is_unique and emp.index.isin(panel.index).all()
    panel['employment_actual'] = emp.actual
    panel['employment_poll'] = emp.consensus
    panel['employment_source'] = emp.source
    tv = pd.read_csv(StringIO(readgit(TV+':us_surveys/us_calendar_tradingview_20261226.csv')))
    for k,title in [('headline',HEAD),('prices',PRICES),('employment','ISM Manufacturing Employment')]:
        other = tv[tv.title.eq(title)].copy()
        other.index = pd.to_datetime(other.date,utc=True).dt.tz_localize(None).dt.normalize()
        assert other.loc['2027-01-05','date']=='2027-01-05T15:00:00.000Z'
        panel[k+'_tv_poll'] = other.forecast
        gap = (panel[k+'_actual']-panel[k+'_poll']).round(3)
        panel[k] = gap
        panel[k+'_z'] = gap / gap.shift().expanding(12).std(ddof=1).replace(0,np.nan)
    panel['exception'] = panel.index.strftime('%F').map(EXCEPTIONS).fillna('')
    panel['market_ok'] = panel.exception.eq('')
    assert pd.to_datetime(panel.loc[panel.market_ok,'ff_utc'],utc=True).dt.tz_convert(NY).dt.strftime('%H:%M').eq('10:00').all()
    panel['regime'] = np.where(panel.index.year.isin(RAISING),'raising','other')
    h, p = panel.headline, panel.prices
    panel['cell'] = np.select([h.lt(0)&p.gt(0),h.gt(0)&p.lt(0),h.mul(p).gt(0)],
                              ['miss_beat','beat_miss','same'],'tie')
    panel['discord'] = h.mul(p).lt(0)
    panel['emp_side'] = np.select([panel.employment.gt(0),panel.employment.lt(0),panel.employment.eq(0)],
                                  ['beat','miss','tie'],'unknown')
    parallel = ff[(~ff.series.isin([HEAD,PRICES])) & ff.time.dt.hour.eq(10)]
    panel['other_USD_1000_1059'] = parallel.groupby('date').series.agg(' / '.join).reindex(panel.index).fillna('')
    panel.index.name = 'date'
    panel.to_csv(DETAIL/'t02_events.csv',float_format='%.6f')
    counts = panel.groupby(panel.index.year).agg(
        headline=('headline','count'), prices=('prices','count'), employment=('employment','count'),
        employment_actual=('employment_actual','count'), eligible=('market_ok','sum'), discord=('discord','sum'))
    counts.to_csv(DETAIL/'t02_calendar.csv',index_label='year')
    assert len(panel)==240 and panel.employment.count()==113
    assert panel.employment.first_valid_index()==pd.Timestamp('2013-12-02')
    return panel


if __name__ == '__main__':
    x=event_list()
    print(x[x.market_ok].groupby(['regime','cell']).size())
    print(x.loc['2026-06':,['headline_poll','headline_tv_poll','prices_poll','prices_tv_poll','employment_poll','employment_tv_poll']])
    print(x.groupby('cell').size())
