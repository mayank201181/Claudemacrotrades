"""Artificial FX only. Prove that only rejected sessions can break the freeze."""
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
import runpy

import pytest
from hybrid import duka_guard, cnh_repair
from history import engine, quarantine as q, sources
from history.store import pack, unpack, digest
from history.run import refresh


def days():
    first = date(2002, 5, 6)
    return [str(d) for i in range(42) if (d:=first+timedelta(days=i)).weekday()<5]


def spec(key="USDCNH"):
    return dict(id=key, source="Generated", symbol=key, feed="duka",
                asset_class="FX", unit="price", bar_type="ohlc", calendar="FX",
                second="Generated check", second_feed="nyhour", convention="Generated")


def batch(dates, bad=()):
    base = len("sample")
    primary = [[d,base,base*(12 if d in bad else 1),base,base] for d in dates]
    return dict(primary=primary, secondary=[[d,None,None,None,base] for d in dates])


def verify(monkeypatch, kind="verified_cross", *, partial=False, change=False):
    def candidate(key, dates, *, allow_close_only):
        assert allow_close_only
        result={}
        for d in dates:
            if kind:
                duka_guard.note(key, d, "level", "chart", kind)
            v = len("candles") * (12 if change else 1)
            result[d] = (None,None,None,v) if partial else (v,v,v,v)
        return result
    monkeypatch.setattr(cnh_repair, "verified", candidate)


@pytest.mark.parametrize("kind",["verified_bi5","verified_cross"])
@pytest.mark.parametrize("partial",[True,False])
def test_only_verified_old_sessions_cross_freeze(monkeypatch, kind, partial):
    ds = days()
    stale = ds[2]
    entry = spec()
    prior, old, _ = engine.merge(entry,None,batch(ds,[stale]),ds[-1])
    original = deepcopy(old)
    check = q.Review(entry, prior, ds[-1])
    check.inspect(prior, old)
    verify(monkeypatch,kind,partial=partial)
    (item,data,audit),_ = check.combine(entry,old,batch(ds[-10:]),False,prior)
    check.finish(item,audit,data)
    assert old == original
    assert audit["revised"] == 1 and audit["added"] == 0
    assert item["quarantine"] == [dict(date=stale,action=kind,source="stored",reason="level")]
    assert data["c"][2] == len("candles")
    assert (data["o"][2] is None) == partial
    assert all(engine.as_rows(data)[d]==engine.as_rows(old)[d] for d in ds if d!=stale)
    # A repeat full upstream backfill cannot put the defect back.
    again = q.Review(entry,item,ds[-1])
    again.inspect(item,data)
    (new,next_shard,receipt),_ = again.combine(entry,data,batch(ds,[stale]),True,item)
    again.finish(new,receipt,next_shard)
    assert pack(next_shard) == pack(data)
    assert new["quarantine"] == item["quarantine"]


@pytest.mark.parametrize("kind,change",[(None,False),("verified_cross",True)])
def test_unverified_or_out_of_band_is_withheld(monkeypatch,kind,change):
    ds=days()
    entry=spec()
    verify(monkeypatch,kind,change=change)
    check=q.Review(entry,None,ds[-1])
    (item,data,audit),clean=check.combine(entry,None,batch(ds,[ds[1]]),True,None)
    check.finish(item,audit,data)
    assert ds[1] not in data["d"] and item["quarantine"][0]["action"]=="quarantine"
    assert all(r[0]!=ds[1] for r in clean["secondary"])


def test_capture_is_shared_between_cross_and_direct_request(monkeypatch):
    ds = days()
    ctx = sources.Context([spec()],ds[0],ds[-1],True)
    calls=[]
    def native(*args):
        calls.append(1)
        duka_guard.note("USDCNH",ds[1],"level","chart")
        return batch(ds)["primary"]
    monkeypatch.setattr(sources,"_ny",native)
    for _ in range(2):
        result=sources._direct(ctx,"USDCNH","duka",ds[0],ds[-1])
        assert ds[1] not in {r[0] for r in result}
    assert calls==[1]
    assert len(ctx.rejected["USDCNH"])==1


