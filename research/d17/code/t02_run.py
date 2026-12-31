"""D17 topic 2. Run with the shared inputs, then t02_report.py and t02_verify.py."""
import numpy as np
import pandas as pd

from common import D, states
from t02_signals import COST, CLOCK, HOLDS, prices, signals
from t02_stats import Match, adjust, paths

OUT = D / "cases"
EARLY = ("NKY", "KOSPI", "HSI", "DAX")


def save(frame, key):
    frame.to_csv(OUT / f"t02_{key}.csv", index=False, float_format="%.9g",
                 date_format="%Y-%m-%d")


def directions(rule):
    if rule.startswith("e"):
        return [("short", -1, "signed")]
    simple = [("long", 1, "signed"), ("short", -1, "signed")]
    if rule.startswith("d"):
        return simple + [("long", 1, "abs"), ("short", -1, "abs"), ("both", 0, "abs")]
    return simple


def calendar_parts(name, symbol, path, clock, horizons):
    result = []
    for h in horizons:
        select = path[f"dec{h}"].notna()
        both = path.loc[select, ["entry", "turn", f"exit{h}", f"dec{h}", f"jan{h}", f"ret{h}"]].copy()
        if both.empty:
            continue
        both.columns = ["entry", "turn", "exit", "entry_turn_bp", "turn_exit_bp", "full_bp"]
        both = both.rename_axis("signal").reset_index()
        both.insert(0, "clock", clock)
        both.insert(0, "symbol", symbol)
        both.insert(0, "market", name)
        both.insert(4, "h", h)
        result.append(both)
    return result


def event_rows(name, symbol, s, state, path):
    idx = s.side.abs().eq(1)
    row = state.loc[idx].copy()
    row.insert(0, "side", np.where(s.side[idx] > 0, "long", "short"))
    row.insert(0, "rule", s.rule)
    row.insert(0, "symbol", symbol)
    row.insert(0, "market", name)
    row["clock"] = s.clock
    row["entry"] = path.loc[idx, "entry"]
    row["cost_bp"] = COST[name]
    for h in s.horizons:
        row[f"exit{h}"] = path.loc[idx, f"exit{h}"]
        row[f"net_bp{h}"] = s.side[idx] * path.loc[idx, f"ret{h}"] - COST[name]
        if s.rule.startswith("d"):
            row[f"abs_less_cost_bp{h}"] = path.loc[idx, f"ret{h}"].abs() - COST[name]
    return row.rename_axis("signal").reset_index()


def net(ret, sign, question, cost):
    return (np.abs(ret) if question == "abs" else sign * ret) - cost


def panels(name, hour, old):
    from t02_timing import checks
    for is_gap in (False, True):
        symbol, x = prices(name, is_gap)
        state = states(x.close, early=(name in EARLY))
        if is_gap:
            # The opening print has no access to the same day's close.
            state = state.shift(1, fill_value="unknown").assign(era=state.era)
        recent = hour.loc[hour.market == name, "hour_side"]
        extended = old.loc[old.market == name, "hour_side"]
        full = (pd.concat([extended, recent.loc["2026-12":]])
                if len(extended) else recent)
        template = list(signals(name, x, full, gap=is_gap))
        if not is_gap and len(extended):
            # Retain and count the initial short Yahoo window as a sensitivity.
            from t02_signals import Signal
            template.append(Signal("b60recent", recent.reindex(x.index), "close", (1,) + HOLDS))
        if not is_gap and name in ('SPX','NKY'):
            # Preserve the common 59-session index test and add two different
            # archive clocks separately. No duplicate in the pooled result.
            from t02_signals import Signal
            if not (OUT/'t02_earlier_hour.csv').exists():
                from t02_earlier_hour import save as save_check
                save_check()
            extra = pd.read_csv(OUT/'t02_earlier_hour.csv', parse_dates=['signal']).set_index('signal')
            side = extra.loc[extra.market==name,'hour_side'].reindex(x.index)
            template.append(Signal('b60_archive', side, 'close', (1,) + HOLDS))
        yield symbol, x, state, template
        if name == "NKY" and is_gap:
            yield from checks(x, state, template)


