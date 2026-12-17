"""One metric definition for events, complements and all-session controls."""
import numpy as np

from research.c13.outcomes import iso, read

FIELDS = ("n", "up", "down", "mean", "median", "mfe", "mae")
HALVES = ("first_", "second_")
COLUMNS = (*FIELDS, "dates", "start", "second_start", "end", "q25", "q75",
           *(p + k for p in HALVES for k in FIELDS))


def section(x):
    if len(x) == 0:
        return (0, 0, 0, None, None, None, None)
    r = x[:, 0]
    return (len(x), int((r > 0).sum()), int((r < 0).sum()), r.mean(), *np.median(x, axis=0))


def summarize(d, x):
    """Sorted entry dates, ties at the middle observation always go to half two."""
    if not len(d):
        return dict(zip(COLUMNS, (*section(x), 0, None, None, None, None, None,
                                  *section(x), *section(x)), strict=True))
    i = d.searchsorted(d[len(d)//2])
    result = (*section(x), 1 + np.count_nonzero(d[1:] != d[:-1]), iso(d[0]), iso(d[i]), iso(d[-1]),
              *np.percentile(x[:, 0], (25, 75)), *section(x[:i]), *section(x[i:]))
    return dict(zip(COLUMNS, result, strict=True))


def describe(s, side, base):
    if s["n"] < 20:
        return "thin"
    if not side:
        return "neutral"
    if not base.get("n") or not np.isfinite(base.get("q25", np.nan)):
        return "no baseline"
    return read(s["n"], s["median"], side, base["q25"], base["q75"])
