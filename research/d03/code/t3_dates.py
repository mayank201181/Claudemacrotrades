"""Dated shipping reports for the 16 Dec 2026 scan.

The earlier cases and wire additions are a hand-coded sample. Links point to
the public dated records consulted. Use the UKMTO report clock or a timed
financial wire where available. For historical date references use the
incident day in the agency account (including later reports), otherwise the
dated dispatch. Publication lags make these calendar comparisons only.
No claim of an exhaustive census.

For the much denser 2026 log, classify UKMTO reports programmatically, taking
account of verified updates and documented vessel / location corrections.
"""
import csv
import io
import re
from urllib.parse import quote
from typing import NamedTuple

UK_SHA = "7aa5fe102a151f42c7b6d5412cd7e38916563ffa"
UK_PATH = f"{UK_SHA}/docs/incidents.csv"
UK_URL = "https://raw.githubusercontent.com/sjbe/hormuz-incident-log/" + UK_PATH
UK_LINK = "https://github.com/sjbe/hormuz-incident-log/blob/" + UK_PATH
EVIDENCE = ("https://raw.githubusercontent.com/iMariner/maritime-security-tracker/"
            "493ed928f8c7a41507be10984670d9a3fe1a7249/data/living-evidence.json")
ROUTES = ("https://github.com/JohnMitiguy/event-study/blob/"
          "15e806c5ef8d2514a02e6ce38397fa9de695536e/events/supply_route_candidates.md#L")
OIL = ("https://github.com/lukehamiltn/oil-tracker/blob/"
       "ab9112e4ef19feb7b4b238e4c968baa96843cfd2/news_data/market_news/")
IRAN = ("https://github.com/sarsaeroth/conflict/blob/"
        "1d907f53d95342badb73417d1f74dbee3457909e/sabotage/data/raw/handcoded_senders/iran.csv")
HANKUK = ("https://github.com/h-i-sutton/h-i-sutton.github.io/blob/"
          "2eaf2a7378b0994a3b5ef934997063d47a55822a/_posts/"
          "2021-01-08-Hankuk-Chemi-Seized-Tanker-In-Iran.md#L16")
FRO = ("https://github.com/mszymanowicz/finBERT/blob/"
       "d2e8059a3d736864255bcd771103e341866f62af/data%20scrapping/dir/FRO.csv#L17")
URL_INDEX = ("https://github.com/meghana009/CSCI499-Volisense/blob/"
             "0e07d1b5ea128c758f39f4b0f19073f146464e92/"
             "Filtered%20CSV-20240913T034913Z-001/Filtered%20CSV/fdata")
OH, SO, RS = "Gulf of Oman", "Strait of Hormuz", "Red Sea"

# Dated pre-existing public archives of Central News Agency (Taiwan) and
# Reuters titles. The URL path names are the exact archive record keys.
TREES = {
    "2101": "c199875167f96d5438520cca894d41bf23b6421c",
    "2108": "feff65145dae4b2fb6a0f524ac237c8580ef9b75",
    "2211": "5a347206453785a279acdb166a61d93e4ac0c76a",
    "2304": "d2be20a22a2dc60f772667fccdff13df36c9e4b5",
    "2305": "27d7893cb575fb90a9aa849bb8c17587a676bff4",
    "2312": "3ed5fb6bfd97b6a39c6e3d6d70bec78b39f36717",
    "2401": "1bd6eaf2786acb148ee0e8e342410f7e68006a6a",
    "2402": "18c257e8e98653bef9110c77d30e09e38720a56c",
    "2403": "477f8d15b7404391de57a133e9f43cf7b4231993",
    "2407": "bfe583079298dfbc65ada6eb4906315a8a86a4ea",
    "2408": "457222bf8538c0c965f03112aea87fc42d16e3ea",
    "2409": "a2120a446a5e05378dd2d28c05fdf4998fd42fd6",
    "2507": "2d637ef3f806bcd0a7e04d218592eb7f2487dd36",
    "2509": "622074fdce6378e48f4f35da198f7e73dd4b4728",
    "2511": "1565bc51662e64ee8b132a9df1e33e16750e3fc4",
    "2605": "c51ac79961831297d8b0fcb79272e886fb8e693a",
    "2606": "d53d6dbcd299f2b241369cdbe640b658fc55cba8",
    "2608": "0b287fc36f4be362f7ee070f5d57b4518161e255",
    "2609": "44bb57175d7370ce4c6561ae609a66b44c59bc66",
}

