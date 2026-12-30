"""Display the reference-only market comparisons without changing the event windows."""
import pandas as pd

from cascade import read
from design import LABEL, ROOT, RULES, T, save
from scorecard import model, num, sign, table

NOTES={
    "es":"No clear early move. The base input is a month old.",
    "kr":"Two long intervals and five prior hours cannot establish pricing.",
    "cn":"Little response either way. The last-input split adds little.",
    "id":"One covered interval. No inference.",
    "ph":"The fix drift more often opposed the call. No matched first hours.",
    "th":"Little alignment. Even correct oil calls produced little THB response.",
    "ch":"Prior-hour alignment weakens over the whole interval. The rule itself failed.",
    "fr":"Only six short intervals and a single hit. No inference.",
    "de":"Some early movement, yet the subsequent EUR move remained positive in both groups.",
    "au":"The prior hour often opposed the sign. Earlier months are too remote to attribute.",
    "ea":"A small majority moved early. Little further movement even without that drift.",
    "ec":"Little independent evidence. Headline arrives at the same instant.",
    "jp":"The calendar was known well ahead. Prior-hour direction was uninformative.",
    "ca":"The seasonal input is nearly a year old. The US co-release matters more."
}


def mark(row,key):
    if row is None or not row[key+"_n"]:return "—"
    v=row[key+"_med"]
    return ("0.0" if abs(v)<.05 else sign(v,1))+f" ({int(row[key+'_n'])})"


def cell(row):
    if row is None:return "—"
    return mark(row,"right")+" / "+mark(row,"wrong")+f"<br>usual {num(row.ordinary_abs,1)}"


def ratio(n,d):
    return f"{int(n)}/{int(d)}" if d else "—"


def report():
    stocks=["release","model","asset","horizon"]
    m=read("market_leans").set_index(stocks)
    full=read("market_full_pre").set_index(stocks)
    spot=read("market_brief").set_index(["release","model"])
    assert m.index.is_unique and full.index.is_unique
    rows,drift,raw=[],[],[]
    for k in LABEL:
        name=RULES[k][0].name
        a=spot.loc[k,name]
        label=k.upper()+" · "+model(name)
        code="DE" if k in ("ea","ec","de") else k.upper()
        h={"DE":"DE midday","CN":"CN curve","FR":"FR TEC"}.get(code,"daily")
        q=[(a.asset,a.horizon),(a.asset+" peers",a.horizon),
           (code+"2Y",h),(code+"10Y","Spain reference" if k=="es" else h)]
        prices=[]
        for asset,horizon in q:
            key=(k,name,asset,horizon)
            v=m.loc[key] if key in m.index else None
            assert v is not None or asset=="TH2Y"
            prices.append(cell(v))
            record=dict(zip(stocks,key))
            if v is not None:
                for col in ["unit","right_n","right_med","wrong_n","wrong_med","tie_n","tie_med",
                            "ordinary_n","ordinary_abs","non_event_n","non_event_abs",
                            "pre_n","pre_med","pre_aligned_n","priced_med","unpriced_med"]:
                    if col in v.index:record[col]=v[col]
                assert v.right_n+v.wrong_n+v.tie_n==v.calls_n
            raw.append(record)
        rows.append([label,a.asset+" "+a.horizon,*prices])
        b=full.loc[k,name,a.asset,a.horizon]
        assert b.drift_n==b.aligned_n+b.other_n
        short=ratio(a.pre_aligned_n,a.pre_n)
        long=ratio(b.aligned_n,b.drift_n)
        hour=ratio(round(a.hour_n*a.prior_hour_aligned),a.hour_n) if a.hour_n else "—"
        post=(mark(a,"priced")+" / "+mark(a,"unpriced")) if a.pre_n else "—"
        drift.append([k.upper(),short,hour,long+"<br>"+num(b.median_hours,1)+" h",post,NOTES[k]])
    save(pd.DataFrame(raw),T/"pricing.csv")
    parts=["# How much of the call was visible in prices?",
           "**The clearest euro response was on the eight occasions when the headline call was wrong.** EUR/USD moved 6.8 log bp against the call and the euro lost 8.1 signed bp against peers. When right, the median move was −0.4 signed bp in both cases. The German federal release still moved EUR/USD in the direction of the states even after aligned drift.",
           "## Before the release",
           "Counts show moves in the direction of the frozen reference divided by covered calls. Zero belongs in the denominator. Short runs from the last input to just before release within two sessions. Prior hour uses its own clock. Full interval includes older inputs and the median elapsed hours, so other news can dominate. Post compares the signed FX response after aligned and other **short** intervals. Parentheses are window counts. A dash means no matching window.",
           table(["ID","Short","Prior hour","Full interval","Post, aligned / other","Assessment"],drift),
           "## What followed a correct or incorrect direction?",
           "Each cell shows the median signed move on **right / wrong** calls, with available observations in parentheses. Usual is the median absolute move on all surveyed releases with prices. Exact prints are a separate category in the [data](tables/pricing.csv). An empty right or wrong sample has no median. Low counts, especially in Asia, preclude a reliable comparison.",
           table(["Reference","FX window","vs USD","vs peers","Local 2y","Local 10y"],rows),
           "FX is in log price bp. Positive means local appreciation on an above call or depreciation on a below call. Yield changes are actual bp, positive for higher yields on an above call or lower yields on a below call. Rates use the daily or noon windows in the [coverage table](markets.md). Germany supplies euro rates. The daily sample can include other news, and Germany’s noon endpoint can be the next session. PHP uses consecutive ECB fixes because no BSP call has a covered first hour. The entries describe the mechanical references, including those that failed.",
           "[Market method and timing exceptions](markets.md) · [All horizons and rules](tables/market_leans.csv) · [Full drift](tables/market_full_pre.csv) · [Concurrent news](tables/market_companions.csv) · [Decision sheet](brief.md)"]
    (ROOT/"pricing.md").write_text("\n\n".join(parts)+"\n")


if __name__=="__main__":
    report()
