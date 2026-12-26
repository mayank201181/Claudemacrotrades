"""Day-26 history. Separate actual dated poll records from final-poll proxies."""
from hashlib import sha256
import json
from urllib.request import Request, urlopen

import pandas as pd
from engine import KEY, SIMPLE, bin_id, design, predict, score
from inputs import CACHE, TABLES, NOW, information, write

SNAPS = (
    ("2026-09-25T16:44:06Z","aa2b56a8a0d0f1ba86437793666c4a213aa8adc9",
     "a80cb33a325f810d018695bffe517ab46d2c6eebdfddc801dfe6199574f6200c"),
    ("2026-11-25T04:33:40Z","6d7e5968f31f7f2c0c6a1dcb170869f2b0a58b68",
     "9004c95dc74004a07e334b6860368406c2a5f5a576be4350acf8b10a3df4ba0b"))


def archived():
    rows = []
    for stamp,rev,digest in SNAPS:
        dt = stamp[:10]
        url = ("https://api.github.com/repos/gunluk-raporlar/borsa-raporlari/contents/"
               f"data/ekonomik-takvim/{dt}.json?ref={rev}")
        path = CACHE/(dt+".json")
        if not path.exists():
            path.write_bytes(urlopen(Request(url,headers={"Accept":"application/vnd.github.raw+json"}),
                                     timeout=45).read())
        data = path.read_bytes()
        assert sha256(data).hexdigest()==digest
        for r in json.loads(data):
            if r["olay"] not in ("ISM Manufacturing PMI","ISM Services PMI") or r["tahmin"] is None:
                continue
            assert r["gercek"] is None
            rows.append(dict(month=stamp[:7],snapshot=stamp,release_date=r["tarih"],poll=r["tahmin"],
                             target="M" if "Manufacturing" in r["olay"] else "S",source=url,sha256=digest))
    # Another provider at the same early information point. Do not pool
    # the two quotes as independent target observations.
    rev = "9e4279880a12e92cc208668b8a6d47f30fbff4a3"
    digest = "914436b40bb3a0e5af0ad14f8f46b7dc61b4d3651382d3f8ed480e0fab130b27"
    url = ("https://api.github.com/repos/QuarkFX/forex-economic-calendar/contents/"
           "output/myfxbook_21days.json?ref="+rev)
    path = CACHE/"mfb-2026-11-26.json"
    if not path.exists():
        path.write_bytes(urlopen(Request(url,headers={"Accept":"application/vnd.github.raw+json"}),
                                  timeout=45).read())
    data = path.read_bytes()
    assert sha256(data).hexdigest()==digest
    rec = json.loads(data)
    for e in rec["events"]:
        if e["id"] in ("mfb_317681","mfb_317837"):
            assert not e["actual"]
            rows.append(dict(month="2026-11",snapshot=rec["updated_at"],release_date=e["date"],
                             poll=float(e["forecast"]),target="M" if e["id"]=="mfb_317681" else "S",
                             source=url,sha256=digest))
    return rows


def dated(base,data,fits,history):
    x = information(data["first"],"snapshot")
    output = []
    for r in archived():
        key = (r["target"],r["month"])
        b = base.loc[[key]].copy()
        assert str(b.release_utc.iloc[0].date()) == r["release_date"]
        assert pd.Timestamp(r["snapshot"]) <= pd.Timestamp(r["month"]+"-26T03:45Z")
        b["consensus"] = r["poll"]
        xx,_ = design(b,x)
        f = predict(xx,fits[(fits.vintage=="first")&(fits.year==b.year.iloc[0])]).iat[0]
        h = b.sd.iloc[0]/2
        actual = b.actual.iloc[0]
        output.append(dict(**r,forecast=f,threshold=h,side=int(f>h)-int(f< -h),
                           actual=actual,error=actual-r["poll"],final_ff=base.at[key,"consensus"]))
    write(pd.DataFrame(output),"early_polls")
    early_tables(data,history,"early_history")


def early_tables(data, history, name):
    # Also require exactly the currently reported survey names and flash.
    rows = []
    for v, frame in data.items():
        available = information(frame,"snapshot").actual.unstack("key").notna()
        early = history[(history.stage=="snapshot") & (history.vintage==v) & (history.year>=2010)]
        for t in ("M","S"):
            use = available.loc[t]
            keys = [k for k in use if "." not in k]
            same = use[keys].eq(use.loc[NOW,keys]).all(axis=1)
            for model,g in early[early.target==t].groupby("model"):
                band = g.loc[g.month==NOW,"band"].iat[0]
                hist = g[g.surprise.notna()]
                for label, subset in [("day26",hist),("same_headlines", hist[hist.month.isin(same[same].index)])]:
                    for matched in [False,True]:
                        z = subset[subset.band==band] if matched else subset
                        rows.append(dict(vintage=v,target=t,model=model,scope=label,same_band=matched,
                                         today_band=band,**score(z)))
    write(pd.DataFrame(rows),name)
