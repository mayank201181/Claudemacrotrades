"""Official 2027 overrides for the local trading calendars used by Seasonality.

Only the dates missing from QuantLib 1.44 are overridden. A day is a session
when *every* component of a joint calendar is open, including on makeup days.
"""
from datetime import datetime

# Weekday closures (MMDD). A shortened trading day still has a close.
# HKEX CT/077/26. Offshore CNH follows Hong Kong, not the onshore calendar.
# https://www.hkex.com.hk/-/media/HKEX-Market/Services/Circulars-and-Notices/Participant-and-Members-Circulars/SEHK/2026/ce_SEHK_CT_077_2026.pdf
_HK = "0101 0208 0209 0326 0329 0405 0513 0609 0701 0916 1001 1008 1227"
CLOSED = {
    "HKD": frozenset(_HK.split()),
    "CNH": frozenset(_HK.split()),
    # CFETS, with the State Council's adjusted weekends for China.IB.
    # https://www.chinamoney.com.cn/chinese/rdgz/20261218/3468757.html
    # https://www.gov.cn/zhengce/content/202611/content_7085101.htm
    "CNY": frozenset("0101 0205 0208 0209 0210 0211 0212 0405 0503 0504 0505 0609 0915 "
                     "1001 1004 1005 1006 1007".split()),
    # IDX Peng-00169/BEI.POP/09-2026, 241 trading days including the March closure.
    # https://www.idx.co.id/StaticData/NewsAndAnnouncement/ANNOUNCEMENTSTOCK/Exchange/Libur%20Bursa%20Peng-00169%20ID-No.%20Peng-00169BEI.POP09-2026.pdf
    "IDR": frozenset("0101 0105 0205 0308 0309 0310 0311 0312 0315 0325 0326 0506 0517 0518 "
                     "0519 0520 0601 0817 1224 1231".split()),
    # TWSE. Feb 2–3 are settlement-only. Dec 31 observes the following New Year.
    # https://www.twse.com.tw/holidaySchedule/holidaySchedule?date=2027&response=html
    "TWD": frozenset("0101 0202 0203 0204 0205 0208 0209 0210 0301 0405 0406 0430 0609 0915 "
                     "0928 1011 1025 1224 1231".split()),
}
# Shanghai keeps the CFETS weekday closures but never trades the makeup weekends.
# https://english.sse.com.cn/news/newsrelease/c/c_20261231_10842936.shtml
CLOSED["XSHG"] = CLOSED["CNY"]
# NSE/CMTR/78111, 22 Dec 2026. 29 Oct has only the evening Muhurat session.
# https://nsearchives.nseindia.com/content/circulars/CMTR78111.pdf
CLOSED["XNSE"] = frozenset("0126 0310 0322 0326 0414 0415 0419 0517 0616 1029".split())
# The exchange's circular stands in when its website does not answer. It is the same capital-market calendar.
CLOSED["INR"] = CLOSED["XNSE"]
IB_WEEKENDS = frozenset("0131 0214 0508 0926 1009".split())


def is_open(market, day):
    key = day.strftime("%m%d")
    if day.weekday() >= 5:
        return market == "CNY" and key in IB_WEEKENDS
    return key not in CLOSED[market]


# NSE cash segment (QuantLib India). The website's table, when it is the 2027 one, replaces the circular above,
# so a holiday added during the year arrives by itself. Never use a bank holiday forecast or the prior year's dates.
# https://www.nseindia.com/resources/exchange-communication-holidays
NSE_URL = "https://www.nseindia.com/api/holiday-master?type=trading"


def india_closures(data):
    """Validate the exchange's annual capital-market table before it replaces the circular."""
    rows = data["CM"]
    dates = set()
    for serial, row in enumerate(rows, 1):
        if not isinstance(row, dict) or row.get("Sr_no", serial) != serial:
            raise ValueError("out of order NSE calendar")
        d = datetime.strptime(row["tradingDate"], "%d-%b-%Y").date()
        if d.year != 2027 or d.strftime("%A") != row["weekDay"] or d in dates:
            raise ValueError("wrong year or invalid NSE trading day")
        dates.add(d)
    # Reject truncated responses. Republic Day is a Tuesday in 2027.
    closed = frozenset(d.strftime("%m%d") for d in dates if d.weekday() < 5)
    if not 8 <= len(closed) <= 32 or "0126" not in closed or max(closed) < "1001":
        raise ValueError("incomplete NSE calendar")
    return closed
