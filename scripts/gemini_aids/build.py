"""Assemble the full Gemini task plans from prompt_*.txt + common.txt into built/. Run: python3 -I build.py"""
import os
H = os.path.dirname(os.path.abspath(__file__))
DOCS = {
 "ANALOGS": ("1gAirgGwTEOjGesMMTkBmUkMIClVGJNbpzlHORM_24EA", "gaid_analogs_current"),
 "REDTEAM": ("1RdRR1aFJX3Wj_ocqM55p8Mz9bmR219pkbZoydGaZxzw", "gaid_redteam_current"),
 "SCENARIOS": ("1zmhYyYXDkTacE_5v14bUQayo6K97v028tyGdEmO3VRU", "gaid_scenarios_current"),
 "INTRADAY": ("1jESKJB-xu103DVIG5JhEKkgUhQHn-enm2toRCTpTDyQ", "gaid_intraday_current"),
}
common = open(os.path.join(H, "common.txt")).read()
def build(code, body, slot="", email=""):
    docid, title = DOCS[code]
    c = common.replace("{DOCID}", docid).replace("{TITLE}", title).replace("{CODE}", code)
    c = c.replace("{SLOT}", slot).replace("{EMAIL}", email)
    return body.replace("{DOCID}", docid).rstrip() + "\n\n" + c
os.makedirs(os.path.join(H, "built"), exist_ok=True)
out = {}
for code, f in [("ANALOGS", "analogs"), ("REDTEAM", "redteam"), ("SCENARIOS", "scenarios")]:
    out[f] = build(code, open(os.path.join(H, f"prompt_{f}.txt")).read())
intr = open(os.path.join(H, "prompt_intraday.txt")).read()
slots = [("asia", "ASIA CLOSE", "15:00", "LONDON OPEN, 17:00 SGT"),
         ("london", "LONDON OPEN", "17:00", "NY OPEN, 23:00 SGT"),
         ("ny", "NY OPEN", "23:00", "tomorrow's Macro Takeaways")]
for key, name, hour, nxt in slots:
    body = intr.replace("{SLOTNAME}", name).replace("{HOUR}", hour).replace("{NEXTSLOT}", nxt)
    out[f"intraday_{key}"] = build("INTRADAY", body, slot="-" + key.upper(),
        email=" The one exception: the short email described above.")
for k, v in out.items():
    open(os.path.join(H, "built", f"{k}.txt"), "w").write(v)
    print(k, len(v))
