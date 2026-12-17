"""Restore the tables of the descriptive C08 scan, offline, using Python 3 only.

Run python research/c08/export_joint.py or python C08_tables.zip. No data, Git,
compiler, network, package imports or fresh statistical draws are involved.
"""
from __future__ import annotations

import csv
from hashlib import sha256
import io
import json
import lzma
from pathlib import Path
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
# In the downloadable archive Python supplies a virtual path inside the ZIP.
ROOT = HERE.parent if HERE.is_file() else HERE
ARCHIVE = HERE if HERE.is_file() else ROOT/"C08_tables.zip"
PACKED = ("fx_regime_corr", "tail_corr", "confirmation", "turning_point_table", "stabilisation")
TWINS = dict(regime="fx_regime_corr", tail="tail_corr", desk="confirmation")
TARGETS = dict(joint_regime=("regime",), joint_tail=("tail",),
               joint_turns=("paths","desk","recovery"))
SOURCES = {k:"tables/"+k+".columns.csv.xz" for group in TARGETS.values() for k in group}
RATES = (*[m+"_"+t for t in ("full","cond","ref") for m in ("J","I","X")],
         "dJ","legs_pp","correl_pp")
FIRST = ("status group rho_id path_id pair driver driver_instrument freq regime basis "
         "series economy kind target window event_window family instrument equity event proxy "
         "direction period desk arm comparison scope tenor dir_a dir_b strike_a unit_a strike_b "
         "unit_b preferred_b target_a n_windows neff n_full neff_full n_ref neff_ref "
         "J_full J_cond dJ legs_pp correl_pp I_full I_cond X_full X_cond J_ref I_ref X_ref "
         "placebo_pctl placebo_x_pctl p q bh10 p_j q_j bh10_j reason").split()
IDENT = set("status economy family instrument event proxy direction period desk series".split())


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024**2),b""):
            h.update(chunk)
    return h.hexdigest()


def derive(group, r):
    """Reconstitute the three probabilities and signed changes from integer counts."""
    if not r["n_full"]:
        r.update(dict.fromkeys(RATES, ""))
        return
    def read(k, n):
        return [int(r[n]),int(r["a_"+k]),int(r["b_"+k]),int(r["j_"+k])]
    full, on = read("full","n_full"), read("cond","n_windows")
    ref = [a-b for a,b in zip(full,on)] if group=="tail" else full
    for side,(n,a,b,j) in (("full",full),("cond",on),("ref",ref)):
        if not 0<=j<=min(a,b)<=max(a,b)<=n or a+b-j>n:
            raise ValueError("Inconsistent hit counts")
        r["J_"+side] = str(j/n) if n else ""
        r["I_"+side] = str((a*b)/(n*n)) if n else ""
        r["X_"+side] = str((j*n-a*b)/(n*n)) if n else ""
    m,a,b,j = on
    n,c,d,k = ref
    if m and n:
        r["dJ"] = str((j*n-k*m)/(m*n))
        r["legs_pp"] = str(100*(a*b*n*n-c*d*m*m)/((m*n)**2))
        r["correl_pp"] = str(100*((j*m-a*b)*n*n-(k*n-c*d)*m*m)/((m*n)**2))
    else:
        r.update(dJ="",legs_pp="",correl_pp="")


def columns(name, meta, read):
    """Read ordinary transposed CSV blocks, separated by an empty record."""
    fields, block, count = meta["fields"], [], 0
    with lzma.open(io.BytesIO(read(SOURCES[name])),"rt",encoding="utf-8",newline="") as f:
        for record in csv.reader(f):
            if record:
                if record[0]!=fields[len(block)] or (block and len(record)-1!=len(block[0])):
                    raise ValueError("Misaligned field in "+name)
                block.append(record[1:])
            else:
                if len(block)!=len(fields):
                    raise ValueError("Incomplete block in "+name)
                count += len(block[0])
                for row in zip(*block):
                    yield dict(zip(fields,row))
                block = []
    if block or count!=meta["rows"]:
        raise ValueError("Wrong number of rows in "+name)


def layout(name, meta):
    keys = list(meta["fields"])
    if name=="recovery":
        keys.extend(["fx_economy","sessions",*[f"v1_id_{s}" for s in (5,10,20,40)]])
    for k in [*RATES, "n_ref","neff_ref","strike_a","strike_b","unit_a","unit_b"]:
        if k not in keys:
            keys.append(k)
    mapping = {}
    if name in TWINS:
        with (ROOT/(TWINS[name]+".csv")).open(newline="") as f:
            for k in next(csv.reader(f)):
                label = "rho_"+k if k in keys and k not in IDENT else k
                mapping[k] = label
                if label not in keys:
                    keys.append(label)
    return keys, mapping


