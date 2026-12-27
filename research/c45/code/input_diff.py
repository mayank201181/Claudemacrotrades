"""Audit additions and source repairs after the pre-score specification commit.

Optional audit requiring Git history. No model, outcome or grade is read.
"""
from io import BytesIO
import subprocess
import pandas as pd
from design import I,ROOT,T,save

FREEZE="f330826d128f86c602e19477be4f71461cebd083"


def original(path):
    return subprocess.check_output(["git","show",f"{FREEZE}:research/c45/{path}"],cwd=ROOT)


def compare():
    for file in ("code/lean_engine.py","code/score.py","code/features.py","code/design.py","frozen.md",
                 "inputs/events.csv","inputs/states.csv","inputs/oil.csv"):
        assert original(file)==(ROOT/file).read_bytes(),file
    rows=[]
    for name in ("asia_features","euro_features","indicators"):
        path="inputs/"+name+".csv"
        left=pd.read_csv(BytesIO(original(path)),dtype=str,keep_default_na=False)
        right=pd.read_csv(ROOT/path,dtype=str,keep_default_na=False)
        key=["series","period"]
        merged=left.merge(right,on=key,how="outer",indicator=True,suffixes=("_then","_now"),validate="one_to_one")
        for _,r in merged.iterrows():
            tags=[c for c in left if c not in key and r[c+"_then"]!=r[c+"_now"]]
            if r["_merge"]=="both" and not tags:continue
            op={"left_only":"removed","right_only":"added","both":"updated"}[r["_merge"]]
            what=" ".join(tags) if op=="updated" else "row"
            if name=="indicators":assert r.series=="cnflash" and op=="added"
            if name=="euro_features":assert op=="added" or not {"time_utc","actual"}&set(tags)
            if op=="removed":assert r.series=="cn_orders"
            v=dict(panel=name,series=r.series,period=r.period,action=op,fields=what)
            for col in ("time_utc","actual","vintage","source"):
                for version in ("then","now"):
                    tag=col+"_"+version
                    v[tag]=r.get(tag,"")
            rows.append(v)
    d=pd.DataFrame(rows)
    save(d,T/"input_changes.csv")
    print(d.groupby(["panel","action"]).size().to_string())


if __name__=="__main__":
    compare()
