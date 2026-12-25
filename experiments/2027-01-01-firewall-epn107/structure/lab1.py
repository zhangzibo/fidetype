import sys, re
from itertools import groupby
sys.path.insert(0, sys.argv[2])
import meta
cats, out = meta.labels(sys.argv[1])
ok = all(re.fullmatch(r"[A-Za-z]{1,20}", c) for c in cats if c)
print("categories", cats if ok else "(non-gesture strings present; not printed)")
for k, v in out.items():
    print(k, [(g, len(list(r))) for g, r in groupby(v)])
