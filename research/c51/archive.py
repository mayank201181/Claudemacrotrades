"""Issuer texts located after the first price run. Never eligibility, controls or graded tests."""

from __future__ import annotations

import csv
import hashlib
from datetime import date

from .design import END, OUT, frame
from .features import augment, size
from .paths import Engine

ARCHIVE = "archive only"
LINK_FIELDS = (
    "kind",
    "news",
    "hour",
    "zone",
    "time_basis",
    "news_ny",
    "start",
    "start_status",
    "plan_end",
    "end",
    "total",
    "pace",
    "pace_ccy",
    "daily_m",
    "motive",
    "expected",
    "stopped_early",
    "original",
    "source",
    "sentence",
    "additional_source",
    "notes",
    "prior_pct",
    "same_year_pct",
    "news_year_pct",
)


def read_notices(terms):
    """Require separate, pinned issuer evidence and explicit links back to the freeze."""
    pins = (OUT / "evidence/archive.sha256").read_text().splitlines()
    for line in pins:
        expected, path = line.split()
        if hashlib.sha256((OUT / path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Changed archive input {path}")
    with (OUT / "evidence/recovered_notices.csv").open() as f:
        late = list(csv.DictReader(f))
    with (OUT / "screens.csv").open() as f:
        screens = {row["programme"] for row in csv.DictReader(f)}
    original = {row["id"]: row for row in terms}
    identifiers = {row["id"] for row in late}
    assert len(identifiers) == len(late)
    for row in late:
        key = row["id"]
        assert row["frozen_id"] == (key if key in original else "")
        assert row["screen_id"] == (key if key in screens else "")
        if key in original:
            assert all(row[k] == original[key][k] for k in ("currency", "sign"))
        assert row["currency"] in {"TRY", "RUB", "CLP"} and row["sign"] in {"1", "-1"}
        assert row["sentence"] and row["source"].startswith("https://")
        assert row["motive"] and row["pace"] and row["total"] and row["stopped_early"]
        assert date.fromisoformat(row["news"]) <= END.date()
        assert (row["start_status"] == "missing") == (not row["start"])
        if row["start"]:
            assert row["news"] <= row["start"]
            for field in ("end", "plan_end"):
                assert not row[field] or row["start"] <= row[field]
    with (OUT / "evidence/archive_screens.csv").open() as f:
        for row in csv.DictReader(f):
            assert not row["parent_id"] or row["parent_id"] in identifiers | screens | original.keys()
            assert row["source"].startswith("https://") and row["sentence"] and row["reason"]
    return late


def report(late, programmes, usd, survey, refs, policy, positions):
    """Replay the same four windows and fixed horizon. Leave the original CSV input untouched."""
    engine = Engine(usd, late)
    rows = []
    for item in late:
        metrics = size(item, engine.usd, survey, refs)
        if item["id"] == "TR200103":
            # No point forecast inside the published USD 50m–300m range.
            for bound, amount in (("low", "50"), ("high", "300")):
                v = size(dict(item, daily_m=amount), engine.usd, survey, refs)
                metrics[f"usd_m_{bound}"] = v["usd_m_day"]
                for period in ("prior", "same_year"):
                    metrics[f"{period}_{bound}_pct"] = v[f"{period}_pct"]
            metrics["size_basis"] = "announced daily range"
        rows.append({**item, **metrics, "sample": ARCHIVE})
    enriched = frame("archive_programmes", rows)
    augment(enriched, engine, policy, positions, output="archive_features")
    linked = {r["frozen_id"]: r for r in rows if r["frozen_id"]}
    # Append the later evidence to the right of all original and derived columns.
    output = []
    for item in programmes.to_dict(orient="records"):
        revised = linked.get(item["id"], {})
        # None keeps all percentage columns numeric, with identical rounding in both tables.
        output.append({**item, **{f"archive_{k}": revised.get(k) for k in LINK_FIELDS}})
    frame("programmes", output)

    def windows(observed):
        observations, _ = engine.stages(observed=observed)
        for record in observations:
            item = engine.terms_by_id[record["id"]]
            record.update(sample=ARCHIVE, frozen_id=item["frozen_id"], start_status=item["start_status"])
        return observations

    paths = windows(False)
    frame("archive_stages", paths)
    frame("archive_reported_ends", [r for r in windows(True) if r["stage"] in ("first20", "rest")])
    return paths
