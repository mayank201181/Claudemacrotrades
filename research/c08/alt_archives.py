"""Public release archive discovery and headline checks for KCS and China MoT."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re

import pandas as pd

from alt_sources import BASE, END

FOLDER = BASE / "archives"


def plan(key):
    queries = {}
    if key.startswith("kr"):
        from alt import stamped_releases
        board = stamped_releases()[0]
        for t in pd.date_range("2016-01-01", "2023-08-01", freq="MS"):
            for day in (10, 20):
                d = t.replace(day=day)
                if d >= pd.Timestamp("2023-08-20"):
                    continue
                query = f'"{d.year}년 {d.month}월 1일 ~ {d.month}월 {d.day}일 수출입 현황" 관세청 수출 수입 보도자료'
                if key == "kr4":
                    pub = board.get(d.date(), d.date() + dt.timedelta(days=1))
                    query = (f'"{pub:%Y-%m-%d}" 관세청 이달 1∼{d.day}일 수출액 수입액 억달러 무역수지 '
                             f'{d.year}년 {d.month}월 {d.day}일까지 통관기준 잠정치')
                    if d.date() == dt.date(2020,7,20):
                        query = ('2020년 7월 20일 수입액 "248억 달러" "246억 달러" 수출 통관기준 '
                                 '관세청 보도자료 13.7% 7월 1일부터 20일까지 2020.7.21')
                if key == "kr5":
                    pub = board.get(d.date(), d.date() + dt.timedelta(days=1))
                    query = (f'관세청은 {d.year}년 {d.month}월 {pub.day}일 {d.month}월 1일부터 {d.day}일까지 '
                             '수출액 수입액 무역수지 억 만달러 수출입 잠정치')
                if key == "kr3":
                    query = f'site:eiec.kdi.re.kr/policy/materialView.do "’{d.year-2000}년 {d.month}월 1일" "{d.month}월 {d.day}일 수출입 현황" 관세청 수출 억 달러'
                if key == "kr2":
                    query = f'{d.year}년 {d.month}월 1~{d.day}일 수출 수입 억 달러 관세청 통관기준 {d.year}.{d.month}.{day+1}'
                queries[f"{key}_{d.date()}"] = query
    else:
        for t in pd.date_range("2023-01-01", END, freq="W-SUN"):
            start = t - pd.Timedelta(days=6)
            title = f"{start.month}月{start.day}日-{t.month}月{t.day}日全国物流保通保畅运行情况"
            if key == "cn":
                query = f'"{title}" {t.year}年 交通运输部 集装箱吞吐量 揽收量'
            elif key == "cn2":
                query = f'site:mot.gov.cn/zhuanti/wuliubtbc/qingkuangtongbao_wuliu/ {t.year}年 {title} 揽收量 集装箱吞吐量'
            else:
                raise ValueError(key)
            queries[f"{key}_{t.date()}"] = query
    return queries


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", choices=["kr", "kr2", "kr3", "kr4", "kr5", "cn", "cn2"])
    args = parser.parse_args()
    FOLDER.mkdir(exist_ok=True)
    if args.queries:
        print(json.dumps(plan(args.queries), ensure_ascii=False))


def articles(prefix):
    """Read publisher excerpts from public results and fetched pages."""
    import html
    from urllib.parse import urlsplit
    for p in sorted(FOLDER.glob(prefix+"*.txt")):
        for block in re.split(r"(?m)^---\n+(?=Title: )", p.read_text()):
            m = re.search(r"(?ms)^Title: (.*?)\nURL: (.*?)\nPublished: (.*?)\nAuthor: .*?\nHighlights:\n(.*)$", block)
            if not m:
                continue
            title, link, stamp, body = m.groups()
            if not link.startswith(("https://","http://")):
                continue
            pub = None
            if stamp[:4].isdigit():
                pub = pd.Timestamp(stamp).date()
            key = hashlib.sha256(link.encode()).hexdigest()[:16]
            full = BASE / ("page_"+key+".txt")
            if full.exists():
                text = full.read_text()
            else:
                text = body
            compact = re.sub(r"[\s*|]", "", html.unescape(title+" "+text))
            yield dict(file=p.name, url=link, domain=urlsplit(link).netloc, posted=pub,
                       text=compact, page=full.name if full.exists() else "", title=title)


def china():
    from altdata.sources import china_mot
    from alt import stamped_releases
    _, board = stamped_releases()
    records, links = [], {}
    for a in articles("cn"):
        t, posted, domain = a["text"], a["posted"], a["domain"]
        if not posted:
            continue
        title = china_mot.TITLE.search(t)
        if not title and "交通运输部" in t:
            title = re.search(china_mot.TITLE.pattern.removesuffix("全国物流保通保畅运行情况"), t)
        if not title:
            continue
        # Search indexes sometimes stamp a bulletin with the first day in
        # its title. For a dated bulletin use the actual on-page stamp.
        dates = [posted]
        for stamp in re.findall(r"20[2-3]\d-\d\d-\d\d", t):
            try:
                dates.append(dt.date.fromisoformat(stamp))
            except ValueError:
                continue
        for candidate in dates:
            try:
                d = china_mot._week(title, candidate)
                posted = candidate
                break
            except ValueError:
                continue
        else:
            continue
        if d.year < 2022 or posted > END:
            continue
        if domain.endswith("mot.gov.cn"):
            rank = 0
        elif domain.endswith(".gov.cn"):
            rank = 1
        elif domain.endswith(("cctv.com", "logclub.com", "zgjtqx.org.cn", "56ec.org.cn")):
            rank = 2
        elif "交通运输部" in t:
            rank = 3
        else:
            continue
        if d in board and posted < board[d] - dt.timedelta(days=2):
            continue
        ports = set(re.findall(r"集装箱吞吐量约?([\d.]+)万(?:标箱|TEU)", t))
        collected = set(re.findall(r"邮政快递(?:企业累计|企业|业|累计)?揽收量约?([\d.]+)亿件", t))
        if (not ports or not collected) and rank <= 2 and not a["page"]:
            links[a["url"]] = (d, rank)
        if len(ports) != 1 or len(collected) > 1:
            continue
        teu = round(float(next(iter(ports))) * 10000)
        parcels = round(float(next(iter(collected))) * 100000000) if collected else None
        if (teu <= 0) or (parcels is not None and parcels <= 0):
            continue
        stamp = max(posted, board.get(d, posted), d + dt.timedelta(days=1))
        records.append(dict(date=d, available=stamp, teu=teu, parcels=parcels, rank=rank,
                            source=a["url"], file=a["file"], page=a["page"], title=a["title"]))
    return pd.DataFrame(records).drop_duplicates(["date","source","teu","parcels"]), links


def korea():
    from altdata.sources import kcs_flash
    from alt import stamped_releases
    board, _ = stamped_releases()
    records, links = [], {}
    for a in articles("kr"):
        t, posted, domain = a["text"], a["posted"], a["domain"]
        m = kcs_flash.WINDOW.search(t)
        if m:
            try:
                d = kcs_flash._date(m)
            except ValueError:
                continue
            official_title = True
        elif posted and "관세청" in t:
            window = re.search(r"(?<!\d)(?:(\d{1,2})월|이달|이번달|지난|이날)1일?(?:[~∼～\-]|부터)(?:\d{1,2}월)?(10|20)일", t)
            if not window:
                continue
            d = dt.date(posted.year, int(window[1] or posted.month), int(window[2]))
            official_title = False
        else:
            continue
        if d < dt.date(2016, 1, 1) or d >= dt.date(2023, 8, 20):
            continue
        if domain.endswith("customs.go.kr"):
            rank = 0
        elif domain.endswith(("kdi.re.kr", "korea.kr")):
            rank = 1
        elif domain.endswith(("yna.co.kr","edaily.co.kr","fnnews.com","etoday.co.kr","newspim.com",
                              "joongang.co.kr","hani.co.kr","donga.com","chosun.com","mk.co.kr",
                              "hankyung.com","newsis.com","khan.co.kr","sisaweekly.com","ytn.co.kr",
                              "asiae.co.kr","news1.kr","sedaily.com","mt.co.kr","ajunews.com","kbs.co.kr", "newstomato.com","heraldcorp.com")):
            rank = 2
        elif "관세청" in t and domain.endswith((".co.kr", ".go.kr")):
            rank = 3
        else:
            continue
        if posted is None:
            if rank > 1 or not official_title:
                continue
            posted = board.get(d)
            if posted is None and rank == 0:
                m = re.search(rf"배포일시.*?({d.year})\.(\d{{1,2}})\.(\d{{1,2}})\.", t)
                if m:
                    posted = dt.date(*map(int, m.groups()))
        if posted is None or (posted-d).days not in range(0, 8):
            continue
        # Exa metadata can date a Korean morning issue on the prior UTC day.
        expected = board.get(d, d + dt.timedelta(days=1))
        stamp = max(posted, expected)
        if rank == 0 and d not in board:
            matches = re.findall(rf"({d.year})\.(\d{{1,2}})\.(\d{{1,2}})\.", t)
            dates = [dt.date(*map(int,r)) for r in matches if int(r[1]) == d.month and d.day < int(r[2]) < 29]
            if dates:
                stamp = max(min(dates), stamp)
        if rank > 1:
            # Use the public news item at the earliest on the next local day.
            stamp = max(stamp, posted + dt.timedelta(days=1))
        if not a["page"] and not domain.endswith("korea.kr"):
            links[a["url"]] = (d, rank)
        def amounts(label):
            seq = label + r"(?:액|금액|실적)?(?:\(통관기준[가-힣]*\))?(?:은|이|규모는)?(?:(?:전년(?:동기|같은기간)대비)?[\d.]+%[가-힣]{1,5})?([\d,]+)억(?:([\d,]+)만)?(?:미)?달러"
            vals = []
            for match in re.finditer(seq, t):
                amount = int(match[1].replace(",",""))*100 + int((match[2] or "0").replace(",",""))/100
                if "평균" not in t[max(0,match.start()-5):match.start()]:
                    vals.append((match.start(), amount))
            return vals
        exports, imports = amounts("수출"), amounts("수입")
        if not exports or not imports:
            continue
        i, exp = exports[0]
        j, imp = imports[0]
        if not 0 < j-i < 250 or not 0.45 < exp/imp < 2.0 or min(exp,imp)<5000:
            continue
        records.append(dict(date=d, available=stamp, exp=exp, imp=imp, rank=rank, source=a["url"],
                            file=a["file"], page=a["page"], title=a["title"], quote=t[max(0,i-44):j+26]))
    return pd.DataFrame(records).drop_duplicates(["date","source","exp","imp"]), links


def candidates(key, verbose=True):
    raw, links = (korea if key == "kr" else china)()
    if raw.empty:
        return raw, {}
    raw["sourced"] = raw.page.ne("")
    raw = raw.sort_values(["date", "rank", "sourced","available","source"],
                          ascending=[True,True,False,True,True])
    raw.to_csv(BASE / f"{key}_raw.csv", index=False)
    needed = {}
    if key == "kr":
        target = set(raw.date)
        for u,(d,r) in links.items():
            if ((d not in target and list(needed.values()).count(d) < 3)
                    or (r == 0 and raw[raw.date==d]["rank"].min()>r)):
                needed[u] = d
    else:
        target = set(raw.dropna(subset=["parcels"]).date)
        for u,(d,r) in sorted(links.items(), key=lambda t:t[1]):
            if d not in target and d not in needed.values():
                needed[u] = d
    if verbose:
        print(key,len(raw),raw.date.nunique(),len(needed),raw.drop_duplicates("date").groupby("rank").size().to_dict())
        print(raw.groupby(raw.date.map(lambda d:d.year)).date.nunique().to_dict())
        print("totals", len(target))
    return raw, {"page_"+hashlib.sha256(u.encode()).hexdigest()[:16]+".txt":u for u in needed}


def release_frames(chart):
    """Use the first complete article per observation in fixed source priority."""
    from alt import stamped_releases
    from altdata import core, holidays
    from snapshots import ROOT
    frames, receipts = {}, []
    kcs, _ = stamped_releases()
    for key, measures in [("kr", ["exp", "imp"]), ("cn", ["teu", "parcels"])]:
        raw, _ = candidates(key, verbose=False)
        raw = raw.dropna(subset=measures)
        if key == "kr":
            from urllib.parse import urlsplit
            for d, examples in raw.groupby("date"):
                amounts = examples[measures]
                if (amounts.max()-amounts.min()).max() <= 100:
                    continue
                # A date with inconsistent reprints needs corroboration from
                # at least three distinct publishers for the same pair. Never
                # reconstruct the missing amount from quoted growth or balance.
                outlets = examples.source.map(lambda u: urlsplit(u).netloc)
                support = pd.Series({idx: outlets[(amounts - row).abs().max(axis=1) <= 100].nunique()
                                     for idx, row in amounts.iterrows()})
                if support.max() < 3:
                    raw = raw.drop(examples.index)
                else:
                    raw = raw.drop(support[support < support.max()].index)
        for measure in measures:
            spread = raw.groupby("date")[measure].agg(lambda x: x.max() - x.min())
            # KCS rounds to USD 100 million in headlines. Two close estimates
            # can differ slightly from a headline. Never average sources.
            assert spread.max() <= (100 if key == "kr" else 0), spread.nlargest()
        selected = raw.drop_duplicates("date").copy()
        if key == "kr":
            assert selected.date.max() < min(dt.date.fromisoformat(chart[sid]["hist"]["d"][0])
                                             for sid in ("kr_exp20", "kr_imp20"))
            # Retain the news date + one day rather than backdating a reprint.
            # A report without an independent KCS posting date receives the
            # two-week floor and stays outside the strict clock.
            observed = selected.date.isin(kcs) | selected["rank"].le(1)
            floor = selected.date.map(lambda v: v + dt.timedelta(days=14))
            selected["available"] = selected.available.where(observed, floor)
            selected["vintage"] = observed.map({True: "observed", False: "lagged"})
            for day in (10, 20):
                part = selected[selected.date.map(lambda v: v.day == day)]
                for field in measures:
                    series = f"kr_{field}{day}"
                    f = part.set_index("date")[[field,"available","vintage","source"]].rename(columns={field:"value"})
                    frames[series] = f
        else:
            selected["vintage"] = "observed"
            for field in measures:
                series = f"cn_mot_{field}"
                f = selected.set_index("date")[[field,"available","vintage","source"]].rename(columns={field:"value"})
                replay = core.weekly(f.value, holidays=holidays.ASIA)
                check = pd.DataFrame(replay["hist"]).set_index("d")
                tab = pd.DataFrame(chart[series]["hist"]).set_index("d")
                for window in ("yoy4", "yoy13"):
                    cut = tab[window].dropna()
                    assert check[window].reindex(cut.index).eq(cut).all(), series
                frames[series] = f
        for r in selected.itertuples():
            evidence = r.page or r.file
            path = (BASE if r.page else FOLDER) / evidence
            receipts.append(dict(country={"kr":"KOR","cn":"CHN"}[key], date=r.date, available=r.available,
                                 vintage=r.vintage, source_priority=r.rank, url=r.source,
                                 evidence=str(path.relative_to(BASE)), sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    pd.DataFrame(receipts).to_csv(ROOT / "alt_issues.csv", index=False)
    return frames
