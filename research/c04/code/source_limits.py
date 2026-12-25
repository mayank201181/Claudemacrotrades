"""Public source request register. Data only, no network methods or credentials."""
from __future__ import annotations

import csv
from pathlib import Path
from urllib.parse import urlsplit
import json

import pandas as pd
import credit_source
import curves_source
import rates_source
import fred_refresh

HERE=Path(__file__).resolve().parent
PUBLIC="https://github.com/mayank201181/Claudemacrotrades"


def blank(value):
    return "" if pd.isna(value) else str(value)


def table(f):
    return pd.read_csv(f,dtype=str,keep_default_na=False)


def build(work,root,stamp):
    receipt=json.loads((work/"staged/receipt.json").read_text())
    revision=receipt["commit"]
    supplied={Path(row["path"]).name for row in receipt["files"]}
    manifest=root/"phase1/wide/coverage.csv"
    wide=table(manifest).set_index("asset")
    records=[]

    def add(kind,ref,url,note,file="",detail=""):
        url=str(url).strip()
        if url and urlsplit(url).scheme not in ("http","https"):
            raise ValueError("Unexpected public source reference "+url[:80])
        records.append(dict(category=kind,series=ref,requested_file=blank(file),url=url,
                            access_or_use=blank(note),detail=blank(detail)))

    series=fred_refresh.inventory(True)
    ledger=work/"staged/fred_receipts.csv"
    claims={a.series:a.source for a in table(ledger).itertuples()} if ledger.is_file() else {}
    for k,v in sorted(series.items(),key=lambda pair:(not pair[1]["live"],pair[0])):
        add("Economic releases" if v["live"] else "Historical releases",k,v["url"],
            claims.get(k,"Indexed public table"),v["filename"],", ".join(v["modules"]))
    for code in credit_source.SERIES:
        add("Credit",code,credit_source.CSV+code,"Local only",code+".csv",
            "Do not put the series in a public staging branch.")
    for n,u in curves_source.DE.items():
        symbol=f"DE{n}Y"
        note="Staged" if wide.at[symbol,"first"] else "outside_allowlist"
        add("Yield curves",symbol,u,note,symbol+".csv","Bundesbank midday reference.")
    filename="glcnominalddata.zip"
    add("Yield curves","UK nominal spot curves",curves_source.UK_HISTORY,
        "Staged" if filename in supplied else "HTTP 403 during initial collection",filename,
        "Official Bank of England daily history. Continuous zero-coupon yields.")
    add("Yield curves","UK current workbook",curves_source.UK_CURRENT,"Short rolling file",
        "latest-yield-curve-data.zip","Supplies published recent zero-coupon nodes only.")
    urls=rates_source._uk_urls(rates_source._expected("UK", stamp))
    for url in urls:
        add("Yield curves","UK 10Y par",url,"Archive windows","UK10Y.csv",
            "One staged file must cover the full series and retain the published DATE and IUDMNPY columns.")
    for row in table(HERE/"archival_requests.csv").itertuples():
        add("Archive research",row.name,row.url,row.status,row.filename,row.detail)
    for row in table(work/"history/boom_extra/wanted.csv").itertuples():
        if row.asset in series:
            continue
        add("Investment gaps",row.asset,row.source,row.status,detail=row.detail)
    for row in table(work/"desk_history/wanted.csv").itertuples():
        add("Desk gaps",row.code,row.url,row.status,detail=row.detail)
    sources=table(root/"phase1/wide/sources.csv.gz")
    # Preserve the actual daily endpoint, including rejected empty HTTP 200
    # responses. A real-time snapshot is not a historical closing series.
    for row in sources[sources.group.isin(["extended","supplement"])].itertuples():
        k=row.key
        if k not in wide.index or int(wide.at[k,"matches"]) or "interval=1d" not in row.url:
            continue
        status=row.status if row.status!="ok" else "No clean daily observations"
        add("Missing daily history",k,row.url,status,detail=wide.at[k,"detail"])

    d=pd.DataFrame(records).drop_duplicates(["category","series","url"])
    d.to_csv(root/"source_requests.csv",index=False,quoting=csv.QUOTE_MINIMAL)
    n=sum(v["live"] for v in series.values())
    current=[f["path"].removeprefix("history/") for f in receipt["files"] if not f["path"].endswith(".md")]
    lines=["# Public inputs and unavailable sources","",
           f"**{stamp:%d %b %Y, %H:%M UTC}.** The public [history branch]({PUBLIC}/tree/codex-inputs/history) "
           f"was read at [{revision[:12]}]({PUBLIC}/tree/{revision}/history). "
           f"The [source register]({PUBLIC}/blob/{revision}/history/README.md) describes the staged files. "
           "See [every requested URL](source_requests.csv) and [actual daily coverage](phase1/wide/coverage.csv).","",
           "## Staged for this release",""]
    lines.extend("- "+f"\u0060{path}\u0060" for path in current)
    lines+=["","JST release 6 is the Stata file. It has noncommercial and attribution conditions. "
            "See [terms and citation](phase2/jst_sources.md). The Yale workbook is historical. The [valuation notes](valuation_notes.md) "
            "identify the later source. Staged data files remain outside this research branch.","",
            "## Highest-impact gaps","",
            "- **FX.** Investing.com and RBNZ are \u0060source_blocked\u0060 and excluded. A replacement for a missing Asian or EM "
            "pair must supply hourly or finer spot quotes with a verifiable timestamp convention. "
            "A local reference price, NDF or monthly BIS series cannot supply the New York close. "
            "See [FX continuity](phase1/fx_continuity.md) and [hourly coverage](phase1/fx_continuity_hourly.csv).",
            "- **Rates.** The Bundesbank daily API is outside the cloud allowlist. The historical UK curve ZIP and "
            "a named-tenor BoE request were refused during the original collection. UK par and spot yields are separate. "
            "RBA F2 provides no 30-year constant maturity. See [curve sources](curves_notes.md).",
            "- **Earlier markets.** An official table, citation or catalogue is listed where no independently verified file URL exists. "
            "An interpolated nineteenth-century price, an unlicensed chart or a central parity is insufficient to replace an observed close. "
            "See [investment gaps](phase4/boom_gaps.csv).",
            "- **Desk.** Branch histories and publication lags determine which inputs can be compared. "
            "[Screen receipts](phase5/desk_state.md) and [older sources](phase5/flow_sources.csv) use different clocks.","",
            "## How a new capture reads the files","",
            "Use unmodified, public publisher files in the private work directory under \u0060staged/history/\u0060. "
            "Files with compatible names in the public history branch are read there automatically. "
            "A repository URL here records a request or citation. It is not a request to upload restricted data.",
            f"Direct economic data downloads returned HTTP 503 in the initial environment. The initial build read published "
            f"FRED and ALFRED table text preserved from the public search index. The fresh loader uses the {len(series)} "
            f"official export and calendar URLs below. {n} require a fresh snapshot. The other {len(series)-n} are "
            "dated historical comparisons, which \u0060--prior\u0060 can carry over with verified hashes. "
            "A failed required live request stops the economic build. It does not silently update a reference date.",
            "The private credit series have separate terms. Keep ICE and Moody’s downloads local. "
            "Only derived matches and the corresponding SPX comparisons enter the public chart book. "
            "See [credit conventions](credit_notes.md).",""]
    for label,frame in d.groupby("category",sort=False):
        lines+=[f"## {label}","", "|Series or file|Endpoint|Status and scope|","|---|---|---|"]
        for r in frame.itertuples():
            name=r.requested_file if r.requested_file and len(r.requested_file)<42 else r.series
            text=(r.access_or_use+" · "+r.detail).strip(" ·").replace("|"," / ").replace("\n"," ")
            lines.append(f"|{name}|[Publisher]({r.url})|{text}|")
        lines+=[""]
    (root/"sources_wanted.md").write_text("\n".join(lines),encoding="utf-8")
    return d
