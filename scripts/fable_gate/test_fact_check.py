"""python3 -m pytest scripts/fable_gate/test_fact_check.py  (made-up editions; the 22 Dec 2026 errors in shape)"""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fact_check as fc  # noqa: E402

PACK = """# pack
Brent | 88.73 | 22 Dec 06:00 | 1d -1.43% [-0.5]
## B. FUTURES PARTICIPATION
Brent | BZG27.NYM | 90.77 (quote 2026-12-21 16:59 NY) | +0.83% | vol 21,402
## D. FX OPTIONS
USDJPY | fwd -3.1%/y (416 straddles) | ATM 1W 7.3~ (29) · 1M 6.2 ±0.2 (21) · 1Y 8.1~ (23) | 1M chg 1d -0.23
USDCNH/CNY [5d] | fwd -3.0%/y (78 straddles) | ATM 1M 2.1 ±0.2 (27) | 1M chg 1d
"""
VOLS = fc.pack_vols(PACK)
TODAY = dt.date(2026, 12, 22)


def c(text, where="body", head=""):
    return dict(id=fc.line_id(text), text=fc.norm(text), section="", head=head, where=where, flags=[])


def test_vol_table_is_read():
    assert VOLS["USDJPY"] == {"1W": 7.3, "1M": 6.2, "1Y": 8.1}
    assert VOLS["USDCNH"]["1M"] == VOLS["USDCNY"]["1M"] == 2.1


def test_wrong_fx_vol_fails():
    for t in ("One-year USDJPY implied volatility is 4.94, the 1st percentile, while forecasts run to 180.",
              "USDJPY one-week implied vol shows 4.17%, the lowest of 495 readings.",
              "USDJPY 1Y 4.94% implied, 0.8 percentile",
              "Long one-year USDJPY vol is cheap at 4.94 for anyone fearing 175.",
              "EURUSD one-year implied vol is 6.6%."):          # not in this pack: cannot be confirmed
        assert fc.rule_vol(c(t), VOLS), t


def test_right_vol_and_probabilities_pass():
    for t in ("USDJPY one-year implied vol is 8.1%, one-month 6.2%.",
              "USDJPY above 163.00 by 30 December: 35% (one-month vol), 22% on two-week vol, no move.",
              "Q1 | USDJPY above 163.00 | 27% → 40% (model, DTCC vol 21 Dec, 1W ATM 7.3, RR25 -1.35, spot 161.65)",
              "USDJPY 1M implied vol 6.2 sits 3.0 above 20-day realised.",
              "S&P one-month implied volatility is 14 against 29.5 realised."):
        assert not fc.rule_vol(c(t), VOLS), t


def test_hedge_sign():
    bad = ("Yields and European stocks now rise together (20-day correlation +0.73, from -0.29): bonds do not hedge equities this week.",
           "Bund 10y yield / Euro Stoxx 50 | -0.29 → +0.73 (250d vs 20d) | Yields rise with stocks: bonds stop hedging equity drawdowns.",
           "US 10y yield / S&P 500 | +0.30 → -0.45 (250d vs 20d) | Bonds hedge equity falls again.")
    good = ("Bund 10y yield / Euro Stoxx 50 | -0.29 → +0.73 (250d vs 20d) | Yields now rise with stocks: bonds hedge equity falls again.",
            "US 10y yield / S&P 500 | +0.30 → -0.45 (250d vs 20d) | Bonds no longer hedge equity falls.",
            "Oil up with Nasdaq 100 up | joint 19% → 7% | Oil spikes now cost tech: long Brent cushions equity risk.")
    assert all(fc.rule_hedge(c(t)) for t in bad)
    assert not any(fc.rule_hedge(c(t)) for t in good)


