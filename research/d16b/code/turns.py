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
        for span in ([1, 2, 3, 4] if name == "JP10" else [2]):
            for h in decisions:
                stop = h + pd.DateOffset(months=span)
                # Exact inverse of [sale - span months, sale). Month-end clipping
                # can allow an extra day or two after h + DateOffset.
                while stop + pd.Timedelta(days=1) - pd.DateOffset(months=span) <= h:
                    stop += pd.Timedelta(days=1)
                if stop.year == h.year or stop < sales.min() or h > sales.max():
                    continue
                boundary = pd.Timestamp(h.year, 12, 31)
                last = curve.loc[:boundary].last_valid_index()
                for leg, start, end in [("Dec", h, boundary), ("Jan+", boundary, stop)]:
                    sel = sales[(sales > start) & (sales <= end)]
                    moves = (100 * curve.diff()).reindex(sel)
                    rows.append([name, h, span, leg, start, end, last, len(sel), moves.count(),
                                 (moves > 0).sum(), moves.median() if moves.notna().any() else None,
                                 " ".join(sel.strftime("%Y-%m-%d"))])
    cols = ["sample", "hike", "months", "leg", "after", "through", "dec_boundary_close",
            "sales", "observed", "higher", "median_sale_bp", "dates"]
    jgb.save(pd.DataFrame(rows, columns=cols), "year_turn")


if __name__ == "__main__":
    main()
