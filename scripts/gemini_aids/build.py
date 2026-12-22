"""Assemble the full Gemini task plans from prompt_*.txt + common.txt into built/. Run: python3 -I build.py"""
import os
H = os.path.dirname(os.path.abspath(__file__))
DOCS = {
 "ANALOGS": ("1gAirgGwTEOjGesMMTkBmUkMIClVGJNbpzlHORM_24EA", "gaid_analogs_current"),
 "REDTEAM": ("1RdRR1aFJX3Wj_ocqM55p8Mz9bmR219pkbZoydGaZxzw", "gaid_redteam_current"),
 "SCENARIOS": ("1zmhYyYXDkTacE_5v14bUQayo6K97v028tyGdEmO3VRU", "gaid_scenarios_current"),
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
# Intraday sweeps (rebuilt 22 Dec 2026): information only, one Doc per slot so that no slot overwrites or recopies another.
intr = open(os.path.join(H, "prompt_intraday.txt")).read()
common_intr = open(os.path.join(H, "common_intraday.txt")).read()
IDOC = {"asia": ("1h-E6DHPrGhfqN-xHpankwE78T41ARdly_AdSSHBknGU", "gaid_intraday_asia_current"),
        "london": ("1El6VBgM7aFv4JXhPWdG_TLFpEz4eMdoTGUZ1IX8Tkmo", "gaid_intraday_london_current"),
        "ny": ("1jESKJB-xu103DVIG5JhEKkgUhQHn-enm2toRCTpTDyQ", "gaid_intraday_current")}
def earlier(*keys):
    if not keys: return ""
    return "; and my Docs of today's earlier sweeps (used only if line 1 carries today's date): " + ", ".join(
        f"{IDOC[k][1]} (ID {IDOC[k][0]})" for k in keys)
slots = [("asia", "ASIA CLOSE", "weekdays", "15:00", "07:00 SGT today", "LONDON OPEN, 17:00 SGT", earlier()),
         ("london", "LONDON OPEN", "daily", "17:00", "15:00 SGT today (07:00 SGT on Saturday and Sunday)",
          "NY OPEN, 23:00 SGT", earlier("asia")),
         ("ny", "NY OPEN", "daily", "23:00", "17:00 SGT today", "tomorrow's Macro Takeaways", earlier("asia", "london"))]
for key, name, days, hour, since, nxt, seen in slots:
    body = intr + "\n" + common_intr
    for k, v in {"{SLOTNAME}": name, "{DAYS}": days, "{HOUR}": hour, "{SINCE}": since, "{NEXTSLOT}": nxt, "{EARLIER}": seen,
                 "{DOCID}": IDOC[key][0], "{TITLE}": IDOC[key][1], "{SLOT}": "-" + key.upper()}.items():
        body = body.replace(k, v)
    out[f"intraday_{key}"] = body
for k, v in out.items():
    open(os.path.join(H, "built", f"{k}.txt"), "w").write(v)
    print(k, len(v))
