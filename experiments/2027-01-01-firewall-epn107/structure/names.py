"""Field NAMES only (no values) of one EMG-EPN-107 userData.mat. Prints the MAT header version, then the struct
tree: name, type and shape (never a value). Personal fields are not descended into for values."""
import sys
import numpy as np
import scipy.io as sio
path = sys.argv[1]
with open(path, "rb") as fh:
    head = fh.read(128)
print("header:", head[:10].decode("ascii", "replace"), "v7.3/HDF5" if b"MATLAB 7.3" in head else "v5-v7")
m = sio.loadmat(path, squeeze_me=True, struct_as_record=False)
def tree(o, name, depth, maxd=4):
    pad = "  " * depth
    if hasattr(o, "_fieldnames"):
        print(f"{pad}{name}: struct")
        if depth < maxd:
            for f in o._fieldnames:
                tree(getattr(o, f), f, depth + 1, maxd)
    elif isinstance(o, np.ndarray) and o.dtype == object:
        print(f"{pad}{name}: object array shape {o.shape}")
        if o.size and depth < maxd:
            tree(o.flat[0], name + "[0]", depth + 1, maxd)
    elif isinstance(o, np.ndarray):
        print(f"{pad}{name}: ndarray {o.dtype} shape {o.shape}")
    else:
        print(f"{pad}{name}: {type(o).__name__}")
for k in m:
    if not k.startswith("__"):
        tree(m[k], k, 0)
