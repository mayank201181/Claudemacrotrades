"""Post-discovery execution checks on the Nikkei cash index open."""
import json
import numpy as np
import pandas as pd

from common import CACHE, D, END, daily, yahoo
from t02_signals import Signal, HOLDS, signals


def tokyo_open(jpx):
    """CME USD Nikkei future, after one hour to avoid an index-opening fill."""
    sym = "NKD=F"
    q = yahoo(sym, True)
    q.index = q.index.tz_convert("Asia/Tokyo").tz_localize(None)
    q = q[(q.index.minute == 0) & (q.index.second == 0)]
    idx = jpx.index[jpx.index >= q.index.min().normalize()]
    bar = pd.DataFrame(index=idx)
    for h, field in [(10, "open"), (14, "close")]:
        data = q[field].where(q.volume > 0)
        bar[field] = data.reindex(idx + pd.Timedelta(hours=h)).to_numpy()
    bar["high"] = bar["low"] = np.nan  # signal measured solely in cash
    info = json.loads((CACHE / "Y_NKD=F_1h.json.meta").read_text())
    info.update(first=str(bar.dropna(subset=["open", "close"]).index.min().date()),
                last=str(bar.dropna(subset=["open", "close"]).index.max().date()),
                paired_days=int(bar[["open", "close"]].notna().all(axis=1).sum()))
    for d in pd.date_range("2026-12-22", END):
        info[str(d.date())] = ("no cash session" if d not in bar.index else
                              "ok" if bar.loc[d, ["open", "close"]].notna().all() else "unknown")
    pd.DataFrame([info]).to_csv(D/"cases/t02_tokyo_source.csv", index=False)
    return bar


def checks(x, state, template):
    delayed = [Signal(s.rule+"_close", s.side, "cash_close", HOLDS) for s in template]
    yield "^N225", x, state, delayed
    nk = daily("NKD=F").where(lambda z: z > 0)
    from common import states
    nxt = states(nk.close)
    globex = [Signal(s.rule+"_globex", s.side, "Globex", s.horizons)
              for s in signals("NKY", nk, None, gap=True)]
    yield "NKD=F", nk, nxt.shift(1, fill_value="unknown").assign(era=nxt.era), globex
    tape = tokyo_open(x)
    local = [Signal(s.rule+"_Tokyo", s.side.reindex(tape.index), "Tokyo10", s.horizons)
             for s in template]
    yield "NKD=F", tape, state.reindex(tape.index), local
