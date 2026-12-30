"""Check dated ISM calendar records against two public mirrors. No model inputs."""

import csv
import datetime as dt
from hashlib import sha256
from io import StringIO
import json

from evidence import ET, FACTORY, read, save, source

FILES = {
    "FF": (*FACTORY, "forex_factory_history.csv"),
    "LiveMacroEval": ("LiveMacroEval/LiveMacroEval", "ef52f2ce115ad3c8020ae591b04e60ec5a08ed2c",
                      "Results/market_surprise_capture_score/step_15_2_historical_preprocessing/"
                      "field_releases.csv"),
    "WSCN": ("qweeqw231/macro-news", "0156987b97924f924a0842d979a1f6feab5a86c9",
             "data/macro/events/us_ism.json"),
}
DIGESTS = {
    "FF": "bd1ae1c482d5c1af28693b30f338bda4fdcdb89b81909bf4ac1b73e86eeab9f5",
    "LiveMacroEval": "d6e01f6eb294e0840b163e72645517c658448fd70a13574ab7a55ff6eb26b591",
    "WSCN": "2257b56caccfa5af0d4c44b7e5f22c7a3935cd35cbd234f6fc684138aa742cab",
}


def records(name):
    src = FILES[name]
    data = read(*src)
    assert sha256(data).hexdigest() == DIGESTS[name]
    stream = StringIO(data.decode("utf-8-sig"))
    if name == "FF":
        titles = {"ISM Manufacturing PMI": "M", "ISM Services PMI": "S"}
        reader = csv.reader(stream)
        for stamp, country, _, title, actual, poll, prior in reader:
            if country == "USD" and title in titles:
                yield (titles[title], dt.datetime.fromisoformat(stamp), float(actual), float(poll),
                       reader.line_num)
    elif name == "LiveMacroEval":
        fields = {"ism_manufacturing": "M", "ism_services": "S"}
        reader = csv.DictReader(stream)
        for r in reader:
            if r["field_id"] in fields:
                ts = dt.datetime.fromisoformat(r["release_datetime_et"]).replace(tzinfo=ET)
                yield (fields[r["field_id"]], ts.astimezone(dt.timezone.utc), float(r["A"]),
                       float(r["C"]), reader.line_num)
    else:
        obj = json.load(stream)
        for r in obj["events"]:
            assert r["source"] == "wscn" and r["ticker"] == "US151132"
            ts = dt.datetime.fromisoformat(r["releaseAt"].replace("Z", "+00:00"))
            # Preserve the release field even when actualLatest is different.
            yield "M", ts, float(r["actual"]), float(r["consensus"]), r["period"]


def compare():
    ff = {(t, ts.date()): (ts, a, c, key) for t, ts, a, c, key in records("FF")}
    assert len(ff) == 480
    rows = []
    for name in ("LiveMacroEval", "WSCN"):
        seen = set()
        for target, stamp, actual, poll, key in records(name):
            index = target, stamp.date()
            assert index not in seen and index in ff
            seen.add(index)
            clock, value, survey, line = ff[index]
            rows.append(dict(provider=name, target=target, provider_line_or_period=key, ff_line=line,
                             ff_utc=clock.isoformat(), provider_utc=stamp.isoformat(),
                             ff_actual=value, provider_actual=actual, ff_poll=survey, provider_poll=poll,
                             ff_minus_provider_poll=round(survey - poll, 1),
                             ff_minus_provider_minutes=int((clock - stamp).total_seconds() / 60)))
    assert len(rows) == 583 and all(r["ff_actual"] == r["provider_actual"] for r in rows)
    assert sum(r["ff_minus_provider_minutes"] != 0 for r in rows) == 3
    save("polls", rows)
    save("poll_sources", [dict(provider=name, source=source(*src), sha256=DIGESTS[name])
                          for name, src in FILES.items()])


if __name__ == "__main__":
    compare()
