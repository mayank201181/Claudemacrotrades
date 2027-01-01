"""Optional independent replay comparison. Supply the second out directory."""
from pathlib import Path
import hashlib,sys,csv
base=Path(__file__).resolve().parents[1]
other=Path(sys.argv[1]).resolve()
assert base!=other
files=sorted(p for p in base.iterdir() if p.is_file() and p.name not in {
    'freeze_B.sha256','frozen_B.md','freeze_H4.sha256','frozen_H4.md','last_message.txt',
    'manifest.sha256','replay_check.csv','hour_sources.csv','prior_research.csv'})
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
rows=[(p.name,digest(p),digest(other/p.name)) for p in files]
assert all(a==b for f,a,b in rows),[f for f,a,b in rows if a!=b]
with (base/'replay_check.csv').open('w') as out:
    w=csv.writer(out)
    w.writerow(['file','original_sha256','replay_sha256'])
    w.writerows(rows)
print('identical',len(rows))