def main():
    from t02_hour import save_marks
    if not (OUT / "t02_last_hour.csv").exists():
        save_marks()
    hour = pd.read_csv(OUT / "t02_last_hour.csv", parse_dates=["signal"]).set_index("signal")
    if not (OUT / "t02_fx_hour.csv").exists():
        from t02_minute import save_fx
        save_fx()
    old = pd.read_csv(OUT / "t02_fx_hour.csv", parse_dates=["signal"]).set_index("signal")
    summary, influence, splits, turns, legs, latest, dates, valid = ([] for _ in range(8))
    for name in CLOCK:
        events = []
        for symbol, x, state, template in panels(name, hour, old):
            matcher = Match(state)
            cost = COST[name]
            holds = sorted(set(h for s in template for h in s.horizons))
            clock = template[0].clock
            path = paths(x, clock, holds)
            eligible = pd.concat([s.side.notna() for s in template], axis=1).any(axis=1)
            turns.extend(calendar_parts(name, symbol, path.loc[eligible], clock, holds))
            width = (x.high > x.low) & x.close.between(x.low, x.high)
            dates.append(dict(market=name, symbol=symbol, clock=clock,
                              first=x.close.first_valid_index(), last=x.close.last_valid_index(),
                              sessions=len(x), missing_close=int(x.close.isna().sum()),
                              range_dates=int(width.sum()), first_range=x.close.where(width).first_valid_index(),
                              last_range=x.close.where(width).last_valid_index(),
                              invalid_range=int((x.close.notna() & ~width).sum()),
                              valid_trend=int(matcher.ok.sum()), cost_bp=cost))
            for s in template:
                assert s.clock == clock
                events.append(event_rows(name, symbol, s, state, path))
                valid.append(dict(market=name, symbol=symbol, clock=s.clock, rule=s.rule,
                                  first_eligible=s.side.first_valid_index(), last_eligible=s.side.last_valid_index(),
                                  eligible=int(s.side.notna().sum()), ordinary=int(s.side.eq(0).sum()),
                                  longs=int(s.side.eq(1).sum()), shorts=int(s.side.eq(-1).sum()),
                                  unavailable_or_ineligible=int(s.side.isna().sum())))
                side = s.side.to_numpy()
                control = side == 0
                status = "unknown" if np.isnan(side[-1]) else {1: "long", -1: "short", 0: "ordinary"}[side[-1]]
                if s.rule.startswith("e") and np.isnan(side[-1]):
                    high = x.high.where((x.high > x.low) & x.close.between(x.low, x.high))
                    if high.tail(20).notna().all():
                        status = "no_new_high"
                latest.append(dict(market=name, symbol=symbol, rule=s.rule, clock=clock,
                                   as_of=x.index[-1], status=status, **state.iloc[-1].to_dict()))
                for label, sign, question in directions(s.rule):
                    test = side == sign if sign else np.abs(side) == 1
                    for h in s.horizons:
                        labelset = dict(market=name, symbol=symbol, rule=s.rule, side=label,
                                        question=question, clock=clock, h=h, cost_bp=cost)
                        y = net(path[f"ret{h}"].to_numpy(), sign, question, cost)
                        row, subs, score = matcher.evaluate(y, test, control, h)
                        summary.append({**labelset, **row})
                        influence.append(score)
                        splits.extend({**labelset, **item} for item in subs)
                        # Re-match cross-year windows to cross-year controls. Mark each
                        # half at own starting level, allocating half the round-trip
                        # cost to each leg. Leg moves are not an additive attribution.
                        for leg in ("dec", "jan"):
                            part = net(path[f"{leg}{h}"].to_numpy(), sign, question, cost/2)
                            ok = np.isfinite(part) & matcher.ok
                            if not (test & ok).any():
                                continue
                            stat, _ = matcher.estimate(part, test & ok, control & ok)
                            legs.append({**labelset, "leg": leg, **stat})
        ledger = pd.concat(events, ignore_index=True).sort_values(["signal", "rule"])
        save(ledger, "events_" + name)
        print(name, len(ledger), "signals", len(summary), "tests so far", flush=True)
    summary, pool = adjust(pd.DataFrame(summary), influence)
    save(summary, "tests")
    save(pool, "pools")
    save(pd.DataFrame(splits), "splits")
    save(pd.DataFrame(legs), "yearlegs")
    save(pd.concat(turns, ignore_index=True), "turns")
    save(pd.DataFrame(latest), "latest")
    save(pd.DataFrame(dates), "coverage")
    save(pd.DataFrame(valid), "rule_coverage")
    print("market tests", len(summary), "equal-weight tests", len(pool),
          "minimum adjusted p", min(summary.p_adj.min(), pool.p_adj.min()), flush=True)


if __name__ == "__main__":
    main()
