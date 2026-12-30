"""Synthetic A3 only. No study inputs, event dates or holdout outcomes are read."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

import primary
import transfer as tr


DAY = tr.cal.DAY


def prints(index, eligible=1):
    return pd.DataFrame(dict(date=index, available=index + 7*DAY,
                             value=np.cos(np.arange(len(index))/4), eligible=eligible,
                             vintage="first" if eligible else "revised"))


def test_same_issue_target_and_strict_release_filter():
    months = pd.date_range("2001-01-31", periods=95, freq="ME")
    ip = prints(months).assign(series="IP_ALFRED")
    pub = months[8:] + 7*DAY
    first = primary.Sample("strict", "USA", "L1", months, pd.DataFrame(), pub, pub[::9])
    l1 = tr.alfred(first, ip)
    assert l1.dates.equals(months[7:-5]) and l1.releases.equals(pub) and l1.turns.equals(pub[::9])
    assert l1.frame.date.tolist() == list(months[[14, 39, 64, 89]])
    assert l1.frame.known.tolist() == list(ip.available.iloc[[19, 44, 69, 94]])
    l3 = tr.alfred(tr.replace(first, lead="L3"), ip)
    assert l3.dates.equals(months) and l3.releases.equals(months[6:] + 7*DAY)
    assert l3.turns.equals(months[[28, 53, 78]] + 7*DAY)
    ip.loc[16, "eligible"] = 0
    with pytest.raises(ValueError, match="first issues"):
        tr.alfred(first, ip)


def test_quarterly_ties_missing_quarters_and_publication_batches():
    q = prints(pd.date_range("1991-03-31", periods=18, freq="QE"))
    q["value"] = np.where(q.index == 3, 1., 0.)
    # The centre ties a flank. No turn. A strict hump produces a down turn.
    assert tr.quarterly(q).direction.iloc[0] == 0
    q["value"] = -(q.index - 3)**2
    assert tr.quarterly(q).direction.iloc[0] == -1
    q.loc[6, "available"] = q.available.iat[7]
    tape = tr.quarterly(q)
    assert tape.available.is_unique and tape.direction.iat[0] == 0
    assert tape.date.iat[0] == q.date.iat[7]
    q.loc[7, "available"] = q.date.iat[7] + 126*DAY
    tape = tr.quarterly(q.drop(index=8))
    assert q.date.iat[7] not in set(tape.date)
    assert tape.date.tolist() == list(q.date.iloc[[6, 15, 16, 17]])


def test_source_gaps_and_backfill_ceiling():
    x = prints(pd.date_range("1991-01-31", periods=32, freq="ME"), 0)
    x.loc[:8, "available"] = x.available.iat[12]
    tape = tr.monthly(x.drop(index=18), "JPN", "curve_JPN")
    assert tape.available.min() == x.available.iat[12]
    assert tape.available.is_unique
    assert not tape.available.between(x.available.iat[18], x.available.iat[24]).any()


def test_pool_weights_and_common_shocks(monkeypatch):
    monkeypatch.setattr(primary, "phase", lambda iso, grid: np.full(len(grid), "cli+"))
    common = tr.weights("A3")
    grid = pd.date_range("2001-05-31", periods=4, freq="12ME")
    pub = pd.date_range("2000-05-31", "2004-05-31", freq="ME")
    parts = []
    for iso, dates, signs in (("GBR", grid[:3], grid[:1]), ("DEU", grid[:1], grid[1:])):
        sample = primary.Sample("country", iso, "L2", grid, pd.DataFrame(dict(date=dates, known=dates)),
                                pub, signs - pd.offsets.MonthEnd(3))
        parts.append(tr.score(sample, "", "", "", common))
    row = tr.pool("L2", parts, common)
    assert row["n_episodes"] == 4 and row["n_time_blocks"] == 3
    assert row["hit_rate"] == .25 and row["matched"] == .375
    # Sum of independent strata HG(4,1,3) and HG(4,3,1).
    assert row["placebo_p"] == pytest.approx(1 - .25**2)
    assert not row["label_test"] and "placebo_p" not in parts[0][0]


@pytest.fixture
def synthetic(monkeypatch, tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(tr, "HERE", repo)
    monkeypatch.setattr(tr, "WORK", tmp_path)
    monkeypatch.setattr(tr.cal, "CACHE", tmp_path)
    monkeypatch.setattr(tr, "verify", lambda: None)
    monkeypatch.setattr(tr, "git", lambda _, key: (repo / key.split("/")[-1]).read_bytes())

    months = pd.date_range("1953-04-30", "2003-12-31", freq="ME")
    m = prints(months)
    m.assign(series="IP_ALFRED").to_csv(tmp_path / "usmacro.csv", index=False)
    bci = [m.assign(series="BCI_" + iso, eligible=0,
                    available=(months.to_period("M") + 4).start_time)
           for iso in tr.COUNTRIES["L1"] if iso != "TWN"]
    pd.concat(bci).to_csv(tmp_path / "bci.csv", index=False)
    q = prints(months[months.is_quarter_end]).assign(series="IP_AUS")
    q.to_csv(tmp_path / "oecd.csv", index=False)
    ref = months.to_period("M").start_time.rename("date")
    keys = ["T10Y1YM"] + ["curve_" + iso for iso in tr.COUNTRIES["L2"]]
    yields = pd.DataFrame({k: m.value.to_numpy() for k in keys}, index=ref)
    clocks = pd.DataFrame({k: m.available.to_numpy() for k in keys}, index=ref)
    # German IP uses the EMU currency index. A German currency series is deliberately absent.
    sessions = pd.bdate_range("1985-01-01", "1999-12-31")
    z = np.random.default_rng(113).normal(size=len(sessions)).cumsum()
    neer = pd.DataFrame({k: np.exp(z/100) for k in ("JPN", "EMU", "GBR", "CAN", "AUS")}, index=sessions)
    market = {"yields": yields, "yields_available": clocks, "neer": neer}
    monkeypatch.setattr(tr.cal, "market", market.__getitem__)

    def observations(key):
        dated = months[12::16]
        return pd.DataFrame(dict(date=dated, known=dated + 7*DAY, eligible=dated.year >= 1978))

    registered = ("IP_JPN", "IP_DEU", "IP_GBR", "IP_CAN", "PMI_TWN", "PMI_USA", "IP_USA", "curve2")
    ledger = m.assign(direction=np.sign(np.sin(m.index/5)), eligible=months.year >= 1978)
    for mod in (tr.cal, primary):
        monkeypatch.setattr(mod, "phase", lambda iso, grid: np.full(len(grid), "cli+"))
        monkeypatch.setattr(mod, "support", lambda key, strict=False: (months[months.year >= 1978]
                                                                     if strict else months, None, None))
        monkeypatch.setattr(mod, "event_frame", observations)
        monkeypatch.setattr(mod, "leads", lambda: dict.fromkeys(registered, ledger))
    (repo / "primary.csv").write_text("lead,n_calendar,n_events,n_episodes\nL1,8,7,6\nL2,7,7,7\nL3,8,8,8\n")
    (repo / "null_top3.csv").write_text("synthetic\n")
    (repo / "shortlist.csv").write_text("id\nsynthetic\n")
    pin = tr.digest(repo / "shortlist.csv")
    (repo / "shortlist.sha256").write_text(pin + "  shortlist.csv\n")
    for name, files in {"primary": ["primary.csv", "null_top3.csv"],
                        "shortlist": ["shortlist.csv", "shortlist.sha256"]}.items():
        receipt = dict(utc="2006-01-01T00:00:00Z", commit="mock",
                       sha256={k: tr.digest(repo / k) for k in files})
        (repo / (name + "_receipt.json")).write_text(json.dumps(receipt))
    lock = tmp_path / "holdout.lock"
    lock.write_text(json.dumps(dict(utc="2006-01-02T00:00:00Z", commit="mock", shortlist_sha256=pin)))
    return lock


def test_closed_and_tampered(synthetic):
    lock = synthetic
    with pytest.raises(ValueError, match="joint holdout"):
        tr.main(lock.with_name("other.lock"))
    (tr.HERE / "null_top3.csv").write_text("changed\n")
    with pytest.raises(ValueError, match="receipt member"):
        tr.main(lock)
    (tr.HERE / "shortlist.csv").write_text("changed\n")
    with pytest.raises(ValueError, match="digest"):
        tr.main(lock)
    assert not (tr.HERE / "untouched.csv").exists()
    assert not (tr.HERE / "crosscountry.csv").exists()


def test_synthetic_opening(synthetic):
    assert tr.curve("USA").available.max() == pd.Timestamp("1976-05-07")
    us, cross = tr.main(synthetic)
    with pytest.raises(FileExistsError):
        tr.main(synthetic)
    assert len(us) == 10 and len(cross) == 20
    assert us[us.label_test].lead.tolist() == ["L2"]
    assert cross[cross.label_test].lead.tolist() == ["L1", "L3"]
    assert set(us.loc[us.lead.eq("L2"), "sample"]) == {"strict", "early"}
    assert us.loc[us["sample"].eq("early"), "n_calendar"].item() == 17
    for lead in ("L1", "L3"):
        cuts = us[us.lead == lead].set_index("sample")
        assert cuts.at["strict", "n_calendar"] < cuts.at["pre1990", "n_calendar"] + cuts.at["1990plus", "n_calendar"]
        assert cuts.at["1990plus", "n_events"] == cuts.at["1990plus", "n_calendar"]
    aussie = cross[(cross.economy == "AUS") & (cross.lead == "L3")].set_index("sample")
    assert aussie.at["country", "n_episodes"] == 0 and np.isnan(aussie.at["country", "hit_rate"])
    assert aussie.at["quarterly", "n_episodes"] > 0
    assert cross.loc[cross.economy == "DEU", "target"].tolist() == ["IP_DEU", "DAX", "NEER_EMU"]
    for lead, group in cross.groupby("lead"):
        pool = group[group.economy == "POOL"].iloc[0]
        country = group[group["sample"] == "country"]
        assert pool.n_episodes == country.n_episodes.sum()
        assert pool.hits == country.hits.sum()
        assert pool.matched == pytest.approx((country.matched * country.n_episodes).sum() / pool.n_episodes)
        assert pool.covered_countries == len(tr.COUNTRIES[lead]) - int(lead == "L3")
    for file, frame in (("untouched.csv", us), ("crosscountry.csv", cross)):
        assert len(pd.read_csv(tr.HERE / file)) == len(frame)
        assert not {"value", "date", "known", "available"} & set(frame)
