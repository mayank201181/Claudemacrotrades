"""Rebuild the numerical parts of results.md from results.json, without prices."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
NAMES = {"development": "Development", "holdout": "Holdout", "pooled": "Pooled",
         "development_no_0809": "Dev ex 2008–09", "pooled_no_0809": "Pooled ex 2008–09"}
SIDES = ("up", "down", "neither")
DASH = "—"


def fmt(x, digits=2):
    if x is None:
        return DASH
    if abs(x) < .5 * 10**(-digits):
        return f"{0:.{digits}f}"
    return f"{x:+.{digits}f}".replace("-", "−")


def pct(x):
    return f"{x:.1%}" if x is not None else DASH


def prob(x):
    return f"{x:.3f}" if x is not None else DASH


def table(headings, rows, left=1):
    def render(values):
        return "| " + " | ".join(map(str, values)) + " |"
    assert all(len(x) == len(headings) for x in rows)
    return "\n".join([render(headings), render(["---"]*left + ["---:"]*(len(headings)-left)),
                      *[render(x) for x in rows]])


def interval(x):
    return f"{x['share']*100:.1f} [{100*x['wilson95'][0]:.1f}–{100*x['wilson95'][1]:.1f}]"


def race_row(name, x):
    return [name, f'{x["n"]:,}', *[interval(x[s]) for s in SIDES]]


def bold(row):
    return [f"**{a}**" for a in row]


def main_tables(doc):
    rows = []
    for name, s in doc["samples"].items():
        r = s["cells"][doc["primary"]]
        e, x = r["signal"], r["excess"]
        line = [NAMES[name], e["n"], pct(r["crisis_share"]), fmt(e["mean"]), fmt(e["median"]),
                pct(e["hit"]), fmt(r["all_days"]["mean"]), fmt(r["matched"]["mean"]),
                fmt(x["mean"]), fmt(x["t"]), prob(x["p"]), prob(x["q18"])]
        rows.append(bold(line) if name == "holdout" else line)
    summary = table(["Sample", "n", "08–09", "Mean", "Med", "Fade", "All", "Match",
                     "Δ", "tΔ", "pΔ", "q18"], rows)
    rows = []
    for e in doc["events"]:
        if "15_20" not in e["pairs"] or e["date"] < "2017-01-01":
            continue
        path = e["path"]
        first = "Censored"
        if path and path["first_utc"]:
            dt = datetime.fromisoformat(path["first_utc"]).astimezone(timezone(timedelta(hours=9)))
            first = f'{path["mixed"].title()} · {dt:%d %b %H:%M}'
        rows.append([e["date"], fmt(e["fx_pct"]), fmt(e["kospi_pct"]), e["decile"],
                     *[fmt(v) for v in e["returns_pct"].values()], first])
    event_table = table(["Seoul date", "FX", "KOSPI", "RV decile", "+5", "+10", "+20",
                         "First close · KST"], rows)
    rows = []
    for key in ["development", "holdout", "pooled"]:
        m = doc["samples"][key]["races"]["15_20"]["mixed"]
        label = NAMES[key]
        rows.append(bold(race_row(label + " · signal", m["signal"])))
        rows.append(race_row(label + " · all", m["all_days"]))
        rows.append(race_row(label + " · draw", m["matched_draw"]))
        rows.append([label + " · exact match", DASH,
                     *[f'{m["expected_matched"][side]*100:.1f}' for side in SIDES]])
    races = table(["Sample", "n", "Up first", "Down first", "Neither"], rows)
    return {"summary": summary, "events": event_table, "races": races}


def full(sample, name, primary):
    focus = name in ("development", "holdout")
    sig, matched, all_days, races = [], [], [], []
    for key, c in sample["cells"].items():
        a, x, m = c["signal"], c["excess"], c["matched"]
        pair = f'{c["fx_pct"]:.1f} / −{abs(c["kospi_pct"]):.1f}'
        row = [pair, c["h"], a["n"], pct(c["crisis_share"]), fmt(a["mean"]), fmt(a["median"]),
               pct(a["hit"]), fmt(a["t"]), fmt(x["mean"]), fmt(x["t"]), prob(x["p"]), prob(x["q18"])]
        if focus:
            row.append(prob(x["q36"]))
        sig.append(bold(row) if key == primary else row)
        ctl = [pair, c["h"], m["n"], fmt(m["mean"]), fmt(m["median"]), pct(m["hit"]), fmt(m["t"])]
        matched.append(bold(ctl) if key == primary else ctl)
        if key.startswith("10_15_"):
            b = c["all_days"]
            all_days.append(["All days", c["h"], b["n"], fmt(b["mean"]), fmt(b["median"]),
                             pct(b["hit"]), fmt(b["t"])])
        if c["h"] == 20:
            race = sample["races"][key.rsplit("_", 1)[0]]["mixed"]
            races.append(race_row(pair + " · signal", race["signal"]))
            races.append(race_row(pair + " · draw", race["matched_draw"]))
            races.append([pair + " · exact", DASH,
                          *[f'{race["expected_matched"][side]*100:.1f}' for side in SIDES]])
    labels = ["FX / K", "h", "n", "08–09", "Mean", "Med", "Fade", "t₀", "Δ", "tΔ", "pΔ", "q18"]
    if focus:
        labels += ["q36"]
    all_race = sample["races"]["15_20"]["mixed"]["all_days"]
    return "\n\n".join([
        f'<details>\n<summary><b>{NAMES[name]}</b> · 18 cells, controls and six races</summary>',
        "**Signal returns and excess over matched controls**",
        table(labels, sig),
        "**All-day and matched random-day returns**",
        table(["FX / K", "h", "Dates", "Mean", "Median", "Fade", "t₀"], all_days + matched),
        "**20-session races, % [95% Wilson]**",
        table(["FX / K", "n", "Up first", "Down first", "Neither"],
              [race_row("All days", all_race)] + races),
        "</details>"])


def render(text, doc):
    parts = main_tables(doc)
    parts["grid"] = "\n\n".join(full(s, k, doc["primary"]) for k, s in doc["samples"].items())
    for name, content in parts.items():
        begin, end = f"<!-- {name} -->", f"<!-- /{name} -->"
        before, rest = text.split(begin)
        _, after = rest.split(end)
        text = before + begin + "\n\n" + content + "\n\n" + end + after
    return text


if __name__ == "__main__":
    report = BASE / "results.md"
    report.write_text(render(report.read_text(), json.loads((BASE / "results.json").read_text())))
