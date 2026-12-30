"""Build C09's two grade tables from the published summaries, without fitting or reopening data."""
from __future__ import annotations

from datetime import date
from hashlib import sha256
from pathlib import Path
import json

import numpy as np
import pandas as pd

from release_evidence import STATUSES, history_notes, rows as release_rows

HERE = Path(__file__).resolve().parent
ERAS = ["pre2000", "2000_17", "2018plus"]
REGIMES = ["bull", "bear", "hiking", "cutting", "pause", "high_vix", "low_vix"]
EPS_PP = 1e-10
BRIEF = {
    "L1": ("US manufacturing PMI turned up", "US industrial production growth trough"),
    "L2": ("US 2s10s steepened", "S&P 500 stabilisation after a 10% decline"),
    "L3": ("US industrial production growth turned down", "Dollar index peak"),
}

# Vocabulary keyed to the economic source, transformation and sign in the sealed grid.
# The grid reverses claims, credit spreads and the Sahm measure before detecting turns.
DESCRIPTION = {
    ("GACDFSA066MSFRBPHI", "d12", "C08", 1): "The 12-month change in Philly Fed activity turned up",
    ("claims", "level", "C08", -1): "US initial claims growth turned up",
    ("hours", "level", "C08", -1): "The 12-month change in US factory hours turned down",
    ("baa", "level", "C08", 1): "The US Baa spread over 10-year Treasuries turned narrower",
    ("continuing", "level", "C08", -1): "US continuing claims growth turned up",
    ("ISM_PRICES_USA", "level", "C08", 1): "ISM prices paid turned up",
    ("curve2", "level", "C08", 1): "US 2s10s turned steeper",
    ("EMPLOYMENT_HISTORY_USA", "level", "C08", 1): "ISM employment turned up",
    ("ORDERS_HISTORY_USA", "level", "C08", 1): "ISM new orders turned up",
    ("BCI_USA", "level", "C08", 1): "OECD US business confidence turned up",
    ("permits", "level", "C08", 1): "Growth in US building permits turned up",
    ("IP_USA", "d3", "mean", -1):
        "The three-month change in US industrial production growth crossed below its prior 36-month mean",
    ("GACDFSA066MSFRBPHI", "level", "C08", 1): "Philly Fed activity turned up",
    ("ORDERS_HISTORY_USA", "level", "C08", -1): "ISM new orders turned down",
    ("IP_USA", "level", "C08", -1): "US industrial production growth turned down",
    ("NOCDFSA066MSFRBPHI", "d12", "BB4", -1):
        "The 12-month change in Philly Fed new orders turned down with four months of confirmation",
    ("sahm", "level", "C08", 1): "The real-time Sahm measure turned down",
    ("ISM_PRICES_USA", "level", "C08", -1): "ISM prices paid turned down",
    ("petroleum", "level", "C08", 1): "growth in US petroleum products supplied turned up",
    ("joint_SPX_up_DXY_up_t63_n756_J", "level", "C08", -1):
        "The frequency of joint 63-session SPX and DXY upside hits turned down over 756 matured pairs",
    ("curve3m", "level", "C08", -1): "US 3m10y turned flatter",
    ("joint_SPX_up_NDX_up_t63_n252_I", "level", "C08", -1):
        "The product of separate SPX and NDX 63-session upside hit rates turned down over 252 matured pairs",
    ("EMPLOYMENT_HISTORY_USA", "level", "C08", -1): "ISM employment turned down",
}
STATES = {
    "all": "",
    "above_ma": "{market} above its 200-session average",
    "bull": "SPX above its 200-session average",
    "bear": "SPX at or below its 200-session average",
    "dd10": "SPX at least 10% below its running high",
    "slope_pos": "US 10-year yield above the 2-year",
    "high_rv": "20-session SPX realised volatility above its trailing 80th percentile",
}


