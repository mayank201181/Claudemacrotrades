"""C17 C9. All trade figures, HTML, XML and HWPX fixtures are synthetic."""
import datetime as dt
import io
import json
from zipfile import ZipFile

import pytest

from altdata.sources import customs as c
from altdata.sources import jp_flash as jp
from altdata.sources import kcs_flash as kcs
from altdata.sources import kr_exports as kr

D = dt.date
JAN = D(2026, 1, 10)
DEC = D(2025, 12, 10)


def kcs_page(day, key="a", amount=14300, reported="10.0% 증가"):
    stamped = day + dt.timedelta(days=1)
    daily = f"조업일수 [(’{(day.year-1)%100}) 5.0 일, (’{day:%y}) 6.5일] 고려 시 일평균 수출액 [금액] {reported}"
    month = f"당 월 ({day.month}.1.-{day.day}.)"
    return f"""<title>관세청-{day.year}년 {day.month}월 1일~{day.day}일 수출입 현황</title>
    <caption>상세보기 표</caption><th>등록일</th><td>{stamped:%Y.%m.%d}</td>
    <p>수출은 {amount//100}억 달러, 수입 110억 달러</p>(단위: 백만 달러, %)
    <tr><td>{month}</td><td>연간누계</td><td>전월</td><td>{month}</td><td>연간누계</td></tr>
    <tr><td>수 출 (전년동기대비 증감률)</td><td>10,000</td><td>600,000</td><td>13,000</td>
    <td>{amount:,} (43.0)</td><td>700,000</td></tr>
    <tr><td>수입</td><td>18,000</td><td>100,000</td><td>10,000</td><td>11,000</td><td>200,000</td></tr>
    {daily}<p>첨부파일</p><a href="/common/nttFileDownload.do?fileKey={key*32}">release.hwpx</a>
    <a href="/common/nttFileDownload.do?fileKey={'b'*32}">release.pdf</a>"""


def annex(day, chips="△2.4", china="0.0", us="10.7"):
    def row(*cells):
        return "<hp:tr>" + "".join(f"<hp:tc><hp:t>{s}</hp:t></hp:tc>" for s in cells) + "</hp:tr>"
    interval = f"({day.month}.1.~{day.day}.)"
    header = row("수출" + interval, "수입" + interval)
    data = (f'<sec xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph">'
            f'<hp:t>{day.year}년 {day.month}월 1일 ~ {day.month}월 {day.day}일 수출입현황</hp:t>'
            '<hp:t>단위 : 백만 달러, 전년동기대비 %</hp:t>' + header
            + row(*(["주요품목", "금액", "증감률"] * 2))
            + row("반도체제조장비", "400", "42.0", "반도체", "900", "88.9")
            + row("반 도 체", "2,000", chips, "석탄", "450", "75.0")
            + header + row(*(["주요국가", "금액", "증감률"] * 2))
            + row("중 국", "4,000", china, "미국", "990", "87.6")
            + row("미 국", "2,200", us, "중국", "700", "30.3") + "</sec>")
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr("Contents/section0.xml", data)
    return buf.getvalue()


def test_kcs_daily_and_attachment(monkeypatch):
    page = kcs_page(JAN)
    assert kcs.parse(page, JAN) == (14300, 11000)
    assert kr.attachment(page) == kr.FILE + "a"*32
    monkeypatch.setattr(kr, "download", lambda url: annex(JAN))
    expected = {"daily": 10, "chips": -2.4, "china": 0, "us": 10.7}
    assert kr.metrics(page, JAN)[0] == expected
    assert kr.metrics(page.replace("[(’", "(’").replace("일]", "일)"), JAN)[0] == expected
    for bad in (page.replace("6.5일", "0일"), page.replace("(’25)", "(’24)"),
                page.replace("10.0% 증가", "△10.0% 감소"), page.replace(".-10.)", ".-20.)", 1)):
        assert "daily" not in kr.metrics(bad, JAN)[0]
    for payload in (annex(DEC), annex(JAN.replace(day=20)), b"not a zip"):
        monkeypatch.setattr(kr, "download", lambda url: payload)
        assert kr.metrics(page, JAN)[0] == {"daily": 10}


def test_kcs_split_guards():
    text, rows = kr.hwpx(annex(JAN), JAN)
    for bad in ("수입", "수출(1.1.~20.)"):
        changed = [[s if not s.startswith("수출(") else bad for s in row] for row in rows]
        assert kr.splits(text, changed, JAN) == {}
    before_country = next(i for i, row in enumerate(rows) if row[0] == "주요국가") - 1
    for bad in ([], [["수입", "수출"]], [["", "수입(1.1.~10.)", "수출(1.1.~10.)"]]):
        changed = rows[:before_country] + bad + rows[before_country + 1:]
        assert kr.splits(text, changed, JAN) == {"chips": -2.4}
    with pytest.raises(ValueError):
        kr.splits(text.replace("전년동기대비", "비중"), rows, JAN)
    with pytest.raises(ValueError):
        kr.splits(*kr.hwpx(annex(JAN, china="−100.1"), JAN), JAN)
    with pytest.raises(ValueError):
        kr.attachment(kcs_page(JAN).replace(".pdf", ".hwpx"))


