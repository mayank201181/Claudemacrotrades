"""South African Reserve Bank release-vintage quarterly current account."""
import calendar
import datetime as dt
import json
import re
import fiscal_xlsx

def discover(content,row):
    dates=[dt.date.fromisoformat(x["Period"][:10]) for x in json.loads(content) if x.get("Value") is not None and x.get("Timeseries","").startswith("Current account balance (R millions, seasonally adjusted at annual rate)")]
    last=max(dates)
    year,month=divmod(last.year*12+last.month-1+3,12)
    name=calendar.month_name[month+1]
    return row["params"]["release_template"].format(year=year,month=name)

def parse(content,row):
    if row["params"].get("api"):
        # The release workbook is not posted for every quarter (none for Q3 2026), the API is.
        points={x["Period"][:10]:float(x["Value"])/1000 for x in json.loads(content) if x.get("Value") is not None and x.get("Timeseries","").startswith("Current account balance (R millions, seasonally adjusted at annual rate)")}
        if not points:raise ValueError("No quarterly current account observations")
        return sorted(points.items())
    rows=fiscal_xlsx.rows(content,"Quarterly")
    dates=next(r for r in rows if r.get("B","").strip()=="R millions, seasonally adjusted and annualised")
    levels=next(r for r in rows if r.get("B","").strip()=="Current account balance")
    out=[]
    for col,code in dates.items():
        if not re.fullmatch(r"\d{4}0[1-4]",code) or not levels.get(col):continue
        year,month=int(code[:4]),3*int(code[-1]);out.append((dt.date(year,month,calendar.monthrange(year,month)[1]).isoformat(),float(levels[col])/1000))
    if not out:raise ValueError("No quarterly current account observations")
    return sorted(out)
