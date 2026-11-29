"""Japan Customs' monthly exports to mainland China as a share of world exports."""
import calendar
import csv
import io
from datetime import date

def observations(body, country):
    table = list(csv.reader(io.StringIO(body.decode("cp932"))))
    labels, names = table[2:4]
    if country:
        column = next(i for i, name in enumerate(names) if name.strip() == country and labels[i].startswith("Exp-"))
    else:
        column = labels.index("Exp-Total")
    result = {}
    for row in table[4:]:
        if row[column].strip() and row[0]:
            y, m = map(int, row[0].split("/"))
            result[date(y,m,calendar.monthrange(y,m)[1]).isoformat()] = float(row[column])
    return result

def discover(body, row):
    row["_world_exports"] = observations(body,None)
    return row["params"]["asia_url"]

def parse(body, row):
    china = observations(body, "CHINA")
    return sorted((d, 100*china[d]/w) for d,w in row["_world_exports"].items() if w>0 and d in china)