def test_outage_and_stage_failure_do_not_claim_a_correction(monkeypatch):
    lab=runpy.run_path(str(Path(__file__).with_name("test_history_engine.py")))
    ds=days()
    key="AUDCNH"
    cfg=spec(key)
    verify(monkeypatch)
    item,old,_=engine.merge(cfg,None,batch(ds,[ds[1]]),ds[-1])
    item.update(sha256=digest(pack(old)),bytes=len(pack(old)))
    store=lab["Memory"]()
    store.files[item["sha256"]]=pack(old)
    store.index=pack(dict(series=[item]))
    class Provider:
        def prepare(self,*args):
            return self
        def fetch(self,ctx,spec,start,end):
            if spec["id"]==key and self.down:
                raise TimeoutError
            return batch(ds)
    provider=Provider()
    provider.down=True
    transfer=store.transfer
    def fail_put(data=None,**params):
        if params.get("id")==key:
            raise TimeoutError
        return transfer(data,**params)
    store.transfer=fail_put
    for i in range(2):
        refresh(store,[cfg,spec("EURCNH")],provider,"append",f"3-{i}",lab["NOW"])
        row=unpack(store.index)["series"][0]
        assert row["sha256"]==item["sha256"] and row["status"]=="failed"
        assert row["quarantine"][0]["action"]=="quarantine"
        provider.down=False


def test_earlier_fixing_is_outside_native_guard():
    ds=days()
    cfg=spec()
    prior,old,_=engine.merge(cfg,None,batch(ds,[ds[1]]),ds[-1])
    prior["primary_first"]=ds[5]
    review=q.Review(cfg,prior,ds[-1])
    review.inspect(prior,old)
    assert not review.journal


def test_held_day_mask_applies_to_audit_and_legs():
    ds = days()
    cfg = spec()
    meta, old, _ = engine.merge(cfg, None, batch(ds), ds[-1])
    meta.update(source="Dukascopy bid, NY 17:00",
                quarantine=[dict(date=ds[1], action="quarantine"),
                            dict(date=ds[2], action="verified_cross")])
    allowed = q.usable(old, meta)
    assert set(allowed["d"]) == set(ds) - {ds[1]}
    assert ds[1] in old["d"]
    peers = q.peer_closes("AUDCNH", {"USDCNH":old}, {"USDCNH":meta})
    assert set(peers) == set(ds) - {ds[1], ds[2]}


def test_verified_cold_hole_restored_later_only_when_logged(monkeypatch):
    ds = days()
    cfg = spec()
    prior, old, _ = engine.merge(cfg, None, batch(ds[:1]+ds[3:]), ds[-1])
    prior.update(quarantine=[dict(date=ds[1], action="quarantine", source="chart", reason="level")])
    check = q.Review(cfg, prior, ds[-1])
    check.inspect(prior, old)
    verify(monkeypatch)
    (item, data, receipt), _ = check.combine(cfg, old, batch(ds[-10:]), False, prior)
    check.finish(item, receipt, data)
    assert ds[1] in data["d"] and ds[2] not in data["d"]
    assert receipt["added"] == 1 and not receipt["revised"]
    assert item["quarantine"][0]["action"] == "verified_cross"


@pytest.mark.parametrize("partial",[True,False])
def test_verified_repair_of_latest_stored_session_is_merged(monkeypatch, partial):
    ds = days()
    last = ds[-1]
    entry = spec()
    prior, old, _ = engine.merge(entry, None, batch(ds, [last]), last)
    check = q.Review(entry, prior, last)
    check.inspect(prior, old)
    verify(monkeypatch, partial=partial)
    # The same defective terminal quote comes back in the refresh window.
    (item, data, audit), _ = check.combine(entry, old, batch(ds[-10:], [last]), False, prior)
    check.finish(item, audit, data)
    assert data["d"][-1] == last and data["c"][-1] == len("candles")
    assert (data["o"][-1] is None) == partial
    assert audit["primary_first"] == ds[-10]
    assert item["quarantine"][0]["action"] == "verified_cross"
    assert all(engine.as_rows(data)[d] == engine.as_rows(old)[d] for d in ds if d != last)