def condition(row):
    words = DESCRIPTION[row.series, row.transform, row.rule, row.side]
    if row.confirm >= 0:
        words += " and " + DESCRIPTION[row.second, row.second_transform, row.second_rule, row.side2]
    days = f"{row.from_days}–{row.to_days} days earlier"
    state = STATES[row.state].format(market=row.market)
    return words + (", both " if row.confirm >= 0 else " ") + days + (
        ", with " + state + " at the decision" if state else "")


def load(name):
    return pd.read_csv(HERE / (name + ".csv"), float_precision="round_trip")


def check_file(name, digest):
    if sha256((HERE / name).read_bytes()).hexdigest() != digest:
        raise ValueError("Changed artifact " + name)


def check_inputs():
    for receipt in ("primary_receipt", "discovery_receipt", "shortlist_receipt"):
        for name, digest in json.loads((HERE / f"{receipt}.json").read_text())["sha256"].items():
            check_file(name, digest)
    receipt = json.loads((HERE / "opening_receipt.json").read_text())
    check_file("opening.json", receipt["opened_sha256"])
    for phase in receipt["phases"].values():
        for name, digest in phase["sha256"].items():
            check_file(name, digest)


def transfer(row):
    return (row.n_episodes >= 10 and row.multiyear >= 5 and row.n_time_blocks >= 5
            and row.lift_pp > EPS_PP)


def eras_support(periods):
    return (set(periods.index) == set(ERAS) and len(periods) == 3
            and (periods.n_episodes >= 2).all() and (periods.multiyear >= 1).all()
            and (periods.lift_pp > EPS_PP).all())


def grade(selection, held, lift_pp, stable, neighbours, agree):
    if selection and held:
        return "A"
    if (bool(selection) != bool(held)) and lift_pp >= 10:
        return "B"
    if not selection and not held and stable and neighbours >= 5 and 2 * agree > neighbours:
        return "C"
    return "D"


def take(row, names, prefix=""):
    return {prefix + k: row[k] for k in names.split()}


def retrospective():
    primaries = load("primary").set_index("lead")
    tests = pd.concat([load("untouched"), load("crosscountry")])
    chosen = tests.loc[tests.label_test].set_index("lead", verify_integrity=True)
    anchors = load("anchor_neighbours").query("dimension == 'anchor'").set_index("lead")
    periods = load("anchor_eras").set_index(["lead", "era"])
    rows = []
    for lead, primary in primaries.iterrows():
        check, anchor = chosen.loc[lead], anchors.loc[lead]
        assert check["sample"] == ("early" if lead == "L2" else "pooled")
        selection = primary.selection_rank_p < .05
        stepdown = primary.rw_p < .10
        beats = check.lift_pp > EPS_PP
        stable = eras_support(periods.loc[lead].loc[ERAS])
        n, agree = int(anchor.neighbours), int(anchor.agree)
        assert bool(anchor.majority) == (n >= 5 and 2 * agree > n)
        held = transfer(check)
        legacy = ["NO EDGE", "NO EDGE", "WATCH", "PASS"][sum(map(int, (selection, stepdown, beats)))]
        g = grade(selection, held, primary.lift_pp, stable, n, agree)
        row = dict(lead=lead, condition=BRIEF[lead][0], event=BRIEF[lead][1],
                   retrospective_grade=g, legacy_label=legacy, selection_pass=selection,
                   rw_pass=stepdown, assigned_transfer_beats=beats, transfer_pass=held,
                   **primary.to_dict(), **take(check,
                     "sample n_events n_episodes hits n_distinct_releases hit_rate matched lift_pp "
                     "placebo_p multiyear n_time_blocks lo90_pp hi90_pp", "transfer_"),
                   discovery_event_cell=int(anchor.value), neighbours=n, agree=agree,
                   share_positive=agree / n, all_eras_positive=stable)
        for key in ["all", *ERAS]:
            row.update(take(periods.loc[lead, key],
                            "hits n_episodes hit_rate matched lift_pp multiyear", "b_" + key + "_"))
        rows.append(row)
    return pd.DataFrame(rows)


