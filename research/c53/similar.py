"""Print exact file copies, high-overlap file pairs and repeated source runs. No source text."""
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import PurePosixPath
from inventory import REV, git, objects

by_blob = defaultdict(list)
for item in git('ls-tree','-rz',REV).split(b'\0')[:-1]:
    h,p=item.split(b'\t',1)
    by_blob[h.split()[2]].append(p.decode())
exact = {path:blob for blob,paths in by_blob.items() for path in paths}
is_vendor = lambda p: p.startswith(('node_modules/','site/vendor/'))
is_sql = lambda p: p.endswith('.sql')
quot = lambda p: chr(96)+p+chr(96)
print('## Copies and similar files\n')
copies = [sorted(paths) for paths in by_blob.values() if len(paths)>1]
print(f'{sum(map(len,copies))} paths share {len(copies)} identical Git blobs. Includes empty files and licences. '
      'Identical content alone does not make two paths interchangeable.\n')
for group in sorted(copies):
    print('- '+', '.join(map(quot,group)))

# Compare non-empty text regardless of extension. Rare-first prefixes suffice for
# >=85% Jaccard: a qualifying pair must share a member of both prefixes.
texts,counts = {},Counter()
code = {}
for p,_,src in objects():
    lines = [(i,line.strip()) for i,line in enumerate(src.splitlines(),1) if line.strip()]
    atoms = {line for i,line in lines}
    if len(atoms)>=5:
        texts[p]=atoms
        counts.update(atoms)
    if PurePosixPath(p).suffix[1:] in 'py js mjs cjs ts gs mts cts sql cpp hpp sh yml css html append'.split():
        code[p] = [(i,s) for i,s in lines if len(s)>3 and not s.startswith(('# ','//','-- ','/*','* '))]

seen = defaultdict(list)
matches = []
for p,atoms in texts.items():
    keys = sorted(atoms,key=lambda s:(counts[s],s))[:1+len(atoms)*15//100]
    for q in set(q for s in keys for q in seen[s]):
        if exact[p]==exact[q]:continue
        b = texts[q]
        if min(len(atoms),len(b)) < .85*max(len(atoms),len(b)):continue
        common = len(atoms&b)
        overlap = common/(len(b)+len(atoms)-common)
        if overlap>=.85:
            matches.append((overlap,p,q))
    for s in keys:seen[s].append(p)
print(f'\n### Similar files ({len(matches)} pairs)\n')
print('Distinct blobs sharing at least 85% of the union of their distinct trimmed nonblank lines, minimum five such lines. '
      'Order and repeated lines do not affect this screen. Compressed JSON was expanded. Binaries are exact-match only.\n')
for fraction,p,q in sorted(matches,reverse=True):
    print(f'- {fraction:.1%} {quot(p)} and {quot(q)}')

# Every identical sequence of K substantive lines has an equal first K-tuple.
K=12
windows = defaultdict(list)
longest = {}
for p,lines in code.items():
    for i in range(len(lines)-K+1):
        key = tuple(s for _,s in lines[i:i+K])
        for q,j in windows[key]:
            if p==q or exact[p]==exact[q]:continue
            other=code[q]
            if i and j and lines[i-1][1]==other[j-1][1]:continue
            n=K
            while i+n<len(lines) and j+n<len(other) and lines[i+n][1]==other[j+n][1]:
                n+=1
            if n>longest.get((p,q),(0,))[0]:
                longest[p,q]=n,lines[i][0],other[j][0]
        windows[key].append((p,i))
groups = Counter()
show = []
for (p,q),(n,i,j) in longest.items():
    tag = 'vendor' if is_vendor(p) or is_vendor(q) else 'SQL' if is_sql(p) and is_sql(q) else 'other'
    groups[tag]+=1
    if tag=='other':show.append((n,p,i,q,j))
print(f'\n### Repeated code ({len(longest)} distinct file pairs)\n')
print('Twelve or more consecutive matching source lines after trimming, ignoring blanks, very short lines and common comment prefixes. '
      'Excludes byte-identical file pairs. This flags copied logic as well as standard scaffolding. '
      f"{groups['vendor']} pairs touch vendor files and {groups['SQL']} more are SQL pairs. "
      f"Longest matches for the remaining {groups['other']} follow (up to 40, one per pair). "
      'Read each pair before drawing conclusions. The script computes the full set.\n')
for n,p,i,q,j in sorted(show,reverse=True)[:40]:
    print(f'- {n} lines at {quot(p+":"+str(i))} and {quot(q+":"+str(j))}')
