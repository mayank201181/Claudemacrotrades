"""Independent policy calendars for the FX study. Check calendar coverage before any join to FX."""
from io import BytesIO
import pandas as pd
import numpy as np

from common import blob, INPUTS, D, END
from market import bis, get

MAIN = "615082a77a5d25da468872cf380563243a3119c9"
RAW = "https://raw.githubusercontent.com/"
COPOM = RAW + "ajdavidl/corpus-atas-copom/663ad0c2d38dd288f3c36b28788ebd20d339e767/"
MEX = (RAW + "jimenagomezm/indice_incertidumbre_mexico/7798f98895a9b3e9bf8c0523def969ea060fb491/"
       "data/processed/banxico/banxico_anuncios_metadata.csv")
C47 = {"IN_RBI":"INR","KR_BOK":"KRW","MY_BNM":"MYR","TH_BOT":"THB","ID_BI":"IDR",
       "PH_BSP":"PHP","TW_CBC":"TWD"}
TR_PIN = "025c2d7cfbc53cb53edf6af6bdc041ce14c92955"
TR = "aniltepe/tcmb-ppk/"+TR_PIN
TREE = "https://api.github.com/repos/"+"aniltepe/tcmb-ppk/git/trees/"+TR_PIN+"?recursive=1"


def tr_archive():
    import json
    index = json.loads(get("ppk_tree.json", TREE).read_bytes())
    assert index["sha"] == TR.split("/")[-1]
    return [row["path"] for row in index["tree"] if row["path"].startswith("ppk_json/")
            and row["path"].endswith(".json")]


def turkish():
    import json
    from concurrent.futures import ThreadPoolExecutor
    months = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
    def read(f):
        if f in {"ppk_json/2008/8.json", "ppk_json/2015/DUY2015-39.json",
                 "ppk_json/2016/DUY2016-15.json", "ppk_json/2021/DUY2021-47.json"}:
            return pd.NaT   # HTTP 503
        try:
            p = get(f.replace("/", "_"), RAW+TR+"/"+f)
        except ValueError as e:
            print(str(e),flush=True)
            return pd.NaT
        date = json.loads(p.read_bytes())["date"].strip()
        if date == "20 ve 25 Haziran 2006":
            return pd.Timestamp(2006,6,20)
        try:
            day, month, year = date.split()
            return pd.Timestamp(int(year), months.index(month)+1, int(day))
        except ValueError:
            print(f, date)
            return pd.NaT
    with ThreadPoolExecutor(3) as pool:
        dates = list(pool.map(read, tr_archive()))
        assert pd.isna(dates).sum() == 4
        return pd.DatetimeIndex(dates+[pd.Timestamp(2006,6,25)]).dropna().sort_values()


def decision(c, d):
    """Rate outside the [-1,+3] effective-date band vs its ending value."""
    if c not in bis("CBPOL"):
        return "unknown", "No BIS policy series"
    if c == "IDR" and d == pd.Timestamp("2016-08-19"):
        return "unknown", "Series switch"
    x = bis("CBPOL")[c]
    before = x.loc[d-pd.Timedelta(days=8):d-pd.Timedelta(days=2)].dropna()
    after = x.loc[d+pd.Timedelta(days=1):d+pd.Timedelta(days=4)].dropna()
    if before.empty or after.empty:
        return "unknown", "Missing effective-rate boundary"
    bp = round(100*(after.iloc[-1]-before.iloc[-1]),2)
    return ("raise" if bp>0 else "cut" if bp<0 else "hold",
            f"BIS {before.index[-1].date()} to {after.index[-1].date()} {bp:+g} bp")


def calendar():
    ev = pd.read_csv(BytesIO(blob(MAIN, "research/c47_inputs/events.csv")))
    ev = ev.loc[ev.type.isin(C47)].copy()
    ev["date"] = pd.to_datetime(ev.utc, utc=True).dt.tz_convert("Asia/Singapore").dt.tz_localize(None).dt.normalize()
    tv = pd.read_csv(BytesIO(blob(INPUTS,"us_surveys/nonus_calendar_tradingview_20261226.csv")))
    tv = tv[tv.title.str.contains("Interest Rate Decision") & tv.country.isin(["KR","IN","TH"])].copy()
    tv.date = pd.to_datetime(tv.date, utc=True).dt.tz_localize(None).dt.normalize()
    out = []
    for row in ev.itertuples():
        c, d = C47[row.type], row.date
        act, reason = decision(c,d)
        extra = tv[(tv.date == d) & (tv.country == c[:2]) & tv.actual.notna() & tv.previous.notna()]
        if len(extra) == 1:
            ref = extra.iloc[0]
            bp = round(100*(ref.actual-ref.previous),2)
            label = "raise" if bp>0 else "cut" if bp<0 else "hold"
            if act != "unknown":
                assert label == act, (c,d,act,label)
            act = label
            reason = f"TradingView {ref.id} {bp:+g} bp"
        out.append((c,d,act,"C47",reason))
    for d in turkish():
        if d.year < 2011:
            act, reason = "unknown", "Earlier instrument mix"
        else:
            act, reason = decision("TRY", d)
        out.append(("TRY",d,act,"CBRT summary date",reason))
    x = pd.read_csv(get("banxico.csv",MEX),parse_dates=["publication_date"])
    for r in x.itertuples():
        act = {"ease":"cut","tighten":"raise","hold":"hold"}[r.decision]
        if r.publication_date.year < 2003:
            continue  # incomplete pre-announcement era
        out.append(("MXN",r.publication_date,act,"Banxico notice metadata",r.policy_instrument))
    cal = pd.read_csv(get("bcb_dates.csv",COPOM+"copom_dates.csv"),parse_dates=["end_date"])
    br = pd.read_csv(get("copom.csv",COPOM+"decisions.csv")).dropna(subset=["meeting"])
    assert cal.minute.diff().dropna().eq(1).all()
    br = cal.merge(br[br.meeting>=55],left_on="minute",right_on="meeting",validate="1:1")
    for r in br.itertuples():
        if r.end_date.year < 2001:
            continue  # 1998–2000 includes repeated dates and unnumbered changes
        out.append(("BRL",r.end_date,{"lower":"cut","raise":"raise","keep":"hold"}[r.decision],
                    "Copom minutes","Meeting "+str(r.minute)))
    f = pd.DataFrame(out,columns=["code","date","direction","source","remark"])
    f = f.sort_values(["code","date"])
    assert not f.duplicated(["code","date"]).any() and f.date.max() <= END
    return f


def publish():
    from market import receipt_table
    f = calendar()
    f.to_csv(D/"market_meetings.csv",index=False)
    rows = []
    for c in "PHP IDR INR KRW TWD MYR THB VND BRL MXN TRY".split():
        m = f.loc[f.code.eq(c)]
        for year in range(1995, 2027):
            dt = m.loc[m.date.dt.year.eq(year)]
            prev = m.date.diff().dt.days.reindex(dt.index)
            rows.append(dict(code=c,year=year,n=len(dt),first=dt.date.min(),last=dt.date.max(),
                             unknown=(dt.direction=="unknown").sum(),max_gap_from_previous=prev.max(),
                             gaps_over_90_days=" ".join(dt.date[prev>90].dt.strftime("%F"))))
    pd.DataFrame(rows).to_csv(D/"market_meeting_audit.csv",index=False)
    receipt_table()


if __name__=="__main__":
    publish()
