"""Separate calendar legs for all policy windows crossing year-end, including empty legs."""
import pandas as pd
import jgb


def main():
    y, dates, early, hikes = jgb.data()
    panels = [(f"JP{t}", dates[t][dates[t].year >= 2005], y[f"{t}Y"], hikes) for t in (5, 10, 20, 30)]
    panels += [("JP10 history", dates[10][(dates[10].year >= 1990) & (dates[10].year < 2005)], y["10Y"], early)]
    panels.extend(jgb.abroad())
    rows = []
    for name, sales, curve, decisions in panels:
        sales = pd.DatetimeIndex(sales)
        # The independent auction archive can begin later than the curve.
        coverage_start = pd.Timestamp(sales.min().year, 1, 1)
        coverage_end = min(curve.last_valid_index(), pd.Timestamp(sales.max().year, 12, 31))
        if name in ("DE10", "GB10"):
            coverage_end = min(coverage_end, pd.Timestamp("2026-11-30"))
        for span in ([1, 2, 3, 4] if name == "JP10" else [2]):
            for h in decisions:
                stop = h + pd.DateOffset(months=span)
                # Exact inverse of [sale - span months, sale). Month-end clipping
                # can allow an extra day or two after h + DateOffset.
                while stop + pd.Timedelta(days=1) - pd.DateOffset(months=span) <= h:
                    stop += pd.Timedelta(days=1)
                if stop.year == h.year or stop < sales.min() or h > coverage_end:
                    continue
                boundary = pd.Timestamp(h.year, 12, 31)
                last = curve.loc[:boundary].last_valid_index() if boundary <= coverage_end else pd.NaT
                for leg, start, end in [("Dec", h, boundary), ("Jan+", boundary, stop)]:
                    sel = sales[(sales > start) & (sales <= end)]
                    moves = (100 * curve.diff()).round(6).reindex(sel)
                    status = ("pre-sample" if end < coverage_start else
                              "not observed yet" if start >= coverage_end else
                              "partial" if start < coverage_start - pd.Timedelta(days=1) or end > coverage_end
                              else "complete")
                    rows.append([name, h, span, leg, start, end, last, status, len(sel), moves.count(),
                                 (moves > 0).sum(), moves.median() if moves.notna().any() else None,
                                 " ".join(sel.strftime("%Y-%m-%d"))])
    cols = ["sample", "hike", "months", "leg", "after", "through", "dec_boundary_close",
            "coverage", "sales_in_file", "observed", "higher", "median_sale_bp", "dates"]
    jgb.save(pd.DataFrame(rows, columns=cols), "year_turn")


if __name__ == "__main__":
    main()