def test_small_samples_need_a_count():
    assert fc.rule_small_n(c("Euro: past extremes did not bounce (12% in ten days, 8 cases)."))
    assert fc.rule_small_n(c("Against the crowd 25% of the time vs 47% (n=8, thin)"))
    assert not fc.rule_small_n(c("Euro: past extremes bounced in 1 of 8 cases after ten days (12%, thin sample)."))
    assert not fc.rule_small_n(c("Gold up in 87% of years; 15 years each."))


def test_weekday_must_match_the_date():
    assert fc.rule_date(c("Core PCE is due Tuesday 23 December."), TODAY)
    assert not fc.rule_date(c("Core PCE is due Wed 23 Dec; payrolls Fri 8 Jan."), TODAY)


def test_settlement_from_a_last_trade_is_flagged():
    got = fc.flags(c("February Brent settled at $90.77, up 0.8%."), TODAY, fc.pack_last_trades(PACK), {})
    assert any(f.startswith("SETTLE") for f in got)


def test_positioning_percentile_against_the_scanner():
    pos = fc.positioning_rows("Nasdaq 100 (lev funds) | 2026-12-16 | 8,002 | +20,470 | 98 | CROWDED LONG | x")
    assert pos == {("nasdaq", "lev funds"): 98}
    assert fc.flags(c("Leveraged funds: Nasdaq at the 96th percentile."), TODAY, [], pos)
    assert not fc.flags(c("Leveraged funds: Nasdaq at the 98th percentile."), TODAY, [], pos)


def test_two_prices_for_one_settlement():
    a, b = c("Brent settled at $90.77."), c("Brent settled at $90.61.")
    assert set(fc.inconsistent([a, b])) == {a["id"], b["id"]}


def test_rounding_goes_one_way():
    one, two = fc.numbers("5.0")[0], fc.numbers("5.02")[0]
    assert one.supported_by(two) and not two.supported_by(one)
    assert fc.numbers("$1.5bn")[0].supported_by(fc.numbers("$1,471m")[0])
    assert not fc.numbers("$1.5bn")[0].supported_by(fc.numbers("$1,371m")[0])


def test_sums_are_recomputed():
    q = fc.numbers("5.02 and 4.98")
    assert fc.calc_results("calc: 5.02 - 4.98 = 0.04", q)[0][0].value == .04
    assert fc.calc_results("calc: 5.02 - 4.98 = 0.05", q)[1]
    assert fc.calc_results("calc: 5.02 - 4.88 = 0.14", q)[1]      # 4.88 is in no quote


BODY = """<html><body><h2>THE LAST 24H IN 60 SECONDS</h2><p>1. The US 10-year yield closed at 5.02%, up 4bp on the day.</p>
<h2>FOOTER</h2><p>Fact check: PASS</p></body></html>"""
FULL = BODY.replace("<h2>FOOTER", "<h2>THEMES</h2><p>Ruritania widget exports rose 12.3% on the year</p><h2>FOOTER")


def edition(tmp_path, body=BODY, full=FULL):
    (tmp_path / "in").mkdir(exist_ok=True)
    (tmp_path / "ck" / "src").mkdir(parents=True, exist_ok=True)
    (tmp_path / "b.html").write_text(body)
    (tmp_path / "f.html").write_text(full)
    (tmp_path / "in" / "market_pack.md").write_text(PACK)
    (tmp_path / "in" / "news.txt").write_text("Treasury par yields 21 Dec: 10-year 5.02 vs 4.98 on Friday\nRuritania widget exports rose 12.3% on the year\n")
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    (tmp_path / "ck" / "live.tsv").write_text("".join(f"{a}\t5.02\t5.03\t{now}\tfeed\n" for a in ["US10Y"] + [f"A{i}" for i in range(7)]))
    (tmp_path / "ck" / "coverage.tsv").write_text("news.txt\tyields\tIN\titem 1\nmarket_pack.md\tprices\tLEFT OUT\tnothing new\n")
    return ["fact_check.py", "gate", "--body", str(tmp_path / "b.html"), "--full", str(tmp_path / "f.html"), "--pack",
            str(tmp_path / "in" / "market_pack.md"), "--inputs", str(tmp_path / "in"), "--out", str(tmp_path / "ck"), "--date", "2026-12-22"]


