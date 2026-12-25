"""Optional source diagnostic on >90-calendar-day gaps. Never used to create bars.

Check the middle month of each long missing span against the same vendor's
independent BID hourly binary format. Only count hours with positive volume.
"""
import argparse
import calendar
import lzma
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from hybrid import cnh
from research.c01.fx_fetch import archive


def inspect(gaps_file, out, cached):
    table = pd.read_csv(gaps_file, parse_dates=["left", "right"])
    rows = []
    for item in table[table.days > 90].itertuples():
        middle = item.left + (item.right - item.left) / 2
        url = cnh.URL.replace("USDCNH", item.asset).format(year=middle.year, month=middle.month - 1)
        name = f"bi5/{item.asset}/{middle:%Y-%m}.bi5.gz"
        if cached and not (out / "raw" / name).with_suffix(".meta").exists():
            continue
        count, status = None, "ok"
        complete = 0
        try:
            body = archive(out, name, url)
            if not body:
                status = "empty response"
            else:
                payload = lzma.decompress(body)
                slots = calendar.monthrange(middle.year, middle.month)[1] * 24
                assert len(payload) == slots * cnh.RECORD.size
                count, by_day = 0, {}
                for i, record in enumerate(cnh.RECORD.iter_unpack(payload)):
                    assert record[0] == i * 3600
                    count += int(record[-1] > 0)
                    if record[-1] > 0:
                        stamp = pd.Timestamp(year=middle.year, month=middle.month, day=1, tz="UTC")
                        local = (stamp + pd.Timedelta(hours=i)).tz_convert("America/New_York")
                        day = (local.tz_localize(None) + pd.Timedelta(hours=7)).date()
                        if day.weekday() < 5:
                            by_day[day] = by_day.get(day, 0) + 1
                complete = sum(n == 24 for n in by_day.values())
        except (OSError, lzma.LZMAError, AssertionError, RuntimeError) as exc:
            status = type(exc).__name__ + " " + str(exc)
        rows.append(dict(asset=item.asset, gap_days=item.days, month=f"{middle:%Y-%m}",
                         status=status, hours_with_volume=count,
                         complete_rolls=complete if count is not None else None, url=url))
        print(item.asset, f"{middle:%Y-%m}", status, count, complete, flush=True)
        if "403" in status or "429" in status:
            break
    result = pd.DataFrame(rows)
    result.to_csv(out / ("fx_gap_cached.csv" if cached else "fx_gap_source_check.csv"), index=False)
    if len(result):
        print(result.drop(columns="url").to_string(index=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gaps", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--cached", action="store_true")
    args = p.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    inspect(args.gaps, args.out, args.cached)