def transfer_dates(roster, episodes):
    """Account for the locked geographic lift by date without rematching or rescoring."""
    result = []
    for q in roster.itertuples(index=False):
        rows = episodes[episodes.id == q.id].fillna({"turn_2": ""})
        domestic = rows[rows["sample"] == "discovery"]
        held = rows[rows["sample"] == "odd"]
        spacing = max(270, q.to_days - q.from_days)
        us = {date.fromisoformat(x.decision): x for x in domestic.itertuples()}
        assignments = {(x.turn_1, x.turn_2): day for day, x in us.items()}
        assert len(assignments) == len(us) == q.n_episodes
        block_counts = held.groupby("time_block").size()
        for decision, group in held.groupby("decision"):
            day = date.fromisoformat(decision)
            gap, closest = min((abs((day-d).days), d) for d in us)
            signs = group[["turn_1", "turn_2", "time_block"]].drop_duplicates()
            assert len(signs) == 1 and group.economy.is_unique
            a, b, block = signs.iloc[0]
            reused = assignments.get((a, b))
            if gap == 0:
                assert reused == day
            if reused is not None:
                assert abs((day-reused).days) <= spacing
            hits, expected = int(group.hit.sum()), group.matched.sum()
            result.append(dict(id=q.id, cell=q.cell, decision=decision, turn_1=a, turn_2=b,
                time_block=block, spacing_days=spacing, closest_us=closest.isoformat(), gap_days=gap,
                same_turns_us=reused.isoformat() if reused else "", same_us_date=gap == 0,
                within_spacing=gap <= spacing, held_n=len(group), block_n=block_counts[block],
                held_hits=hits, held_expected=expected,
                pooled_contribution_pp=100*(hits-expected)/len(held),
                equal_block_contribution_pp=100*(hits-expected)/(len(block_counts)*block_counts[block]),
                us_hit=us[day].hit if day in us else None,
                us_matched=us[day].matched if day in us else None,
                us_change_pct=us[day].change if day in us else None))
    return pd.DataFrame(result)


def move_sizes(paths):
    """Descriptive arithmetic on already published US terminal and path changes."""
    assert paths["sample"].eq("discovery").all() and paths["unit"].eq("pct").all()
    assert not paths.decision.duplicated().any() and paths.sign.nunique() == 1
    assert paths.change.notna().all() and (paths.hit == (paths.change*paths.sign > 0)).all()
    assert paths.adverse_extreme.le(0).all() and paths.favourable_extreme.ge(0).all()
    hits, missed = paths[paths.hit], paths[~paths.hit]
    n = len(paths)
    hit_part = hits.change.sum()/n
    miss_part = missed.change.sum()/n
    assert abs(hit_part+miss_part-paths.change.mean()) < 1e-10
    return dict(move_mean=paths.change.mean(), hit_move_median=hits.change.median(),
                hit_move_p25=hits.change.quantile(.25), hit_move_p75=hits.change.quantile(.75),
                hit_contribution_pct=hit_part, miss_contribution_pct=miss_part,
                hits_with_opposite_close=int(hits.adverse_extreme.lt(0).sum()),
                hit_opposite_move_median=(hits.adverse_extreme*hits.sign).median(),
                misses_with_favourable_close=int(missed.favourable_extreme.gt(0).sum()),
                miss_favourable_move_median=(missed.favourable_extreme*missed.sign).median())


def vix_history(records):
    """Count the origin of US regime labels, independently of selection and grades."""
    by_id = {}
    for r in records:
        if not r["onsets"]:
            continue
        for key in r["onsets"].split("|"):
            bucket = by_id.setdefault(key, dict(n_vix_prelaunch=0, n_vix_mixed=0,
                                                n_vix_postlaunch=0, n_vix_missing=0,
                                                n_vix_high_prelaunch=0, n_vix_calendar_conflict=0))
            bucket["n_vix_"+r["vix_history"]] += 1
            bucket["n_vix_high_prelaunch"] += r["vix_history"] == "prelaunch" and r["vix_high"] == "1"
            if r["fred_vix_high"] and r["vix_high"] and r["vix_high"] != r["fred_vix_high"]:
                assert r["fred_vix_same_dates"] == r["vix_high"]
                bucket["n_vix_calendar_conflict"] += 1
    return by_id


