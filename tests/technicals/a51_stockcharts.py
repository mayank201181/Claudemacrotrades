"""Capture the StockCharts $UST10Y EOD summary and three public ChartSchool styles.

Capture-only dependencies: Inkscape and Tesseract. No screenshots or market
levels are kept in the normalized reference. The source SVG uses path outlines
for text. Read the printed indicator legends using OCR and the two plotted
cloud boundary paths from the vector chart, including the 26-session offset.
"""

import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from email.utils import parsedate_to_datetime
from hashlib import sha256
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree

SUMMARY = "https://stockcharts.com/freecharts/symbolsummary.html?sym=%24UST10Y"
STYLE = {
    "macd": "p59749230423",
    "bollinger": "p62195116429",
    "ichimoku": "p17629306858",
}


def download(root, name, url):
    file = root / ("stockcharts_" + name)
    meta = file.with_suffix(file.suffix + ".retrieval.json")
    if not file.exists() or not meta.exists():
        with urlopen(
            Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30
        ) as response:
            file.write_bytes(response.read())
            receipt = {
                "url": url,
                "utc": parsedate_to_datetime(response.headers["Date"]).isoformat(),
            }
            meta.write_text(json.dumps(receipt))
    info = json.loads(meta.read_text())
    if info["url"] != url:
        raise ValueError(f"Private cache belongs to a different request: {name}")
    info["sha256"] = sha256(file.read_bytes()).hexdigest()
    return file, info


def cloud_position(svg):
    chart = ElementTree.parse(svg).getroot()
    # Current conversion line ends at the last observed candle. Cloud lines
    # extend 26 chart steps beyond it. All these paths share a price panel.
    lines = [
        item
        for item in chart
        if item.get("clip-path") and "fill:none" in item.get("style", "")
    ]

    def points(item):
        return {
            float(x): float(y)
            for x, y in re.findall(r"[ML]([\d.]+),([\d.]+)", item[0].get("d", ""))
        }

    (conversion,) = [
        points(item) for item in lines if "stroke:#00008b;" in item.get("style", "")
    ]
    coordinates = sorted(conversion)
    last, step = coordinates[-1], coordinates[-1] - coordinates[-2]
    clouds = [
        points(item) for item in lines if "stroke-opacity:0.5;" in item.get("style", "")
    ]
    if len(clouds) != 2 or any(abs((max(x) - last) / step - 26) > 1e-6 for x in clouds):
        raise ValueError("Cloud legend style/displacement changed")
    # OHLC glyph has a vertical range and a right-facing closing tick.
    ticks = [
        item
        for item in chart
        if item.tag.endswith("}line")
        and any(c in item.get("style", "") for c in ("stroke:#000;", "stroke:#d00;"))
        and float(item.get("x1")) == last
        and float(item.get("x2")) > last
        and item.get("y1") == item.get("y2")
    ]
    if len(ticks) != 1:
        raise ValueError("Ambiguous last StockCharts OHLC closing tick")
    y = float(ticks[0].get("y1"))
    borders = [c[last] for c in clouds]
    if min(abs(b - y) for b in borders) < 1:
        raise ValueError("Cloud boundary too close to distinguish at chart resolution")
    return int(y < min(borders)) - int(y > max(borders))


def extract(root, asof):
    summary_url = "https://stockcharts.com/json/data?" + urlencode(
        {
            "cmd": "get-symbol-data",
            "symbols": "$UST10Y",
            "optionalFields": "symbolsummary",
            "src": "freecharts-symbol-summary",
        }
    )
    data, receipt = download(root, "summary.json", summary_url)
    (entry,) = json.loads(data.read_text())["symbols"]
    timestamp = datetime.strptime(entry["intradayDate"], "%Y-%m-%d %H:%M")
    if (
        entry["symbol"] != "$UST10Y"
        or not entry["companyInfo"]["isEOD"]
        or timestamp.date() != asof
        or datetime.strptime(entry["latestTrade"], "%d %b %Y").date() != asof
    ):
        raise ValueError(
            "StockCharts EOD summary belongs to a different instrument or session"
        )
    reference = {
        "rsi": float(entry["rsi"]),
        "sma50200": int(entry["sma50"] > entry["sma200"])
        - int(entry["sma50"] < entry["sma200"]),
    }
    method = {name: "StockCharts published EOD Symbol Summary" for name in reference}
    urls = {name: SUMMARY for name in reference}
    receipts = {"summary": receipt}
    timestamps = {name: receipt["utc"] for name in reference}

    def chart_item(item):
        study, style = item
        url = "https://stockcharts.com/c-sc/sc?" + urlencode(
            {
                "s": "$UST10Y",
                "w": 850,
                "i": style,
                "v": "svg",
                "p": "D",
                "ed": asof.isoformat(),
            }
        )
        file, record = download(root, study + ".svg", url)
        png = file.with_suffix(".png")
        subprocess.run(
            ["inkscape", str(file), "-w", "2125", "-o", str(png)],
            check=True,
            capture_output=True,
        )
        text = subprocess.check_output(
            ["tesseract", str(png), "stdout", "--psm", "11"],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        date_label = f"{asof.day}-{asof:%b-%Y}"
        if date_label not in text or "UST10Y" not in text or "(Daily)" not in text:
            raise ValueError(f"Date/instrument/timeframe mismatch on the {study} chart")
        if study == "macd":
            value = float(
                re.search(r"MACD\(12,26,9\)\s+Hist\s+([+\-\d.]+)", text).group(1)
            )
            if not value:
                raise ValueError("Printed histogram rounds to zero")
            value = int(value > 0) - int(value < 0)
        elif study == "bollinger":
            value = float(re.search(r"%B\(20,2\.0\)\s+([+\-\d.]+)", text).group(1))
        else:
            if not re.search(r"ICHIMOKU\(9,26,52\)", text, re.IGNORECASE):
                raise ValueError("Unexpected cloud parameters")
            value = cloud_position(file)
        return study, value, record

    with ThreadPoolExecutor(max_workers=3) as pool:
        for study, value, record in pool.map(chart_item, STYLE.items()):
            reference[study] = value
            urls[study] = record["url"]
            timestamps[study] = record["utc"]
            receipts[study] = record
            method[study] = (
                "StockCharts published SharpChart, latest close tick vs plotted cloud (26 sessions)"
                if study == "ichimoku"
                else "StockCharts published SharpChart indicator legend"
            )
    return {
        "source": "StockCharts:$UST10Y",
        "summary": SUMMARY,
        "last_bar": entry["intradayDate"],
        "session": asof.isoformat(),
        "readings": reference,
        "url": urls,
        "method": method,
        "receipts": receipts,
        "retrieved": timestamps,
    }
