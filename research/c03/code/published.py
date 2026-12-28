"""Reconstruct the retrospective supplements from a dated article register.

Human-readable public sources are indexed by explicit document, target, release
and locator. The review clock is NOT a contemporaneous survey capture. A
named report never overwrites a populated consensus or creates a strict quote.
"""
from __future__ import annotations

from datetime import date
from urllib.parse import urlsplit
from decimal import Decimal
from zoneinfo import ZoneInfo

from c03io import CODE, digest, read, require, when
from calendar_data import ZONES
from design import BANKS, CUTOFF, EVENTS

POLL_FILE = "published_polls.csv"
PRINT_FILE = "published_prints.csv"


def citation(text):
    # No request is made. Preserve the indexed publisher URL, including
    # legacy Korean press citations only available under their original scheme.
    parts = urlsplit(text)
    return bool(parts.hostname and not parts.username and not parts.password
                and parts.scheme in ("http","https"))


def publication(r):
    if r["published_utc"]:
        require(when(r["published_utc"]) <= when(CUTOFF) and
                when(r["published_utc"]) <= when(r["reviewed_utc"]), "Future publication")
    elif r["published_day"]:
        require(date.fromisoformat(r["published_day"]) < when(CUTOFF).date(), "Unverified publication day")
    else:
        require(r["provider"] in {"FXBus","TradingCharts"} and r["locator"],
                "Unverified publication must be a dated calendar record")
    require(when(r["reviewed_utc"]) > when(CUTOFF), "Expected later research collection")


def supplement(archives):
    lookup = {(r["event"],r["release_local_date"]): r.copy() for r in archives}
    require(len(lookup) == len(archives), "Duplicate releases before supplements")
    seen = set()
    pins = read(CODE / POLL_FILE)
    for i, p in enumerate(pins,2):
        e, day = key = p["event"], p["local_date"]
        require(e in EVENTS and key not in seen, "Invalid supplemental release " + str(key))
        seen.add(key)
        publication(p)
        require(p["unit"] == "percent" and p["provider"] and citation(p["url"]),
                "Expected a named poll expressed in percent")
        require(Decimal(p["actual"]).is_finite() and Decimal(p["consensus"]).is_finite(),"Invalid article value")
        stamp = when(p["release_utc"])
        require(stamp.astimezone(ZoneInfo(ZONES[e[:2]])).date().isoformat() == day
                and stamp <= when(CUTOFF), "Article date or zone mismatch")
        loc = f"row {i} " + p["locator"]
        if key not in lookup:
            require(citation(p["actual_url"]) and citation(p["clock_url"]),
                    "A missing release needs actual and clock evidence")
            lookup[key] = dict(event=e, release_local_date=day, release_utc="", source_event_utc="",
                    consensus="", actual=p["actual"], actual_source=POLL_FILE, actual_locator=loc,
                    raw_actual=p["actual"]+"%", actual_basis="published_reported_print", unscheduled="0")
        r = lookup[key]
        require(r["actual"] and Decimal(r["actual"])==Decimal(p["actual"]),"Initial print mismatch "+str(key))
        if key == ("ID_BI","2016-08-19"):
            # The effective benchmark changed, but this poll explicitly asks
            # about the same 7-day reverse repo quoted in the announcement.
            require(r["archive_status"]=="instrument_reset_no_comparable_poll" and
                    p["provider"]=="Reuters" and "7-day reverse repo" in p["locator"]
                    and p["actual_url"].endswith("sp_186716.aspx"),"BI target mismatch")
            r["archive_status"]="matched_new_instrument"
        if key == ("PH_BSP","2016-06-23"):
            # The June 3 corridor reset was already effective. Reject the old
            # 4% field but accept a dated panel explicitly surveying the new RRP.
            require(r["raw_consensus"]=="4.00%"
                    and r["archive_status"]=="instrument_reset_no_comparable_poll"
                    and p["provider"]=="Reuters" and p["published_day"] > "2016-06-03"
                    and Decimal(p["consensus"])==3, "BSP target mismatch")
            r["archive_status"]="obsolete_instrument_quote_rejected"
        require(r["consensus"]=="" and r["unscheduled"]=="0" and r.get("archive_status","") not in
                {"target_switch","instrument_reset_no_comparable_poll","no_rate_target"},
                "Cannot replace a poll or fill a regime reset")
        r.update(archive_original_time=r["release_utc"], archive_original_source=r.get("source",""),
                 archive_original_quote=r.get("raw_consensus",""),
                 archive_original_locator=r.get("locator",""))
        if r["release_utc"]!=p["release_utc"]:
            require(citation(p["clock_url"]) and p["clock_basis"],"New clock needs evidence")
            r.update(release_utc=p["release_utc"], clock_basis=p["clock_basis"],
                     calendar_evidence=p["clock_basis"], calendar_file=POLL_FILE,
                     calendar_locator=p["clock_url"])
        r.update(source=POLL_FILE, locator=loc, consensus=p["consensus"], raw_consensus=p["consensus"]+"%",
                 capture_utc=p["reviewed_utc"],
                 capture_basis=("retrospective_article_review" if p["published_day"] or p["published_utc"]
                                else "retrospective_calendar_review"), commit_utc="",
                 archive_status="published_poll", publication_utc=p["published_utc"],
                 publication_day=p["published_day"], article_url=p["url"], survey_provider=p["provider"])
    for i,p in enumerate(read(CODE/PRINT_FILE),2):
        e, day = key = p["event"],p["local_date"]
        t = when(p["release_utc"])
        require(key not in lookup and e in EVENTS and p["unit"]=="percent", "Unpaired print")
        require(t.astimezone(ZoneInfo(ZONES[e[:2]])).date().isoformat()==day and t<=when(CUTOFF)
                and p["published_day"]<=CUTOFF[:10] and when(p["reviewed_utc"])>when(CUTOFF),
                "Unpaired print clock")
        require(citation(p["actual_url"]) and citation(p["clock_url"])
                and Decimal(p["actual"]).is_finite(), "Unpaired print evidence")
        loc = f"row {i} " + p["locator"]
        emergency = key==("ID_BI","2013-08-29")
        lookup[key] = dict(event=e, release_local_date=day, release_utc=p["release_utc"],
                     source_event_utc="", consensus="", actual=p["actual"], actual_source=PRINT_FILE,
                     actual_locator=loc, raw_actual=p["actual"]+"%", actual_basis="published_reported_print",
                     unscheduled=str(int(emergency)), source=PRINT_FILE, locator=loc,
                     raw_consensus="", capture_utc="", commit_utc="", capture_basis="",
                     archive_status="emergency_no_verified_poll" if emergency else "no_forecast",
                     calendar_file=PRINT_FILE, calendar_locator=p["clock_url"], clock_basis=p["clock_basis"],
                     publication_day=p["published_day"], article_url=p["actual_url"])
    return list(lookup.values())