@pytest.fixture
def korea(monkeypatch):
    rows = {}
    docs = {}
    for day, key, amount, reported, chips in ((JAN, "a", 14300, "10.0% 증가", "△2.4"),
                                               (DEC, "c", 11700, "△10.0% 감소", "5.1")):
        page = kcs_page(day, key, amount, reported)
        rows[day] = (*kcs.parse(page, day), page, kcs.BOARD)
        docs[kr.FILE + key*32] = annex(day, chips)
    monkeypatch.setattr(kcs, "_batch", lambda: rows)
    monkeypatch.setattr(kr, "download", docs.__getitem__)
    return rows, docs


def test_kcs_independent_comparisons(korea):
    now = dt.datetime(2026, 1, 12, tzinfo=c.SGT)
    cut = kr.fetch(10, now)
    assert cut["previous_date"] == str(DEC)
    assert [row["change"] for row in cut["stats"]] == [20, -7.5, 0, 0]
    assert "14,300" not in json.dumps(cut)
    rows, docs = korea
    docs.pop(kr.FILE + "c"*32)
    assert ["value" in v for v in kr.fetch(10, now)["stats"]] == [True, False, False, False]
    with pytest.raises(ValueError):
        kr.fetch(10, dt.datetime(2026, 1, 11, 7, 59, tzinfo=c.SGT))
    rows.pop(DEC)
    with pytest.raises(ValueError):
        kr.fetch(10, now)


def jp_xml(day, stamp, totals="4,400,000 4,000,000 10.0 3,800,000 4,000,000 -5.0 600,000 0 -"):
    def period(d):
        return f"令和 {d.year-2018}年 {d.month}月" + ("上旬" if d.day == 10 else "上中旬")
    title = f"令和 {stamp.year-2018}年 {stamp.month}月{stamp.day}日 {period(day)}分貿易統計（速報）"
    values = "".join(f"<v>{x}</v>" for x in totals.split())
    return (f'<?xml version="1.0" encoding="Shift_JIS"?><root><title>{title}</title>'
            f'<header>{period(day)} {period(day.replace(year=day.year-1))}</header>{values}</root>').encode("cp932")


def test_mof_signs_cut_units_and_revision():
    day, posted = D(2025, 12, 20), D(2026, 1, 9)
    totals = "3,800,000 4,000,000 -5.0 4,400,000 4,000,000 10.0 △600,000 0 -"
    assert jp.parse(jp_xml(day, posted, totals), day, posted) == dict(exports=-5, imports=10, balance=-600)
    for bad in (totals.replace("△", ""), totals.replace("-5.0", "5.0"), totals.replace("4,000,000", "0", 1)):
        with pytest.raises(ValueError):
            jp.parse(jp_xml(day, posted, bad), day, posted)
    for wrong, when in ((DEC, posted), (day.replace(year=2024), posted), (day, posted.replace(year=2025))):
        with pytest.raises(ValueError):
            jp.parse(jp_xml(day, posted), wrong, when)
    with pytest.raises(ValueError):
        jp.parse(b'<!DOCTYPE x><root/>', day, posted)


def test_release_calendar():
    text = """<tr><td>2025年12月（上中旬）</td><td>2026年1月9日（速報）</td><td>XML版</td></tr>
              <tr><td>2025年12月</td><td>2026年1月22日（速報）</td><td>XML版</td></tr>"""
    posted = dt.datetime(2026, 1, 9, 7, 50, tzinfo=c.SGT)
    assert jp.archive(text) == {D(2025, 12, 20): posted}
    with pytest.raises(ValueError):
        jp.archive(text.replace("XML", "PDF"))
    cal = """上旬分 上中旬分 月分 輸出確報 令和7年 (2025年) 12月分 令和7年12月25日 1月9日 1月22日
        令和8年 (2026年) 1月分 1月29日 2月6日 2月18日 2月分 2月26日 3月6日"""
    assert jp.calendar(cal)[D(2025, 12, 20)] == posted.date()
    assert jp.calendar(cal)[D(2026, 2, 10)] == D(2026, 2, 26)