def summary():
    roster = load("shortlist")
    comp = load("odds_comparisons").set_index(["id", "sample"], verify_integrity=True)
    splits = load("odds_splits").set_index(["id", "sample"], verify_integrity=True)
    moves = load("odds_moves").set_index("id", verify_integrity=True)
    red = load("redteam_b").set_index("id", verify_integrity=True)
    episodes = load("odds_episodes")
    timeline = transfer_dates(roster, episodes)
    failed = load("failure_paths").query("sample == 'discovery'")
    notes = history_notes(release_rows("release_evidence"))
    vix = vix_history(release_rows("state_review"))
    rows, refs = [], []
    for row in roster.itertuples(index=False):
        key = row.id
        us, even, odd, early = (comp.loc[key, s] for s in ("discovery", "even", "odd", "early"))
        assert tuple(comp.loc[key].query("grade_sample").index) == ("odd",)
        assert odd.cell == us.cell == even.cell == early.cell == moves.loc[key].cell == row.cell
        assert all(getattr(row, k) == us[k] for k in ("n_episodes", "n_events", "hits", "n_base", "multiyear"))
        assert abs(row.lift_pp - us.lift_pp) < 1e-8
        stable = eras_support(splits.loc[key].loc[ERAS])
        assert stable == (row.usable_era_bits == row.positive_era_bits == 7)
        assert row.majority == (row.neighbours >= 5 and 2 * row.agree > row.neighbours)
        sel, held = row.selection_p < .05, transfer(odd)
        assert held == odd.positive_transfer
        g = grade(sel, held, row.lift_pp, stable, row.neighbours, row.agree)
        result = "positive geographic transfer" if held else "descriptive only"
        info = dict(id=key, grade=g, discovery_rank=row.discovery_rank, cell=row.cell,
                    condition=condition(row), market=row.market, direction="up" if row.target_sign == 1 else "down",
                    horizon_sessions=row.horizon, evidence=result, fragile=g == "D")
        focus = episodes[episodes.id == key]
        common = set(focus.loc[focus["sample"] == "discovery", "decision"])
        overlap = len(common & set(focus.loc[focus["sample"] == "odd", "decision"]))
        assert len(common) == row.n_episodes
        dated = timeline[timeline.id == key]
        assert dated.same_us_date.sum() == overlap and dated.held_n.sum() == odd.n_episodes
        assert abs(dated.pooled_contribution_pp.sum() - odd.lift_pp) < 1e-9
        assert abs(dated.equal_block_contribution_pp.sum() - odd.equal_time_lift_pp) < 1e-9
        refs.append(dict(**info, **take(us, "hits n_episodes base hit_rate matched lift_pp", "us_"),
                         placebo_p=row.placebo_p, bh_q=row.bh_q, rw_p=row.rw_p, selection_p=row.selection_p,
                         selection_pass=sel, all_eras_positive=stable, neighbours=row.neighbours,
                         agree=row.agree, transfer_sample="odd", holdout_pass=held,
                         odd_shared_us_dates=overlap,
                         **take(odd, "n_events n_episodes hits n_base base_hits expected multiyear n_dates "
                            "n_time_blocks n_markets_used positive_markets base hit_rate matched lift_pp "
                            "lo90_pp hi90_pp placebo_p mc_p positive_blocks equal_time_lift_pp "
                            "equal_country_lift_pp median_country_lift_pp drop_best_block_lift_pp "
                            "raw_median matched_move_median n_false false_median", "odd_"),
                         **take(even, "hits n_episodes hit_rate matched lift_pp n_time_blocks n_dates", "even_"),
                         **take(early, "hits n_episodes hit_rate matched lift_pp n_time_blocks n_dates", "early_")))
        if g == "D" and row.lift_pp < 15:
            continue
        line = dict(**info, **take(us, "base matched hit_rate lift_pp n_events n_episodes hits n_base base_hits "
                    "multiyear n_time_blocks lo90_pp hi90_pp"),
                    **take(moves.loc[key], "move_median move_p25 move_p75 matched_move_median "
                        "n_false false_share false_move_median false_move_p25 false_move_p75 "
                        "decision_to_first_days_median decision_to_first_days_p25 decision_to_first_days_p75 "
                        "turn_to_first_days_median turn_to_first_days_p25 turn_to_first_days_p75 "
                        "turn_age_days_median turn_age_days_p25 turn_age_days_p75"),
                    **move_sizes(focus[focus["sample"] == "discovery"]), move_unit="pct",
                    selection_p=row.selection_p, holdout_pass=held, selection_pass=sel,
                    all_eras_positive=stable, neighbours=row.neighbours, agree=row.agree,
                    share_positive=row.share_positive, rankable_positive=row.rankable_positive,
                    placebo_p=row.placebo_p, bh_q=row.bh_q, rw_p=row.rw_p,
                    state_perm_p=row.state_perm_p, rotation_p=row.marginal_rotation_p,
                    **take(even, "hits n_episodes hit_rate matched lift_pp n_dates n_time_blocks", "even_"),
                    **take(odd, "hits n_episodes hit_rate matched lift_pp n_dates n_time_blocks "
                           "positive_markets n_markets_used lo90_pp hi90_pp placebo_p "
                           "equal_time_lift_pp equal_country_lift_pp drop_best_block_lift_pp", "odd_"),
                    odd_shared_us_dates=overlap,
                    odd_same_us_date_n=dated.loc[dated.same_us_date, "held_n"].sum(),
                    odd_same_turns_n=dated.loc[dated.same_turns_us.ne(""), "held_n"].sum(),
                    odd_within_spacing_n=dated.loc[dated.within_spacing, "held_n"].sum(),
                    odd_outside_spacing_n=dated.loc[~dated.within_spacing, "held_n"].sum(),
                    **take(early, "hits n_episodes hit_rate matched lift_pp", "early_"))
        for split in ERAS + REGIMES:
            line.update(take(splits.loc[key, split], "hits n_episodes hit_rate matched lift_pp", split + "_"))
        if row.state != "all":
            line.update(take(splits.loc[key, "same_state"], "base matched lift_pp multiyear", "state_"))
        line.update(take(red.loc[key], "same_transition_lift_pp same_transition_free "
                         "all_active_lift_pp continuing_n continuing_lift_pp cooldown_n cooldown_lift_pp "
                         "delay_1_pp delay_7_pp delay_30_pp exclude_both_pp"))
        for k in ("series", "transform", "rule", "side", "second", "second_transform", "second_rule", "side2",
                  "state", "from_days", "to_days", "utility"):
            line[k] = getattr(row, k)
        misses = failed.loc[failed.id == key]
        assert len(misses) == line["n_false"]
        line["failed_episodes"] = " | ".join(
            f"{r.decision} to {r.end}. {r.description}" for r in misses.itertuples())
        line["failure_file"] = "failure_paths.csv"
        assert sum(notes[key]["n_release_"+status] for status in STATUSES) == row.n_episodes
        line.update(notes[key])
        assert sum(vix[key]["n_vix_"+k] for k in ("prelaunch", "mixed", "postlaunch", "missing")) == row.n_episodes
        line.update(vix[key])
        rows.append(line)
    table = pd.DataFrame(rows).sort_values(["grade", "discovery_rank"])
    table.insert(0, "rank", np.arange(1, len(table) + 1))
    held = pd.DataFrame(refs)
    held.insert(0, "map_rank", held.id.map(table.set_index("id")["rank"]).astype("Int64"))
    return table.reset_index(drop=True), held, timeline


def save(df, name):
    df.to_csv(HERE / (name + ".csv"), index=False, float_format="%.15g", lineterminator="\n")


if __name__ == "__main__":
    check_inputs()
    save(retrospective(), "results")
    odds, held, dates = summary()
    save(held, "holdout")
    save(odds, "odds_map")
    save(dates, "transfer_dates")
    print(odds.groupby("grade").size().to_dict())
