"""Public calendar inputs for Potential trades. No release outcomes or consensus."""
import json
import re
from datetime import date, datetime, time, timedelta
from http.client import HTTPException
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo

from scripts.events48h.build import ROW
from .calendar_markets import BANK, COUNTRY, banks_for
from .score import session_age

SGT = ZoneInfo("Asia/Singapore")
RAW = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades"
MIGRATIONS = Path(__file__).resolve().parents[1] / "supabase/migrations"
MEETINGS = set("""US_FOMC_DECISION EZ_ECB UK_BOE JP_BOJ CH_SNB SE_RIKSBANK NO_NORGES CA_BOC
                   AU_RBA NZ_RBNZ KR_BOK TW_CBC IN_RBI ID_BI MY_BNM PH_BSP TH_BOT SG_MAS""".split())
DATA = dict(CPI="CPI", HICP_FLASH="HICP", NFP="payrolls", EMPLOYMENT="jobs", LFS="jobs",
            PCE="PCE", JOLTS="JOLTS", GDP_ADV="GDP", GDP="GDP")
INSTITUTION = {
    "US": "Fed|Federal Reserve", "EA": "European Central Bank", "GB": "Bank of England",
    "AU": "Reserve Bank of Australia", "NZ": "Reserve Bank of New Zealand", "CA": "Bank of Canada",
    "JP": "Bank of Japan", "CH": "Swiss National Bank", "NO": "Norges Bank", "SE": "Riksbank",
    "CN": "People['’]s Bank of China", "IN": "Reserve Bank of India", "ID": "Bank Indonesia",
    "KR": "Bank of Korea", "MY": "Bank Negara Malaysia", "PH": "Bangko Sentral ng Pilipinas",
    "SG": "Monetary Authority of Singapore", "TH": "Bank of Thailand", "TW": "Central Bank of Taiwan",
    "MX": "Banco de M[eé]xico", "BR": "Banco Central do Brasil", "ZA": "South African Reserve Bank",
}
RELEASES = (
    ("PCE", r"personal income and outlays|\bpce\b"),
    ("JOLTS", r"job openings and labor turnover|\bjolts\b"),
    ("HICP", r"\bhicp\b"),
    ("CPI", r"\bcpi\b|consumers? price (?:indices|index|inflation)|consumer prices"),
    ("payrolls", r"employment situation|non[- ]?farm payrolls"),
    ("wages", r"\b(?:wages?|earnings|compensation per employee)\b"),
    ("jobs", r"labou?r (?:force|market)|\b(?:un)?employment\b"),
    ("GDP", r"\bgdp\b|gross domestic product|national accounts"),
)


def _label(country, key):
    code = {"EA": "EZ", "GB": "UK"}.get(country, country)
    return f"{code} {key}"


def _library(now):
    # Fixed publication dates of the two committed, validated dash.event_cal loads.
    for start, name in (("2026-12-11", "032_event_cal_2027.sql"),
                        ("2026-12-13", "039_event_cal_2027_gapfill.sql")):
        if now.date().isoformat() < start:
            continue
        for line in (MIGRATIONS / name).read_text(encoding="utf8").splitlines():
            match = ROW.match(line)
            if not match or match[6] == "true" or "'unverified " in line:
                continue
            code, key = match[2].split("_", 1)
            country = {"EZ": "EA", "UK": "GB"}.get(code, code)
            if match[2] == "CN_LPR":
                kind, label = "meeting", "LPR"
            elif match[2] in MEETINGS:
                kind, label = "meeting", BANK[country]
            elif key in DATA:
                kind, label = "data", _label(country, DATA[key])
            else:
                continue  # minutes, producer prices, oil inventories, surveys, etc.
            day, clock = match[3], None
            if match[4].lower() != "null":
                stamp = datetime.fromisoformat(match[4].strip("'")).astimezone(SGT)
                day, clock = stamp.date().isoformat(), stamp.strftime("%H:%M")
            yield dict(country=country, kind=kind, when=day, time_sgt=clock, what=label)


