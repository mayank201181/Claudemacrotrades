import base64
import gzip
import json

import pytest
from hybrid.audit_dependence import CHART_COLS, chart_doc, implied_items


def chart(rows):
    data=base64.b64encode(gzip.compress(json.dumps(rows).encode())).decode()
    return dict(v=1,as_of='2026-12-01',a='AUDUSD',b='GBPJPY',
                tenors=[21,63,126],columns=CHART_COLS,
                codec='gzip+base64+json',data=data)


def test_monthly_aggregates_only():
    row=[0,1,0,202611,211,41,39,10,0.1,241]
    args=('AUDUSD__GBPJPY',{'AUDUSD','GBPJPY'})
    assert chart_doc(chart([row]),*args)==1
    for unsafe in [[row,row],[[*row[:3],20261125,*row[4:]]],[[*row[:7],51,*row[8:]]],
                   [['2026-11-25',*row[1:]]]]:
        with pytest.raises(ValueError):
            chart_doc(chart(unsafe),*args)


def test_implied_requires_genuine_vol_inputs():
    row=dict(a='EURUSD',b='USDJPY',adir='up',tenor=21,status='ok',implied_joint=.2)
    with pytest.raises(ValueError,match='unsubstantiated'):
        implied_items([row],1,{'EURUSD','USDJPY'})