# Key = CNA date and dispatch number. Values are repository path stems.
CNA = {
    "202211160394": "2022-11-16-CNA-以色列富豪油輪阿曼外海遇襲-船身微損無人受傷",
    "202305030406": "2023-05-03-CNA-美國海軍-伊朗在荷莫茲海峽扣押油輪-一週內第2起",
    "202312120127": "2023-12-12-CNA-葉門叛軍飛彈擊中油輪起火-船體受損無人傷亡",
    "202312240079": "2023-12-24-CNA-美軍-美艦與油輪紅海分別遇襲-幸無人傷亡",
    "202312240177": "2023-12-24-CNA-美軍-葉門-青年運動-控制區發射無人機-擊落4架",
    "202402180183": "2024-02-18-CNA-紅海油輪遭飛彈擊中-葉門叛軍坦承犯行",
    "202403160022": "2024-03-16-CNA-紅海油輪險遭擊中-48小時內第3艘商船遇襲",
    "202403240096": "2024-03-24-CNA-美軍-葉門叛軍紅海射飛彈-中國籍油輪遇襲",
    "202407150312": "2024-07-15-CNA-英國海事機構-葉門外海商船遭攻擊-人船均安",
    "202407160056": "2024-07-16-CNA-報復以色列空襲加薩-葉門青年運動攻擊紅海油輪",
    "202408230333": "2024-08-23-CNA-葉門叛軍攻擊商船-菲律賓政府敦促海員避開紅海",
    "202408250100": "2024-08-25-CNA-葉門叛軍攻擊商船-美-船上石油恐外洩造成環境災難",
    "202409020337": "2024-09-02-CNA-路透-2艘油輪紅海遇襲-不確定是否葉門叛軍所為",
    "202507160364": "2025-07-16-CNA-伊朗查扣阿曼海外國油輪-船載200萬公升燃油",
    "202509010331": "2025-09-01-CNA-葉門青年運動對紅海油輪射彈-疑鎖定以色列背景船隻",
    "202511150008": "2025-11-14-CNA-伊朗攔截貨船並引入領海-為6月來首見扣押油輪事件",
    "202511150210": "2025-11-15-CNA-伊朗證實查扣1艘波斯灣油輪-稱所載石化貨品未經許可",
    "202304270379": "2023-04-27-CNA-美國海軍-伊朗革命衛隊阿曼灣扣押一艘油輪",
    "202401110338": "2024-01-11-CNA-伊朗通訊社-伊朗海軍在阿曼灣扣押一艘油輪",
    "202605070060": "2026-05-07-CNA-油輪違反伊朗港口封鎖-美軍戰機開火擊毀船舵",
    "202605080403": "2026-05-08-CNA-美軍對2艘伊朗籍油輪開火-執行港口封鎖任務",
    "202605080357": "2026-05-08-CNA-德黑蘭稱企圖干擾伊朗石油出口-扣押阿曼灣1艘油輪",
    "202605080132": "2026-05-08-CNA-中國油輪據報首次在荷莫茲海峽遇襲",
    "202606030013": "2026-06-02-CNA-波札那籍油輪無視封鎖航向伊朗-遭美軍飛彈擊中",
    "202606090009": "2026-06-08-CNA-美軍阿曼灣攔截赴伊朗油輪-船起火後印度船員均安",
    "202606100391": "2026-06-10-CNA-阿曼外海油輪遇襲致1傷2失蹤-疑遭美國飛彈擊中",
    "202608080186": "2026-08-08-CNA-荷莫茲海峽再傳船隻遇襲-阿聯控伊朗攻擊國營油輪",
    "202609090029": "2026-09-09-CNA-回擊伊朗飛彈攻勢-美軍摧毀5艘伊朗原油油輪",
}


def cna(record):
    stem = CNA[record]
    month = stem[2:4] + stem[5:7]
    return f"https://raw.githubusercontent.com/agora0/{month}/{TREES[month]}/_posts/{quote(stem)}.html"


class Report(NamedTuple):
    # Use UTC for timed alerts or attacks. Otherwise use the documented day.
    anchor: str
    area: str
    report: str
    source: str
    evidence: str
    corroboration: str = ""
    incident_date_if_known: str = ""
    log_number: str = ""
    log_incident_utc: str = ""
    context_url: str = ""


