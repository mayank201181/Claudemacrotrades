"""D16b jobs. Run python research/d16b/code/jobs.py from the repository root."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from scipy.stats import hypergeom

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache/jobs"
CACHE.mkdir(exist_ok=True, parents=True)
os.environ["MPLCONFIGDIR"] = str(CACHE / "mpl")
D16 = "173b257d30600dd44e8abeda7598ecd012220f6b"
CARVER = "bbf5cf823e16be1cca27493a94099eb8cf33f6e7"
NY = "America/New_York"
B = 20_000
SEED = 161602
FIELDS = ["m30", "m60", "close", "next", "daily0", "daily1", "overnight"]
RECEIPTS = []


def d16(name, **kw):
    raw = subprocess.check_output(["git", "show", f"{D16}:research/d16/details/{name}.csv"], cwd=ROOT)
    return pd.read_csv(BytesIO(raw), **kw)


def get(name, url, pin=None):
    dest = CACHE / name
    if not dest.exists():
        req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(req, timeout=90) as r:
            dest.write_bytes(r.read())
    raw = dest.read_bytes()
    digest = sha256(raw).hexdigest()
    assert not pin or digest == pin, name
    RECEIPTS.append(dict(file=name, url=url, sha256=digest))
    return raw


def roster():
    r = d16("t04_roster", parse_dates=["date"], index_col="date")
    q = d16("t04_paths", parse_dates=["date", "pre", "intraday_next_date", "daily_next_date"])
    assert len(r) == 239 and len(q) == 8 * len(r) and (q.pre < q.date).all()
    assert not q.duplicated(["asset", "date"]).any()
    for key in ["intraday_next_date", "daily_next_date"]:
        assert (q[key].isna() | q[key].dt.year.eq(q.date.dt.year)).all()
    for key in ["jobs", "jobless", "pay"]:
        assert np.allclose(r[key], r[key + "_actual"] - r[key + "_survey"])
    t = q[q.asset.eq("TU")].set_index("date").sort_index()
    assert t.index.equals(r.index)
    t["sign"] = np.sign(t.jobs)
    t["eligible"] = t.jobs.ne(0) & (t.jobs.abs() < 50)
    t["case"] = t.eligible & (t.jobs * t.jobless > 0) & (t.jobs * t.pay < 0)
    assert t.case.equals(t.ordinary & t.both_against)
    t["signed"] = t.sign * t.m60
    policy = d16("t05_policy", parse_dates=["date"], index_col="date").decision_bp
    changes = policy[policy.ne(0)].sort_index()
    starts = changes.index.to_series().where((changes > 0) & ~(changes.shift() > 0)).ffill()
    stage = starts.where(changes > 0).reindex(t.index - pd.Timedelta(days=1), method="ffill")
    t["hiking_since"] = stage.dt.strftime("%Y-%m-%d").values
    assert len(t[t.case]) == 13 and t[t.case].signed.notna().all()
    for z, k, n in [(t[t.case].signed, 12, 13), (t[t.eligible].signed, 41, 112),
                    ((t.sign * t.next)[t.case], 7, 13)]:
        assert z.count() == n and (z > 0).sum() == k
    return t, q


def yahoo(sym, width):
    start = {"5m":1793577600, "1d":1136073600}[width]
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}%3DF?interval={width}&period1={start}&period2=1798588800"
    d, = json.loads(get(sym + width + ".json", url))["chart"]["result"]
    assert d["meta"]["dataGranularity"] == width
    ts = pd.to_datetime(d["timestamp"], unit="s", utc=True).tz_convert(NY).tz_localize(None)
    x = pd.DataFrame(d["indicators"]["quote"][0], index=ts)
    x = x[(ts.weekday < 5) & x.close.between(x.low, x.high)]
    if width == "1d":
        x = x[x.index.hour < 17]
        x.index = x.index.normalize()
    else:
        x = x[(x.index.minute % 5 == 0) & (x.index.second == 0)]
        x.index += pd.Timedelta(minutes=5)
    assert x.index.is_unique
    return x


def polygon(sym, dates):
    # The public writer takes window_start UTC, stitches at 00:00 UTC
    # on third Fridays and can retain an illiquid delivery contract.
    # Never bridge an absent mark or substitute this for a D16 market.
    hashes = {"ZT":"e661c825defe29e976cf64236200d0fd82b8bcda037a459f6d080339b5a2a8c9",
              "ZF":"d8afdb373d5b74341a7d34470190d1d534527ff4295e53e7bf00aabc11e5b68b",
              "ZN":"60ee15f6b682b4ae2ea7874c5e299bd51366c7bcaeac9983585662c18d08dc3b"}
    name = sym+"_5min.csv"
    url = ("https://raw.githubusercontent.com/kyewellsthebest/FutureTradingBot/"
           "80ca34f0a1f12ea452ba86ba62600514691cba2d/data/polygon/"+name)
    p = pd.read_csv(BytesIO(get(name, url, hashes[sym])))
    p.index = pd.to_datetime(p.ts, utc=True).dt.tz_convert(NY).dt.tz_localize(None) + pd.Timedelta("5min")
    p = p[(p.volume > 0) & p.close.between(p.low,p.high) & ~p.index.duplicated(keep=False)]
    p = p[p.index.normalize().isin(dates)].sort_index()
    return p


def dex_five(dates):
    """Recover the ZF and ZN M5 clock from simultaneous non-payroll ZN observations."""
    frames = {}
    for sym, pin in [
        ("ZF", "ebd70af8fae39fd233b6e2cd9a2a8b1e7758bdb75552e75ecc960d320d952607"),
        ("ZN", "4cb7d2552028d278bb023b977fcdfeb2b2a924d04395c8a4e78b5f1f64cfdaf0"),
    ]:
        url = ("https://raw.githubusercontent.com/DexWilder/algo-lab/"
               "0f76c2b19df0e4b1a5912433f09561a7d643418c/data/processed/"+sym+"_5m.csv")
        x = pd.read_csv(BytesIO(get(sym+"_dex.csv",url,pin)),parse_dates=["datetime"],index_col="datetime")
        frames[sym] = x[(x.volume>0) & x.close.between(x.low,x.high)
                        & ~x.index.duplicated(keep=False)].sort_index()
    rec = d16("t02_sources").set_index("file").loc["TY.csv"]
    ref = pd.read_csv(BytesIO(get(rec.name, rec.url, rec.sha256)))
    ref = ref[ref.Date.str[-4:].ge("2019") & ref.Volume.gt(0) & ref.Close.between(ref.Low,ref.High)]
    ref.index = pd.to_datetime(ref.Date+" "+ref.Time,format="%m/%d/%Y %H:%M")+pd.Timedelta("1h")
    ref = ref[~ref.index.duplicated(keep=False)].Close.sort_index()
    excluded = d16("t04_roster", parse_dates=["date"]).date
    audit, frames_kept = [], []
    delta = pd.Timedelta("5min")
    for month in dates.to_period("M").unique():
        if month < frames["ZN"].index.min().to_period("M"):
            continue
        ix = ref.loc[str(month)].between_time("08:00","12:00").index
        ix = ix[~ix.normalize().isin(excluded)]
        base = (ref.reindex(ix).values-ref.reindex(ix-delta).values)
        def corr(tape, shift):
            ts = ix-pd.Timedelta(minutes=int(shift))
            change = tape.close.reindex(ts).values-tape.close.reindex(ts-delta).values
            active = np.isfinite(base) & np.isfinite(change)
            if active.sum() < 200:
                return -1.
            return np.corrcoef(base[active], change[active])[0,1]
        grid = [(corr(frames["ZN"], h+m), h+m) for h in range(-300,301,60) for m in [-5,0,5]]
        (peak, shift), (other, _) = sorted(grid, reverse=True)[:2]
        cross = corr(frames["ZF"],shift)
        valid = peak>.70 and peak-other>.10 and cross>.50
        audit.append(dict(month=str(month), minutes_to_NY_end=shift, ZN_corr=peak,
                          ZN_runner_up=other,ZF_cross_corr=cross, admitted=valid))
        if valid:
            z = frames["ZF"].loc[str(month)].copy()
            z.index += pd.Timedelta(minutes=int(shift))
            frames_kept.append(z)
    pd.DataFrame(audit).to_csv(ROOT/"jobs_clock.csv",index=False,float_format="%.6g")
    return pd.concat(frames_kept).sort_index() if frames_kept else frames["ZF"].iloc[:0]


def futures(sym, dates):
    # Adapt D16 t04_prices.five and mark. Preserve highs/lows and never mix feeds within an hour.
    blocks = []
    if sym in {"TU", "TY"}:
        receipt = d16("t02_sources").set_index("file").loc[sym + ".csv"]
        raw = get(receipt.name, receipt.url, receipt.sha256)
        z = pd.read_csv(BytesIO(raw))
        z = z[z.Date.str[-4:] >= "2006"]
        z.index = pd.to_datetime(z.Date + " " + z.Time, format="%m/%d/%Y %H:%M") + pd.Timedelta(hours=1)
        z.columns = z.columns.str.lower()
        ok = ((z.volume > 0) | (z.high > z.low)) & z.close.between(z.low, z.high)
        blocks.append(("M5", z[ok & ~z.index.duplicated(keep=False)].sort_index()))
    if sym == "FV":
        blocks.append(("Dex M5", dex_five(dates)))
        blocks.append(("Polygon M5", polygon("ZF", dates)))
    blocks.append(("Yahoo M5", yahoo({"TU":"ZT", "TY":"ZN", "FV":"ZF"}[sym], "5m")))
    out = {}
    for date in dates:
        start = date + pd.Timedelta("8h30min")
        stamps = pd.date_range(start, periods=13, freq="5min")
        for name, tape in blocks:
            p = tape.reindex(stamps)[["high", "low", "close"]]
            if p.isna().any().any():
                continue
            unit = {"TU":128, "TY":64, "FV":128}[sym]
            row = {sym+"_source":name, sym+"_hour":round((p.close.iat[-1]-p.close.iat[0])*unit*2)/2}
            if sym == "TU":
                # Prevailing grid from differences, robust to constant back-adjustment.
                prior = tape.loc[date-pd.Timedelta("31d"):date-pd.Timedelta("1ns"), "close"]
                differences = (prior.diff().abs() * 256).round().dropna()
                half_count = int((differences % 2 == 1).sum())
                cost = .25 if half_count >= 20 else .5  # expresses half tick in D16's 1/128
                row.update(half_grid_changes=half_count, cost_128=cost)
                for offset, prefix in [(0,"full"),(1,"delay")]:
                    base = p.close.iloc[offset]
                    q = p.iloc[offset+1:]
                    for key, val in [("last", q.close.iat[-1]), ("high", max(base, q.high.max())),
                                     ("low", min(base, q.low.min()))]:
                        row[prefix+"_"+key] = round((val - base)*256)/2
            out[date] = row
            break
    return pd.DataFrame.from_dict(out, orient="index").reindex(
        index=dates, columns=list(dict.fromkeys([sym+"_source", sym+"_hour"] +
            [k for r in out.values() for k in r])))


def rolls(dates):
    """Independent contract IDs, not assumed to be the source of the M5 history."""
    q = pd.DataFrame(index=dates)
    # The original archive stops in March 2024. Add only missing later
    # dates from the identical series used in the JGB contract audit.
    extension = ("https://raw.githubusercontent.com/BorderCollieLover/pysystemtrade/"
                 "22342a773e310abd63d8281b1b7bee4c0de3f92e/data/futures/multiple_prices_csv_spliced/")
    checksums = {"US2":"d33d9ec35e944f378ff41f72ef0738a26bf06c09a4bf5d87e14729bf92d4689f",
                 "US5":"d7a4719ace51dbe4696b6fc62cb5e6fd185b031fc8ac0136b6ea2569a7fcc845",
                 "US10":"07d4739bb4d27f5d998c4d17cb154cbcace14aec3fbaae6bd42025248ad37f5f",
                 "DX":"a484ec8461cc11fd486557017f0b43dca0470ef76d97fb74eccefb06e10178a4"}
    for sy, a in [("US2","TU"), ("US5","FV"), ("US10","TY"), ("DX","DX")]:
        url = f"https://raw.githubusercontent.com/robcarver17/pysystemtrade/{CARVER}/data/futures/multiple_prices_csv/{sy}.csv"
        ext = pd.read_csv(BytesIO(get(sy+"_late.csv", extension+sy+".csv", checksums[sy])),
                          parse_dates=["DATETIME"], index_col="DATETIME")
        if sy == "DX":
            d = ext
            q[a+"_ID_source"] = "extension"
        else:
            orig = pd.read_csv(BytesIO(get(sy+".csv", url)),parse_dates=["DATETIME"], index_col="DATETIME")
            cutoff = orig.index.max().normalize()
            d = pd.concat([orig, ext[ext.index.normalize()>cutoff]])
            q[a+"_ID_source"] = np.where(dates>cutoff,"extension","original")
        d = d.dropna(subset=["PRICE", "PRICE_CONTRACT"]).sort_index()
        day = d.groupby(d.index.normalize())
        last = day.last()
        q[a+"_ID"] = last.PRICE_CONTRACT.reindex(dates)
        q[a+"_IDs_day"] = day.PRICE_CONTRACT.nunique().reindex(dates)
        q[a+"_intraday_roll_assumed"] = 0.
        if a == "FV":
            prev = last.shift()
            same = last.PRICE_CONTRACT.eq(prev.PRICE_CONTRACT)
            prior = prev.PRICE.where(same, prev.FORWARD.where(prev.FORWARD_CONTRACT.eq(last.PRICE_CONTRACT)))
            q["FV_prior_date"] = last.index.to_series().shift().reindex(dates)
            q["FV_day_roll"] = ((prior - prev.PRICE)*128).reindex(dates)
            q["FV_day_same"] = ((last.PRICE - prior)*128).reindex(dates)
            q["FV_day_strip"] = ((last.PRICE - prev.PRICE)*128).reindex(dates)
            assert np.allclose((q.FV_day_roll + q.FV_day_same).dropna(), q.FV_day_strip[q.FV_day_same.notna()])
    # Supplementary daily public strip. Keep unknown roll contribution out of same-contract numbers.
    zf = yahoo("ZF", "1d")
    q["ZF_daily_date"] = zf.index.to_series().shift().reindex(dates)
    q["ZF_daily_128"] = (zf.close.diff()*128).reindex(dates)
    for key in ["ZF_daily_date", "FV_prior_date"]:
        assert (q[key].isna() | (q[key].dt.year == q.index.year)).all()
    return q


def path(t, q):
    cases = t[t.case].copy()
    dates = cases.index
    for a in ["TU", "TY", "FV"]:
        cases = cases.join(futures(a, dates))
    assert np.allclose(cases.TU_hour, cases.m60)
    cases = cases.join(rolls(dates))
    # Record independent timing audit columns without using agreement as a filter.
    for sym, unit in [("ZT",128), ("ZN",64)]:
        p = polygon(sym, dates)
        for date in dates:
            steps = pd.date_range(date+pd.Timedelta("8h30min"), periods=13, freq="5min")
            z = p.close.reindex(steps)
            if z.notna().all():
                cases.loc[date, sym+"_polygon_check"] = round((z.iloc[-1]-z.iloc[0])*unit*2)/2
    cases["FV_roll_in_hour"] = 0.0 * cases.FV_hour.where(cases.FV_source.eq("Polygon M5"))
    for a in ["TU", "TY", "FV"]:
        k = a+"_intraday_roll_assumed"
        cases[k] = cases[k].where(cases[a+"_hour"].notna() & ~cases[a+"_IDs_day"].gt(1))
        cases[a+"_against"] = cases.sign * cases[a+"_hour"]
    for a in ["DX", "DXY", "USDJPY"]:
        df = q[q.asset.eq(a)].set_index("date").reindex(dates)
        cases[a+"_hour"] = df.m60
        cases[a+"_source"] = df.clock_source
        cases[a+"_against"] = -cases.sign * df.m60
    from jobs_fx import basket
    b = basket(dates)
    idx = b.USDJPY.dropna().index
    assert np.allclose(b.loc[idx, "USDJPY"], cases.loc[idx, "USDJPY_hour"], atol=1e-5)
    cases["basket_bp"] = b.basket_bp
    cases["basket_against"] = -cases.sign * cases.basket_bp
    cases["DX_intraday_roll_assumed"] = 0.0 * cases.DX_hour.where(~cases.DX_IDs_day.gt(1))
    for g in ["full", "delay"]:
        x = cases[[g+"_low",g+"_high"]].mul(cases.sign, axis=0)
        cases[g+"_mae_net"] = x.min(axis=1) - cases.cost_128
        cases[g+"_mfe_net"] = x.max(axis=1) - cases.cost_128
        cases[g+"_net"] = cases[g+"_last"] * cases.sign - cases.cost_128
        assert cases[g+"_net"].between(cases[g+"_mae_net"], cases[g+"_mfe_net"]).all()
    cases["first5_gross"] = cases.signed - cases.delay_last * cases.sign
    cases["delay_fixed_net"] = cases.delay_last * cases.sign - .5
    cases["FV_day_same_against"] = cases.sign * cases.FV_day_same
    cases["ZF_daily_against"] = cases.sign * cases.ZF_daily_128
    votes = cases[["TY_against","FV_against"]]
    cases["fresh_vote"] = votes.gt(0).where(votes.notna()).astype(float).mean(axis=1)
    cases.to_csv(ROOT/"jobs_events.csv", float_format="%.9g")
    pd.DataFrame(RECEIPTS).drop_duplicates().sort_values("file").to_csv(ROOT/"jobs_sources.csv", index=False)
    return cases


def scopes(f):
    """Reproduce t04_tables panels, retaining masks so one shuffle moves whole cells."""
    f = f.copy()
    f["small_dual"] = f.both_against & f.ordinary
    f["large_dual"] = f.both_against & ~f.ordinary
    f["u_only"] = f.u_against & ~f.w_against
    f["pay_only"] = f.w_against & ~f.u_against
    f["disagree"] = f.u_against | f.w_against
    sections = ["u_against", "w_against", "both_against", "both_support", "following_negative",
                "small_dual", "large_dual", "u_only", "pay_only", "disagree"]
    states = dict(w5=0, w21=0, ma50=0, ma200=0, rv=1, y5=0, y21=0, pos=0, pctile=50)
    dims = ["jobs_side", "jobless_side", "pay_side"]
    full = np.ones(len(f), bool)
    masks = [f[k].to_numpy() for k in sections]
    for idx in f.groupby(dims).indices.values():
        row = np.zeros(len(f), bool)
        row[idx] = True
        masks.append(row)
    for fed in sorted(f.fed.unique()):
        stage = f.fed.eq(fed).to_numpy()
        yield stage, masks
    panels = masks + [f.jobs_side.eq(v).to_numpy() for v in ["beat","miss","inline"]]
    for k, cut in states.items():
        if f[k].isna().all():
            continue
        for state in [f[k] > cut, f[k] <= cut, f[k].isna()]:
            if not state.any():
                continue
            parts = [state.to_numpy()] + [(state & f[g]).to_numpy()
                                           for g in ["disagree", "both_against", "small_dual"]]
            panels.extend(parts)
            yield state.to_numpy(), parts
    yield full, panels


def search(t, q):
    # A random permutation of the outcome rows is the inverse permutation of
    # all membership rows. Shared keys retain dependence between overlapping pools.
    from functools import lru_cache
    priority = np.random.default_rng(SEED).random((B, len(t)))
    raw_scope = (t.eligible & t.signed.notna()).to_numpy()
    wins = t.signed.to_numpy()[raw_scope] > 0
    rule = t.case.to_numpy()[raw_scope]
    observed = int(wins[rule].sum())
    exact = float(hypergeom.sf(observed - 1, len(wins), wins.sum(), rule.sum()))
    threshold = exact * (1 + 1e-10)

    @lru_cache(maxsize=12)
    def perm(pool):
        # 239 dates, so the permutation fits uint8.
        mask = np.frombuffer(pool, dtype=bool)
        return np.argsort(priority[:, mask], axis=1).astype(np.uint8)

    fixed = wins[perm(raw_scope.tobytes())][:, rule].sum(axis=1) >= observed
    hit = np.zeros(B, bool)
    trace = []
    for asset, f in q.groupby("asset"):
        f = f.sort_values("date")
        assert f.date.tolist() == t.index.tolist()
        panel = list(scopes(f))
        for leg in FIELDS:
            price = f[leg].to_numpy()
            valid = np.isfinite(price)
            if not valid.any():
                continue
            cnt = possible = 0
            for scope, masks in panel:
                for base in [scope, scope & f.ordinary.to_numpy()]:
                    for move in [price * np.sign(f.jobs.to_numpy()), price]:
                        pool = base & valid
                        if move is not price:
                            pool &= f.jobs.ne(0).to_numpy()
                        N = int(pool.sum())
                        if N < 2:
                            continue
                        labels = np.unique(np.asarray(masks)[:, pool], axis=0)
                        n = labels.sum(axis=1)
                        labels = labels[(n > 0) & (n < N)]
                        if not labels.size:
                            continue
                        n = labels.sum(axis=1)
                        for direction in [1, -1]:
                            y = move[pool] * direction > 0
                            K = int(y.sum())
                            cnt += len(n)
                            if K in (0, N):
                                continue
                            # Exact min-p exceedance. Skip only mathematically
                            # impossible tails, never a data-dependent cell-size screen.
                            k = hypergeom.isf(threshold, N, K, n).astype(int) + 1
                            assert np.all(hypergeom.sf(k-1, N, K, n) <= threshold)
                            assert np.all(hypergeom.sf(k-2, N, K, n) > threshold)
                            keep = k <= np.minimum(n, K)
                            if keep.any():
                                possible += int(keep.sum())
                                shuffled = y[perm(pool.tobytes())].astype(np.float32)
                                counts = shuffled @ labels[keep].astype(np.float32).T
                                hit |= (counts >= k[keep]).any(axis=1)
            trace.append(dict(asset=asset, leg=leg, candidates=cnt, reachable=possible))
        print("search", asset, flush=True)
    assert np.all(hit | ~fixed)
    pd.DataFrame(trace).to_csv(ROOT/"jobs_search.csv", index=False)
    return dict(draws=B, exact=exact, fixed=int(fixed.sum()), extreme=int(hit.sum()),
                p_raw=(int(fixed.sum())+1)/(B+1), p_search=(int(hit.sum())+1)/(B+1),
                candidates=sum(r["candidates"] for r in trace), reachable=sum(r["reachable"] for r in trace))


def matched(t):
    rows = []
    for stage, g in t[t.eligible & t.m60.notna()].groupby("fed"):
        a, b = g[g.case], g[~g.case]
        if len(a) == 0:
            continue
        assert len(b) > 0
        distance = np.abs(np.subtract.outer(a.jobs.abs().to_numpy(), b.jobs.abs().to_numpy()))
        side = a.sign.to_numpy()[:,None] != b.sign.to_numpy()
        days = np.abs(np.subtract.outer(a.index.to_numpy(), b.index.to_numpy()) / np.timedelta64(1, "D"))
        cost = distance + .01 * side + 1e-8 * days
        for i, j in zip(*linear_sum_assignment(cost)):
            rows.append(dict(case=a.index[i], control=b.index[j], fed=stage,
                             case_k=a.jobs.iloc[i], control_k=b.jobs.iloc[j], abs_gap_k=distance[i,j],
                             case_signed=a.signed.iloc[i], control_signed=b.signed.iloc[j]))
    pairs = pd.DataFrame(rows).sort_values("case")
    assert pairs.control.is_unique and not set(pairs.control).intersection(t.index[t.case])
    pairs.to_csv(ROOT/"jobs_pairs.csv", index=False)
    return pairs


def stats(series):
    z = series.dropna()
    return dict(n=len(z), hits=int((z > 0).sum()), flat=int((z == 0).sum()),
                median=z.median(), mean=z.mean(), total=z.sum(min_count=1))


def diagnostics(t, c):
    rows = []
    def add(label, z):
        rows.append(dict(sample=label, **stats(z)))
    for a in ["TU","TY","FV","DXY","DX","USDJPY","basket","FV_day_same","ZF_daily"]:
        add(a, c[a+"_against"])
    add("08:35 net", c.delay_net)
    add("08:35 fixed cost", c.delay_fixed_net)
    add("first five gross", c.first5_gross)
    add("full gross", c.signed)
    add("full net", c.full_net)
    one = t.eligible & (t.u_against ^ t.w_against)
    for label, mask in [("all small",t.eligible), ("both",t.case), ("one",one),
                        ("unemployment only",one & t.u_against),("pay only",one & t.w_against),
                        ("neither",t.eligible & ~t.u_against & ~t.w_against)]:
        add(label,t.signed[mask])
    for k in [25,35,50,75]:
        mask = t.jobs.abs().lt(k) & t.jobs.ne(0)
        add(f"<{k}k",t.signed[mask & t.both_against])
        add(f"<{k}k baseline",t.signed[mask])
    for yr in [2015,2019]:
        add(f"since {yr}",t.signed[t.case & (t.index.year >= yr)])
    for stage in ["hike","hold","cut"]:
        add("prior "+stage, t.signed[t.case & t.fed.eq(stage)])
    add("hiking", t.signed[t.case & t.hiking_since.notna()])
    add("outside hiking", t.signed[t.case & t.hiking_since.isna()])
    for key, f in t.groupby("hiking_since"):
        add("hiking "+key, f.signed[f.case])
    out = pd.DataFrame(rows)
    out.to_csv(ROOT/"jobs_diagnostics.csv",index=False,float_format="%.8g")
    print(out.to_string(index=False))


def chart(c):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1,2,figsize=(11,6.2), dpi=165, sharex=True,sharey=True)
    for a, key, title in zip(ax, ["full","delay"], ["08:30− to 09:30","08:35 to 09:30"]):
        y = np.arange(len(c))
        vals = c[key+"_net"]
        a.hlines(y,c[key+"_mae_net"],c[key+"_mfe_net"],lw=3,color="#a0b8c3")
        a.scatter(vals,y,c=np.where(vals > 0,"#00695f","#ae4123"),s=43,zorder=3)
        a.axvline(0,color="#445763",lw=1)
        a.set_yticks(y,c.index.strftime("%d %b %Y"))
        a.set_title(f"{title} NY  ·  {(vals>0).sum()}/{len(c)} positive", color="#233d4d",fontsize=12)
        a.grid(axis="y", alpha=.17)
        a.tick_params(length=0, pad=7)
        a.spines[:].set_visible(False)
    ax[0].invert_yaxis()
    fig.suptitle("US jobs  |  What remained after the first five minutes?",fontsize=17,
                 fontweight="bold",ha="left",x=.04,y=.965,color="#182f45")
    fig.text(.04,.874,"Two-year Treasury futures  •  signed 1/128 points after half a tick  •  positive = against the payroll signal",fontsize=11)
    fig.text(.04,.045,"Bars show the 5-minute high/low range through 09:30. Dots mark the net endpoint. Left panel requires advance knowledge of the release.",fontsize=9)
    fig.subplots_adjust(top=.77, bottom=.145,left=.15,right=.975,wspace=.105)
    fig.savefig(ROOT/"jobs.png",facecolor="white")
    plt.close(fig)


def main():
    t, q = roster()
    c = path(t, q)
    t[["release_utc", "jobs", "jobless", "pay", "fed", "hiking_since", "eligible", "case", "m60",
       "signed", "next", "intraday_next_date"]].to_csv(ROOT/"jobs_roster.csv",float_format="%.8g")
    inference = search(t, q)
    pairs = matched(t)
    diagnostics(t, c)
    chart(c)
    votes = c.fresh_vote.mean()
    result = {**inference, "fresh":"agree" if votes>.5 else "reverse" if votes<.5 else "mixed",
              "fresh_mean":votes, "matched":bool((pairs.case_signed>0).sum() > (pairs.control_signed>0).sum())}
    (ROOT/"jobs_chance.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result)


if __name__ == "__main__":
    main()
