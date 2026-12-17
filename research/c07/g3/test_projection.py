import numpy as np
import pandas as pd
import pytest
from analogs import paths, publish


def test_original_endpoints_survive_projection_and_admit_no_other_fields():
    rng = np.random.default_rng(20261217)
    dates = pd.bdate_range("2000-01-03",periods=750)
    credit = pd.DataFrame({"USIG":rng.normal(size=len(dates)).cumsum()},index=dates)
    spx = pd.Series(100+rng.normal(size=len(dates)),index=dates).drop(dates[3::4])
    b = paths.daily(credit,{"USIG":"bp"},spx=spx)
    meta = dict(symbol="USIG",projected=True,windows=list(b["groups"]),last=dates[-1].date().isoformat())
    publish.check_book(meta,b)
    earlier = 0
    for methods in b["groups"].values():
        for options in methods.values():
            for group in options.values():
                for (i,d,tail),row in zip(group["refs"],group["selected_dates"],strict=True):
                    assert d is None
                    j = dates.get_loc(row[0])
                    assert spx.index.get_indexer([dates[j]],method="pad")[0] == i
                    earlier += spx.index[i] < dates[j]
                    assert row[1:] == [dates[j+min(tail,h)].date().isoformat() for h in paths.HORIZONS]
    assert earlier > 0
    b["groups"]["20"]["vol"]["60"]["selected_dates"][0].append("2000-01-01")
    with pytest.raises(ValueError,match="Projection dates"):
        publish.check_book(meta,b)
