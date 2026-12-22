"""Offline tests for completeness_check.py: python3 -I test_completeness_check.py"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHK = os.path.join(HERE, "completeness_check.py")

SECTIONS = ["READ FIRST · today in 30 seconds", "TRADE BOOK [Fable 5.2]", "THE LAST 24H IN 60 SECONDS",
            "ASIA RADAR", "DOLLAR DRIVERS", "CREDIT & FUNDING", "AI INSIGHTS", "ASIA RATES",
            "CROSS-THEME SYNTHESIS & HONEST CAVEATS", "WHAT COULD THE MARKET BE GETTING WRONG?",
            "RADAR (SGT)", "ADMIN FLAGS: none", "SHADOW BOOK [Fable 5.2] — tested, not carded"]
FOOTER = ("<h2>FOOTER</h2><p>Completeness: 31 of 31 steps done · not run (outage): none · "
          "Must run: 5 of 5 run · dropped (late): none · Completeness sweep: 8 searches · 3 items · "
          "Primary pages: 25/25 fetched · Accuracy gate: 300 numbers checked · "
          "Grok consolidated: Grok Bot landed 07:00 · Study leads: file 19 leads · "
          "Opus strengths (R82): Consensus vs priced: 5 events · Market pack: 06:38 · Asia radar: H1 M29 · Papers radar: file H 2 M 3 L 9; printed 5; 60s bullets 1 · Angle sweep: 06:24 · angles 7/9 · blind spots 2 (explained 2) · leads 3 tested 3 carded 1 · Alt data: 15 alerts, 2 cited in themes, 1 cards with an Alt clause, 3 TESTED · C09 odds: Q09 (snapshot 16 Dec) · Multi-asset: rates 2 / none · equities 1 / none · FX 4 / P70 · R board 19 Dec · Factor watch: 18 rows, 0 carded, 6 tested, 0 conflicts · Exa: 7 items · Bloomberg: 59 · Desk pack: fresh · AI feed: fresh · Aids: fresh · Prediction markets: 7 · Attention table: 13 Dec</p>")


def page(body_extra="", footer_extra=""):
    body = "".join(f"<h2>{s}</h2><p>text. China's readout dropped the line on the yuan.</p>" for s in SECTIONS)
    return "<div>" + body + body_extra + FOOTER.replace("</p>", footer_extra + "</p>") + "</div>"


def run(html, extra=()):
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
        f.write(html)
    r = subprocess.run([sys.executable, "-I", CHK, f.name, *extra], capture_output=True, text=True)
    os.unlink(f.name)
    return r.returncode, r.stdout


cases = [
    ("clean edition passes", page(), 0),
    ("unfilled catalyst placeholder fails",
     page(body_extra="<p>STI up in 93% of 15 years · CLEARS PLACEBO · catalyst: &lt;orchestrator&gt;</p>"), 2),
    ("two-word placeholder fails", page(body_extra="<p>catalyst: &lt;dated event&gt;</p>"), 2),
    ("comparisons and real tags pass",
     page(body_extra="<p>p&lt;0.05, n &lt; 20, USDJPY &lt;160, a&lt;b&gt;c in <b>bold</b> and <span class='x'>tags</span></p>"), 0),
    ("step number before the colon passes",
     page().replace("Completeness sweep: 8 searches", "Completeness sweep 2.2: done, 8 searches"), 0),
    ("flagged data rows dropped passes", page(footer_extra=" · Gemini maker feeds: all 5 read, flagged rows dropped"), 0),
    ("late mail not run without outage fails",
     page(footer_extra=" · Not run (named cause): inbox mail after 06:02 SGT: no later sweep file exists"), 2),
    ("named outage passes", page(footer_extra=" · flow check: not run — Yahoo HTTP 503 after one retry"), 0),
    ("skip for time fails", page(footer_extra=" · NOT RUN for time: flow check"), 2),
    ("(time) fails", page(footer_extra=" · expressions skipped (time)"), 2),
    ("dropped late fails", page().replace("dropped (late): none", "dropped (late): Exa sweep"), 2),
    ("skip without reason fails", page(footer_extra=" · gfeed feeds not read"), 2),
    ("missing section fails", page().replace("<h2>CREDIT & FUNDING</h2>", ""), 2),
    ("missing R83 line fails", page().replace("Completeness: 31 of 31", "Done:"), 2),
    ("cut for the clock in body fails", page(body_extra="<p>The row table is left out today for time.</p>"), 2),
]
# R107 (22 Dec 2026): the Opus book is held to Fable's lists; only the trade book heading differs.
FACT = " · Fact check: PASS (900 lines, 5,000 numbers)"  # R111, Opus only
OPUS = page(footer_extra=FACT).replace("TRADE BOOK [Fable 5.2]", "TRADE BOOK [Opus 5.6]")
cases += [
    ("opus clean passes", OPUS, 0, ["--book", "opus"]),
    ("opus without the fact check fails", page().replace("TRADE BOOK [Fable 5.2]", "TRADE BOOK [Opus 5.6]"), 2, ["--book", "opus"]),
    ("opus skip fails", page(footer_extra=FACT + " · Scanner: not read").replace("TRADE BOOK [Fable 5.2]", "TRADE BOOK [Opus 5.6]"), 2, ["--book", "opus"]),
    ("opus page fails the fable list", OPUS, 2, []),
    ("opus page without the credit block fails", OPUS.replace("<h2>CREDIT & FUNDING</h2>", ""), 2, ["--book", "opus"]),
    ("fable page fails the opus list", page(), 2, ["--book", "opus"]),
]
BODY = ("<div><p>Built 07:40 SGT</p><h2>TRADES</h2><p>long USDKRW filled</p><h2>THE LAST 24H IN 60 SECONDS</h2><p>news</p>"
        "<h2>WHAT COULD THE MARKET BE GETTING WRONG?</h2><p>x</p><p>Email: 40 KB of 95 · themes in attachment: all</p>"
        "<p>Full edition attached · gate on full file: PASS (36 items) · 60 seconds same as full file: PASS (24 items) · dashboard: Trades, Next 48h, Attention, Themes.</p></div>")
cases += [
    ("R102 one-email body passes", BODY, 0, []),
    ("R104 body without the market-wrong block passes",
     BODY.replace("<h2>WHAT COULD THE MARKET BE GETTING WRONG?</h2>", "<h2>CORRELATION SHIFTS</h2>"), 0, []),
    ("footer reply instructions are not a placeholder",
     page(footer_extra=" · Reply with the [numbers] that mattered · drop Qnn · add: &lt;question&gt; · drop Tnn"), 0),
    ("R102 body without its 60 seconds fails", BODY.replace("THE LAST 24H IN 60 SECONDS", "NEWS"), 2, []),
    ("R102 body with a time cut fails", BODY.replace("<p>x</p>", "<p>Asia radar left out today for time.</p>"), 2, []),
    ("R102 body with a placeholder fails", BODY.replace("<p>x</p>", "<p>catalyst: &lt;orchestrator&gt;</p>"), 2, []),
    ("full edition carrying the mark is still checked in full",
     page(body_extra="<p>gate on full file: PASS</p>").replace("<h2>CREDIT & FUNDING</h2>", ""), 2),
    ("R107 one-email body passes for opus", BODY, 0, ["--book", "opus"]),
]
cases += [
    ("R106 body without the 60s match line fails", BODY.replace(" · 60 seconds same as full file: PASS (24 items)", ""), 2, []),
]
ITEMS = "".join(f"<p>{i}. Story {i} happened, a source link.</p>" for i in range(1, 25))
SIX = "<h2>THE LAST 24H IN 60 SECONDS</h2><p>Times are SGT.</p>" + ITEMS + "<p>Key data prints: none.</p>"
FULL = page().replace("<h2>THE LAST 24H IN 60 SECONDS</h2><p>text. China's readout dropped the line on the yuan.</p>", SIX)
BODY106 = ("<div><h2>TRADES</h2><p>t</p><table><tr><td>" + SIX.replace("<h2>", "<p><b>").replace("</h2>", "</b></p>")
           + "</td></tr></table><h2>ATTENTION TOP 3</h2><p>a</p>"
           "<p>gate on full file: PASS (36 items) · 60 seconds same as full file: PASS (24 items)</p></div>")
tmpb = tempfile.NamedTemporaryFile("w", suffix=".html", delete=False)
tmpb.write(BODY106); tmpb.close()
tmps = tempfile.NamedTemporaryFile("w", suffix=".html", delete=False)
tmps.write(BODY106.replace("<p>7. Story 7 happened, a source link.</p>", "")); tmps.close()
tmpx = tempfile.NamedTemporaryFile("w", suffix=".html", delete=False)
tmpx.write(BODY106.replace("<p>24. Story", "<p>24. Another story")); tmpx.close()
cases += [
    ("R106 identical 60 seconds pass", FULL, 0, ["--match-body", tmpb.name]),
    ("R106 item missing from the email fails", FULL, 2, ["--match-body", tmps.name]),
    ("R106 item worded differently fails", FULL, 2, ["--match-body", tmpx.name]),
    ("R106 fewer than 20 items fails", FULL.replace("<p>3. Story 3 happened, a source link.</p>", "")
     .replace("<p>4. Story 4 happened, a source link.</p>", "").replace("<p>5. Story 5 happened, a source link.</p>", "")
     .replace("<p>6. Story 6 happened, a source link.</p>", "").replace("<p>8. Story 8 happened, a source link.</p>", ""),
     2, ["--match-body", tmpb.name]),
    ("R106 body file alone still checks as a body", BODY106, 0, []),
]
bad = 0
for case in cases:
    name, html, want = case[:3]
    code, out = run(html, case[3] if len(case) > 3 else [])
    ok = code == want
    bad += not ok
    print(("ok  " if ok else "FAIL") + f" {name}: exit {code}" + ("" if ok else "\n" + out))

# R109 (22 Dec 2026): the attachment opens like the email, keeps every word of the full edition, and still gates in full.
RF = "<table><tr><td><p>READ FIRST · today in 30 seconds</p><p>BOOK: none</p></td></tr></table>"
FULL109 = ("<html><body>" + FULL.replace("<h2>READ FIRST · today in 30 seconds</h2>", "<p>Built 07:43 SGT</p>" + RF)
           .replace("<h2>DOLLAR DRIVERS</h2>", "<h2>THEMES</h2><h3>1. Yen</h3><p>theme text</p><h2>DOLLAR DRIVERS</h2>") + "</body></html>")
BODY109 = ("<div><p>Built</p><h2>TRADES</h2><p>email trades</p>" + SIX + "<h2>DOLLAR DRIVERS</h2><p>email dollar</p>"
           "<p><b>Themes:</b> 1 today</p><p>Full edition attached · gate on full file: PASS (36 items) · "
           "60 seconds same as full file: PASS (24 items)</p></div>")


def layout(full, body, *extra):
    d = tempfile.mkdtemp()
    f, b = os.path.join(d, "x_full.html"), os.path.join(d, "b.html")
    open(f, "w").write(full); open(b, "w").write(body)
    r = subprocess.run([sys.executable, "-I", CHK, f, "--match-body", b, *extra], capture_output=True, text=True)
    return r.returncode, r.stdout, open(f).read(), f, b


def expect(name, ok, detail=""):
    global bad, extra_n
    extra_n += 1
    bad += not ok
    print(("ok  " if ok else "FAIL") + " " + name + ("" if ok else f"\n{detail}"))


extra_n = 0
rc, out, new, f, b = layout(FULL109, BODY109)
order = [new.find(x) for x in ("email trades", "Story 1 ", "email dollar", "THE FULL EDITION", "READ FIRST", "theme text", "TRADE BOOK [", ">FOOTER<")]
expect("R109 email sections first, then the full edition", rc == 0 and -1 not in order and order == sorted(order), out + str(order))
expect("R109 60 seconds printed once, email footer left out", new.count("Story 1 ") == 1 and "Full edition attached" not in new)
expect("R109 phone width set, build copy kept", 'name="viewport"' in new and os.path.exists(f.replace("_full.html", "_full_build.html")))
subprocess.run([sys.executable, "-I", CHK, f, "--match-body", b], capture_output=True)
expect("R109 running it twice changes nothing", open(f).read() == new)
rc, out, new, f, b = layout(FULL109, BODY109.replace("<h2>THE LAST 24H IN 60 SECONDS</h2>", "<table><tr><td><p><b>THE LAST 24H IN 60 SECONDS</b></p>")
                            .replace("<h2>DOLLAR DRIVERS</h2>", "</td></tr></table><h2>DOLLAR DRIVERS</h2>"))
expect("R109 heading inside the box is handled", "laid out like the email" in out and new.count("Story 1 ") == 1, out)
rc, out, new, f, b = layout(FULL109, BODY109, "--no-arrange")
expect("R109 --no-arrange leaves the file alone", new == FULL109)
rc, out, new, f, b = layout(FULL109.replace("READ FIRST · today", "READ FIRST today").replace("<table>", "<div>").replace("</table>", "</div>"), BODY109)
expect("R109 unexpected shape: file unchanged, edition not held up", rc == 0 and "NOT applied" in out and "THE FULL EDITION" not in new, out)
gone = layout(FULL109, BODY109)[2]
gone = re.sub(r'<h2 id="mt-\d+">DOLLAR DRIVERS</h2>', "", gone)
code, out = run(gone)
expect("R109 an email section never stands in for a missing full one", code == 2 and "DOLLAR DRIVERS" in out, out)
print(f"completeness_check tests: {len(cases) + extra_n - bad} passed, {bad} failed")
sys.exit(1 if bad else 0)
