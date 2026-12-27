"""Design constants and the trading calendar. No network access or market data in this module."""

from __future__ import annotations

import os
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from hybrid.cache import atomic_text
from technicals.feeds import fx_closed

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[1]
HOME = Path(os.getenv("C51_HOME", "/workspace/scratch/c51")).resolve()
if HOME == REPO or REPO in HOME.parents:
    raise ValueError("C51_HOME must be outside Git")
NY = ZoneInfo("America/New_York")
DAY = pd.Timedelta(days=1)
ASOF = "2026-12-27"
END = pd.Timestamp("2026-12-24")
CUT = pd.Timestamp("2019-01-01")
# C25's global NY sessions. Do not apply local holidays to an offshore FX close.
b = pd.bdate_range("1999-01-01", END)
DAYS = b[~fx_closed(b) & ~b.isin(pd.to_datetime(["2016-12-26", "2017-01-02", "2022-12-26"]))]
N = len(DAYS)
SPLIT = int(DAYS.searchsorted(CUT))
SEED, DRAWS, Q = 20261227, 2_000, 0.10
WINDOWS = ("news", "wait", "first20", "rest")
STAGE_TESTS = [f"{a}.{s}" for a in ("main", "basket") for s in WINDOWS]
PRIMARY = STAGE_TESTS + ["exNO_" + k for k in STAGE_TESTS] + ["NO.news", "NO.month"]
COST = dict(
    USD=0,
    EUR=4,
    SEK=6,
    NOK=6,
    CAD=4,
    MXN=8,
    ZAR=12,
    SGD=5,
    THB=12,
    INR=10,
    KRW=10,
    BRL=15,
    TRY=20,
    RUB=35,
    ILS=15,
    ISK=40,
    COP=25,
    CLP=25,
    PEN=25,
    ARS=75,
    CZK=12,
    HUF=15,
    UAH=75,
    Brent=10,
)
# Each positive unit is a USD value of the domestic currency. Subtract the comparator.
PEERS = {
    "SEK": {"EUR": 0.5, "NOK": 0.5},
    "NOK": {"EUR": 0.5, "SEK": 0.5, "Brent": 0.10},
    "ISK": {"EUR": 0.5, "NOK": 0.5},
    "ILS": {"EUR": 0.5, "ZAR": 0.5},
    "INR": {"SGD": 0.5, "THB": 0.5},
    "KRW": {"SGD": 0.5, "THB": 0.5},
    "RUB": {"NOK": 0.5, "CAD": 0.5},
    "TRY": {"ZAR": 0.5, "MXN": 0.5},
    "MXN": {"ZAR": 0.5, "CAD": 0.5},
    "BRL": {"MXN": 0.5, "ZAR": 0.5},
    **{c: {"MXN": 0.5, "CAD": 0.5} for c in ("COP", "CLP", "PEN", "ARS")},
    **{c: {"EUR": 0.5, "ZAR": 0.5} for c in ("CZK", "HUF", "UAH")},
}
MAIN = {c: ("EUR" if c in {"SEK", "NOK", "ISK", "CZK", "HUF"} else "USD") for c in PEERS}
G10 = {"EUR", "NOK", "SEK", "CAD"}
FLOOR = {c: (5.0 if c in G10 else 10.0) for c in PEERS}
DRAFT = {
    "c18": "5ebdd803ee0c5f39d6aea6764f5180e471320acc",
    "c23": "b4c4555ac7683de6496729f564091696234231bc",
    "c24": "9565b1ed99593c02856414964d0bfcf63778697b",
    "c25": "67229f64175e53949064ba67393f031543ee02de",
}
MAIN_PIN = "185fdff5bb341f5155bea20ec61d61da073ba4df"
SURVEY = "https://data.bis.org/static/bulk/WS_DER_OTC_TOV_csv_col.zip"
POLICY = "https://data.bis.org/static/bulk/WS_CBPOL_csv_col.zip"
REFERENCE = "https://data.bis.org/static/bulk/WS_XRU_csv_col.zip"


def label(i):
    return DAYS[i].date().isoformat() if i is not None and 0 <= i < N else ""


def idx(day):
    return int(DAYS.searchsorted(pd.Timestamp(day))) if day else None


def last(day):
    return int(DAYS.searchsorted(pd.Timestamp(day), "right")) - 1 if day else None


def event_index(row):
    """First session whose close follows publication. Never assign a time to an empty date."""
    if not row["news"]:
        return None
    day = pd.Timestamp(row["news"])
    if row["hour"]:
        stamp = pd.Timestamp(f"{row['news']} {row['hour']}", tz=row["zone"]).tz_convert(NY)
        day = stamp.tz_localize(None).normalize() + (DAY if stamp.hour >= 17 else 0 * DAY)
    elif row["time_basis"] == "after NY close":
        day += DAY
    return idx(day)


def uncertain_clock(row):
    """Bounds can settle a date. A correction time cannot timestamp the initial release."""
    basis = row["time_basis"].lower()
    return (not row["hour"] and basis not in ("before ny close", "after ny close")) or any(
        word in basis for word in ("proxy", "scheduled", "unknown")
    )