def reuters_title(day, position, area, report, second, occurred):
    # Reuters title metadata only. Positions in the pinned trees are 1-based.
    month = day[2:4] + day[5:7]
    url = f"https://api.github.com/repos/agora0/{month}/git/trees/{TREES[month]}?recursive=1"
    return Report(day, area, report, f"Reuters title, tree entry {position}", url, second, occurred)


def ticker(month, row):
    return f"{OIL}{month}.csv#L{row}"


def cited_reports():
    return [
        Report("2019-05-12", OH, "Fujairah tanker sabotage", "WAM via supply-route table",
               ROUTES+"25", URL_INDEX+"2019-05-13_6986.csv#L1086", "2019-05-12"),
        Report("2019-06-13T13:49:43Z", OH, "Front Altair and Kokuka Courageous attacks",
               "Reuters L8N23K204 via finBERT metadata", FRO, ROUTES+"27", "2019-06-13"),
        Report("2019-07-18T10:18:02Z", SO, "Iran reports tanker seizure by Larak Island",
               "Reuters KCN1UD03K URL index, Benzinga timestamp",
               URL_INDEX+"2019-07-18_3932.csv#L1495", ticker("2019-07", 140),
               context_url=ticker("2019-07", 134)),
        Report("2019-07-19T17:57:51Z", SO, "British tanker seized",
               "Dow Jones URL index, Benzinga timestamp",
               URL_INDEX+"2019-07-19_3298.csv#L2650", ticker("2019-07", 170), "2019-07-19",
               context_url=ROUTES+"28"),
        Report("2019-10-11T07:47:58Z", RS, "Jeddah tanker explosions, reported missile attack",
               "Reuters KBN1WQ02L URL index, Benzinga citing NITC",
               URL_INDEX+"2019-10-11_4121.csv#L1127", ticker("2019-10", 81), "2019-10-11"),
        Report("2020-11-25T14:52:44Z", RS, "Agrari holed off Shuqaiq",
               "Reuters via supply-route table, Benzinga timestamp",
               ROUTES+"31", ticker("2020-11", 150), "2020-11-25"),
        reuters_title("2021-01-05", 1268, SO, "Hankuk Chemi seized", HANKUK, "2021-01-04"),
        Report("2021-07-29", "Off Oman", "Mercer Street attack, first day",
               "UKMTO via supply-route table, conflicting times", ROUTES+"34",
               "https://home.treasury.gov/news/press-releases/jy0443", "2021-07-29"),
        reuters_title("2021-08-04", 1256, OH, "Asphalt Princess armed boarding (IRN-040)", IRAN, "2021-08-03"),
        Report("2022-11-15", "Off Oman", "Pacific Zircon drone strike (IRN-054)",
               "AP and Reuters via CNA 16 Nov", cna("202211160394"), IRAN, "2022-11-15"),
        Report("2023-04-27T12:20:25Z", OH, "Marshall Islands-flagged tanker seized",
               "AFP and Reuters via CNA, Benzinga timestamp", cna("202304270379"), ticker("2023-04", 268), "2023-04-27"),
        Report("2023-05-03", SO, "Second tanker seizure", "CNA citing US Fifth Fleet",
               cna("202305030406"), incident_date_if_known="2023-05-03"),
        Report("2023-07-05T12:58:40Z", SO, "Attempted seizures, shots fired at tanker",
               "AP via Benzinga", ticker("2023-07", 13)),
        Report("2023-12-11T21:00:00Z", RS, "Missile hit, HIST-RS-20231211-STRINDA",
               "AFP and Reuters via CNA, approximate time of strike", cna("202312120127"), EVIDENCE, "2023-12-11"),
        Report("2023-12-23", RS, "Drone strike, HIST-RS-20231223-SAI-BABA",
               "CNA citing CENTCOM", cna("202312240079"), EVIDENCE, "2023-12-23"),
        Report("2023-12-23", RS, "Norwegian tanker near miss, date match HIST-RS-20231223-BLAAMANEN",
               "Reuters via CNA, IMO date match", cna("202312240177"), EVIDENCE, "2023-12-23"),
        Report("2024-01-11T17:14:26Z", OH, "St Nikolas seized",
               "UKMTO and IRNA via CNA, Benzinga timestamp", cna("202401110338"), ticker("2024-01", 103), "2024-01-11"),
        Report("2024-02-16", RS, "Pollux targeted, hit disputed by register HIST-RS-20240216-POLLUX",
               "Reuters via CNA 18 Feb, Dubai 17 Feb account of prior day", cna("202402180183"), EVIDENCE, "2024-02-16"),
        Report("2024-03-15", RS, "Near miss, date match HIST-RS-20240315-MADO",
               "Reuters via CNA 16 Mar, Cairo 15 Mar", cna("202403160022"), EVIDENCE, "2024-03-15"),
        Report("2024-03-23", RS, "Missile attack, HIST-RS-20240323-HUANG-PU",
               "CNA reporting 23 Mar CENTCOM account", cna("202403240096"), EVIDENCE, "2024-03-23"),
        Report("2024-04-26", RS, "Maisha near miss and Andromeda Star hit",
               "Reuters via HIST-RS-20240426-MAISHA", EVIDENCE, incident_date_if_known="2024-04-26"),
        Report("2024-05-17", RS, "Wind hit", "Reuters via HIST-RS-20240517-WIND",
               EVIDENCE, incident_date_if_known="2024-05-17"),
        Report("2024-07-10", RS, "Mount Fuji near miss", "UKMTO via HIST-RS-20240710-MOUNT-FUJI",
               EVIDENCE, incident_date_if_known="2024-07-10"),
        Report("2024-07-15", RS, "Tanker hit, HIST-RS-20240715-CHIOS-LION",
               "Reuters and UKMTO via CNA, 15 Jul dispatch", cna("202407160056"), EVIDENCE, "2024-07-15",
               context_url=cna("202407150312")),
        Report("2024-07-15", RS, "Product tanker hit, HIST-RS-20240715-BENTLEY-I",
               "Reuters and UKMTO via CNA, 15 Jul dispatch", cna("202407160056"), EVIDENCE, "2024-07-15",
               context_url=cna("202407150312")),
        Report("2024-08-08", RS, "Delta Blue attacks, first date", "UKMTO via HIST-RS-20240808-DELTA-BLUE",
               EVIDENCE, incident_date_if_known="2024-08-08"),
        Report("2024-08-12", RS, "Delta Atlantica attacked", "UKMTO via HIST-RS-20240812-DELTA-ATLANTICA",
               EVIDENCE, incident_date_if_known="2024-08-12"),
        Report("2024-08-21", RS, "Sounion tanker hit off Hodeidah, HIST-RS-20240821-SOUNION",
               "CNA 25 Aug and AFP via CNA 23 Aug date the strike to 21 Aug",
               cna("202408250100"), EVIDENCE, "2024-08-21", context_url=cna("202408230333")),
        Report("2024-09-02", RS, "Blue Lagoon I, second vessel disputed, HIST-RS-20240902-AMJAD",
               "Reuters via CNA", cna("202409020337"), EVIDENCE, "2024-09-02"),
        Report("2025-07-16", OH, "Tanker seized carrying fuel", "AFP via CNA",
               cna("202507160364"), incident_date_if_known="2025-07-16"),
        Report("2025-08-31", RS, "Scarlet Ray near miss", "UKMTO 029-25 via supply-route table",
               ROUTES+"46", EVIDENCE, "2025-08-31", context_url=cna("202509010331")),
        Report("2025-11-14T10:57:51Z", SO, "Talara seized after transit",
               "Bloomberg via Benzinga", ticker("2025-11", 147), cna("202511150008"), "2025-11-14",
               context_url=cna("202511150210")),
        Report("2026-05-04", SO, "Reported attack and deck fire, HIST-ME-20260504-JV-INNOVATION",
               "CNA 8 May citing Reuters for tanker identification", cna("202605080132"), EVIDENCE, "2026-05-04"),
        Report("2026-05-06", OH, "Blockade enforcement strike, HIST-ME-20260506-HASNA",
               "AFP via CNA, 6 May Washington dispatch", cna("202605070060"), EVIDENCE, "2026-05-06"),
        Report("2026-05-08", OH, "Tanker strikes, HIST-ME-20260508-SEA-STAR-III and SEVDA",
               "AFP via CNA", cna("202605080403"), EVIDENCE, "2026-05-08"),
        Report("2026-05-08", OH, "Seizure, HIST-ME-20260508-OCEAN-KOI", "CNA citing Iranian state media",
               cna("202605080357"), EVIDENCE, "2026-05-08"),
        Report("2026-06-02", SO, "Missile strike, HIST-ME-20260602-LEXIE", "CNA citing CENTCOM",
               cna("202606030013"), EVIDENCE, "2026-06-02"),
        Report("2026-06-08", "Off Oman", "Tanker disabled by strikes, HIST-ME-20260608-MARIVEX",
               "Reuters via CNA, CENTCOM account", cna("202606090009"), EVIDENCE, "2026-06-08"),
        Report("2026-06-10", OH, "Reported strike, HIST-ME-20260610-JALVEER",
               "Reuters via CNA", cna("202606100391"), EVIDENCE, "2026-06-10"),
        Report("2026-07-24", RS, "NCC Masa attacked", "Saudi Press Agency, Reuters via HIST-RS-20260724-NCC-MASA",
               EVIDENCE, incident_date_if_known="2026-07-24"),
        Report("2026-08-08", SO, "UAE reports attack on state company tanker",
               "AFP via CNA, dispatch date", cna("202608080186")),
        Report("2026-09-08", OH, "Strikes incl. HIST-ME-20260908-CHARMINAR, Kaviz and Riesco",
               "CNA citing 8 Sep CENTCOM statement", cna("202609090029"), EVIDENCE, "2026-09-08"),
    ]


