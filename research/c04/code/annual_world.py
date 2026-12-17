"""Annual US and international comparisons, without a forecast or backtest.

JST R6 adaptations are CC BY-NC-SA 4.0. Keep the underlying annual panel
and Shiller prices private. See phase2/jst_sources.md for citations and terms.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

if __package__:
    from . import chartbook, figures
else:
    import chartbook
    import figures


BACK, AHEAD, COUNT = 5, 3, 4
SOURCE = "https://www.macrohistory.net/database/"
LICENCE = "CC BY-NC-SA 4.0"
TERMS = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
BOOK = "jst_world.html"
METRICS = {
    "equity": ("Equity total return", "%", "equity_tr_index", "Shiller"),
    "yield": ("Long government yield", "bp", "long_rate_bp", "Federal Reserve H.15"),
    "slope": ("Long minus short yield", "bp", "slope_bp", "Federal Reserve H.15"),
}
POOLS = {"global": "Global", "us": "US only"}


def _shiller(core, history, stamp, year, usa):
    """Reconstruct cash-dividend returns and identify the US convention change."""
    diag = json.loads((history / "valuation_diagnostics.json").read_text())
    receipt = pd.read_csv(history / "sources_valuation.csv").set_index("key").loc["valuation_workbook"]
    if receipt.url != diag["workbook"] or pd.Timestamp(diag["published_utc"]) > stamp:
        raise ValueError("Use the pinned Shiller workbook available by the cutoff")
    key = pd.Timestamp(diag["as_of_utc"]).strftime("%Y%m%dT%H%M%SZ")
    name = Path("raw") / "valuation" / key / receipt.path
    path = next((d / name for d in [history.parent, core.parent] if (d / name).is_file()), None)
    if path is None:
        raise FileNotFoundError("Run valuation.py first to capture the public Shiller workbook")
    payload = path.read_bytes()
    if sha256(payload).hexdigest() != receipt.sha256:
        raise ValueError("Shiller workbook digest mismatch")
    raw = pd.read_excel(BytesIO(payload), sheet_name="Data", header=None)
    if list(raw.iloc[7, :3].astype(str).str.strip()) != ["Date", "P", "D"]:
        raise ValueError("Missing nominal prices or trailing dividends")
    tab = raw.iloc[8:, :3].apply(pd.to_numeric, errors="coerce").dropna(subset=[0])
    tab.columns = ["ref", "P", "D"]
    tab.index = pd.to_datetime((tab.pop("ref") * 100).round().astype(int).astype(str), format="%Y%m")
    # The last workbook row is a single provisional close even when that
    # edition remains the latest source in the following calendar year.
    excluded = pd.Period(diag["excluded"], freq="M").start_time
    if tab.index[-1] != excluded:
        raise ValueError("Shiller provisional row differs from valuation receipt")
    tab = tab[(tab.index.year <= year) & (tab.index < excluded)]
    if not tab.index.equals(pd.date_range(tab.index[0], tab.index[-1], freq="MS")):
        raise ValueError("Nonconsecutive Shiller observations")
    december = tab[tab.index.month == 12].copy()
    december.index = december.index.year
    averages = tab.groupby(tab.index.year).mean()

    def nominal(d):
        return 100 * ((d.P + d.D) / d.P.shift() - 1)

    dec = nominal(december)
    mean = nominal(averages)
    overlap = pd.concat({"jst": usa.equity_return_pct, "dec": dec, "avg": mean}, axis=1).dropna()
    # Require two consecutive regimes and verify both formulas before use.
    error = overlap[["dec", "avg"]].sub(overlap.jst, axis=0).abs()
    alt = error.dec > 1e-5
    if not alt.any() or not alt.is_monotonic_increasing:
        raise ValueError("Review annual equity measurement basis")
    switch = int(alt[alt].index.min())
    early, late = error.dec.loc[~alt], error.avg.loc[alt]
    if len(early) < 100 or late.max() > 1e-5:
        raise ValueError("JST and Shiller annual equity conventions need review")
    info = dict(workbook=diag["workbook"], publication=diag["published_utc"], switch=switch,
                first=early.index.min(), last=late.index.max(), n_early=len(early), n_late=len(late),
                err_early=early.max(), err_late=late.max())
    return dec / 100, info


def _rates(core, stamp, year, usa):
    """Calendar-year means of 12 monthly averages, in basis points."""
    def annual(key):
        d = pd.read_csv(core / "macro" / (key + ".csv"), parse_dates=["reference"])
        d = d.loc[(pd.to_datetime(d.available_utc, utc=True) <= stamp)
                  & (d.reference.dt.year <= year)].set_index("reference").value
        if not d.index.to_period("M").is_unique:
            raise ValueError("Repeated H.15 month " + key)
        g = d.groupby(d.index.year)
        return 100 * g.mean().where(g.count() == 12)

    long, short = annual("nominal10"), annual("funds")
    out = pd.DataFrame({"yield": long, "slope": long-short})
    error = pd.concat({"long": (usa.long_rate_bp-long).abs(),
                       "short": (usa.short_rate_bp-short).abs()}, axis=1).dropna().tail(30)
    if len(error) < 30 or error.long.max() > 1 or error.short.max() > 1:
        raise ValueError("Recent US JST and H.15 conventions no longer align")
    return out, dict(rate_from=error.index[0], rate_to=error.index[-1],
                     err_long=error.long.max(), err_short=error.short.max())


def _reference(equity, rates, latest):
    """End on the last joint complete year. Do not fill any internal holes."""
    available = equity.dropna().index.intersection(rates.dropna().index)
    available = available[available <= latest]
    if not len(available):
        raise ValueError("No shared observed annual US comparison")
    year = int(available.max())
    years = range(year-BACK, year+1)
    current = {k: rates[k].reindex(years).to_numpy() for k in ("yield", "slope")}
    sample = equity.reindex(years[1:]).to_numpy()
    if not np.isfinite(sample).all() or np.min(sample) <= -1:
        raise ValueError("Incomplete Shiller dividend and price comparison")
    if not all(np.isfinite(x).all() for x in current.values()):
        raise ValueError("Incomplete H.15 annual comparators")
    current["equity"] = np.r_[1.0, np.cumprod(1 + sample)]
    return year, current


@dataclass(frozen=True)
class Match:
    iso: str
    country: str
    year: int
    distance: float
    values: np.ndarray

    @property
    def start(self):
        return self.year - BACK

    @property
    def through(self):
        return self.year + AHEAD


def _changes(x, equity):
    return 100 * (x[1:] / x[:-1] - 1) if equity else np.diff(x)


def _relative(x, equity):
    return 100 * (x / x[BACK] - 1) if equity else x - x[BACK]


def _candidates(panel, metric, today, year, switch):
    equity = metric == "equity"
    moves = _changes(today, equity)
    field = METRICS[metric][2]
    candidates = []
    for iso, table in panel.groupby("iso", sort=True):
        yrs = table.year.to_numpy(dtype=int)
        levels = table[field].to_numpy(dtype=float)
        runs = table.equity_run.to_numpy(dtype=float)
        if not np.all(np.diff(yrs) == 1):
            raise ValueError("Missing country-year keys for " + iso)
        for i in range(BACK, len(yrs)-AHEAD):
            j = i + AHEAD
            if yrs[j] >= year - BACK:
                continue
            if equity and iso == "USA" and yrs[j] >= switch:
                continue
            values = levels[i-BACK:j+1]
            if not np.isfinite(values).all():
                continue
            if equity and (not (runs[i-BACK:j+1] == runs[i]).all() or (values <= 0).any()):
                continue
            pre = _changes(values[:BACK+1], equity)
            error = float(np.sqrt(np.mean((pre - moves) ** 2)))
            candidates.append(Match(iso, table.country.iat[0], int(yrs[i]), error, values))
    return sorted(candidates, key=lambda x: (x.distance, x.year, x.iso))


def _select(candidates, pool):
    eligible = [m for m in candidates if pool == "global" or m.iso == "USA"]
    selected = []
    for m in eligible:
        if any(m.start <= h.through and h.start <= m.through for h in selected):
            continue
        selected.append(m)
        if len(selected) == COUNT:
            break
    if len(selected) != COUNT:
        raise ValueError("Too few distinct episodes " + pool)
    return selected, len(eligible), len({m.iso for m in eligible})


def _line(label, year, values, metric, note):
    path = _relative(values, metric == "equity")
    years = np.arange(year-BACK, year-BACK+len(values))
    item = chartbook.curve(label, years, path, BACK, step=12, note=note)
    # Only reference years are meaningful here. Suppress the date scaffold.
    for k, y in [("start", years[0]), ("end", years[BACK]), ("through", years[-1])]:
        item[k] = str(y)
    if len(values) > BACK+1:
        item["moves"] = item["y"][BACK+1:]
    return item


def _page(metric, pool, current, year, matches, n, countries):
    title, unit, _, provider = METRICS[metric]
    key = f"jst_world_{metric}_{pool}"
    eq = metric == "equity"
    score_unit = "pp" if eq else unit
    comparator = ("US equity total return" if eq else "US 10Y" if metric == "yield"
                  else "US 10Y less effective Fed funds")
    source = f"{comparator}, {year-BACK}–{year}. Data from {provider}."
    now = _line("US reference", year, current, metric, source)
    lines, records = [], []
    for rank, m in enumerate(matches, start=1):
        note = (f"{m.country}, {m.start}–{m.year}. The root mean squared difference across the five annual "
                f"moves is {m.distance:.2f} {score_unit}. History continues to {m.through}.")
        line = _line(f"#{rank} {m.country}", m.year, m.values, metric, note)
        lines.append(line)
        move = _relative(m.values, eq)[BACK+1:]
        records.append(dict(chart=key, chart_key=key, figure=BOOK+"#"+key, png=key+".png",
                            metric=metric, pool=pool, eligible_windows=n, countries=countries, rank=rank,
                            comparator=comparator, current_start=year-BACK, current_match=year,
                            current_1y_move=_changes(current, eq)[-1],
                            current_5y_move=_changes(current[[0, -1]], eq)[0],
                            country=m.country, iso=m.iso, start=m.start, match=m.year, through=m.through,
                            annual_rmse=m.distance, distance_unit=score_unit, move_unit=unit,
                            plus_12m=move[0], plus_24m=move[1], plus_36m=move[2],
                            source="JST R6 adaptation", licence=LICENCE))
    subtitle = f"{comparator}, {year-BACK}–{year}. Four matches from {n:,} eligible windows."
    descr = (f"{countries} eligible " + ("countries." if countries > 1 else "country.") +
             " Tap a history to see its annual distance. The table gives cumulative moves from the match.")
    page = chartbook.page(key, title + " · " + POOLS[pool], subtitle,
                          "% relative to match" if eq else "Basis points from match",
                          now, lines, category="Annual paths · " + POOLS[pool],
                          clock="Months from match · annual observations",
                          description=descr, foot=f"Current US comparator from {provider}. "
                          "Local nominal figures. Annual definitions vary by country. "
                          "Adapted from JST R6 under CC BY-NC-SA 4.0.")
    page["moveUnit"] = unit
    return page, records


def _book(output, pages):
    """Use the shared offline viewer with annual labels and annual continuations."""
    path = output / BOOK
    chartbook.save_book(path, "JST · Annual US comparisons", pages=pages)
    html = path.read_text()
    # These substitutions are local to this generated annual-only book.
    # No artificial dates or weekly horizon names belong on the annual charts.
    if "const date=d=>" in html:
        html, count = re.subn(r"const date=d=>[^;\n]+;", "const date=d=>String(d);", html)
        if count != 1:
            raise ValueError("Review annual formatter against the shared viewer")
    if "...[5,10,20,60].map" in html:
        html = html.replace("...[5,10,20,60].map", "...[12,24,36].map")
    elif "preview.horizons" not in html:
        raise ValueError("Review the annual horizon rows in overlays.html")
    html = re.sub(r"const keyticks=\[[^\]]+\],occupied=\[\];",
                  "const keyticks=[l0,0,l1,...list[0].x,...list[1].x].filter(t=>t>=l0),occupied=[];",
                  html)
    html = html.replace("p.key+' · '+p.title+' · '+p.subtitle", "p.title")
    info = ('<p>JST Macrohistory Database R6. Adapted annual paths by C04. '
            f'<a href="jst_sources.md">Sources and citations</a> · '
            f'<a href="{TERMS}">{LICENCE}</a> · Noncommercial research only. '
            'Jordà, Schularick and Taylor (2017). Jordà et al. (2019, 2021).</p>')
    html = html.replace("</main>", info + "\n</main>")
    path.write_text(html, encoding="utf-8")


def _png(page, path):
    """Show annual markers and reference years with the chartbook colours."""
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    from matplotlib.lines import Line2D

    figures.init()
    text, line = figures.txt, figures.line
    ink, calm, green = figures.INK, figures.CALM, figures.GREEN
    fig = plt.figure(figsize=(6.6, 9.5))
    lines = page["lines"]
    figures.section(fig, page["category"].upper(), "Annual observations", .963)
    text(fig, .055, .906, page["title"], 19.5, ink, "bold")
    text(fig, .055, .857, f"US comparator   {lines[0]['start']}–{lines[0]['end']}", 12.3, ink, "bold")
    text(fig, .943, .857, page["unit"], 10.7, calm, align="right")
    line(fig, .828)
    ax = fig.add_axes([.128, .487, .788, .304])
    lo, hi = -12*BACK, 12*AHEAD
    ax.set_xlim(lo, hi)
    ax.axvspan(0, hi, color="#eaf3f7", zorder=0)
    ax.grid(axis="y", color=figures.MUTE, linewidth=.7)
    ax.axhline(0, color="#8b9eaa", lw=.75)
    ax.axvline(0, color="#617c8a", ls="--", lw=1.0)
    for i, item in reversed(list(enumerate(lines))):
        x, y = item["x"], item["y"]
        col = chartbook.COLORS[i]
        if i == 0:
            ax.plot(x, y, color="white", lw=4.5, zorder=8)
        ax.plot(x, y, color=col, lw=1.65 if i else 2.85,
                marker="o", markersize=3.6 if i else 4.4, zorder=9 if i == 0 else 3,
                alpha=.94 if i else 1, clip_on=False)
    ticks = list(range(lo, hi+1, 12))
    ax.set_xticks(ticks, ["0" if t == 0 else f"{t:+d}".replace("-", "−") for t in ticks])
    ax.set_xlabel("Months from match", fontsize=11, labelpad=7, color=calm)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=6))
    ax.tick_params(labelsize=10.3, pad=5)
    text(fig, .057, .397, "Country", 10.8, calm, "bold")
    text(fig, .535, .397, "Start – match", 10.8, calm, "bold", "center")
    text(fig, .94, .397, "Continues to", 10.8, calm, "bold", "right")
    line(fig, .375)
    for i, item in enumerate(lines):
        y = .347 - i * .046
        col, weight = chartbook.COLORS[i], ("normal" if i else "bold")
        fig.add_artist(Line2D([.056,.092], [y,y], color=col, linewidth=3.0,
                              transform=fig.transFigure))
        text(fig, .108, y, item["label"], 10.2, ink, weight)
        text(fig, .535, y, f"{item['start']} – {item['end']}", 11.4, ink, weight, "center")
        text(fig, .94, y, item["through"] if i else "—", 11.4, calm, align="right")
    line(fig, .132)
    text(fig, .055, .103, "Shading shows three years of observed history after each match.",
         10, ink, "bold")
    provider = "Shiller" if "equity" in page["key"] else "Federal Reserve H.15"
    text(fig, .055, .073, f"US comparator from {provider}. Definitions vary across countries.", 9.6, calm)
    text(fig, .055, .043, f"Adapted JST R6 · Jordà et al. · {LICENCE} · Noncommercial", 9.5, green)
    fig.savefig(path, dpi=150, metadata={"Software": "C04 · Annual paths"})
    plt.close(fig)


def _guide(output, frame, current, year, info):
    period = (f"It uses the last five complete US calendar-year moves. "
              f"The first move ends in {year-BACK+1}. No partial {year+1} figure enters.")
    if year < info["latest"]:
        period = (f"The five moves end in the last year with all three US inputs. "
                  f"Published December prices and dividends support returns through {info['equity_end']}. "
                  f"Twelve available monthly H.15 readings support both rates through {info['rates_end']}. "
                  "The provisional final workbook row is excluded.")
    sections = [
        "# Annual US comparisons against the JST archive",
        "",
        f"**[Open the offline chartbook]({BOOK})** or use the phone charts below. "
        "Download the HTML to use its selector. Tap a dated line to isolate a history and "
        "choose **Zoom forward** for its continuation. The [match table](jst_world.csv) "
        "links every historical row to its chart key and PNG.",
        "",
        f"The dark line covers {year-BACK}–{year}. {period} "
        "Year labels identify reference years. Each point is 12 months from the preceding point. "
        "The shaded path continues for three observed years after each historical match.",
        "",
        "|US series|Last calendar year|Five years|Global book|US-only book|",
        "|---|---:|---:|---|---|",
    ]
    for metric, (name, unit, _, _) in METRICS.items():
        values = current[metric]
        recent = _changes(values, metric == "equity")[-1]
        full = (100 * (values[-1] / values[0] - 1) if metric == "equity" else values[-1] - values[0])
        links = []
        for pool in POOLS:
            row = frame.loc[(frame.metric == metric) & (frame.pool == pool)].iloc[0]
            links.append(f"[Open]({row.figure}) · [PNG]({row.png})")
        suffix = "%" if unit == "%" else " bp"
        sections.append(f"|{name}|{recent:+.2f}{suffix}|{full:+.2f}{suffix}|{links[0]}|{links[1]}|")
    sections.extend([
        "",
        "## How the matches were chosen",
        "",
        "- Each comparison ranks five annual changes by their root mean squared difference from the US sequence. "
        "The equity distance uses percentage points of annual nominal total return. The government yield and "
        "curve distances use basis points of annual change. Starting rate levels, currencies and inflation are unconstrained.",
        "- Global includes the US. The US-only search ranks its own pool separately. The same US history may reappear. "
        "Within each page, take the four closest paths whose entire displayed spans share no calendar year, "
        "even across countries. Exact ties sort by earlier match year, then country code.",
        "- All displayed years must be available and must precede the current US baseline year. "
        "Equity paths cannot cross an index restart. The search requires a complete three-year follow-up, "
        "so breaks and recent episodes reduce coverage. The distance uses only the five moves through the match.",
        "- The equity chart divides each nominal total-return index by its match value and subtracts one, "
        "shown in percent. Rate charts subtract the match level. At +12, +24 and +36 months the numbers are "
        "cumulative historical changes from the match. There are no monthly data between adjacent annual dots.",
        "- Horizons overlap across separate pages. Annual histories span different monetary systems, "
        "inflation rates, market structures and instruments. These comparisons measure resemblance only. "
        "They provide no tested forecast or probability.",
        "",
        "## US source checks",
        "",
        f"- **Equities.** [Robert Shiller’s archived workbook]({info['workbook']}) was published "
        f"{info['publication']}. Divide December’s average nominal price plus its trailing annual dividend by "
        "the previous December’s average price, then subtract one. Compound these annual gross factors. "
        "This convention credits dividends annually and uses December averages instead of exchange closes.",
        f"- **A break in the US archive.** That convention matches {info['n_early']} annual JST observations "
        f"from {info['first']} to {info['switch']-1}. "
        f"For {info['switch']}–{info['last']}, the {info['n_late']} JST returns instead match the same formula "
        f"using annual mean prices and dividends. Both reconciliations agree within 0.00001 percentage points. "
        "This is an empirical reconciliation. All US equity comparisons exclude the second convention, including in continuations. "
        "Other countries retain JST’s local nominal returns and national measurement conventions.",
        "- **Yields and curve.** The [Federal Reserve H.15](https://www.federalreserve.gov/releases/h15/) "
        "comparator averages 12 monthly nominal Treasury 10-year yields, and subtracts the average effective "
        f"federal funds rate for the slope. Over {info['rate_from']}–{info['rate_to']}, the maximum absolute "
        f"differences against US JST were {info['err_long']:.3g} bp for the long yield and "
        f"{info['err_short']:.3g} bp for the short rate. The JST long and short instruments vary in maturity and issuer.",
        "",
        "## Reading the rows",
        "",
        "Each row links to its chart. Distance is in percentage points for equities and basis points for rates. "
        "The final three columns use the move unit stated on each row.",
        "",
        "|Chart|Rank|Country|Start – match|Through|Distance|Unit|+12m|+24m|+36m|",
        "|---|---:|---|---|---:|---:|---|---:|---:|---:|",
    ])
    for r in frame.itertuples():
        label = f"{r.metric.title()} · {POOLS[r.pool]}"
        sections.append(f"|[{label}]({r.png})|{r.rank}|{r.country}|{r.start}–{r.match}|{r.through}|"
                        f"{r.annual_rmse:.2f}|{r.move_unit}|{r.plus_12m:+.2f}|{r.plus_24m:+.2f}|{r.plus_36m:+.2f}|")
    sections.extend([
        "",
        "## Attribution and terms",
        "",
        f"[JST Macrohistory Database R6]({SOURCE}), adapted by C04 under [{LICENCE}]({TERMS}). "
        "**Noncommercial research only.** Source levels remain private. Changes include the filters in "
        "[JST sources and citations](jst_sources.md), separate US measurement checks, rebasing and ranking. "
        "The charts and derived JST comparisons retain the same noncommercial share-alike terms. "
        "Credit Jordà, Schularick and Taylor (2017), Jordà, Knoll, Kuvshinov, Schularick and Taylor (2019), "
        "and Jordà, Richter, Schularick and Taylor (2021).",
        "",
    ])
    (output / "jst_world.md").write_text("\n".join(sections), encoding="utf-8")


def build(core: Path, history: Path, output: Path, cutoff: pd.Timestamp):
    """Write a six-page annual chartbook and its historical row table."""
    core, history, output = map(Path, (core, history, output))
    stamp = pd.Timestamp(cutoff)
    stamp = stamp.tz_localize("UTC") if stamp.tz is None else stamp.tz_convert("UTC")
    year = stamp.tz_convert("America/New_York").year - 1
    panel = pd.read_csv(history / "jst_panel.csv", float_precision="round_trip")
    if panel.duplicated(["iso", "year"]).any():
        raise ValueError("Duplicate JST key")
    panel = panel.sort_values(["iso", "year"])
    usa = panel.loc[panel.iso == "USA"].set_index("year")
    rates, rate_info = _rates(core, stamp, year, usa)
    equity, info = _shiller(core, history, stamp, year, usa)
    info.update(rate_info, latest=year, rates_end=rates.dropna().index.max(),
                equity_end=equity.last_valid_index())
    year, current = _reference(equity, rates, year)
    pages, rows = [], []
    output.mkdir(exist_ok=True, parents=True)
    for metric in METRICS:
        matches = _candidates(panel, metric, current[metric], year, info["switch"])
        for pool in POOLS:
            page, records = _page(metric, pool, current[metric], year, *_select(matches, pool))
            page["horizons"] = [12, 24, 36]
            pages.append(page)
            rows.extend(records)
            _png(page, output / records[0]["png"])
    _book(output, pages)
    index = pd.DataFrame(rows)
    index.to_csv(output / "jst_world.csv", index=False, float_format="%.10g")
    _guide(output, index, current, year, info)
    return index


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["core", "history", "output"]:
        parser.add_argument(name, type=Path)
    parser.add_argument("cutoff", type=pd.Timestamp)
    result = build(**vars(parser.parse_args()))
    print(result.groupby("chart").agg({"rank": "count", "eligible_windows": "first"}))