def qualify(r):
    if not r["news"] or not r["start"]:
        return "missing date"
    if r["start"] < r["news"]:
        return "announced after start"
    if r.get("date_conflict") == "yes":
        return "conflicting calendar"
    if r.get("start_status") in ("inferred", "later confirmation", "retrospective"):
        return "unconfirmed ex ante start"
    if (r["id"].startswith("MXN_q") and r["id"] != "MXN_q200304") or r["kind"] in ("reset", "fiscal"):
        return "mechanical reset"
    if r["kind"] not in ("spot", "hedge", "auction"):
        return "separate instrument"
    if r["currency"] == "NOK":
        if r["change50"] != "yes" and r.get("release_class") != "restart":
            return "routine or unverified change"
        if r.get("firm_news") == "no":
            return "official series only"
    if int(r["sign"]) == 0:
        return "no directional flow"
    if r["id"] == "MXN_200303":
        return "state-contingent rule"
    if r.get("original") == "no":
        return "secondary source"
    if r["id"] == "SE2027":
        return "live holdout"
    return "scheduled"


def weights(c, book, no_oil=False):
    if book == "basket":
        terms = PEERS[c]
    elif book == "main":
        terms = {MAIN[c]: 1.0}
    elif book == "Nordic_peer":
        terms = {"NOK" if c != "NOK" else "SEK": 1.0}
    else:
        # Named secondary cross, expressed in domestic strength units as well.
        terms = {book: 1.0}
    return {c: 1.0, **{k: -v for k, v in terms.items() if k != "USD" and not (k == "Brent" and no_oil)}}


def cost(c, book, no_oil=False):
    return float(sum(abs(v) * COST[k] for k, v in weights(c, book, no_oil).items()))


def budgets(currencies):
    base = (
        "https://github.com/mayank201181/Claudemacrotrades/blob/"
        + DRAFT["c24"]
        + "/research/c24/code/design.py#L39-L53"
    )
    rows = []
    for c in sorted(currencies):
        for which in ("main", "basket"):
            for leg, weight in weights(c, which).items():
                named = leg in (
                    "EUR",
                    "SEK",
                    "NOK",
                    "CAD",
                    "KRW",
                    "INR",
                    "BRL",
                    "MXN",
                    "ZAR",
                    "THB",
                    "SGD",
                    "Brent",
                )
                rows.append(
                    dict(
                        currency=c,
                        book=which,
                        pair=MAIN[c] + c if which == "main" else "basket",
                        leg=leg,
                        weight=weight,
                        leg_budget_bp=COST[leg],
                        contribution_bp=abs(weight) * COST[leg],
                        round_trip_bp=cost(c, which),
                        normal_floor_bp=FLOOR[c],
                        source=base,
                        basis="C24 budget" if named else "C51 assumption extending C24 budgets",
                    )
                )
    frame("costs", rows)


def frame(name, rows, cols=None):
    df = pd.DataFrame(rows, columns=cols)
    if df.shape[1] == 0:
        raise ValueError(f"Missing columns for {name}")
    # programmes.csv doubles as an input. An interrupted write must leave it replayable.
    atomic_text(
        OUT / (name + ".csv"),
        lambda f: df.to_csv(f, index=False, float_format="%.7g", lineterminator="\n"),
    )
    return df


def normal(r, floor):
    """r[t] is the return ending at close t. The scale never contains r[t]."""
    return (r.abs().rolling(21, min_periods=21).mean().shift(1) * 1.2533).clip(lower=floor)


def ranges(row, shift=0, observed=False):
    """Inclusive return indices. Flag simultaneous announcements in both descriptive windows."""
    i = event_index(row)
    i = i + shift if i is not None else None
    # A later suspension cannot retrospectively shorten a published plan.
    deadline = row["end"] if observed else row.get("plan_end", row["end"])
    a, b = idx(row["start"]), last(deadline)
    if deadline and pd.Timestamp(deadline) > END:
        b = N
    f = min(a + 19, b) if a is not None and b is not None else (a + 19 if a is not None else None)
    intervals = {
        "news": (i, i),
        "wait": (i + 1 if i is not None else None, a - 1 if a is not None else None),
        "first20": (a, f),
        "rest": (a + 20 if a is not None else None, b),
        "fixed20": (a, a + 19 if a is not None else None),
    }
    if row["currency"] == "NOK" and row.get("month"):
        first = pd.Timestamp(row["month"] + "-01")
        end = first + pd.offsets.MonthEnd(0)
        intervals["month"] = (
            idx(first.date().isoformat()),
            last(end.date().isoformat()) if end <= END else N,
        )
        if row.get("release_class") == "monthly":
            from .evidence.prepare_norway import workdays

            # Planned last Oslo business day. Do not consult the next notice's realised date.
            cut = idx(workdays(row["month"])[-1].isoformat()) - 1
            intervals["before_next"] = (intervals["month"][0], cut if end <= END else N)
        if row.get("release_class") == "revision":
            intervals["remainder"] = (
                max(a, i + 1) if a is not None and i is not None else None,
                intervals["month"][1],
            )
    return intervals


def split_of(a, b):
    if a is None or b is None or a > b or b >= N or a < 1:
        return ""
    return "early" if b < SPLIT else "late" if a >= SPLIT else "crosses"