# Matching vessel type or confirmed attack from a second register or text update.
# 205 and 250 include immediate approaches, excluding the wider Gulf of Aden
# and Persian Gulf. 131 is tagged Red Sea but the report itself says Al-Faw, Iraq.
EXCEPTIONS = {
    4: "Skylight, HIST-ME-20260301-SKYLIGHT",
    5: "MKD Vyom, HIST-ME-20260301-MKD-VYOM",
    6: "Hercules Star, HIST-ME-20260301-HERCULES-STAR",
    127: "Disabling fire in Oman, HIST-ME-20260905-KYLO and STARK-I",
    128: "LPG tanker projectile strike, INC-20260908-001",
    133: "Tanker match by date and location, INC-20260910-001",
    141: "LPG tanker hit by debris",
    147: "Reported tanker projectile strike and fire",
    187: "Louise 1 hull blasts, INC-20261030-001",
    197: "Vieila struck at waterline, INC-20261105-014",
    199: "Tanker fire and evacuation, INC-20261107-016",
    202: "Tanker struck, confirmed in update",
    205: "Attack on tanker approaching Strait of Hormuz",
    208: "Tanker strike, second strike reported in update",
    215: "Tanker hit on stern",
    216: "Tanker hit in engine room",
    217: "LPG tanker struck, HIST-ME-20261122-GM2",
    230: "Tanker fire attributed to projectile in update",
    233: "Tanker incident reclassified as attack in update",
    245: "Outbound LNG tanker hit, engine-room fire off Khasab",
    250: "Tanker reported sunk off Djibouti on Bab el-Mandeb approach",
}


