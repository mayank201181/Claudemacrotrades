"""Quarter-end French employment estimates covering both employees and the self-employed."""
import calendar,re,html
from datetime import date
from urllib.parse import urljoin
from fiscal_xlsx import rows
def discover(body,row):
    section=body.decode().split('id="titre-emploiSalarie"',1)[1].split('<h2',1)[0]
    link=re.search(r'<a\b[^>]*href="([^"]+)"[^>]*data-i18n="tableau-bord-prochaine-parution"',section)
    if not link:raise ValueError('INSEE employment dashboard no longer links the labour release')
    return urljoin('https://www.insee.fr',html.unescape(link[1]))
def discover_second(body,row):
    links=set(re.findall(r'href="(/fr/statistiques/fichier/\d+/[^"]+_ETE\.xlsx)"',body.decode(),re.I))
    if len(links)!=1:raise ValueError('Quarterly comprehensive employment workbook unavailable; retain last good figure')
    return urljoin('https://www.insee.fr',links.pop())
def parse(body,row):
    table=rows(body,'glissement trim en milliers')
    line=next(r for r in table if r.get('D','')=='Emploi total (salarié et non salarié)')
    points=[]
    for col,period in table[0].items():
        m=re.fullmatch(r'T([1-4]) (\d{4})',period);v=line.get(col)
        if not m or not v or v in ('nd','n.d.','…'):continue
        try:n=round(float(v)*1000)
        except ValueError:continue
        year=int(m[2]);month=int(m[1])*3;points.append((date(year,month,calendar.monthrange(year,month)[1]).isoformat(),n))
    return sorted(points)
