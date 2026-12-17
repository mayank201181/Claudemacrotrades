"""Assemble the Gemini research desk task plans from prompt_*.txt + common.txt into built/. Run: python3 -I build.py"""
import os
H = os.path.dirname(os.path.abspath(__file__))
TASKS = {"topdown": ("TOPDOWN", "gres_topdown"), "bottomup": ("BOTTOMUP", "gres_bottomup")}
common = open(os.path.join(H, "common.txt")).read()
os.makedirs(os.path.join(H, "built"), exist_ok=True)
for key, (code, prefix) in TASKS.items():
    body = open(os.path.join(H, f"prompt_{key}.txt")).read().rstrip()
    text = body + "\n\n" + common.replace("{CODE}", code).replace("{PREFIX}", prefix)
    open(os.path.join(H, "built", f"{key}.txt"), "w").write(text)
    print(key, len(text))
