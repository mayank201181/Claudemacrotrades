"""The public and private outputs share an edition, never a level."""
import json

import numpy as np
import pandas as pd

from seasonality import core, moves, moves_closes as private
from technicals import moves_h4 as h4


def test_daily_keeps_only_absolute_readings_and_excludes_change_paths(tmp_path):
    days = np.busday_offset(np.datetime64('2026-12-30'), np.arange(-120, 1))
    stamp = '2026-12-31T00:00:00Z'
    (tmp_path/'moves_dates.json').write_text(json.dumps(dict(built_at=stamp, dates=[dict(date=str(days[-2]))])))
    rng = np.random.default_rng()
    s = core.Series(dict(id='TEST',unit='bp',asset_class='Rates'), days, rng.normal(size=len(days)))
    captured = {}
    rows = [moves.row(k, 'Rates', k, s, '', days[-1].astype(object), captured=captured) for k in ('TEST','FGBL')]
    doc = dict(built_at=stamp,rows=rows)
    package = private.daily(tmp_path,doc,captured)
    assert package['built_at'] == stamp
    for key,j in [('latest',-1),(str(days[-2]),-2)]:
        assert package['cuts'][key] == {'TEST':[s.c[j],'bp']}
    assert str(s.c[-1]) not in json.dumps(doc)


def test_h4_closes_match_dated_rows_and_no_send_without_opt_in(monkeypatch):
    ends = pd.date_range('2026-12-17 02:00Z',periods=8,freq='4h')
    t = h4.Tape(pd.Series(np.random.default_rng().random(len(ends)),index=ends),ends[-1])
    books = {'M':[t]}
    docs = h4.build([dict(id='M',name='Market',group='Equities',unit='%')],ends[-1],books,{})
    package = private.four_hour(docs,books)
    for day,doc in docs.items():
        end = pd.Timestamp(doc['rows'][0]['end'])
        assert package['cuts'][day or 'latest']['M'] == [t.values[end],'']
        assert str(t.values[end]) not in json.dumps(doc)
    sent = []
    monkeypatch.setattr(private, 'upload', lambda frame,data: sent.append(frame) or True)
    monkeypatch.delenv('MOVES_PRIVATE',raising=False)
    private.send('h4',docs,books)
    assert not sent
    monkeypatch.setenv('MOVES_PRIVATE','h4')
    private.send('h4',docs,books)
    assert sent == ['h4']
