"""DTCC FX option print extraction. T is calendar days / 365. DF_quote = 1.

Public inputs: CFTC Part 43/45 specification (fields Call/Put currency and
amount; strike currency pair; exchange rate basis; first exercise date),
https://www.cftc.gov/media/9921/Part43_45TechnicalSpecification12132023CLEAN/download .
The quote basis U/Q means one unit of U costs the reported amount of Q.
Public amounts may be rounded; only explicitly plus-capped rows are rejected.
"""
from __future__ import annotations

import csv
import io
import itertools
import math
import re
import zipfile
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from functools import lru_cache
from statistics import median

COLUMNS = ("date_utc exec_ts_utc pair product call_put expiry days strike "
           "notional_base premium_ccy premium_amt premium_per_unit spot "
           "spot_bar_ts fwd fwd_flag iv delta dissemination_id").split()
PAIRS = ("EURUSD USDJPY GBPUSD AUDUSD NZDUSD USDCAD USDCHF EURJPY AUDJPY EURGBP "
         "USDCNH USDKRW USDTWD USDINR USDSGD USDIDR USDPHP USDTHB USDMYR USDMXN").split()
INDEX_PAIR = {frozenset((p[:3], p[3:])): p for p in PAIRS}
FIELDS = {
    "id": ("dissemination identifier", "dissemination id"),
    "action": ("action type",), "event": ("event type",),
    "package": ("package indicator", "package transaction indicator"),
    "package_id": ("package identifier", "package transaction identifier"),
    "pkg_price": ("package transaction price",), "pkg_spread": ("package transaction spread",),
    "pkg_price_notation": ("package transaction price notation",),
    "pkg_spread_notation": ("package transaction spread notation",),
    "location": ("settlement location",),
    "exec": ("execution timestamp",), "expiry": ("expiration date", "expiry date"),
    "exercise": ("first exercise date",), "value_date": ("maturity date of the underlier",),
    "underlier": ("upi underlier name",),
    "product": ("product name",), "fisn": ("upi fisn", "instrument short name"),
    "style": ("option style", "option exercise style", "upi option exercise style"),
    "call_currency": ("call currency", "call currency-leg 1"),
    "put_currency": ("put currency", "put currency-leg 1"),
    "call_amount": ("call amount", "call amount-leg 1"),
    "put_amount": ("put amount", "put amount-leg 1"),
    "ccy1": ("notional currency-leg 1",), "ccy2": ("notional currency-leg 2",),
    "n1": ("notional amount-leg 1",), "n2": ("notional amount-leg 2",),
    "premium": ("option premium amount",), "premium_ccy": ("option premium currency",),
    "strike": ("strike price",), "strike_pair": ("strike price currency/currency pair", "strike price currency pair"),
    "ex_rate": ("exchange rate",), "basis": ("exchange rate basis",),
}
MISSING = {"", "N/A", "NA", "NULL", "NOT AVAILABLE"}
EXOTIC = re.compile(r'BARRIER|DIGITAL|BINARY|TARGET|EXOTIC|BASKET|PACKAGE|STRADDLE|STRANGLE|COLLAR|KNOCK|TOUCH|ACCU|TAR[NF]|NON[ _-]?STANDARD|\bNSTD\b|VARIANCE|VOLATILITY|(?:^|\W)SWAPS?(?:\W|$)')
FORWARD = re.compile(r'\b(?:FORWARD|FWD|NDF)\b')
NDO = re.compile(r'\b(?:NDO|ND[ -]?OPT(?:ION)?|NON DELIVERABLE (?:FX )?OPT(?:ION)?)\b')
VANILLA = re.compile(r'\bVANILLA\b|\bO VAN\b')


