from common import get
import pandas as pd,io
PH='https://raw.githubusercontent.com/luissito-analytics/Philippine-Business-Cycle-Macroeconomics-Analytics/b67acb029e7a155ed5b235ce9603257e40293946/data/raw/bsp/gir%20-%20Gross%20International%20Reserves.xls'
ID='https://raw.githubusercontent.com/Rlvtick/Macroeconomics_Insights/c309187dff759722d1edc53a9dc241c143566e0e/Cadangan%20Devisa/cadangan%20devisa_databoks.xlsx'
def reserve_sets(india):
    book=pd.ExcelFile(io.BytesIO(get(PH,'t06res_PH')))
    gir={}
    for sheet,year,row in [('1994-2012',1994,17),('2013 - present',2013,16)]:
        a=book.parse(sheet,header=None)
        assert str(a.iloc[row,1]).strip().startswith(('GIR','Gross International'))
        for j in range(5,len(a.columns),13):
            for i in range(12):
                if j+i>=len(a.columns): continue
                month=pd.Period(f'{year}-{i+1:02d}',freq='M')
                assert str(a.iloc[5,j+i])[:3]==month.strftime('%b'),(year,j,i,a.iloc[5,j+i])
                gir[month]=float(a.iloc[row,j+i])
            year+=1
    idr=pd.read_excel(io.BytesIO(get(ID,'t06res_ID')))
    idr.index=pd.to_datetime(idr.date).dt.to_period('M')
    assert idr.index.is_unique
    return dict(INR=india,PHP=pd.Series(gir),IDR=idr.value)
