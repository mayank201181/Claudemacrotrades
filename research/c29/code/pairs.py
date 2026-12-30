"""Constant-sample FX comparisons. Descriptive intersections of existing tests only."""

from __future__ import annotations
import pandas as pd
from panel import CORE, Panel, OUT, days


def linked_views(book):
    """Join only windows with equal anchor, entry, exit, forecast and security."""
    r = book.meta
    loc = r[r.asset_class.eq("fx") & ~r.unsigned].copy()
    loc["position"] = loc.index
    pos = loc.pivot(index="row", columns="lens", values="position")
    for view, other in [("usd", "peer"), ("reference", "ref_peer")]:
        match = pos[[view, other]].dropna().astype("int64")
        a, b = match[view].values, match[other].values
        for j, k in enumerate(CORE):
            valid = book.dates_valid(j)
            joint = (
                valid[a]
                & valid[b]
                & (book.anchor[a] == book.anchor[b])
                & (book.a[a, j] == book.a[b, j])
                & (book.b[a, j] == book.b[b, j])
                & (book.sign[a, j] == book.sign[b, j])
            )
            ix = a[joint]
            z = r.iloc[ix][["ccy", "kind", "reference_clock"]].copy()
            if z.empty:
                continue
            z["session"] = book.anchor[ix]
            z["entry"] = book.a[ix, j]
            z["exit"] = book.b[ix, j]
            z["rows"] = 1
            z["lens"] = view
            z["window"] = k
            for name, h in [("dollar", ix), ("peer", b[joint])]:
                z[name + "_bp"] = book.bp[h, j, 0]
                z[name + "_cost"] = book.fee[h, j]
                z[name + "_net"] = z[name + "_bp"] - z[name + "_cost"]
                z[name + "_z"] = book.z[h, j, 0]
            yield z


def comparison(book):
    split = int(days("2019-01-01"))
    results = []
    for part in linked_views(book):
        first = ["lens", "window", "kind"]
        cols = [k for k in part if k.startswith(("dollar_", "peer_"))]
        for scope in ("type", "currency"):
            groups = first + (["ccy"] if scope == "currency" else [])
            # First compress repeated observations in the same currency.
            z = part.groupby(first + ["ccy", "session"], as_index=False).agg(
                {**dict.fromkeys(cols, "mean"), "entry": "min", "exit": "max", "rows": "sum"}
            )
            z = z.groupby(groups + ["session"], as_index=False).agg(
                {**dict.fromkeys(cols, "mean"), "entry": "min", "exit": "max", "rows": "sum"}
            )
            z["both_positive"] = z.dollar_bp.gt(0) & z.peer_bp.gt(0)
            z["dollar_hit"] = z.dollar_bp.gt(0)
            z["peer_hit"] = z.peer_bp.gt(0)
            for per, mask in [
                ("all", z.rows > 0),
                ("through 2018", (z.session < split) & (z.exit < split)),
                ("since 2019", (z.session >= split) & (z.entry >= split)),
            ]:
                stats = dict.fromkeys(cols + ["both_positive", "dollar_hit", "peer_hit"], "mean")
                out = (
                    z[mask]
                    .groupby(groups, as_index=False)
                    .agg({**stats, "session": "size", "rows": "sum"})
                )
                out["period"] = per
                out["scope"] = scope
                if scope == "type":
                    out["ccy"] = "*"
                results.append(out.rename(columns={"session": "n"}))
    table = pd.concat(results, ignore_index=True)
    table.sort_values(["lens", "kind", "scope", "ccy", "window", "period"]).to_csv(
        OUT / "paired.csv", index=False, float_format="%.8g"
    )


if __name__ == "__main__":
    comparison(Panel.open())
