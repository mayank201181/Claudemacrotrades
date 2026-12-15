"""Dated flow and non-TFF positioning context. Keep all output outside Git.

The historical inputs are revised snapshots. A date in <CODE>.csv is the
modeled availability date for backward as-of joins to US closes. Weekend
dates enter on the next session. See metadata and the original observation ledger.
"""
from __future__ import annotations

import argparse
import csv
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit, urljoin
from zipfile import ZipFile

import pandas as pd
import requests

if __package__:
    from . import desk_state as ds, history_cftc as hc
else:
    import desk_state as ds, history_cftc as hc


FED = "https://www.federalreserve.gov/releases/z1/"
DAY = pd.Timedelta(days=1)
HOSTS = {"www.federalreserve.gov", "publicreporting.cftc.gov", "www.cftc.gov"}
COT = {
    "legacy": ("6dca-aqww", "nc", "noncomm_positions_long_all", "noncomm_positions_short_all",
               ("SPX","NDX","DXY","JPY","EUR","VIX","UST2","UST10")),
    "disagg": ("72hh-3qpy", "mm", "m_money_positions_long_all", "m_money_positions_short_all",
               ("COPPER","WTI","BRENT","GOLD","NATGAS")),
}

Z1={
    "BROKER_CREDIT":("FU663067005",None,"Broker customer and noncustomer receivables including margin loans and other claims"),
    "ETF_US_EQ":("FU564091600","FU564091603","Domestic equity ETFs, total financial asset transactions"),
    "MF_US_EQ":("FU654091600","FU654091603","Domestic equity mutual funds, total financial asset transactions"),
    "ETF_FLOW":("FU564090005",None,"Total ETF financial asset transactions"),
    "MF_FLOW":("FU653164205",None,"Mutual fund share liability transactions"),
    "MMF_FLOW":("FU634090005",None,"Total money market fund financial asset transactions"),
    "ETF_CORP_EQ":("FU563064100","FU563064103","Corporate equity purchases by all ETFs"),
    "MF_CORP_EQ":("FU653064100",None,"Corporate equity purchases by mutual funds"),
    "ETF_TSY":("FU563061103",None,"Treasury purchases by ETFs"),
    "MF_TSY":("FU653061105",None,"Treasury purchases by mutual funds"),
    "ROW_US_EQ":("FU263064105",None,"Rest-of-world US corporate equity purchases"),
    "ROW_US_TSY":("FU263061105",None,"Rest-of-world Treasury purchases")
}