def uk_reports(raw):
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    for r in rows:
        n = int(r["ukmto_number"])
        qualifies = (r["type"] == "Attack" and n != 131
                     and (r["vessel"] == "Tanker" or re.search("tanker", r["details"], re.I))
                     and re.search("Hormuz|Oman|Red Sea", r["place"]))
        if not qualifies and n not in EXCEPTIONS:
            continue
        vessel = "LNG tanker" if "LNG" in r["details"] else "Tanker"
        event = EXCEPTIONS.get(n, vessel + " - " + (r["what_happened"] or "attack"))
        area = {127: OH, 205: "Hormuz approach", 250: "Bab el-Mandeb approach"}.get(n, r["place"])
        date = (r["date_in_report_text_if_different"] or r["incident_date_utc"])[:10]
        # For delayed reports, keep the original machine timestamp and show
        # a more specific incident date only where the cited register gives one.
        date = {197: "2026-11-05", 199: "2026-11-07"}.get(n, date)
        support = EVIDENCE if re.search("HIST-|INC-", event) else ""
        yield Report(r["reported_utc"], area, event, "UKMTO via sjbe",
                     f"{UK_LINK}#L{rows.line_num}", support, date, f"{n:03d}-26",
                     r["incident_date_utc"])

# A narrower descriptive subset requires a report of physical contact,
# sabotage or completed seizure. Leave out debris and splash damage, nearby
# explosions, shots fired, an interrupted boarding and reports with unclear
# contact. These are report classifications, not independent fact findings.
def direct_contact(report):
    if report.log_number:
        return int(report.log_number[:3]) not in {
            4, 11, 37, 62, 102, 126, 137, 141, 199, 205, 233, 242,
        }
    return (report.anchor[:10] not in {
        "2021-08-04", "2023-07-05", "2024-02-16", "2024-03-15", "2024-07-10",
        "2024-08-08", "2024-09-02", "2025-08-31", "2026-05-04", "2026-08-08",
    } and "BLAAMANEN" not in report.report)
