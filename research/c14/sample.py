"""Immutable C13 keys and disjoint incremental reading-change cohort."""
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from research.c13.aggregate import IDENTITY


def read(root, filename, key):
    path = Path(root) / filename
    if not path.exists() and path.with_suffix(".csv.gz").exists():
        path = path.with_suffix(".csv.gz")
    df = pd.read_csv(path, low_memory=False, index_col=key)
    if not df.index.is_unique:
        raise ValueError(f"Duplicate key in {filename}")
    return df


def reference(c13):
    table = read(c13, "forward_table.csv", ["cell", "h"])
    if not table.index.is_unique or set(table.index.levels[1]) != set(HORIZONS):
        raise ValueError("Not a C13 forward table")
    return table


def events(c13, work=None):
    """Keep even empty C13 cells. A date with only a 2d path stays a 2d observation."""
    table = reference(c13)
    catalog = table.xs(2, level="h")[list(IDENTITY)]
    frame = read(c13, "events.csv", "event")
    frame = frame.join(read(c13, "excursions.csv", "event"), validate="1:1")
    frame = frame.join(catalog, on="cell", validate="m:1")
    if frame.band.isna().any() or not (frame.score.ge(60) == frame.band.ne("<60")).all():
        raise ValueError("Unmapped event or band drift")
    if work is not None:
        overlay = read(work, "changes_overlay.csv", "event")
        overlay["changed"] = overlay.change_kind.notna().astype("int8")
        overlay.loc[overlay.change_kind.eq("unknown"), "changed"] = -1
        frame = frame.join(overlay[["changed", "change_kind", "release_date"]], validate="1:1")
        frame["changed"] = frame.changed.fillna(-1).astype("int8")
        # Added CFTC rows have their own cooldown and replace sub-60 CFTC rows.
        change = frame.band.eq("<60") & frame.changed.eq(1) & frame.tab.ne("cftc")
        frame.loc[change, "band"] = "change"
        more = read(work, "changes.csv", "event")
        more["changed"] = 1
        if not more.band.eq("change").all() or not more.tab.eq("cftc").all():
            raise ValueError("Unexpected incremental sample")
        frame = pd.concat([frame, more], verify_integrity=True)
        catalog = pd.concat([catalog[catalog.band != "<60"],
                             frame.loc[frame.band == "change", ["cell", *IDENTITY]]
                             .drop_duplicates().set_index("cell")], verify_integrity=True)
    else:
        catalog = catalog[catalog.band != "<60"]
    frame = frame[frame.band != "<60"].copy()
    if catalog.duplicated().any() or frame.r2.isna().any() or not (frame.sd60 > 0).all():
        raise ValueError("Non-unique cell or invalid path")
    for h in HORIZONS:
        for name in ("mfe", "mae"):
            if not frame[f"{name}{h}"].isna().equals(frame[f"r{h}"].isna()):
                raise ValueError("Unpaired excursion")
        count = frame[frame.band != "change"].groupby("cell")[f"r{h}"].count()
        expected = table.xs(h, level="h").query("band != '<60'").n
        if not count.reindex(expected.index, fill_value=0).eq(expected).all():
            raise ValueError("C13 attrition")
    return frame, catalog


def days(series):
    return series.to_numpy(dtype="datetime64[D]").astype("int32")


def measurements(frame, h):
    """Signed return in outcome quote. Only excursions have already been oriented."""
    return frame[[f"r{h}", f"mfe{h}", f"mae{h}"]].to_numpy() / (frame.sd60.to_numpy()[:, None] * np.sqrt(h))


def cutoffs(frame, maps):
    """Lock tags at the signal's public date before any roll to a later settlement.

    C13 obs_date may be a reference period, including an unpublished CFTC
    position date. Apply the original publication clock, never that earlier
    reference date. For simultaneous market signals use the C13 dated close.
    """
    import re
    from functools import lru_cache
    from datetime import date
    from research.c13.countries import available
    from .prices import _released

    @lru_cache(maxsize=100000)
    def published(stamp, note):
        if "next ECB session" in note:
            return available(stamp, ("XECB", 1))
        match = re.search(r"(day|week|month|quarter|year) end \+ (\d+)d", note)
        if not match:
            raise ValueError("Unrecognized Countries release assumption")
        return available(stamp, (match[1], int(match[2])))

    cut = frame.entry_date.copy()
    if "release_date" in frame:
        release = frame.release_date.replace("", np.nan).dropna()
        cut.loc[release.index] = release
    tabs = frame["map"].map(maps.tab)
    # Delayed curves can become public during a settlement holiday. Stop
    # on that release date even when C13 rolls entry to the following day.
    delayed = frame.loc[tabs.isin(["analogs", "technicals", "trend"]) & (frame.obs_date < frame.entry_date)]
    if not delayed.empty:
        def curve_day(stamp, outcome):
            code = outcome.split(":")[-1]
            region = "JP" if code.startswith("US_JP_") else code[:2]
            return _released(region, date.fromisoformat(stamp)).isoformat()
        cut.loc[delayed.index] = [curve_day(stamp, outcome) for stamp, outcome in
                                  zip(delayed.obs_date, delayed["map"].map(maps.outcome))]
    countries = tabs.eq("countries")
    x = frame.loc[countries]
    cut.loc[countries] = [published(obs, note) for obs, note in zip(x.obs_date, x["map"].map(maps.note))]
    if cut.isna().any() or (cut > frame.entry_date).any():
        raise ValueError("Observation not available at entry")
    return cut.rename("known_date")