class Archive:
    def __init__(self, work, cutoff, fetch):
        self.work = Path(work)
        self.cut = pd.Timestamp(cutoff).tz_convert("UTC")
        self.day = self.cut.tz_localize(None).normalize()
        self.fetch = fetch
        self.desk = ds.Snapshot(self.work/"raw"/"desk", self.cut, fetch)
        self.extra = ds.Snapshot(self.work/"raw"/"desk_history", self.cut, fetch)
        self.dst = self.work/"desk_history"
        self.dst.mkdir(parents=True,exist_ok=True)
        self.meta, self.wanted, self.ledger, self.sources = [], [], [], {}

    def capture(self, name, url):
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc not in HOSTS:
            raise ValueError("Unknown public source")
        path, meta = (self.extra.root / (name + ext) for ext in (".gz", ".meta"))
        if not meta.exists():
            if not self.fetch:
                raise FileNotFoundError(meta)
            r = requests.get(url, timeout=90, allow_redirects=False)
            body = r.content
            record = dict(url=url, status=r.status_code, retrieved_utc=pd.Timestamp.now(tz="UTC").isoformat(),
                          sha256=sha256(body).hexdigest(), size=len(body), location=r.headers.get("Location",""))
            with path.open("xb") as f:
                f.write(gzip.compress(body, compresslevel=1, mtime=0))
            with meta.open("x") as f:
                f.write(json.dumps(record, sort_keys=True)+"\n")
        record = json.loads(meta.read_text())
        body = gzip.decompress(path.read_bytes())
        if record["url"]!=url or record["sha256"]!=sha256(body).hexdigest():
            raise ValueError("Capture digest mismatch")
        self.sources[name]=record
        if record["status"]==404 and name.startswith('vintage_'):
            self.missing(name, 'archive 404', url, 'Use revised values marked by vintage flag only where available')
            return None
        if record["status"]!=200:
            raise RuntimeError(f"{name}: HTTP {record['status']}")
        return body

    def pinned(self, branch, path):
        rev, when = self.desk.commit(branch)
        if pd.Timestamp(when) > self.cut:
            raise ValueError(f"No pre-cutoff publication of {branch}")
        info, data = self.desk.document(branch,path,rev)
        self.sources[branch+"/"+path]=info
        return data

    def cot_archive(self, report):
        code, group, long, short, markets = COT[report]
        current = {r["key"]:r for r in self.pinned("cftc-data","cftc.json")["rows"]}
        mapping = {current[k]["code"]:k for k in markets}
        fields = ",".join([hc.DATE,hc.CODE,long,short,hc.OI])
        codes = ",".join(repr(k) for k in sorted(mapping))
        params = {"$select": fields,"$where": f"{hc.CODE} in({codes})",
                  "$order": f"{hc.DATE},{hc.CODE}", "$limit": 50000}
        url = f"https://publicreporting.cftc.gov/resource/{code}.csv?"+urlencode(params)
        data = pd.read_csv(io.BytesIO(self.capture(report,url)),dtype={hc.CODE:str})
        assert 0 < len(data) < params["$limit"] and not data.duplicated([hc.DATE,hc.CODE]).any()
        data["asset"] = data[hc.CODE].map(mapping)
        data["date"] = pd.to_datetime(data[hc.DATE],format="mixed")
        data["net"] = data[long]-data[short]
        return data.loc[data.date<=self.day].copy()


    def releases(self):
        import collections
        page = self.capture("fed_index",FED).decode()
        assert 'href="/releases/z1/release-dates.htm"' in page
        dated = self.capture("z1_times",FED+"release-dates.htm").decode()
        release, year, quarter = re.search(r"Release Date: ([A-Z][a-z]+ \d+, 20\d\d) (\d+):Q([1-4]) Release",
                                            hc.plain(page)).groups()
        current = pd.Timestamp(release)
        assert current <= self.day
        latest = f"{year}:Q{quarter}"
        links = collections.OrderedDict()
        for period, block in re.findall(r'>(\d+:Q[1-4])</div>\s*<div[^>]*>(.*?)</div>',dated,re.S):
            paths = re.findall(r'href="(/releases/z1/[^"]+)"',block)
            if not paths:
                continue
            qs = pd.Period(period.replace(":",""), freq="Q")
            if period == latest:
                when = current
                archive = None
            else:
                m = re.search(r'/releases/z1/(\d{8})/'," ".join(paths))
                if not m:
                    continue
                when = pd.to_datetime(m[1],format="%Y%m%d")
                archive = next((urljoin(FED,x) for x in paths if x.endswith(".zip")),None)
            if when <= self.day and when > qs.end_time and period not in links:
                links[period] = when, archive
        assert max(d for d,_ in links.values()) == current
        return links


    def missing(self,code,status,url,detail):
        self.wanted.append(dict(code=code,status=status,url=url,detail=detail))

    def add(self,code,category,frequency,unit,description,source,url,method,table):
        """Save date,close for the parent as-of join, with a row-level private provenance tape."""
        frame = table.copy()
        frame["date"] = pd.to_datetime(frame.date)
        frame["observed"] = pd.to_datetime(frame.observed)
        frame["close"] = pd.to_numeric(frame.close)
        frame = frame.loc[frame.date<=self.day].dropna(subset=["close"]).sort_values("date")
        if frame.empty:
            self.missing(code,"no eligible observation",url,description)
            return
        assert frame.date.is_unique and frame.date.is_monotonic_increasing
        assert (frame.date>frame.observed).all()
        if "timing" not in frame:
            frame["timing"] = method
        if "source" not in frame:
            frame["source"] = source
        frame["code"] = code
        frame[["date","close"]].to_csv(self.dst/(code+".csv"),index=False,date_format="%Y-%m-%d",
                                        float_format="%.10g",lineterminator="\n")
        self.ledger.append(frame)
        self.meta.append(dict(code=code,category=category,frequency=frequency,unit=unit,
                              description=description,release_method=method,
                              first=frame.date.iloc[0].date(),last=frame.date.iloc[-1].date(),
                              last_reference=frame.observed.iloc[-1].date(),
                              n=len(frame),source=source,url=url))

    def revised(self):
        """Point-in-time dates and revised values are distinct. Keep frequency/units explicit."""
        if 'href="/releases/z1/data/FRB_Z1_csv.zip"' not in self.capture("fed_index",FED).decode():
            raise ValueError("Recheck the Financial Accounts data link")
        raw=self.capture("z1_tables",FED+"data/FRB_Z1_csv.zip")
        codes = [v[0].encode() for v in Z1.values()]
        records = {}
        pattern = re.compile(rb"^Z1/Z1/(" + b"|".join(codes) + rb")\.Q,.*$",re.M)
        with ZipFile(io.BytesIO(raw)) as archive:
            with archive.open("Z1.csv") as stream:
                assert b"series_name" in stream.readline()
                while block:=stream.read(4<<20):
                    block += stream.readline()
                    if b"Z1/Z1/FU" not in block:
                        continue
                    for m in pattern.finditer(block):
                        fields = next(csv.reader([m[0].decode("latin1").strip()]))
                        symbol = m[1].decode()
                        assert fields[-4:-2] == ["Currency","Millions"]
                        if fields[-1] in ("ND","NA","", "."):
                            continue
                        period = pd.Period(fields[-2],freq="Q").strftime("%Y:Q%q")
                        records[period,symbol] = (float(fields[-1]),fields[1],fields[6])
        return records

    def first_z1(self, when, period, url):
        """Read only the latest quarter in the corresponding vintage's unadjusted tables."""
        name = "vintage_"+when.strftime("%Y%m%d")
        raw = self.capture(name,url)
        if raw is None:
            return {}
        lookup = {q for values in Z1.values() for q in values[:2] if q}
        result = {}
        with ZipFile(io.BytesIO(raw)) as archive:
            for f in archive.namelist():
                if not f.startswith("csv/") or not f.endswith(".csv"):
                    continue
                with archive.open(f) as stream:
                    names = stream.readline().decode("latin1").strip().split(",")
                    if not any(name.removesuffix(".Q") in lookup for name in names[1:]):
                        continue
                    rows = [r.decode("latin1").strip().split(",") for r in stream
                            if r.startswith((period+",").encode())]
                if not rows:
                    continue
                assert len(rows)==1 and len(rows[0])==len(names)
                for k,val in zip(names[1:],rows[0][1:]):
                    key=k.removesuffix(".Q")
                    if key not in lookup or val in ("", "NA", "ND", "."):
                        continue
                    value = float(val)
                    if key in result:
                        if result[key] != value:
                            raise ValueError(f"{period} {key}: inconsistent Fed tables")
                    else:
                        result[key] = value
        if not result:
            self.missing(name,"no matching quarterly FU fields",url,
                         "Use revised rows only, marked in the ledger")
        return result

    def accounts(self):
        periods=self.releases()
        revised=self.revised()
        rows={key:[] for key in Z1}
        for period,(day,url) in periods.items():
            original = self.first_z1(day,period,url) if url else {}
            end = pd.Period(period.replace(":",""),freq="Q").end_time.normalize()
            for code,(series,old,description) in Z1.items():
                sym = next((k for k in (series,old) if k and k in original),None)
                if sym:
                    value = original[sym]
                    when = "archived release"
                    provenance = "vintage_"+day.strftime("%Y%m%d")
                elif (period,series) in revised:
                    sym = series
                    value = revised[period,series][0]
                    when = "current release" if period==next(iter(periods)) else "revised, historical release date"
                    provenance="z1_tables"
                else:
                    continue
                rows[code].append(dict(observed=end,date=day,close=value/1000,timing=when,source=provenance,
                                       original_series=sym+".Q"))
        for code, entries in rows.items():
            assert entries
            v=pd.DataFrame(entries).sort_values("date")
            # Some sectors contain structural zeroes before the first observation.
            v=v.loc[v.close.ne(0).cummax()]
            n=v.loc[v.timing.eq("archived release"),"date"]
            vintage_note = f"Archived quarters {len(n)} since {n.min().date()}." if len(n) else "Revised only."
            self.add(code,"Fed Financial Accounts","quarterly","USD bn",
                     Z1[code][2]+". Unadjusted transactions. "+vintage_note,
                     "Fed Z.1",FED+"release-dates.htm",
                     "Board release date, archived value where available, otherwise revised. See ledger",v)


    def countries(self):
        b="countries-data"
        source = self.pinned(b,"countries.json")
        detail = {(x["c"],x["i"]):x for x in source["rows"]}
        snapshot = self.pinned(b,"snapshot.json")["series"]
        by_name={c:self.pinned(b,"hist/"+c.lower().replace(" ","_")+".json") for c in
                 ["Japan","United States","India","South Korea","Taiwan","China"]}
        for code,country in [("TW_EQ_FLOW","Taiwan"),("IN_EQ_FLOW","India"),("KR_EQ_FLOW","South Korea")]:
            field="foreign_equity_flow"
            row=detail[country,field]
            n=len(by_name[country].get(field,{}).get("p",[]))
            self.missing(code,"insufficient branch history",snapshot[country+"/"+field]["source_url"],
                         f"{n} historical rows, status {row['st']} as of {row['d']}. "
                         "Need dated foreign net cash purchases with publication receipts.")
        # Dates in the raw branch are reference periods. Model lags explicitly.
        # No daily signal is inferred from these slow data.
        choices=[
            ("JP_EQ_FLOW","Japan","foreign_equity_flow",7,.1,"JPY bn",
             "Foreign inward equity purchases. Equity includes investment fund shares following a coverage change"),
            ("JP_BOND_FLOW","Japan","foreign_bond_flow",7,.1,"JPY bn",
             "Foreign inward long debt purchases, including eligible non-sovereigns and excluding bills"),
            ("TIC_US_EQ","United States","tic_net_us_equities",75,.001,"USD bn",
             "Foreign purchases of US equity, all reporting counterparties"),
            ("TIC_US_TSY","United States","tic_net_us_treasuries",75,.001,"USD bn",
             "Foreign purchases of US Treasury securities, all reporting counterparties"),
            ("TIC_US_SEC","United States","tic_net_us_securities",75,.001,"USD bn",
             "Foreign purchases of US securities, all reporting counterparties"),
            ("US_PORTF_IN","United States","portfolio_bop",120,.001,"USD bn",
             "US net incurrence of portfolio investment liabilities, positive foreign inward demand"),
            ("KR_PORTF_OUT","South Korea","portfolio_bop",135,1,"USD bn",
             "Portfolio assets less liabilities. Positive outward, includes debt. Distinct from KOSPI flows"),
            ("IN_PORTF_OUT","India","portfolio_bop",120,1,"USD bn",
             "Portfolio assets less liabilities. Positive outward, includes debt. Distinct from exchange cash flows"),
            ("US_REAL_POLICY","United States","real_policy_rate",45,1,"pp",
             "US policy less core CPI year on year, backward-looking"),
            ("US_DEBT_SERVICE","United States","debt_service_ratio",195,1,"% income",
             "Private nonfinancial debt service burden"),
        ]
        for short,c in [("TW","Taiwan"),("IN","India"),("KR","South Korea"),("JP","Japan"),("CN","China")]:
            choices += [
                ("TIC_"+short+"_US_EQ",c,"tic_net_us_equities",75,.001,"USD bn",
                 "US equity sales to residents of "+c+". Custody-based, distinct from domestic flows"),
                ("TIC_"+short+"_US_TSY",c,"tic_net_us_treasuries",75,.001,"USD bn",
                 "US Treasury sales to residents of "+c+". Custody location can differ from beneficial owner")]
        for code,c,i,lag,scale,units,description in choices:
            doc=by_name[c][i]
            st=snapshot[c+"/"+i]
            assert pd.Timestamp(st["last_success_utc"])<=self.cut
            assert st["state"]=="ok" and doc["p"][-1][0]==st["observation_date"]
            assert abs(doc["p"][-1][1]-st["value"])<1e-4
            values=pd.DataFrame(doc["p"],columns=["reference","value"])
            dates=pd.to_datetime(values.reference)
            freq=doc["f"].lower()
            if freq=="quarterly":
                end=dates.dt.to_period("Q").dt.end_time.dt.normalize()
            elif freq=="monthly":
                end=dates.dt.to_period("M").dt.end_time.dt.normalize()
            else:
                assert freq=="weekly" and dates.dt.weekday.eq(5).all()
                end=dates
            path=b+"/hist/"+c.lower().replace(" ","_")+".json"
            records=pd.DataFrame(dict(observed=end,date=end+lag*DAY,close=values.value*scale))
            source = self.sources[path]["url"]
            method=f"Revised snapshot. Assumed {lag} calendar days after period end, not a release vintage"
            if code=="JP_EQ_FLOW":
                scope=re.search(r"Equity includes investment funds from (\d{4})",detail[c,i]["note"])
                if scope:
                    description+=" in "+scope[1]
            self.add(code, "credit" if code in ("US_REAL_POLICY","US_DEBT_SERVICE") else "flows",
                     freq,units,description,path,source,method,records)

    def positioning(self):
        frozen = self.work/"raw"/"desk_history"/hc.FROZEN_CUT.strftime("%Y%m%dT%H%M%SZ")
        cached = all((frozen/(name+".meta")).is_file() for name in (*COT,"legacy_notes"))
        cot = hc.weekly_source(self.work/"raw"/"history_cftc",self.cut,self.fetch,prefer_archive=cached)
        if cot.cut != self.cut:
            # Preserve observations from the original downloads, even when the
            # official current archive has since revised an older position.
            weekly = Archive(self.work,cot.cut,False)
            weekly.dst = self.dst
            weekly.weekly_positions(cot)
            self.sources.update({"weekly/"+k:v for k,v in weekly.sources.items()})
            self.meta.extend(weekly.meta)
            self.ledger.extend(weekly.ledger)
            self.wanted.extend(weekly.wanted)
        else:
            self.weekly_positions(cot)
        if cot.refresh:
            self.missing("COT_WEEKLY","stale",hc.CHANGE,
                         f"Twice-weekly publication since {cot.launch.date()}. Current desk snapshot separate.")
            for row in self.meta:
                if row["code"].startswith("COT_"):
                    row["stale"] = True
                    row["release_method"] += f". STALE after cadence change on {cot.launch.date()}"
            self.sources["current COT desk"] = cot.refresh.get("desk_receipt",{})
            self.current_cot = cot.refresh

    def weekly_positions(self,cot):
        from pandas.tseries.holiday import USFederalHolidayCalendar
        weekly = cot.reports()
        clock, _, _ = hc.clocks(cot,weekly.date)
        all_dates = clock.loc[clock.release_method!="backfilled"].set_index("date")
        agency = hc.plain(cot.get("announcements",hc.ARCHIVE)[1].decode())
        for m in cot.folder.glob("*.meta"):
            self.sources["cftc_clock/"+m.stem]=json.loads(m.read_text())
        physical, = hc.extract_dates(agency,hc.LONG_DATE+r": CFTC is publishing the historical Disaggregated-COT")
        note_url=hc.ARCHIVE.replace("HistoricalSpecialAnnouncements","AbouttheCOTReports")
        note=hc.plain(self.capture("legacy_notes",note_url).decode())
        start_year=int(re.search(r"and to weekly in (\d{4})",note)[1])
        desk=self.pinned("cftc-data","hist.json")
        current=self.pinned("cftc-data","cftc.json")
        rows={r["key"]:r for r in current["rows"]}
        year=hc.WEEKLY_WINDOWS["1y"]
        years=hc.WEEKLY_WINDOWS["3y"]
        hour=hc.WEEKLY_UTC
        workday=pd.offsets.CustomBusinessDay(calendar=USFederalHolidayCalendar())
        for report,(_,g,_,_,markets) in COT.items():
            table=self.cot_archive(report)
            table=table.loc[table.date<cot.new_data]
            label={"nc":"Legacy non-commercial","mm":"Disaggregated managed money"}[g]
            for symbol in markets:
                a=table.loc[table.asset==symbol,["date","net"]].copy().reset_index(drop=True)
                h=desk[symbol]
                confirmed=a.set_index("date").net.reindex(pd.to_datetime(h["d"])).eq(h[g]).sum()
                if not cot.post_change:
                    assert confirmed==len(h["d"])
                if report=="legacy":
                    a=a.loc[a.date.dt.year>=start_year].copy()
                a=a.sort_values("date",ignore_index=True)
                # Never bridge long pauses in reporting history or a reused contract code.
                group=a.date.diff().gt(21*DAY).cumsum()
                by=a.groupby(group)
                a["window_n"]=(by.cumcount()+1).clip(upper=years)
                a["date_from"]=by.date.shift(years-1).fillna(by.date.transform("min"))
                a["close"]=by.net.transform(lambda x:x.rolling(years,min_periods=year+1).apply(hc._percentile,raw=True))
                def independent_rank(x):
                    window=x.rolling(years,min_periods=year+1)
                    return (100*(window.rank(method="average")-1)/(window.count()-1)).round(1)
                reference=by.net.transform(independent_rank)
                pd.testing.assert_series_equal(a.close,reference,check_names=False)
                ranked=a.loc[a.close.notna() & (a.date>a.date_from+pd.DateOffset(years=1))].copy()
                # The historical D-COT fill was unavailable before the agency publication.
                if report=="disagg":
                    ranked=ranked.loc[ranked.date>=physical].copy()
                if not cot.post_change:
                    assert ranked.close.iloc[-1]==rows[symbol]["g"][g]["p3y"]
                ranked=ranked.join(all_dates,on="date")
                early=ranked.known_utc.isna()
                assert (ranked.loc[early,"date"]<all_dates.index.min()).all()
                # Before the common TFF calendar, wait one additional Fed business day.
                q=ranked.loc[early,"date"].map(lambda d:(d+4*workday).tz_localize("UTC")+hour)
                if len(q):
                    ranked.loc[early,"known_utc"]=q
                    ranked.loc[early,"release_method"]="four_federal_business_days_proxy"
                ranked=ranked.loc[ranked.known_utc<=self.cut].copy()
                assert ranked.known_utc.is_monotonic_increasing
                ranked=ranked.drop_duplicates("known_utc",keep="last")
                ranked=ranked.rename(columns={"date":"observed","release_method":"timing"})
                # A US-close date alone cannot represent an intraday release. When
                # the desk's fixed UTC clock is after 16:00 NY, wait a calendar day.
                local=ranked.known_utc.dt.tz_convert("America/New_York").dt.tz_localize(None)
                ranked["date"]=local.dt.normalize()+pd.to_timedelta((local.dt.hour*60+local.dt.minute>16*60).astype(int),unit="D")
                assert ranked.date.is_unique
                category=("Managed money" if g=="mm" else "Legacy non-commercial")
                market=rows[symbol]["name"]
                method="Modeled CFTC publication date from dated notices and holiday proxies. Delayed a day if after 16:00 ET"
                validation=(f"{confirmed} weekly values matched the separate current desk history" if cot.post_change
                            else f"All {confirmed} overlapping net positions and latest percentile matched the desk")
                self.add(f"COT_{symbol}_PCT",category,"weekly","percentile",
                         f"{market}, {label} futures only, own trailing {years} net reports or shorter above one year. "
                         + validation,
                         report,self.sources[report]["url"],method,ranked)


    def branch_audit(self):
        """Read the eligible public branch trees, never traverse orphaned or unrelated commits."""
        rows = []
        calendar = re.compile(r"season|month.of.year|day.of.year|turn.of.month",re.I)
        for branch in list(ds.INDEX)+["health-data"]:
            archive=self.extra if branch=="health-data" else self.desk
            params=dict(sha=branch,until=self.cut.strftime("%Y-%m-%dT%H:%M:%SZ"),per_page=3)
            link=ds.API+'commits?'+urlencode(params)
            info, commits = archive.request(link)
            self.sources[branch+"/commits"]=info
            status="no public commit by cutoff"
            older=0
            season=[]
            if commits and branch in ds.INDEX:
                status="eligible"
                files={f["path"]:f["sha"] for f in archive.tree(branch)}
                season=[p for p in files if calendar.search(p)]
                for entry in commits[1:]:
                    tree_url=ds.API+'git/trees/'+entry["sha"]+'?recursive=1'
                    record, tree = self.extra.request(tree_url)
                    self.sources[branch+"/"+entry["sha"]]=record
                    if tree.get("truncated"):
                        raise ValueError("Incomplete earlier tree")
                    prev={f["path"]:f["sha"] for f in tree["tree"] if f["type"]=="blob" and
                          f["path"].endswith(".json") and not f["path"].startswith("site/")}
                    changes=[p for p in prev if files.get(p)!=prev[p] and p!="freshness.json"]
                    older+=len(changes)
                for path in ds.INDEX[branch]+ds.EXTRA.get(branch,[]):
                    doc=self.pinned(branch,path)
                    season.extend([key for key in ds.field_names(doc) if calendar.search(key)])
                if branch=="hybrid-data":
                    patterns=self.pinned(branch,"hybrid.json")["settings"]["pattern_months"]
                    self.missing("HYBRID_SEASONALS","no directional calendar conditioning",
                                 self.sources[branch+"/hybrid.json"]["url"],
                                 "Pattern windows measure rolling months "+str(patterns))
            if branch=="technicals-data" and not commits:
                _, stamp=self.desk.commit(branch)
                _, newest=self.desk.request(ds.API+"commits?"+urlencode(dict(sha=branch,per_page=1)))
                detail=f"First reachable commit {stamp}. Parent count {len(newest[0]['parents'])}."
                self.missing("TECHNICALS",status,link,detail)
            rows.append(dict(branch=branch,eligible_commits_checked=len(commits),
                             earlier_changed_files=older,calendar_keys=",".join(sorted(set(season))),
                             latest_eligible_utc=commits[0]["commit"]["committer"]["date"] if commits else "",
                             status=status,url=link))
        if not any(r["calendar_keys"] for r in rows):
            self.missing("DESK_SEASONALS","no eligible directional seasonality table found",
                         ds.API+"git/trees/hybrid-data?recursive=1",
                         "Screened public eligible listing names and sampled summary fields only.")
        pd.DataFrame(rows).to_csv(self.dst/"branch_audit.csv",index=False,lineterminator="\n")

    def finish(self):
        frame=pd.DataFrame(self.meta).sort_values("code").reset_index(drop=True)
        ledger=pd.concat(self.ledger,ignore_index=True).sort_values(["code","date"],ignore_index=True)
        if not frame.code.is_unique or ledger.duplicated(["code","date"]).any():
            raise ValueError("Duplicate dated series")
        if ledger.date.max()>self.day or (ledger.observed>=ledger.date).any():
            raise ValueError("Look-ahead in release tape")
        for i,r in frame.iterrows():
            path=self.dst/(r.code+".csv")
            data=pd.read_csv(path,parse_dates=["date"])
            x=ledger.loc[ledger.code.eq(r.code),["date","close"]].reset_index(drop=True)
            pd.testing.assert_frame_equal(x,data,check_dtype=False,atol=1e-8,rtol=1e-9)
            assert len(data)==r.n
            frame.loc[i,"sha256"]=sha256(path.read_bytes()).hexdigest()
        ledger.to_csv(self.dst/"ledger.csv",index=False,lineterminator="\n",float_format="%.12g")
        frame.to_csv(self.dst/"metadata.csv",index=False,lineterminator="\n")
        pd.DataFrame(self.wanted).sort_values("code").to_csv(self.dst/"wanted.csv",index=False,lineterminator="\n")
        keep=("url","retrieved_utc","status","sha256","size")
        records={k:{field:r.get(field) for field in keep} for k,r in self.sources.items()}
        if hasattr(self,"current_cot"):
            records["post_transition"]=self.current_cot
        (self.dst/"receipts.json").write_text(json.dumps(records,sort_keys=True,indent=2)+"\n")
        return frame


def build(work: Path,cutoff: pd.Timestamp,fetch: bool):
    """Collect outside Git. Reuse the same-cut desk and historical CFTC captures."""
    src=Archive(work,cutoff,fetch)
    src.branch_audit()
    src.countries()
    src.positioning()
    src.accounts()
    return src.finish()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work",required=True,type=Path)
    parser.add_argument("--cutoff",required=True,type=pd.Timestamp)
    parser.add_argument("--fetch",action="store_true")
    args=parser.parse_args()
    table=build(args.work,args.cutoff,args.fetch)
    print(table[["code","first","last","n"]].to_string(index=False))

