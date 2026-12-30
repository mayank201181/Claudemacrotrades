"""Consolidate cutoff checks separately from the raw file range."""
import json
import sys
import pandas as pd
from common import ROOT, CACHE

oil = ('y_CL=F_','y_BZ=F_','y_JPY=X_','y_INR=X_', 'y_KRW=X_', 'y_GC=F_',
       'y_ZN=F_', 'y_^KS11_', 'y_^N225_', 'y_^OVX_', 'y_CLG27.', 'y_BZG27.', 'as_', 'brent_old',
       'ecb_INR','ecb_KRW','ecb_JPY', 'TFF_043602','TFF_097741','TFF_240743','US2Y','m1_USDJPY',
       'tff_', 'cftc_', 'OANDA_USDJPY', 'Brent_Oil', 'eia42675','ECB_FX.csv')


def collect(only_oil=False):
    for ext, name in [('.audit','market_dates'),('.json','source_receipts')]:
        rows=[]
        for path in sorted(CACHE.glob('*'+ext)):
            if only_oil and not path.name.startswith(oil):
                continue
            if ext=='.json' and not path.with_suffix('').exists():
                continue
            record = json.loads(path.read_text())
            if ext=='.json' and 'sha256' not in record:
                continue
            rows.append({'key':path.name[:-len(ext)],**record})
        df = pd.DataFrame(rows)
        if ext=='.audit':
            df['days_before_Dec24'] = (pd.Timestamp('2026-12-24')-pd.to_datetime(df['last'],errors='coerce')).dt.days.clip(lower=0)
        df.to_csv(ROOT/'data'/f'{name}.csv',index=False,lineterminator='\n')


if __name__=='__main__':
    collect('--oil' in sys.argv)