def _key(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


class Rejected(Exception):
    """Each row is assigned the first applicable rejection reason."""


# These exact spellings occurred as implausible FX outrights, including rare
# values that otherwise entered the forward reference population. Field 89
# requires the agreed forward exchange rate. This is a field-specific data
# quality rule; CFTC's explicit all-nine defaults apply to package fields.
UNAVAILABLE_EXCHANGE_RATES = {"99999.9999999999999", "999999999999.99999"}


class _RecordingLines:
    """Buffer physical lines of the current record only, for CSV resynchronization."""
    def __init__(self, source):
        self.source = iter(source)
        self.lines = []

    def __iter__(self):
        return self

    def __next__(self):
        line = next(self.source)
        self.lines.append(line)
        return line


def _strict_records(source):
    lines = _RecordingLines(source)
    reader = csv.reader(lines, strict=True)
    while True:
        lines.lines.clear()
        try:
            yield next(reader)
        except StopIteration:
            break
        except csv.Error:
            # Python's reader natively joins valid multiline fields. If an
            # invalid quote consumed a later dissemination record before it
            # errored, replay the suffix beginning at that record's full ID
            # and original-ID/action columns. Single-line errors resume on
            # the very next physical line.
            for i, line in enumerate(lines.lines[1:], 1):
                if re.match(r'^"[0-9]+","[0-9]*","[A-Z]{4}"', line):
                    lines.source = itertools.chain(lines.lines[i:], lines.source)
                    break
            reader = csv.reader(lines, strict=True)
            yield None


def _rows(path):
    with zipfile.ZipFile(path) as archive:
        members = [n for n in archive.namelist() if n.lower().endswith(".csv")]
        if len(members) != 1:
            raise ValueError(f"Expected one CSV in {path}, found {members!r}")
        with archive.open(members[0]) as data, io.TextIOWrapper(
                data, encoding="utf-8-sig", newline="") as source:
            reader = _strict_records(source)
            header = next(reader, None)
            if not header:
                raise ValueError(f"Missing DTCC header in {path}")
            lookup = {_key(name): i for i, name in enumerate(header)}
            indexes = {field: next((lookup[_key(n)] for n in aliases if _key(n) in lookup), None)
                       for field, aliases in FIELDS.items()}
            for name in ("id", "action", "event", "exec", "expiry", "package", "premium", "strike"):
                if indexes[name] is None:
                    raise ValueError(f"Missing required FX column {name!r} in {path}")
            if indexes["product"] is None and indexes["fisn"] is None:
                raise ValueError(f"Missing product descriptions in {path}")
            for values in reader:
                if values is None:
                    yield None
                    continue
                if not values:
                    continue
                if len(values) != len(header):
                    yield None
                    continue
                yield {field: values[i].strip() if i is not None else ""
                       for field, i in indexes.items()}


@lru_cache(maxsize=8192)
def _family(product, fisn):
    label = f"{product} {fisn}".upper().replace("_", " ").replace("-", " ")
    if EXOTIC.search(label):
        return None
    if NDO.search(label):
        return "NDO"
    if VANILLA.search(label) and ("OPTION" in label or "/O " in label):
        return "Vanilla"
    if FORWARD.search(label) and "OPTION" not in label and "/O " not in label and "NON STD" not in label:
        return "Forward"
    return None


def _positive(s):
    try:
        n = float(s.replace(",", ""))
    except (ValueError, TypeError):
        return None
    return n if n > 0 and math.isfinite(n) else None


@lru_cache(maxsize=2048)
def _two_ccys(s):
    m = re.fullmatch(r"([A-Z]{3})[ /-]?([A-Z]{3})", s.strip().upper())
    return m.groups() if m else ()


def _pair(row):
    currencies = set()
    for field in ("ccy1", "ccy2", "call_currency", "put_currency"):
        value = row[field].upper()
        if value not in MISSING:
            currencies.add(value)
    for field in ("strike_pair", "basis", "underlier"):
        currencies.update(_two_ccys(row[field]))
    return INDEX_PAIR.get(frozenset(currencies))


def _amounts(row):
    return [(row[c].upper(), _positive(row[a])) for c, a in
            (("call_currency", "call_amount"), ("put_currency", "put_amount"),
             ("ccy1", "n1"), ("ccy2", "n2"))]


def _oriented(row, raw_rate, basis, pair, spot, is_forward, audit):
    """Normalize the outright using unit evidence, never the option's premium."""
    kind = "forward_exchange_rate" if is_forward else "invalid_strike"
    rate = _positive(raw_rate)
    if rate is None:
        raise Rejected(kind)
    inverse = 1. / rate
    if rate == inverse:
        return rate
    oriented_pair = "".join(_two_ccys(basis))
    reported = None
    if oriented_pair == pair:
        reported = rate
    elif oriented_pair == pair[3:] + pair[:3]:
        reported = inverse
    # Some prints label the reciprocal orientation. Two uncapped amounts
    # independently imply K = contractual quote amount / base amount.
    amounts = _amounts(row)
    base = next((v for c, v in amounts if c == pair[:3] and v), None)
    quote = next((v for c, v in amounts if c == pair[3:] and v), None)
    if base and quote:
        implied = quote / base
        # Public amounts are rounded. Accept only an unambiguous match within
        # 2% in log space. If both candidates are close, retain source basis.
        direct_matches = abs(math.log(rate / implied)) <= .02
        inverse_matches = abs(math.log(inverse / implied)) <= .02
        if direct_matches != inverse_matches:
            normalized = rate if direct_matches else inverse
            if audit is not None and normalized != reported:
                key = "forward" if is_forward else "strike"
                change = "basis_corrected" if reported is not None else "basis_recovered"
                audit[f"{key}_{change}"] += 1
            return normalized
    if reported is None:
        raise Rejected(kind + "_basis")
    if is_forward and abs(math.log(reported / spot)) > 1. and abs(math.log(1. / reported / spot)) <= .10:
        # Uncorroborated unit ambiguity: reject; do not choose units by spot.
        raise Rejected("forward_units_unverified")
    return reported


def _side(row, pair):
    c, p = row["call_currency"].upper(), row["put_currency"].upper()
    base, quote = pair[:3], pair[3:]
    if c in MISSING:
        c = ""
    if p in MISSING:
        p = ""
    if (c, p) in ((base, quote), (base, ""), ("", quote)):
        return "CALL"
    if (c, p) in ((quote, base), ("", base), (quote, "")):
        return "PUT"
    raise Rejected("unknown_call_put")


def _ts(s):
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError as e:
        raise Rejected("invalid_exec_ts") from e
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)