@pytest.fixture
def japan(monkeypatch):
    jan20 = JAN.replace(day=20)
    days = {JAN: D(2026, 1, 29), DEC: D(2025, 12, 25), jan20: D(2026, 2, 6),
            DEC.replace(day=20): D(2026, 1, 9)}
    dates = {day: dt.datetime.combine(d, jp.CLOCK) for day, d in days.items()}
    calendar = {D(2026, 2, 10): D(2026, 2, 26), D(2026, 2, 20): D(2026, 3, 6)}
    xml = {jp.url(day): jp_xml(day, d) for day, d in days.items()}
    xml[jp.url(DEC)] = jp_xml(DEC, days[DEC], "4,000,000 4,000,000 0.0 4,400,000 4,000,000 10.0 △400,000 0 -")
    monkeypatch.setattr(jp, "_dates", lambda: (dates, calendar))
    monkeypatch.setattr(jp, "download", xml.__getitem__)
    return dates, calendar, xml


def test_mof_latest_eligible_release_and_gap(japan):
    dates, calendar, xml = japan
    now = dt.datetime(2026, 2, 5, tzinfo=c.SGT)
    latest = jp.fetch(10, now)
    assert latest["date"] == str(JAN)
    assert latest["expires_at"] == "2026-02-26T07:50+08:00"
    assert [item["change"] for item in latest["stats"]] == [10, -15, 1000]
    with pytest.raises(ValueError):
        jp.fetch(20, now)  # January 20 figures are not out, no prior Nov fixture either
    assert jp.fetch(20, now + dt.timedelta(days=2))["date"] == "2026-01-20"
    calendar.clear()
    assert jp.fetch(10, now)["expires_at"] == "2026-02-20T07:50+08:00"
    dates.pop(DEC)
    with pytest.raises(ValueError):
        jp.fetch(10, now)


def test_build_comparisons_are_optional(monkeypatch, japan, korea):
    from altdata import build
    specs = [s for s in build.SERIES if s["kind"] == "flash"]
    assert {s["id"] for s in specs} == {"kr_flash10", "kr_flash20", "jp_flash10", "jp_flash20"}
    monkeypatch.setattr(build, "SERIES", specs)
    doc, summary = build.build(today=D(2026, 2, 9))
    assert doc["errors"] == ["kr_flash20"] and not doc["alerts"]
    assert "USD YoY (Δ vs 2025-12-10) · Exports/workday +10.0% (+20.0pp)" in summary
    assert "To China +0.0% (+0.0pp)" in summary
    assert "Net +600.0 JPY bn (+1000.0bn)" in summary
    out = json.dumps(doc, allow_nan=False)
    assert all(needle not in out for needle in ("<tr>", "15,000", "4,400,000", ".hwpx", "fileKey="))
    spec = next(s for s in specs if s["id"] == "jp_flash10")
    due = dt.datetime(2026, 2, 26, 7, 50, tzinfo=c.SGT)
    before = due - dt.timedelta(minutes=1)
    assert build.one(spec, due.date(), before)["state"] == "current"
    assert build.one(spec, due.date(), due)["state"] == "STALE by 1 days"


def test_health_rechecks_release_clock(korea):
    from altdata import build
    from scripts.desk_health import alt_tab
    spec = next(s for s in build.SERIES if s["id"] == "kr_flash10")
    built = dt.datetime(2026, 2, 11, 6, 15, tzinfo=c.SGT)
    result = build.one(spec, built.date(), built)
    panel = dict(id=spec["id"], kind=spec["kind"], as_of=str(JAN), **result)
    doc = dict(series=[panel], built_at=built.isoformat())
    expiry = dt.datetime.fromisoformat(panel["latest"]["expires_at"])
    assert alt_tab(doc, expiry - dt.timedelta(seconds=1))["status"] == "ok"
    warned = alt_tab(doc, expiry.astimezone(dt.timezone.utc))
    assert warned["status"] == "warn" and warned["repair"] is None
    assert warned["stale"] == ["kr_flash10 2026-01-10"]
    for broken in ({"expires_at": None}, {"expires_at": "2029-01-04T08:00+08:00"},
                   {"released_at": expiry.isoformat()}, {"date": "2026-01-20"}):
        bad = dict(panel, latest={**panel["latest"], **broken})
        assert alt_tab(dict(doc, series=[bad]), built)["status"] == "warn"


def test_smoke_check(monkeypatch, japan, korea, capsys):
    from research.c17.customs_check import check
    rows, docs = korea
    for month, key in ((JAN, "d"), (DEC, "e")):
        day = month.replace(day=20)
        page = kcs_page(day, key)
        rows[day] = (*kcs.parse(page, day), page, kcs.BOARD)
        docs[kr.FILE + key*32] = annex(day)

    class History:
        def __init__(self, end):
            self.index = [JAN.replace(day=end)]

    monkeypatch.setattr(kcs, "fetch", lambda end, side: History(end))
    now = dt.datetime(2026, 2, 9, 10, tzinfo=c.SGT)
    assert check(now)
    assert capsys.readouterr().out.count(" OK ") == 4
    docs.clear()
    assert not check(now)
    assert "missing ['china', 'chips', 'us']" in capsys.readouterr().out
