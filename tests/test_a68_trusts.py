"""Synthetic payloads only. Assert units, class identity and data integrity."""
from io import BytesIO
import json

from openpyxl import Workbook
import pytest

from flows.trusts import parse


def test_amova_export_prices_and_cash():
    header = 'インデックスファンドNASDAQ100（アメリカ株式）\n基準日,基準価額（円）,前日比（円）,分配金（税引前）（円）,純資産総額（億円）,基準価額（税引前分配金再投資ベース）（円）\n'
    body = '2026-11-02,1000,,,1.0,1000\n2026-11-04,970,-30,30,0.97,1000\n'
    fund = {'issuer':'amova_trust', 'currency':'JPY', 'code':'645013'}
    q = parse((header+body).encode('utf-8-sig'), fund)
    assert (q.tr.pct_change().iloc[1], q.assets.iloc[1], q.cash.iloc[1]) == (0,97000000,30)
    with pytest.raises(ValueError):
        parse((header+body).encode(), dict(fund, code='645067'))
    with pytest.raises(ValueError):
        parse((header+body+body).encode(), fund)
    with pytest.raises(ValueError):
        parse((header+body).replace('億円', '百万円').encode(), fund)


def test_sumitomo_series_must_share_valuation_dates():
    fund = {'issuer':'smdam','currency':'JPY','code':'0001'}
    nav = [['2026-11-02',100], ['2026-11-04',101]]
    assets = [['2026-11-02',10], ['2026-11-04',11]]
    def page(positions):
        blob = json.dumps([nav,nav,positions,[]])
        return ("""<link rel="canonical" href="https://www.smd-am.co.jp/fund/0001/">
         純資産総額 百万円 再投資基準価額 <script>window.chart = JSON.parse('"""+blob+"');</script>").encode()
    assert parse(page(assets),fund).assets.iloc[-1] == 11000000
    with pytest.raises(ValueError):
        parse(page(assets[:1]),fund)
    with pytest.raises(ValueError):
        parse(page(assets),dict(fund,currency='USD'))
    with pytest.raises(ValueError):
        parse(page(assets),dict(fund,code='0099'))


def test_ssga_japan_book_validates_units_and_capital():
    fund = {'issuer':'ssga_jp','currency':'JPY','code':'999X'}
    def payload(total):
        wb = Workbook()
        tab = wb.active
        tab.title = 'navhist'
        for row in [['ファンド','Synthetic'],['ティッカー','999X'],['基準通貨','JPY'],[],
                    ['基準日','基準価額','発行済受益権口数','純資産総額'],
                    ['2026年11月04日',120,40,total],['2026年11月02日',100,30,3000],
                    ['Issuer notice']]:
            tab.append(row)
        b = BytesIO()
        wb.save(b)
        return b.getvalue()
    q = parse(payload(4800),fund)
    assert (q.shares.diff()*q.nav).iloc[-1] == 1200
    with pytest.raises(ValueError):
        parse(payload(3200),fund)
    with pytest.raises(ValueError):
        parse(payload(4800),dict(fund,code='998X'))