def _notional(row, pair, k):
    amounts = _amounts(row)
    # Use the base amount if present. Contractual strike converts the quote leg.
    for c, factor in ((pair[:3], 1.), (pair[3:], 1. / k)):
        for currency, amount in amounts:
            if currency == c and amount:
                return amount * factor
    raise Rejected("missing_notional")


def _premium(row, pair, spot, n_base):
    p = _positive(row["premium"])
    if p is None:
        raise Rejected("invalid_premium")
    c = row["premium_ccy"].upper()
    if c == pair[3:]:
        return c, p, p / n_base
    if c == pair[:3]:
        return c, p, p * spot / n_base
    raise Rejected("unsupported_premium_ccy")


def _utc_iso(t):
    return t.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _black(f, k, root_t, vol, sign):
    s = vol * root_t
    d1 = math.log(f / k) / s + s / 2
    d2 = d1 - s
    cdf1 = .5 * math.erfc(-sign * d1 / math.sqrt(2.))
    cdf2 = .5 * math.erfc(-sign * d2 / math.sqrt(2.))
    return sign * (f * cdf1 - k * cdf2), sign * cdf1


def _invert(f, k, days, target, side):
    if not math.isfinite(f) or f <= 0:
        raise Rejected("invalid_forward")
    sign = 1 if side == "CALL" else -1
    rt = math.sqrt(days / 365.)
    low, high = .005, 1.50
    p_low = _black(f, k, rt, low, sign)[0]
    p_high = _black(f, k, rt, high, sign)[0]
    if target < p_low:
        raise Rejected("iv_below_lower_bound")
    if target > p_high:
        raise Rejected("iv_above_upper_bound")
    # Equality on a numerically flat intrinsic-value plateau is not identified.
    if target <= max(0., sign * (f - k)):
        raise Rejected("iv_no_time_value")
    while high - low > 1e-7:
        mid = (low + high) / 2
        if _black(f, k, rt, mid, sign)[0] < target:
            low = mid
        else:
            high = mid
    iv = (low + high) / 2
    return iv, _black(f, k, rt, iv, sign)[1]


