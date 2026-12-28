"""Bank Indonesia's survey: read from the report list, or from its fixed page address once it drops off the list."""
import datetime as dt
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "countries" / "mod"))
import asian36  # noqa: E402

URL = "https://www.bi.go.id/en/publikasi/laporan/default.aspx"


def test_last_quarter_out_for_45_days():
    for day, want in (((2026, 12, 28), (2026, 3)), ((2027, 1, 20), (2026, 3)), ((2027, 2, 13), (2026, 3)),
                      ((2027, 2, 14), (2026, 4)), ((2027, 5, 14), (2026, 4)), ((2027, 5, 15), (2027, 1))):
        assert asian36.survey_quarter(dt.date(*day)) == want, day


def test_listed_report_wins_then_fixed_address():
    row = dict(url=URL, params=dict(kind="bi_survey_pmi"))
    listed = b'<a href="/en/publikasi/laporan/Pages/SKDU-Triwulan-IV-2025.aspx">Survey</a>'
    assert asian36.discover(listed, row).endswith("/Pages/PMI-Triwulan-IV-2025.aspx")
    y, q = asian36.survey_quarter(dt.datetime.now(dt.timezone.utc).date())
    got = asian36.discover(b'<a href="/en/publikasi/laporan/Pages/SK-November-2026.aspx">x</a>', row)
    assert got == f"https://www.bi.go.id/en/publikasi/laporan/Pages/PMI-Triwulan-{['I', 'II', 'III', 'IV'][q - 1]}-{y}.aspx"
