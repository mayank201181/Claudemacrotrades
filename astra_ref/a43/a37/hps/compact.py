"""Dashboard projection of the active scanner profile, suitable for JSON queries."""
from __future__ import annotations
from typing import Any


def compact(scan_result: dict[str, Any]) -> dict[str, Any]:
    meta = scan_result["meta"]
    corrected = meta["options_applied"]
    lists: dict[str, list[dict[str, Any]]] = {}
    for table in ("table1", "table2", "comovers"):
        rows = []
        for raw in scan_result[table]:
            values = raw.get("options", {}) if corrected else raw
            entry = {
                "candidate": raw["candidate"], "rank": values.get("rank"),
                "direction": values.get("last_direction" if corrected else "direction"),
                "move": values.get("last_move" if corrected else "move"),
                "unit": raw["move_unit"],
                "cond_hr": values.get("cond_hr"), "joint_hr": values.get("joint_hr"),
                "individual_hr": values.get("individual_hr"),
                "windows": values.get("windows" if corrected else "n_windows"),
                "n": values.get("n"), "effective_n": values.get("n_eff"),
                "p25": values.get("p25"), "median": values.get("median"), "p75": values.get("p75"),
            }
            if table == "comovers":
                entry.update(regime_hr=values.get("regime_hr"), regime_lift=values.get("regime_lift"))
            else:
                entry["divergence_pp"] = values.get("divergence_pp")
            if corrected:
                entry.update(raw_windows=raw["n_windows"], raw_n=raw["n"], status=values.get("status"))
                if meta["options"]["bh"]:
                    entry["q"] = values.get("q")
                if meta["options"]["placebo"]:
                    entry["placebo"] = values.get("placebo")
            if entry["effective_n"] is None:
                entry["effective_n_reason"] = values.get("n_eff_method" if corrected else "n_eff_reason")
            rows.append(entry)
        # A missing adjusted score keeps its source row and sorts after estimable rows.
        lists[table] = sorted(rows, key=lambda r:(r["rank"] is None,r["rank"] or 0,r["candidate"]))
    card_rows=scan_result.get("options_card",[]) if corrected else scan_result["card"]
    card=[]
    for r in card_rows:
        found={k:r[k] for k in ("candidate","rank","divergence_pp","div_q","div_placebo","q","placebo") if k in r}
        card.append(found)
    return {"schema":"hps.compact.v1","anchor":meta["anchor"],"tenor":meta["tenor_sessions"],
            "lookback_years":meta["years"],"as_of":meta["as_of"],"options":meta["options"],
            "rate_unit":"fraction","n_scope":{"table1":"anchor hits","table2":"recent anchor hits","comovers":"joint windows"},
            "candidates":lists,"divergence_card":card}