def rows(name, meta, read):
    if name in TWINS:
        _, mapping = layout(name,meta)
        with (ROOT/(TWINS[name]+".csv")).open(newline="") as f:
            twins = [{mapping[k]:v for k,v in row.items()} for row in csv.DictReader(f)]
    if name=="recovery":
        # v1 measured return over different tenors. Carry all four row numbers,
        # without treating, for instance, a 20-session history as 21 sessions.
        lookup = {}
        with (ROOT/"stabilisation.csv").open(newline="") as f:
            for i,old in enumerate(csv.DictReader(f)):
                key = old["pair"],old["equity"],old["comparison"]
                lookup.setdefault(key,{"fx_economy":old["fx_economy"]})["v1_id_"+old["sessions"]] = str(i)
    for r in columns(name,meta,read):
        r["group"] = name
        if name in TWINS:
            derive(name,r)
            rho = twins[int(r["rho_id"])]
            if any(r[k]!=rho[k] for k in rho.keys() & r.keys()):
                raise ValueError("v1 identity mismatch at "+str(r["rho_id"]))
            r.update(rho)
        if name=="tail":
            extreme = r["window"] in ("lo10","lo20","hi80","hi90")
            r["unit_a"] = "percentile" if extreme else "turn"
            r["strike_a"] = r["window"][2:] if extreme else ""
            if r["kind"]=="official":
                r["unit_b"] = "percentile"
                r["strike_b"] = r["strike_a"] if extreme else ("20" if r["dir_b"]=="-1" else "80")
            else:
                r["unit_b"],r["strike_b"] = ("bp","25") if r["kind"]=="yield" else ("%","5")
        elif name=="desk":
            r["unit_b"] = "turn"
        else:
            r["unit_a"] = "%"
        if name in ("paths","desk"):
            for k in ("J","I","X","neff","n"):
                r[k+"_ref"] = r[k+"_full"]
        if name=="recovery":
            # The reference is a mean of draws of exactly this many cases.
            r["n_ref"] = r["n_windows"]
            r["sessions"] = r["tenor"]
            r.update(lookup[r["pair"],r["equity"],r["comparison"]])
        yield r


def emit(path, sections, facts, read):
    fields = ["group"]
    for s in sections:
        fields.extend(k for k in layout(s,facts[s])[0] if k not in fields)
    heading = [k for k in FIRST if k in fields] + [k for k in fields if k not in FIRST]
    if len(set(heading))!=len(fields):
        raise ValueError("Duplicate column name")
    total = 0
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(heading)
        for name in sections:
            for row in rows(name,facts[name],read):
                w.writerow([row.get(k,"") for k in heading])
                total += 1
    return total


def restore(legacy_only=False):
    """Verify hashes before installing each table. Never overwrite a different local CSV."""
    if ARCHIVE.exists():
        with zipfile.ZipFile(ARCHIVE) as z:
            _restore(z.read,legacy_only)
    else:
        # Also support a manually extracted bundle.
        _restore(lambda path:(ROOT/path).read_bytes(),legacy_only)


def _restore(read,legacy_only):
    info = json.loads(read("manifest_v2.json"))
    specs = json.loads(read("joint_tables.json"))
    with tempfile.TemporaryDirectory(prefix=".c08-",dir=ROOT) as folder:
        def install(name, expected, writer):
            dest = ROOT/(name+".csv")
            if dest.exists():
                if digest(dest)!=expected:
                    raise FileExistsError(f"Local {dest.name} differs from published bytes. Kept untouched.")
            else:
                tmp = Path(folder)/dest.name
                writer(tmp)
                if digest(tmp)!=expected:
                    raise ValueError("SHA-256 mismatch for "+dest.name)
                tmp.replace(dest)
            print("PASS",dest.name,expected,flush=True)
        for name in PACKED:
            path = ROOT/(name+".csv")
            raw = read(path.name)
            expected = info["grid_sha256"][name+".csv"]
            if sha256(raw).hexdigest()!=expected:
                raise ValueError("Corrupt "+path.name)
            install(name,expected,lambda dest:dest.write_bytes(raw))
        if legacy_only:
            return
        for name,path in SOURCES.items():
            if sha256(read(path)).hexdigest()!=specs["facts"][name]["sha256"]:
                raise ValueError("Corrupt "+path)
        for name,sections in TARGETS.items():
            install(name,specs["tables"][name]["sha256"],
                    lambda dest:emit(dest,sections,specs["facts"],read))


if __name__=="__main__":
    restore()