def run(argv, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", argv)
    return fc.main(), capsys.readouterr().out


LINE = fc.line_id("1. The US 10-year yield closed at 5.02%, up 4bp on the day.", "THE LAST 24H IN 60 SECONDS")


def verdict(tmp_path, quote="10-year 5.02 vs 4.98 on Friday", note="calc: (5.02 - 4.98) * 100 = 4", v="OK", source="news.txt"):
    (tmp_path / "ck" / "verdict_a.tsv").write_text(f"{LINE}\t{v}\t{tmp_path}/in/{source}\t{quote}\t{note}\n")
    (tmp_path / "ck" / "logic_a.tsv").write_text(f"{LINE}\tOK\tyield up, level and change agree\n")


def test_gate_passes_only_with_a_real_quote(tmp_path, monkeypatch, capsys):
    argv = edition(tmp_path)
    code, out = run(argv, monkeypatch, capsys)
    assert code == 2 and "NOT CHECKED" in out
    assert "Ruritania" not in out                       # word for word in an input
    verdict(tmp_path)
    code, out = run(argv, monkeypatch, capsys)
    assert code == 0, out
    assert out.startswith("FACT CHECK: PASS")
    verdict(tmp_path, quote="10-year 5.02 vs 4.98 on Monday")
    code, out = run(argv, monkeypatch, capsys)
    assert code == 2 and "quote is not in the source" in out
    verdict(tmp_path, note="")
    code, out = run(argv, monkeypatch, capsys)
    assert code == 2 and "numbers not in the quote" in out
    verdict(tmp_path, v="UNVERIFIED")
    assert run(argv, monkeypatch, capsys)[0] == 2
    verdict(tmp_path, source="../f.html")
    assert "source file not found" in run(argv, monkeypatch, capsys)[1]


def test_an_edited_line_must_be_checked_again(tmp_path, monkeypatch, capsys):
    verdict_argv = edition(tmp_path)
    verdict(tmp_path)
    argv = edition(tmp_path, BODY.replace("5.02%", "5.03%"), FULL.replace("5.02%", "5.03%"))
    assert argv == verdict_argv
    code, out = run(argv, monkeypatch, capsys)
    assert code == 2 and "NOT CHECKED" in out


def test_stale_live_quotes_and_unread_inputs_fail(tmp_path, monkeypatch, capsys):
    argv = edition(tmp_path)
    verdict(tmp_path)
    (tmp_path / "ck" / "live.tsv").write_text("".join(f"A{i}\t5.02\t5.03\t2026-12-22T00:00:00+00:00\tfeed\n" for i in range(8)))
    (tmp_path / "in" / "late.txt").write_text("a late email\n")
    code, out = run(argv, monkeypatch, capsys)
    assert code == 2 and "minutes old" in out and "late.txt" in out


def test_prep_writes_the_work_lists(tmp_path, monkeypatch, capsys):
    argv = edition(tmp_path)
    argv[1] = "prep"
    code, out = run(argv, monkeypatch, capsys)
    assert code == 0 and "Hard rule failures now: 0" in out
    assert LINE in (tmp_path / "ck" / "check_numbers_1.md").read_text()
    assert LINE in (tmp_path / "ck" / "check_logic.md").read_text()


def test_missing_input_is_exit_one(tmp_path, monkeypatch, capsys):
    argv = edition(tmp_path)
    argv[3] = str(tmp_path / "nope.html")
    assert run(argv, monkeypatch, capsys)[0] == 1


def test_an_earlier_edition_is_never_a_source(tmp_path):
    for name in ("template_full.html", "macro_takeaways_opus_2026-12-21_full.html", "opus_mt_spec_v1.txt", "rules.json"):
        (tmp_path / name).write_text("the 10-year was 5.02")
    (tmp_path / "market_pack.md").write_text("10-year 5.02")
    assert [os.path.basename(p) for p in fc.source_files([str(tmp_path)])] == ["market_pack.md"]
    assert fc.Sources([str(tmp_path)]).text(str(tmp_path / "template_full.html")) is None


def test_a_shared_number_is_a_lead_not_proof(tmp_path, monkeypatch, capsys):
    argv = edition(tmp_path, full=FULL.replace("Ruritania widget exports rose 12.3% on the year", "US unemployment rose to 2.8% in December"))
    (tmp_path / "in" / "news.txt").write_text("Treasury par yields 21 Dec: 10-year 5.02 vs 4.98 on Friday\n"
                                              "US unemployment rose to 4.2% in October, while inflation fell to 2.8%\n")
    verdict(tmp_path)
    code, out = run(argv, monkeypatch, capsys)
    assert code == 2 and "US unemployment rose to 2.8%" in out


def test_a_new_column_title_makes_a_new_claim():
    def row(title):
        page = f"<h2>TAPE</h2><table><tr><th>Asset</th><th>{title}</th></tr><tr><td>US10Y</td><td>5.02%</td></tr></table>"
        return fc.claims(fc.lines_of(page), "full")[-1]
    old, new = row("21 Dec close"), row("22 Dec current")
    assert old["text"] == new["text"] == "US10Y | 5.02%" and old["id"] != new["id"]


def test_a_price_that_moved_must_be_corrected_or_explained(tmp_path, monkeypatch, capsys):
    argv = edition(tmp_path)
    verdict(tmp_path)
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    rows = "".join(f"A{i}\t5.02\t5.03\t{now}\tfeed\n" for i in range(8))
    (tmp_path / "ck" / "live.tsv").write_text(rows + f"US10Y\t5.02\t50.2\t{now}\tfeed\n")
    code, out = run(argv, monkeypatch, capsys)
    assert code == 2 and "trades at 50.2" in out
    (tmp_path / "ck" / "live.tsv").write_text(rows + f"US10Y\t5.02\t5.10\t{now}\tfeed\tstill true: dated 21 Dec close\n")
    assert run(argv, monkeypatch, capsys)[0] == 0
    (tmp_path / "ck" / "live.tsv").write_text(rows + f"US10Y\t4.44\t4.44\t{now}\tfeed\n")
    assert "is not printed in the edition" in run(argv, monkeypatch, capsys)[1]


def test_a_headline_with_a_number_is_a_claim():
    got = fc.claims(fc.lines_of("<h2>USDJPY one-year implied volatility is now 4.94%</h2><h2>THE LAST 24H IN 60 SECONDS</h2>"
                                "<h2>TRADE BOOK [Opus 5.6]</h2>"), "body")
    assert len(got) == 1 and fc.rule_vol(got[0], VOLS)


def test_every_market_in_the_email_needs_its_own_live_row(tmp_path, monkeypatch, capsys):
    argv = edition(tmp_path)
    verdict(tmp_path)
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    live = tmp_path / "ck" / "live.tsv"
    live.write_text(f"USDJPY\t5.02\t5.02\t{now}\tfeed\n" * 8)
    out = run(argv, monkeypatch, capsys)[1]
    assert "1 different assets" in out and "no row for US10Y" in out and "USDJPY 5.02 is not printed" in out
    others = "".join(f"A{i}\t5.02\t5.03\t{now}\tfeed\n" for i in range(7))
    live.write_text(others + f"US 10-year\t-\t5.03\t{now}\tfeed\n")
    assert "the email prints 5.02" in run(argv, monkeypatch, capsys)[1]
    live.write_text(others + f"US 10-year\t5.02\t5.03\t{now}\tfeed\n")
    assert run(argv, monkeypatch, capsys)[0] == 0
    assert fc.assets_in("dollar-yen, EUR/USD, Bund 10Y and the Nasdaq") == {"USDJPY", "EURUSD", "DE10Y", "Nasdaq 100"}
