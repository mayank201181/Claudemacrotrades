"""INSEE Enquête Emploi release and its actual weekly hours table."""
import calendar
from datetime import date
import html
import io
import re
from urllib.parse import urljoin
import zipfile
from fiscal_xlsx import rows


def discover(content, row):
    html_text = content.decode()
    section = html_text.split('id="titre-tauxChomage"', 1)[1].split('<h2', 1)[0]
    link = re.search(r'<a\b[^>]*href="([^"]+)"[^>]*data-i18n="tableau-bord-prochaine-parution"', section)
    if link is None:
        raise ValueError("INSEE unemployment release link missing")
    return urljoin(row['url'], html.unescape(link.group(1)))


def discover_second(content, row):
    links = set(re.findall(r'href="(/fr/statistiques/fichier/\d+/Chomage_[^"]+\.zip)"', content.decode(), re.I))
    if len(links) != 1:
        raise ValueError("Expected one unemployment and labour survey data archive")
    return urljoin(row['url'], links.pop())


def parse(content, row):
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        member, = [s for s in archive.namelist() if s.lower().endswith('_sl_indicateurs.xlsx')]
        sheet = rows(archive.read(member), 'Tab9')
    labels = next(r for r in sheet if any(re.fullmatch(r'\d{4}T[1-4]', x) for x in r.values()))
    line = next(r for r in sheet if r.get('A') == "Nombre moyen d'heures travaillées")
    points = []
    for col, period in labels.items():
        match = re.fullmatch(r'(\d{4})T([1-4])', period)
        if match is None or not line.get(col):
            continue
        year = int(match[1])
        month = int(match[2]) * 3
        points.append((date(year, month, calendar.monthrange(year, month)[1]).isoformat(), float(line[col])))
    return points
