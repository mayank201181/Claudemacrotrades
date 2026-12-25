"""Taiwan PMI and NMI from the workbook on the Chung-Hua Institution page. Network free."""
import io
from pathlib import Path
import sys
import zipfile

import pytest

sys.path[:0] = [str(Path(__file__).parents[1] / "countries" / p) for p in ("", "mod")]
import detail_tw as tw  # noqa: E402

PAGE = """<a href="/files/12/PMI-Adjusted.xlsx">PMI Historical Data (Seasonally Adjusted)</a>
<a href="/files/12/PMI-Unadjusted.xlsx">PMI Historical Data (Seasonally Unadjusted)</a>
<a href="/news">NMI Historical Data</a>"""
MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def row(file):
    return dict(url="https://publisher.test/en/", params=dict(file=file, sheet="Taiwan NMI", label="New Orders"))


def workbook():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{MAIN}" xmlns:r="{REL}"><sheets>'
                   '<sheet name="Taiwan NMI" r:id="r1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="r1" Target="worksheets/s.xml"/></Relationships>')
        z.writestr("xl/worksheets/s.xml", f'<worksheet xmlns="{MAIN}"><sheetData><row><c r="A1" t="n"/>'
                   '<c r="B1" t="inlineStr"><is><t>New\nOrders</t></is></c></row>'
                   '<row><c r="A2"><v>46296</v></c><c r="B2"><v>51.5</v></c></row></sheetData></worksheet>')
    return out.getvalue()


def test_the_named_workbook_is_taken_whatever_its_address():
    assert tw.discover(PAGE.encode(), row("PMI Historical Data (Seasonally Adjusted)")) == \
        "https://publisher.test/files/12/PMI-Adjusted.xlsx"
    with pytest.raises(ValueError):
        tw.discover(PAGE.encode(), row("NMI Historical Data"))      # a link that is not a workbook


def test_headers_written_as_inline_text_are_read():
    assert tw.parse(workbook(), row("")) == [("2026-10-31", 51.5)]
