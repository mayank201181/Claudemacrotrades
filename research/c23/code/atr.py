"""Exit ATR. A simple 14-session mean, independent of the MACD Wilder scale."""
import numpy as np
import pandas as pd

from panel import ROOT, WORK, load, write


def components(frame):
    """An incomplete run of true ranges requires the change-based stand-in."""
    c, hi, lo = frame.close, frame.high, frame.low
    prev = c.shift().where(frame.block == frame.block.shift())
    valid = (hi > lo) & (hi >= c) & (lo <= c) & prev.notna()
    tr = (np.maximum(hi, prev)-np.minimum(lo, prev)).where(valid)
    real = tr.rolling(14).mean()
    absolute = (c-prev).abs().rolling(14).mean()
    ratio = (real/absolute.where(absolute > 0)).where(frame.date >= "2006-01-01")
    return real, absolute, ratio


def calibrate(frames, meta, save=True):
    """Full since-2006 calibration per §7. No outcome or return is used."""
    paired = {m: components(x)[2].dropna() for m, x in frames.items()}
    own = pd.Series({k: value.median() if len(value) else np.nan for k, value in paired.items()})
    fallback = own.groupby(meta.asset_class).median().to_dict()
    if any(k in set(meta.asset_class) for k in ("Rates", "Curve")):
        # Same asset family. Only benchmark OHLC series calibrate these ratios.
        rate = pd.read_csv(ROOT / "rates_atr.csv")
        rate_ratio = rate.ratio.median()
        for klass in ("Curve", "Rates"):
            fallback[klass] = rate_ratio
    folder = WORK / "atr"
    folder.mkdir(exist_ok=True, parents=True)
    rows = []
    for market, frame in frames.items():
        klass = meta.loc[market, "asset_class"]
        real, absolute, _ = components(frame)
        ratio = own[market]
        method = "own"
        if not np.isfinite(ratio):
            method = ("rates_class" if klass in ("Curve", "Rates") else klass+"_class")
            ratio = fallback[klass]
        if not np.isfinite(ratio) or ratio <= 0:
            raise ValueError(f"No usable ATR calibration for {market}")
        proxy = absolute*ratio
        frame["atr"] = real.fillna(proxy)
        frame["is_proxy"] = real.isna() & proxy.notna()
        frame["proxy_atr"] = proxy
        if save:
            pd.DataFrame(dict(date=frame.date, atr=frame.atr, is_proxy=frame.is_proxy.astype(int),
                              ratio=ratio, method=method, proxy_atr=proxy)).to_csv(
                                  folder/(market+".csv"), index=False)
        freq = paired[market]
        rows.append(dict(market=market, asset_class=klass, start=frame.date.iloc[0].date(),
                         source=meta.loc[market, "source"], end=frame.date.iloc[-1].date(),
                         method=method, ratio=ratio, calibration_start=frame.date.loc[freq.index[0]].date()
                         if len(freq) else "", paired_sessions=len(freq),
                         real_sessions=real.count(), proxy_sessions=frame.is_proxy.sum(),
                         unavailable=frame.atr.isna().sum(), latest_proxy=bool(frame.is_proxy.iat[-1])))
    if save:
        pd.DataFrame(rows).to_csv(ROOT/"atr_calibration.csv", index=False, float_format="%.10g")
    return rows


if __name__ == "__main__":
    m = pd.read_csv(ROOT / "data_sources.csv").set_index("market")
    m = m[m.status.isin(["use", "range_only"])]
    calibrate({k: load(k, r) for k, r in m.iterrows()}, m)
