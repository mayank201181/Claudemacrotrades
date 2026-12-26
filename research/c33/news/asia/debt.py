"""US Treasury net borrowing announcements. Decimal USD billions, net paydowns negative."""

import re
import subprocess
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from lxml import html

ISSUE = re.compile(
    r"(borrow|issue|net borrowing of marketable debt to total|pay ?down(?: in marketable debt of)?)"
    r" \$([\d,.]+) (billion|trillion)",
    re.IGNORECASE,
)
REVISION = re.compile(
    r"((?:borrowing|pay ?down) estimate|current estimate) is \$([\d,.]+) (billion|trillion)"
    r" (higher|larger|lower) than announced",
    re.IGNORECASE,
)
CASH = re.compile(r"cash balance (?:of |was |is |at )?\$([\d,.]+) (billion|trillion)", re.IGNORECASE)


def convert(num, unit):
    return int(Decimal(num.replace(",", "")) * (1000 if unit.lower() == "trillion" else 1))


def extract(path):
    # The Aug 2015 release is a PDF in the Treasury archive.
    if path.read_bytes().startswith(b"%PDF"):
        body = subprocess.check_output(["pdftotext", str(path), "-"], text=True)
        assert "August 3, 2015" in body
        day, stamp = "2015-08-03", None
    else:
        tree = html.parse(str(path))
        dt = tree.xpath("//time")[0]
        stamp = datetime.fromisoformat(dt.get("datetime"))
        day = stamp.date().isoformat()
        # Retain the press release body. Earlier files use an older DOM.
        block = dt
        for _ in range(4):
            block = block.getparent()
        body = " ".join(block.itertext())
        if len(body) < 350:
            body = " ".join(tree.xpath("//body")[0].itertext())
        if "Press ReleasesTreasury" in body:
            body = body[body.rfind("Press ReleasesTreasury") :]
    quarter = (int(day[5:7]) + 2) // 3
    assert path.name == f"ust{day[:4]}Q{quarter}.html", path
    return " ".join(body.split()), day, stamp


def sourcefiles():
    # 2004Q4 supplies the comparator for 2005Q1.
    return [f"ust{y}Q{q}.html" for y in range(2004, 2027) for q in range(1, 5) if y > 2004 or q == 4]


def us():
    prior = previous = old = None
    for file in sourcefiles():
        s, day, stamp = extract(Path(file))
        pair = [
            convert(val, unit) * (-1 if verb.lower().startswith("pay") else 1)
            for verb, val, unit in ISSUE.findall(s)[:2]
        ]
        assert len(pair) == 2, file
        actual, following = pair
        balances = [convert(x, y) for x, y in CASH.findall(s)]
        if prior is not None:
            # First screen every consecutive pair by the published amounts. From 2008
            # additionally reconcile against the stated revision, rounded independently.
            delta = actual - prior
            if day >= "2008-01-01":
                revision = REVISION.search(s)
                assert revision, file
                stated = convert(revision[2], revision[3]) * (-1 if revision[4].lower() == "lower" else 1)
                if "pay" in revision[1].lower():
                    stated = -stated
                assert (delta >= 50) == (stated >= 50), file
                if delta >= 50:
                    assert abs(delta - stated) <= 1, file
                    delta = stated
            if delta >= 50:
                # Revised/old target cash are first current and second prior balances.
                # Starting cash is last quarter's realised vs estimated close.
                adjustment = delta - balances[0] + previous[1] + balances[2] - previous[0]
                yield file, old, actual, prior, delta, adjustment, balances, previous, day, stamp
        prior, previous, old = following, balances, file


if __name__ == "__main__":
    for f, g, a, p, d, ca, cb, pb, day, stamp in us():
        print(day, f, a, p, d, ca)
