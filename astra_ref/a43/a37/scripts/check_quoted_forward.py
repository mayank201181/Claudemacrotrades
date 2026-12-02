"""Online validation of estimated three-month GBP/USD carry against a London outright."""
import io
import json
from pathlib import Path
import numpy as np
import pandas as pd
from hps.basis import fx_forward_factor
from scripts.fetch_basis import BOE, CACHE, get

ROOT = Path(__file__).resolve().parents[1]
URL = BOE.replace("XUDLJYD,XUDLSFD,XUDLADD,XUDLCDD,XUDLUSS","XUDLDS3,XUDLUSS")
NOTES = "https://www.bankofengland.co.uk/statistics/details/further-details-about-us-dollar-forward-premium-discount-rates-sterling-against-us-dollar-data"

def main():
    CACHE.mkdir(exist_ok=True)
    quoted = pd.read_csv(io.BytesIO(get(URL,"quoted_forward.csv")),index_col="DATE",parse_dates=True).dropna()
    asof = pd.Timestamp(json.loads((ROOT/"audit_config.json").read_text())["asof"])
    quoted = quoted.loc[asof-pd.DateOffset(years=10):asof]
    rates = pd.read_csv(ROOT/"data/rates.csv",index_col=0,parse_dates=True)
    # The source is a calendar-three-month London midpoint. Approximate its
    # actual FX delivery lag and business-day convention by a 3m date offset.
    factor = fx_forward_factor("GBPUSD",quoted.index,quoted.index+pd.DateOffset(months=3),rates)
    quoted_factor = (quoted["XUDLDS3"]/quoted["XUDLUSS"]).to_numpy()
    valid = np.isfinite(factor) & np.isfinite(quoted_factor)
    days = quoted.index[valid]; model = factor[valid]; market=quoted_factor[valid]
    summary = []
    for period,mask in [("all",np.ones(len(days),dtype=bool))]+[(str(y),days.year==y) for y in sorted(set(days.year))]:
        error = 1e4 * (model[mask]-market[mask])
        summary.append(dict(period=period,asset="GBPUSD",tenor="3 calendar months",first=days[mask].min().date(),
              last=days[mask].max().date(),n=int(mask.sum()),median_signed_error_spot_bp=np.median(error),
              median_abs_error_spot_bp=np.median(np.abs(error)),p95_abs_error_spot_bp=np.quantile(np.abs(error),.95),
              rmse_spot_bp=np.sqrt(np.mean(error**2)),carry_sign_match=np.mean(np.sign(model[mask]-1)==np.sign(market[mask]-1)),
              model="flat DFF/SONIA ACT/365F from trade date; spot-lag/business-day delivery and FX basis omitted",
              benchmark="London reported 3m outright XUDLDS3 divided by same-date XUDLUSS",url=URL,notes=NOTES))
    df=pd.DataFrame(summary)
    df.to_csv(ROOT/"quoted_forward_check.csv",index=False,float_format="%.12g")
    print(df.iloc[0,:10].to_string())

if __name__=="__main__":
    main()