def wing_25(delta):
    """Observed wing band, signed unadjusted Black forward delta on the pair's base.

    The Hybrid parser returns *all* solved deltas before its weekly ATM filter.
    Vol uses the same units but only forward references available at execution.
    Rounding here stabilises the band edges against inversion tolerance.
    """
    return .20 <= round(abs(delta), 6) <= .30


def _package_value(raw, notation, spread=False):
    value = raw.strip().upper().replace(",", "")
    if value in MISSING or value in {"NONE", "NOT APPLICABLE"}:
        return False
    if notation == "1":
        return value != "99999.9999999999999"
    if notation == "3":
        return value != "9.9999999999"
    if notation == "4":
        return not (spread and value == "99999")
    return value not in {"99999.9999999999999", "9.9999999999"}


def _parse(row, spot_lookup, references, seen, audit, exact):
    if row is None:
        raise Rejected("malformed_row")
    if row["action"].upper() not in {"NEWT", "NEW"}:
        raise Rejected("not_new")
    if row["event"].upper() not in {"TRAD", "TRADE"}:
        raise Rejected("not_trade")
    if (row["package"].upper() not in {"", "N", "NO", "FALSE", "0"}
            or row["package_id"].upper() not in MISSING
            or _package_value(row["pkg_price"], row["pkg_price_notation"])
            or _package_value(row["pkg_spread"], row["pkg_spread_notation"], spread=True)):
        raise Rejected("package")
    family = _family(row["product"], row["fisn"])
    if not family:
        raise Rejected("unsupported_product")
    if family != "Forward" and any(row[k].endswith("+") for k in ("n1", "n2", "call_amount", "put_amount")):
        raise Rejected("capped_notional")
    # CFTC Part 43/45 1.3.8, Table 4: CNY + HK is offshore CNH.
    # Keep the reported premium currency for audit while using market pair
    # aliases in conversions; never treat unqualified CNY as CNH.
    premium_ccy_reported = row["premium_ccy"].upper()
    if row["location"].upper() == "HK":
        for field in ("ccy1", "ccy2", "call_currency", "put_currency", "strike_pair",
                      "basis", "underlier", "premium_ccy"):
            row[field] = row[field].upper().replace("CNY", "CNH")
    pair = _pair(row)
    if pair is None:
        raise Rejected("unsupported_or_ambiguous_pair")
    t = _ts(row["exec"])
    try:
        expiry = date.fromisoformat(row["expiry"][:10])
    except ValueError as e:
        raise Rejected("invalid_expiry") from e
    days = (expiry - t.date()).days
    if family != "Forward":
        if not 3 <= days <= 200:
            raise Rejected("days_outside_3_200")
        style = row["style"].upper()
        if style not in ("EURO", "EUROPEAN"):
            if style not in MISSING:
                raise Rejected("non_european_style")
            # CFTC field 112: the first exercise date equals expiration for a
            # European option. ISDA classification restricts NDO to European.
            if row["exercise"][:10] != expiry.isoformat() and family != "NDO":
                raise Rejected("european_style_unverified")
            if family == "NDO" and row["exercise"][:10] not in ("", expiry.isoformat()):
                raise Rejected("non_european_style")
    elif not 0 <= days <= 215:
        raise Rejected("forward_outside_match_window")
    identity = row["id"]
    if not identity:
        raise Rejected("missing_id")
    if identity in seen:
        raise Rejected("duplicate_id")
    match = spot_lookup(pair, t)
    if match is None:
        raise Rejected("no_spot")
    spot, bar = match
    if not math.isfinite(spot) or spot <= 0 or not 0 <= (t - bar).total_seconds() <= 7200:
        raise Rejected("no_spot")
    if family == "Forward":
        if row["ex_rate"].replace(",", "") in UNAVAILABLE_EXCHANGE_RATES:
            raise Rejected("forward_placeholder")
        outright = _oriented(row, row["ex_rate"], row["basis"], pair, spot, True, audit)
        references[t.date().isoformat(), pair][expiry.toordinal()].append(outright - spot)
        # An outright deliverable FX forward expires at settlement. NDF fixes
        # and non-standard contracts are excluded from the delivery-date override.
        if "NDF" not in (row["fisn"]+" "+row["product"]).upper() and family == "Forward":
            exact[t.date().isoformat(),pair,expiry.isoformat()].append(outright / spot)
        seen.add(identity)
        raise Rejected("forward_reference")
    basis = row["strike_pair"] if _two_ccys(row["strike_pair"]) else row["basis"]
    k = _oriented(row, row["strike"], basis, pair, spot, False, audit)
    if abs(math.log(k / spot)) > .10:
        raise Rejected("strike_outside_moneyness")
    side = _side(row, pair)
    notional = _notional(row, pair, k)
    ccy, amt, per_unit = _premium(row, pair, spot, notional)
    seen.add(identity)
    return dict(date_utc=t.date().isoformat(), exec_ts_utc=_utc_iso(t), pair=pair, product=family,
                call_put=side, expiry=expiry.isoformat(), days=days, strike=k, notional_base=notional,
                premium_ccy=premium_ccy_reported, premium_amt=amt, premium_per_unit=per_unit, spot=spot,
                spot_bar_ts=_utc_iso(bar), dissemination_id=identity,
                value_date=row["value_date"][:10] if family=="Vanilla" and row["value_date"][:10]>=expiry.isoformat() else "")


