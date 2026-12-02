"""Forged public payloads must fail after decompression as well as on disk."""
import base64
import gzip
import json
from pathlib import Path
import pytest
from vol.audit import CHART_COLS, audit, monthly, view
from vol.views import SNAP_COLS


def compressed(cols,rows):
    data=base64.b64encode(gzip.compress(json.dumps(rows).encode())).decode()
    return {'codec':'gzip+base64+json','columns':list(cols),'data':data}


def test_monthly_chart_forgeries():
    valid=[5,202610,20,.67,20,2.8,None,None]
    assert monthly(compressed(CHART_COLS,[valid]),'2026-11-30')==1
    for rows in ([valid,valid], [[5,202613,20,.67,20,2.8,None,None]], [[5,202610,20,[1,2,3],20,2.8,None,None]],
                 [[5,202610,20,.67,20,{'close':10},None,None]], [[5,20261031,20,.67,20,2.8,None,None]]):
        with pytest.raises(ValueError):monthly(compressed(CHART_COLS,rows),'2026-12-31')


def test_reject_unknown_files_and_symlinks(tmp_path):
    (tmp_path/'daily-close.csv').write_text('date,close\n')
    with pytest.raises(ValueError):audit(tmp_path)
    (tmp_path/'daily-close.csv').unlink()
    (tmp_path/'vol.json').symlink_to(Path('/some/other/branch'))
    with pytest.raises(ValueError):audit(tmp_path)


def test_snapshot_rejects_unlabelled_array():
    cols=list(SNAP_COLS);rows=[['SPX','completed',None,None,None,None,None,0,None,0,'missing',None,
        [1,2,3,4,5,6],[[None]*5]*4,[[0]*5]*4,[[None]*5]*4]]
    doc={**compressed(cols,rows),'v':1,'as_of':'2026-12-01','build_id':'a'*20,'tenor':21,
         'histories':['full','10Y','5Y','2Y','1Y'],'fields':['ratio','range','iv','rv','iv_rv']}
    with pytest.raises(ValueError):view(doc,'snap','21',{'SPX'})
