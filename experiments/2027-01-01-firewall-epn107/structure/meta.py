"""Parse the MCOS metadata blob: class names, the property names of each object, and the cell index of each
property. Prints class names, property-name sets and (for categorical objects) codes + category names only."""
import io, sys, struct
import numpy as np
import scipy.io as sio
from scipy.io.matlab._mio5 import MatFile5Reader
from collections import Counter

def load_cells(path):
    m = sio.loadmat(path, squeeze_me=False, struct_as_record=True)
    ws = m["__function_workspace__"].tobytes()
    hdr = b"MATLAB 5.0 MAT-file".ljust(116, b" ") + b"\x00" * 8 + b"\x00\x01" + ws[2:4]
    r = MatFile5Reader(io.BytesIO(hdr + ws[8:]), struct_as_record=True, squeeze_me=False)
    r.mat_stream.seek(0)
    r.initialize_read()
    r.mat_stream.seek(128)
    h, _ = r.read_var_header()
    v = r.read_var_array(h, process=True)
    return m, v[0, 0]["MCOS"][0]["_ObjectMetadata"].ravel()

def parse(blob):
    b = bytes(blob)
    ver, nstr = struct.unpack_from("<II", b, 0)
    offs = struct.unpack_from("<8I", b, 8)
    # strings from 40 to offs[0]
    raw = b[40:offs[0]].split(b"\x00")
    names = [s.decode("latin-1") for s in raw[:nstr]]
    cls = [struct.unpack_from("<4I", b, o) for o in range(offs[0], offs[1], 16)]
    objs = [struct.unpack_from("<6I", b, o) for o in range(offs[2], offs[3], 24)]
    def blocks(a, z):
        out, o = [], a
        while o < z:
            n, = struct.unpack_from("<I", b, o); o += 4
            props = [struct.unpack_from("<3I", b, o + 12 * i) for i in range(n)]
            o += 12 * n
            o += (8 - o % 8) % 8
            out.append(props)
        return out
    t1 = blocks(offs[1] + 8, offs[2]) if offs[2] > offs[1] + 8 else []
    t2 = blocks(offs[3] + 8, offs[4]) if offs[4] > offs[3] + 8 else []
    return ver, names, cls, objs, t1, t2

if __name__ == "__main__":
    m, cells = load_cells(sys.argv[1])
    ver, names, cls, objs, t1, t2 = parse(cells[0].ravel())
    print("version", ver, "n strings", len(names), "classes", [names[c[1] - 1] for c in cls[1:]])
    print("objects", len(objs) - 1, "type1 blocks", len(t1), "type2 blocks", len(t2))
    pn = Counter()
    for o in objs[1:]:
        cid, _, _, i1, i2, dep = o
        blk = t2[i2 - 1] if i2 else t1[i1 - 1]
        pn[(names[cls[cid][1] - 1], tuple(names[p[0] - 1] for p in blk))] += 1
    for k, v in pn.items():
        print(v, k)


def labels(path, off=2):
    """Per item gesture label (training, testing, sync) from the categorical objects. Returns the category list and
    the labels; reads no other object value."""
    m, cells = load_cells(path)
    ver, names, cls, objs, t1, t2 = parse(cells[0].ravel())
    def props(oid):
        cid, _, _, i1, i2, dep = objs[oid]
        blk = t2[i2 - 1] if i2 else t1[i1 - 1]
        return {names[p[0] - 1]: (p[1], p[2]) for p in blk}, names[cls[cid][1] - 1]
    u = m["userData"][0, 0]
    out, catlist = {}, None
    for part in ("training", "testing", "sync"):
        arr = u[part].ravel()
        labs = []
        for x in arr:
            if "gestureName" not in x[0, 0].dtype.names:
                labs.append("<hidden>")
                continue
            g = x[0, 0]["gestureName"]
            oid = int(np.asarray(g[0]["_ObjectMetadata"]).ravel()[4])
            pr, cn = props(oid)
            assert cn == "categorical"
            t, v = pr["codes"]; assert t == 1
            code = int(np.asarray(cells[v + off]).ravel()[0])
            t, v = pr["categoryNames"]; assert t == 1
            cats = [str(np.asarray(c).ravel()[0]) if np.asarray(c).size else "" for c in np.asarray(cells[v + off]).ravel()]
            catlist = catlist or cats
            labs.append(cats[code - 1] if 0 < code <= len(cats) else f"<undefined:{code}>")
        out[part] = labs
    return catlist, out
