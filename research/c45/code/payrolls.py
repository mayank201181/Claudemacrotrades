"""Independently check the contemporaneous US co-release used in attribution."""
from io import BytesIO
from zipfile import ZipFile
import re
import pandas as pd
from openpyxl import load_workbook
from design import C,I,T,save,offset


def build():
    # The source workbook's modified field has a date without a time. Skip
    # the metadata in memory only. Worksheet values and their file stay intact.
    f=BytesIO()
    with ZipFile(C/"philly.xlsx") as src,ZipFile(f,"w") as tmp:
        for part in src.namelist():
            if part!="docProps/core.xml":
                tmp.writestr(part,src.read(part))
    book=load_workbook(f,read_only=True,data_only=True)
    rows=book["employ"].iter_rows(values_only=True)
    headers=next(rows)
    last=None
    out=[]
    for row in rows:
        p=row[0].replace(":","-")
        if p>="2006-12":
            for j in range(1,len(row)):
                if isinstance(row[j],(int,float)) and isinstance(last[j],(int,float)):
                    vintage=headers[j]
                    year,month=map(int,re.findall(r"\d+",vintage))
                    when=f"{2000+year:04d}-{month:02d}"
                    out.append(dict(period=p,first_available_column=vintage,vintage_month=when,
                                    normal_lag=when==offset(p,1),first_vintage_change=row[j]-last[j],
                                    latest_in_file=row[-1]-last[-1]))
                    break
        last=row
    book.close()
    d=pd.read_csv(I/"indicators.csv").query("series=='nfp'")
    g=d[["period","time_utc","actual","consensus"]].merge(pd.DataFrame(out),on="period",how="outer")
    g["ff_less_first_vintage"]=g.actual-g.first_vintage_change
    g["ff_less_latest"]=g.actual-g.latest_in_file
    save(g,T/"nfp_first_check.csv")


if __name__=="__main__":
    build()