def report_rows(path):
    """Require evidence of a real report before accepting even a zero-ATM result.

    Keep malformed-row accounting. Corrections and unsupported instruments still
    establish report presence. A holiday cannot be inferred from an empty CSV.
    """
    seen = False
    for row in _rows(path):
        if row and row["id"].upper() not in MISSING and row["action"].upper() not in MISSING:
            seen = True
        yield row
    if not seen:
        raise ValueError("DTCC FX report contains no usable source records")


def process_zip(path, spot_lookup, audit=None):
    """Return (print records, mutually exclusive exclusion counts, original row count)."""
    counts, candidates, kept = Counter(), [], []
    references = defaultdict(lambda: defaultdict(list))
    seen = set()
    exact = defaultdict(list)
    total = 0
    for row in report_rows(path):
        total += 1
        try:
            candidates.append(_parse(row, spot_lookup, references, seen, audit, exact))
        except Rejected as e:
            counts[str(e)] += 1

    @lru_cache(maxsize=None)
    def forward_points(day, pair, ordinal, window):
        group = references.get((day, pair), {})
        matched = [point for d in range(ordinal - window, ordinal + window + 1)
                   for point in group.get(d, ())]
        return (median(matched), "matched") if len(matched) >= 3 else (0., "spot")

    for rec in candidates:
        ordinal = date.fromisoformat(rec["expiry"]).toordinal()
        points, flag = forward_points(rec["date_utc"], rec["pair"], ordinal, 5 if rec["days"] <= 40 else 15)
        f = rec["spot"] + points
        try:
            iv, delta = _invert(f, rec["strike"], rec["days"], rec["premium_per_unit"], rec["call_put"])
        except Rejected as e:
            counts[str(e)] += 1
            continue
        rec.update(fwd=f, fwd_flag=flag, iv=iv, delta=delta)
        exact_refs = exact.get((rec["date_utc"],rec["pair"],rec["value_date"]), [])
        rec.update(exact_n=len(exact_refs), exact_ratio=median(exact_refs) if len(exact_refs)>=3 else None)
        kept.append(rec)
    if len(kept) + sum(counts.values()) != total:
        raise AssertionError("FOREX rows fail accounting identity")
    return kept, counts, total
