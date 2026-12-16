"""Compare one public release with all appearances of the global index."""
import calendar
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from assemble import write_rows
from snapshot import get, CACHE


def signed(direction, amount):
    return Decimal(amount) * {"up": 1, "down": -1}[direction]


def main():
    data = (CACHE / "fao-paper/november.md").read_bytes()
    raw = " ".join(data.decode().split())
    uri = re.search(r"URL: (https://www\.fao\.org/newsroom/detail/\S+)", raw)[1]
    assert uri in (HERE / "fetch.mjs").read_text()
    pub = datetime.strptime(re.search(r"\b\d{2}/\d{2}/\d{4}\b", raw)[0], "%d/%m/%Y").date()
    text = re.search(
        r"The FAO Food Price Index .*?averaged [\d.]+ points in (\w+ \d{4}), "
        r"(down|up) ([\d.]+) percent from its revised (\w+) level but still "
        r"(up|down) ([\d.]+) percent from (\w+ \d{4})\.", raw)
    current, direction, change, prior, side, annual, base = text.groups()
    period = datetime.strptime(current, "%B %Y").date()
    previous = datetime.strptime(base, "%B %Y").date()
    assert previous == period.replace(year=period.year - 1)
    assert calendar.month_name[(period.month - 2) % 12 + 1] == prior
    end = period.replace(day=calendar.monthrange(period.year, period.month)[1])
    assert end < pub and (pub - end).days < 31
    mom, yoy = signed(direction, change), signed(side, annual)
    assert mom * yoy < 0
    rows = [x for x in get("countries", "countries.json")["rows"] if x["i"] == "fao_food_price_index"]
    assert len(rows) == len({x["c"] for x in rows}) == 20
    assert len({(x["d"], x["v"], x["src"]) for x in rows}) == 1
    out = []
    for x in rows:
        assert x["d"] == end.isoformat() and x["ag"] == "FAO" and x["f"] == "monthly"
        assert x["u"].startswith("% y/y") and "Global FAO" in x["note"]
        rounded = Decimal(str(x["v"])).quantize(yoy, rounding=ROUND_HALF_UP)
        assert rounded == yoy and rounded != mom and -rounded != yoy
        out.append(dict(country=x["c"], indicator=x["i"], observation=x["d"],
                        check="agrees", source_precision=yoy.as_tuple().exponent * -1))
    write_rows(HERE / "checks.csv", out)
    record = dict(url=uri, sha256=sha256(data).hexdigest(), release_date=pub.isoformat(),
                  period=end.isoformat(), rows=len(rows), independent_observations=1,
                  opposite_monthly_and_annual_signs=True, annual_at_precision=len(out))
    (HERE / "receipt.json").write_text(json.dumps(record, indent=2) + "\n")
    print(record)


if __name__ == "__main__":
    main()
