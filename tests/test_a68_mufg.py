"""Synthetic test data only. No live class observations."""
import pytest
from flows.mufg import parse

RECORD = dict(id='999999', name='テスト米国(S&P500)')
CSV = ('テスト米国（Ｓ＆Ｐ５００）\r\n'
       '基準日,基準価額(円),基準価額（分配金再投資）(円),分配金（税引前）(円),純資産総額（億円）\r\n'
       '2025/01/06,10000,10000,,1.25\r\n'
       '2025/01/07,9800,10100,300,1.50\r\n')


def test_mufg_local_units_and_independent_total_return_nav():
    data = parse(CSV.encode('cp932'), RECORD)
    assert data.index[-1].date().isoformat() == '2025-01-07'
    assert data.nav.iloc[1] == 9800 and data.cash.tolist() == [0, 300]
    assert data.assets.iloc[1] - data.assets.iloc[0] * data.tr.iloc[1] / data.tr.iloc[0] == 23_750_000


@pytest.mark.parametrize('old,new', [('億円','百万円'),('Ｓ＆Ｐ５００','NASDAQ'),
                                     ('2025/01/07','2025/01/06'),('9800','NaN'),
                                     ('10100','0'),('1.25',''),('1.50','-1.50')])
def test_mufg_rejects_identity_units_dates_and_amounts(old, new):
    with pytest.raises(ValueError):
        parse(CSV.replace(old, new).encode('cp932'), RECORD)