def _published(event):
    country = COUNTRY.get(event.get("c") or event.get("country"))
    kind = event.get("k") or event.get("kind")
    title = event.get("ev") or event.get("event") or ""
    if country not in BANK or event.get("proxy"):
        return
    if re.search(r"strategy meeting|minutes|rule-derived", title, re.I):
        return
    inactive = re.search(r"\b(?:cancell?ed|postponed|check outcome)\b",
                         f"{title} {event.get('status', '')}", re.I)
    speech = re.search(r"\b(?:speech|speaks?|testif\w+|testimony|remarks|address|keynote)\b", title, re.I)
    if kind == "speech" or (kind in {"cb", "other"} and speech):
        # A president or committee chair in the same country can be a
        # politician. Outside an expressly central-bank item require the
        # mapped institution in the announcement.
        if kind != "cb" and not re.search(rf"\b(?:{BANK[country]}|{INSTITUTION[country]})\b", title, re.I):
            return
        if not re.search(r"\b(chair(?:man|woman)?|gov(?:ernor)?|president|managing director)\b", title, re.I):
            return
        if re.search(r"\b(?:deputy|vice|assistant|regional|member|former|designate)\b", title, re.I):
            return
        if country == "US" and not re.search(r"\bchair(?:man|woman)?\b", title, re.I):
            return  # regional Fed presidents and other Board members
        kind, label = "meeting", f"{BANK[country]} speech"
    elif country == "CN" and kind in {"data", "cb"} and re.search(r"\b(?:loan prime rate|LPR)\b", title, re.I):
        if re.search(r"\b(?:5|five)[ -]?y", title, re.I):
            return
        # The event library groups the China one-year fixing with policy
        # dates. Name the fixing explicitly. A rule-based date is excluded.
        kind, label = "meeting", "LPR"
    elif kind == "cb":
        bank = re.escape(BANK[country])
        decision = re.search(rf"\b(?:policy|rate|board|mpc|monetary|{bank})\b.*"
                             r"\b(?:decision|meeting|announcement|assessment|review)\b", title, re.I)
        named = title.casefold() == BANK[country].casefold() or (inactive and re.search(rf"\b{bank}\b", title, re.I))
        if not (named or decision):
            return
        kind, label = "meeting", BANK[country]
    elif kind == "data":
        if re.search(r"second (estimate|preliminary)|third estimate|revision|quarterly national accounts", title, re.I):
            return
        key = next((k for k, pat in RELEASES if re.search(pat, title, re.I)), None)
        if key is None:
            return
        label = _label(country, key)
    else:
        return
    return dict(country=country, kind=kind, what=label, inactive=bool(inactive),
                when=event.get("d") or event.get("date"),
                time_sgt=event.get("t") or event.get("time_sgt") or None)


def _source(root, source, filename, now):
    if root is not None:
        raw = (Path(root) / source / filename).read_bytes()
    else:
        with urlopen(f"{RAW}/{source}-data/{filename}", timeout=7) as f:
            raw = f.read(6_000_001)
    if len(raw) > 6_000_000:
        raise ValueError("Oversized calendar")
    doc = json.loads(raw)
    stamp = datetime.fromisoformat(doc.get("fetch_utc") or doc.get("built_sgt"))
    if not stamp.tzinfo or not timedelta(0) <= now - stamp <= timedelta(hours=24):
        return []
    return doc["cal" if source == "countries" else "events"]


def _upcoming(event, now):
    day = date.fromisoformat(event["when"])
    if day < now.date() or session_age(now.date() - timedelta(days=1), day) > 10:
        return False
    # The morning of publication, include date-only decisions such as BoJ
    # with an explicit timing caveat. Do not carry them into a later refresh.
    clock = time.fromisoformat(event["time_sgt"]) if event.get("time_sgt") else time(7)
    return datetime.combine(day, clock, SGT) > now


def load(root, now):
    """Read fresh Countries and Events editions plus issuer-checked 2027 SQL dates."""
    now = now.astimezone(SGT)
    rows = list(_library(now))
    withdrawn = set()
    for source, filename in (("countries", "countries.json"), ("events", "next48h.json")):
        try:
            events = _source(root, source, filename, now)
        except (HTTPException, OSError, ValueError, TypeError, AttributeError, KeyError, RecursionError):
            continue
        for raw in events if isinstance(events, list) else ():
            try:
                item = _published(raw)
                if item:
                    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", item["when"]):
                        continue
                    date.fromisoformat(item["when"])
                    if item.pop("inactive"):
                        withdrawn.add((item["country"], item["what"], item["when"]))
                        continue
                    if item["time_sgt"]:
                        if not re.fullmatch(r"\d{2}:\d{2}", item["time_sgt"]):
                            continue
                        time.fromisoformat(item["time_sgt"])
                    rows.append(item)
            except (ValueError, TypeError, AttributeError):
                continue
    # Prefer a published clock to an undated-hour duplicate even if the clock has passed.
    merged = {}
    for r in rows:
        key = (r["country"], r["what"], r["when"])
        if key in withdrawn:
            continue  # A fresh withdrawal also supersedes a standing SQL date.
        if key not in merged or r["time_sgt"]:
            merged[key] = r
    return sorted((r for r in merged.values() if _upcoming(r, now)),
                  key=lambda r: (r["when"], r["time_sgt"] or "99", r["what"]))


def events_for(row, events, now):
    """Ten Attention weekdays including today's remaining announcements, Singapore dates."""
    now = now.astimezone(SGT)
    banks = banks_for(row)
    out = []
    for event in events:
        if event["country"] in banks and _upcoming(event, now):
            uncertain = not event.get("time_sgt") and event["when"] == now.date().isoformat()
            out.append(dict(kind=event["kind"], when=event["when"],
                            what=event["what"] + (" (time?)" if uncertain else "")))
    return out
