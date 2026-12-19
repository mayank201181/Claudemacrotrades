"""Cross-check Treasury real yields and breakevens against Fed H.15. Counts only.

Run from the repository root with
python -m research.c17.check_real_rates --through 2026-12-18
"""
from argparse import ArgumentParser
from datetime import date
from decimal import Decimal
from io import BytesIO
import json
import re
from xml.etree.ElementTree import iterparse
from zipfile import ZipFile

from hybrid import transport, us_inflation

H15 = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip"


def fed(xml):
    series = {}
    for _, node in iterparse(xml):
        if not node.tag.endswith("}Series"):
            continue
        target = re.fullmatch(r"RIFLGFCY0?(5|7|10|20|30)(_XII)?_N\.B", node.get("SERIES_NAME", ""))
        if target:
            key = (int(target[1]), bool(target[2]))
            if key in series:
                raise ValueError("Duplicate H.15 maturity")
            values = series[key] = {}
            for item in node:
                if item.get("OBS_STATUS") != "A":
                    continue
                d = item.attrib["TIME_PERIOD"]
                if d in values:
                    raise ValueError("Duplicate H.15 date")
                values[d] = Decimal(item.attrib["OBS_VALUE"]) * 100
        node.clear()
    return series


def check(end, get=transport.get_bytes):
    nominal, real = [us_inflation.treasury(get, flag, date(2003, 1, 1), end) for flag in (False, True)]
    with ZipFile(BytesIO(get(H15))) as archive, archive.open("H15_data.xml") as xml:
        reference = fed(xml)
    rows = []
    for t in us_inflation.TENORS:
        implied = us_inflation.breakeven(nominal[t], real[t])
        if implied.keys() != nominal[t].keys() & real[t].keys():
            raise ValueError("Breakevens do not match the observed intersection")
        shared = implied.keys() & reference[t, True].keys() & reference[t, False].keys()
        if not shared:
            raise ValueError(f"No H.15 overlap at {t}Y")
        for d in shared:
            if (real[t][d] != reference[t, True][d] or
                    implied[d] != reference[t, False][d] - reference[t, True][d]):
                raise ValueError(f"H.15 mismatch at {t}Y on {d}")
        rows.append(dict(years=t, treasury_dates=len(implied), treasury_last=max(implied),
                         checked=len(shared), common_last=max(shared),
                         zero=sum(v == 0 for v in implied.values()),
                         negative=sum(v < 0 for v in implied.values())))
    return rows


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--through", type=date.fromisoformat, required=True)
    print(json.dumps(check(parser.parse_args().through), indent=2))
