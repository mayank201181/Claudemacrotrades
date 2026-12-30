"""BIS bulk file fallback of the fundamentals pack: same rows as the API, NaN days dropped.
Made-up series, no network. Run: python3 -I tests/test_fundpack_bis_bulk.py"""
import io, os, sys, zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "fundpack"))
import fundpack as fp

text = """FREQ:Frequency,REF_AREA:Reference area,TIME_PERIOD:Time period or range,OBS_VALUE:Observation Value,TITLE:Title
D: Daily,PH: Philippines,2030-12-14,5.5,"a, b"
D: Daily,PH: Philippines,2030-12-15,NaN,x
D: Daily,PH: Philippines,2030-01-01,9,x
M: Monthly,PH: Philippines,2030-11,5.25,x
D: Daily,BR: Brazil,2030-12-14,15,x
"""
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("a.csv", text)


def fake_get(url, *a, raw=False, **k):
    if not raw:
        raise OSError("503")
    return buf.getvalue()


fp.get = fake_get
rows = fp.bis_rows("WS_CBPOL", "x", {"FREQ": {"D"}, "REF_AREA": {"PH"}}, "2030-10-01")
assert [r["OBS_VALUE"] for r in rows] == ["5.5", "NaN"], rows
assert fp._collect(rows, "REF_AREA", lambda r: "pol", {"PH": "PH"}) == {("PH", "pol"): [("2030-12-14", 5.5)]}
print("fundpack BIS bulk tests: OK")
