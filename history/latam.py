"""Official reference fixings for same-date checks only. Never fill an NY session."""
from datetime import date
from html import unescape
import json
import re
from hybrid.transport import get_bytes


def _sii(year):
    url = f"https://www.sii.cl/valores_y_fechas/dolar/dolar{year}.htm"
    html = unescape(get_bytes(url, timeout=20).decode("latin1"))
    if "Dólar Observado" not in html or f"año {year}" not in html:
        raise ValueError("SII fixing or year mismatch")
    # Monthly panels are newest first. Only the annual grid has calendar columns.
    table = re.findall(r"<table\b[^>]*>(.*?)</table>", html, re.I | re.S)[-1]
    rows = []
    for line in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.I | re.S):
        cells = re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", line, re.I | re.S)
        rows.append([re.sub("<[^>]+>", "", cell).strip() for cell in cells])
    if rows[0][1:] != "Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic".split() or len(rows) < 32:
        raise ValueError("SII annual grid changed")
    for day, row in enumerate(rows[1:32], 1):
        if len(row) != 13 or row[0] != str(day):
            raise ValueError("SII daily row changed")
        for month, cell in enumerate(row[1:], 1):
            if cell and cell != "-":
                yield date(year, month, day), float(cell.replace(".", "").replace(",", "."))


def _trm():
    # Only VIGENCIADESDE, never duplicate a quote over its validity window.
    records = json.loads(get_bytes("https://www.datos.gov.co/resource/32sa-8pi3.json?$limit=25000", timeout=25))
    if not isinstance(records, list) or len(records) >= 25000:
        raise ValueError("TRM response missing or truncated")
    for row in records:
        if row["unidad"] != "COP":
            raise ValueError("TRM unit mismatch")
        yield date.fromisoformat(row["vigenciadesde"][:10]), float(row["valor"])


def closes(symbol, start, end):
    if symbol == "USDCLP":
        pairs = (item for y in range(start.year, end.year + 1) for item in _sii(y))
    elif symbol == "USDCOP":
        pairs = _trm()
    else:
        raise ValueError("Unknown fixing")
    return {day.isoformat(): v for day, v in pairs if start <= day <= end and day.weekday() < 5 and v > 0}
