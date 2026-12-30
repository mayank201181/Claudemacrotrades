"""Calendar snapshots at the task start. No survey means or ex-post substitutions."""
import csv
import json
import subprocess
from hashlib import sha256
from io import StringIO
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
D16 = "173b257d30600dd44e8abeda7598ecd012220f6b"
RAW = "https://raw.githubusercontent.com/"
UPDATES = {
    "tv": ("worrawoot-git/economic-calendar/a96e13aa16d195704582943c8b5aaa8189641d42/data.json",
           "3af769fb6a945f92e3e94dcf7af2539be21b0e4d1b8cc129ec596536644af908", "2026-12-30T15:09:28Z"),
    "fxs": ("catchymangos/-trmnl-fxstreet-calendar/ad34da595383a5feb5981497a7f54fee4f9e98da/docs/calendar.json",
            "d316e08bad6a6ca49111da01699a818996bff94d022434a75c0fe760a58d7bbc", "2026-12-30T13:43:08Z"),
}
# Fields adapted from D16/code/t04_future.py and t02_events.py.
TITLES = {
    "payrolls_k": ("Non Farm Payrolls", "Nonfarm Payrolls", "Non-Farm Employment Change"),
    "unemployment_pct": ("Unemployment Rate",),
    "ahe_mom_pct": ("Average Hourly Earnings MoM", "Average Hourly Earnings (MoM)", "Average Hourly Earnings m/m"),
    "ism_headline": ("ISM Manufacturing PMI",),
    "ism_prices": ("ISM Manufacturing Prices", "ISM Manufacturing Prices Paid"),
}


def table(name):
    ref = f"{D16}:research/d16/details/{name}.csv"
    data = subprocess.check_output(["git", "show", ref], cwd=ROOT).decode()
    return list(csv.DictReader(StringIO(data)))


def main():
    # Most recent file revisions at/before 2026-12-30 15:28:19 UTC.
    sources = {r["file"]: r for r in table("t01_sources")}
    dates = {r["receipt"]: r["snapshot_utc"] for r in table("t04_future")}
    specs = dict(UPDATES)
    for key in ("mfb", "fflive"):
        pin = sources[key+".json"]
        specs[key] = (pin["url"].removeprefix(RAW), pin["sha256"], dates[key])
    records = []
    for key, (path, pin, stamp) in specs.items():
        local = ROOT / ".cache" / (key + ".json")
        local.parent.mkdir(exist_ok=True)
        if not local.exists():
            with urlopen(Request(RAW + path, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as f:
                local.write_bytes(f.read())
        raw = local.read_bytes()
        assert sha256(raw).hexdigest() == pin
        data = json.loads(raw)
        events = data if isinstance(data, list) else data["events"]
        for row in events:
            if row.get("country") not in {"US", "USD"}:
                continue
            title = row.get("title", row.get("name", "")).removesuffix(" (Dec)")
            clock = row.get("date_utc", row.get("datetime", row.get("date"))) or ""
            for field, titles in TITLES.items():
                time = "2027-01-05T15:00:00" if field.startswith("ism") else "2027-01-08T13:30:00"
                if title not in titles or not clock.startswith(time):
                    continue
                assert row.get("actual") in ("", None)
                forecast = row.get("forecast", row.get("consensus"))
                records.append([key, stamp, time+"Z", field, forecast, row.get("previous"), RAW+path, pin])
    assert len(set((r[0], r[3]) for r in records)) == len(records)
    with (ROOT / "forecasts.csv").open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["source", "snapshot_or_commit_utc", "release_utc", "field", "forecast", "previous",
                      "url", "sha256"])
        out.writerows(sorted(records))


if __name__ == "__main__":
    main()
