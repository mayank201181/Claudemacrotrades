"""BoJ dates in forward calendar attachments. See calendar_boj.md for sources."""
from datetime import date, timedelta

# Publication date -> scheduled decision year, decision days (MMDD) in
# the 会合開催 column. Use the final day of a two-day meeting. Separate
# April and October outlook meetings count even when they last one day.
SCHEDULES = {
    "20060615": (2006, "0714 0811 0908 1013 1031 1116 1219"),
    "20061219": (2007, "0118 0221 0320 0410 0427 0517 0615"),
    "20070615": (2007, "0712 0823 0919 1011 1031 1113 1220"),
    "20071220": (2008, "0122 0215 0307 0409 0430 0520 0613 0715 0819 0917 1007 1031 1121 1219"),
    "20081219": (2009, "0122 0219 0317 0407 0430 0522 0616 0715 0811 0917 1014 1030 1120 1218"),
    "20091218": (2010, "0126 0218 0317 0407 0430 0521 0615 0715 0810 0907 1005 1028 1116 1221"),
    "20101221": (2011, "0125 0215 0315 0407 0428 0520 0614 0712 0805 0907 1007 1027 1116 1221"),
    "20111221": (2012, "0124 0214 0313 0410 0427 0523 0615 0712 0809 0919 1005 1030 1120 1220"),
    "20121220": (2013, "0122 0214 0307 0404 0426 0522 0611 0711 0808 0905 1004 1031 1121 1220"),
    "20131220": (2014, "0122 0218 0311 0408 0430 0521 0613 0715 0808 0904 1007 1031 1119 1219"),
    "20141219": (2015, "0121 0218 0317 0408 0430 0522 0619 0715 0807 0915 1007 1030 1119 1218"),
    # Section X names the rescheduled meeting. No complete annual coverage.
    "20191219": (2020, "0715"),
}
# Public corrections are effective only prospectively. In 2011 two meetings
# were shortened on their opening days. Retire the old date the day after
# the announcement and never mark an unscheduled earlier close as foreseeable.
REVISIONS = {
    "20090317": ("20090122", "20090318"),
    "20101116": ("20101028", "20101105"),
    "20110315": ("20110314", None),
    "20110805": ("20110804", None),
}


def _next(day):
    return (date.fromisoformat(day) + timedelta(days=1)).isoformat()


def boj(add, monitor):
    # Through the final day with a full 10-weekday horizon inside 2015.
    monitor("JP", "meeting", "2006-07-01", "2015-12-17")
    for published, (year, dates) in SCHEDULES.items():
        for mmdd in dates.split():
            target = str(year) + mmdd
            notice, replacement = REVISIONS.get(target, (None, None))
            retire = _next(notice) if notice else ""
            add("JP", "meeting", _next(published), date.fromisoformat(target).isoformat(),
                "", "BoJ-" + published, retire)
            if replacement:
                add("JP", "meeting", _next(notice), date.fromisoformat(replacement).isoformat(),
                    "", "BoJ-" + notice)
