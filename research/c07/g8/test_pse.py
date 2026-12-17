"""G8-16 synthetic same-day PSE foreign and market tables. No real market levels."""
import datetime as dt
import io
from types import SimpleNamespace

import pytest

from asiaflows import build as b, sources as s
from scripts.deskpack import deskpack

DAY = dt.date.fromisoformat(str(20261217))
FRI = DAY-dt.timedelta(days=(DAY.weekday()-4)%7)
WEEK = FRI.isocalendar()[:2]
D = dt.timedelta(days=1)


def tables(day, full):
    index = "2.00 2.00 1.00 1.00 (1.00) (50.00)"
    fx = "300 700 (400) 1,000 25.00" if full else "(400) 1,000 25.00"
    market = "40 1,800,000 8 10 200,000 2 50 2,000,000 10" if full else "50 2,000,000 10"
    return f"{day:%d-%b-%y} {index} {fx}\n{day:%d-%b-%y} {market}"


@pytest.mark.parametrize("full", [False,True])
def test_unit_date_activity_and_unique_rows(full):
    def parse(text):
        return s.parse_pse(text,*WEEK,include_cash=True)[0][str(FRI)]
    text = tables(FRI, full)
    assert parse(text) == dict(foreign=-400,total=1000,_cash=2000)
    first, second = text.splitlines()
    variants = [first, text+"\n"+second, text+"\n"+first,
                first+"\n"+tables(FRI-D,full).splitlines()[-1],
                "Daily Foreign Transactions (in million Php)\n"+text,
                text.replace("25.00","25.01"), text.replace("2,000,000","2,000"),
                text.replace("(400)","(1,001)"), text.replace("(400)","(400"), text.replace("25.00","-")]
    if full:
        variants += [text.replace("1,800,000","1,700,000"), text.replace("300 700","330 670")]
    for variant in variants:
        assert "_cash" not in parse(variant)


def test_pse_weekly_cutoff_publication_and_no_carried_turnover(monkeypatch):
    days = list(b.weekdays(FRI-9*D, FRI))
    def fetch(*args):
        raw = {}
        for d in days:
            raw.update(s.parse_pse(tables(d,True), *d.isocalendar()[:2], include_cash=True)[0])
        return {"ph":raw},{},[],{"PHP":dict.fromkeys(raw,50)}, {}, {}
    t = dt.datetime.combine(DAY, dt.time(16), b.SGT)
    spec = next(s for s in b.SERIES if s["id"]=="ph_foreign")
    monkeypatch.setattr(b,"SERIES",[spec])
    monkeypatch.setattr(b,"fetch_all",fetch)
    monkeypatch.setattr(b,"now_sgt",lambda:t)
    doc, state, _ = b.build({})
    p = doc["series"][0]
    assert p["as_of"] == p["expected"] == str(FRI)
    assert p["cash_share"][0]["windows"][1]["share"] == -.2 and "_cash" not in str(state)
    assert all(set(row)=={"total","foreign"} for row in state["raw"]["ph"].values())
    due = dt.datetime.fromisoformat(p["cash_expires_at"])
    assert due.date() == FRI+7*D and due.hour == 19
    assert b.next_cash_print("ph", FRI-D, {str(FRI)}) == p["cash_expires_at"]
    monkeypatch.setattr(deskpack,"get",lambda *a,**kw:doc)
    assert f"PSE {FRI} -20.000%" in deskpack.asia_cash(DAY,t)
    t = due-dt.timedelta(minutes=1)
    doc,_,_ = b.build({})
    assert "PSE" in deskpack.asia_cash(t.date(),t)
    assert "PSE" not in deskpack.asia_cash(t.date(),due)
    assert b.expected_asof("ph",due,set()) == due.date()
    # A bare date at the weekly cutoff can be a corrupt row. It cannot make the
    # preceding Thursday's ratio current without official closure evidence.
    def blank_tail(*args):
        raw, _, months, fx, errors, backlog = fetch()
        raw["ph"].pop(str(FRI))
        return raw, {"ph":[str(FRI)]}, months, fx, errors, backlog
    t = dt.datetime.combine(FRI, dt.time(22), b.SGT)
    monkeypatch.setattr(b,"fetch_all",blank_tail)
    assert "cash_share" not in b.build({})[0]["series"][0]


@pytest.mark.parametrize("full", [False,True])
def test_pse_week_reads_both_pdf_layouts(monkeypatch, full):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    pdf = PdfWriter()
    page = pdf.add_blank_page(width=720,height=120)
    font = DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),
                             NameObject("/BaseFont"):NameObject("/Helvetica")})
    page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"):font})
    stream = DecodedStreamObject()
    lines = ["Daily Foreign Transactions (in Thousand Php)", *tables(FRI,full).splitlines()]
    text = " T* ".join(f"<{line.encode().hex()}> Tj" for line in lines)
    stream.set_data(f"BT /F1 9 Tf 10 90 Td 15 TL {text} ET".encode())
    page[NameObject("/Contents")] = stream
    data = io.BytesIO()
    pdf.write(data)
    result = SimpleNamespace(content=data.getvalue(),status_code=200,raise_for_status=lambda:None)
    monkeypatch.setattr(s.requests,"get",lambda *a,**kw:result)
    rows, _ = s.pse_week(*WEEK)
    assert rows[str(FRI)] == dict(foreign=-400,total=1000,_cash=2000)
