"""PBoC monthly financial statistics and AFRE stocks, original press vintages."""
import calendar
from datetime import date
from html import unescape
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urljoin
from pub35_aux import request

def extract(body):
    text = body.decode("utf-8-sig")
    text = re.sub(r"<(?:head|script|style)\b[^>]*>.*?</(?:head|script|style)>", "", text, flags=re.I|re.S)
    text = unicodedata.normalize("NFKC", " ".join(unescape(re.sub(r"<[^>]+>", " ", text)).split()))
    text = re.sub(r"\s+", "", text)
    title = re.search(r"(20\d{2})年([^<>]{0,12}?)(?:金融统计数据报告|社会融资规模存量统计数据报告)", text)
    if not title:
        return None, {}
    year = int(title[1])
    month = re.search(r"(\d{1,2})月",title[2])
    if month:
        month = int(month[1])
    elif "三季度" in title[2]:
        month = 9
    elif "半" in title[2]:
        month = 6
    elif "一季度" in title[2]:
        month = 3
    elif not title[2] or "全年" in title[2]:
        month = 12
    else:
        return None, {}
    day = date(year,month,calendar.monthrange(year,month)[1]).isoformat()
    prefix = {"m2":r"广义货币(?:供应量)?\(M2\)余额", "m1":r"狭义货币(?:供应量)?\(M1\)余额",
              "real_loans":r"(?:对|向)实体经济发放的人民币贷款余额"}
    result = {}
    for code, anchor in prefix.items():
        match = re.search(anchor+r"(?:为)?([\d,.]+)(万亿元|亿元)[,，]?(?:同比|比上年同期)(增长|下降|减少|增加)([\d.]+)%", text, re.I)
        if match:
            result[code] = float(match[1].replace(",","")) * (1 if match[2]=="万亿元" else 0.0001)
            result[code+"_yoy"] = float(match[4]) * (-1 if match[3] in ("下降","减少") else 1)
    return day, result

def parse(body, row):
    code = row["params"]["code"]
    history = json.loads(Path(__file__).with_name("a46_pbc_history.json").read_text())[code]
    anchor = set(sorted(history)[-3:])
    current = {}
    page = body
    for _ in range(50):
        for href, title in re.findall(r"""<a\b[^>]*href=["']([^"']+)["'][^>]*>(.*?)</a>""",page.decode("utf8"),re.S|re.I):
            title = unescape(re.sub(r"<[^>]*>", "", title)).strip()
            if not re.fullmatch(r"20\d\d年.{0,12}金融统计数据报告", title):
                continue
            day, values = extract(request("GET",urljoin(row["url"],unescape(href))))
            if not day or code not in values:
                raise ValueError("Missing published "+code+" in "+title)
            current[day] = values[code]
            if anchor <= current.keys():
                return sorted({**history, **current}.items())
        more = re.search(r"""queryArticleByCondition\(this,'([^']+)'\)[^>]*>下一页""",page.decode("utf8"))
        if not more:
            break
        page = request("GET",urljoin(row["url"],more[1]))
    raise ValueError("Could not link current PBoC press series to the original archive")
