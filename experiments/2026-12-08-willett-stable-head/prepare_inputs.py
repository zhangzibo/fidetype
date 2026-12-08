"""Private CPU preflight. Reconcile the retained E1a cache with independently pinned originals."""

import argparse
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "src"))

import numpy as np

from inputs import CACHE, E_PATH, I_PATH, SALT, STUDY, digest, e1, file_hash, read, snapshot, verify
from state import write


def reconcile(root, raw, pins, decode):
    hashes = {k: file_hash(root / k) for k in (I_PATH, E_PATH)}
    if hashes != pins["checkpoint_sha256"]:
        raise ValueError("historical checkpoint provenance differs")
    def cached(name):
        key = CACHE + "/" + name
        data = (root / key).read_bytes()
        hashes[key] = hashlib.sha256(data).hexdigest()
        return data
    meta, splits = json.loads(cached("meta.json")), json.loads(cached("splits.json"))
    if e1.make_splits(meta, SALT) != splits:
        raise ValueError("retained split differs from historical recipe")
    actual = sorted(p for p in raw.glob("t5.*/sentences.mat") if p.is_file())
    if not actual or set(pins["session_sha256"]) != {p.parent.name for p in actual}:
        raise ValueError("original source roster differs")
    cursor = 0
    test = set(splits["test"])
    private = root / "p15-62-admission"
    private.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="preflight-", dir=private) as scratch, np.load(
            io.BytesIO(cached("norm.npz")), allow_pickle=False) as stats:
        # The historical reader calls loadmat(str(path)). Give it a fresh private filename
        # containing the verified bytes, never the original name which could be replaced.
        source = Path(scratch) / "sentences.mat"
        for session, path in enumerate(actual):
            source.write_bytes(snapshot(path, pins["session_sha256"][path.parent.name]))
            rows = decode(source)
            source.unlink()
            with np.load(io.BytesIO(cached(f"sess{session}.npz")), allow_pickle=False) as z:
                data, off = z["x"], z["off"]
            if (len(off) != len(rows) + 1 or off[0] != 0 or off[-1] != len(data)
                    or data.dtype != np.uint8 or data.shape[1:] != (e1.N_W,)):
                raise ValueError("cached session layout mismatch")
            norm_rows = []
            for row, original in enumerate(rows):
                signal = original["x"]
                valid = (not original["excluded"] and bool(original["text"])
                         and all(ch in e1.TOK for ch in original["text"]))
                expected = {k: original[k] for k in ("block", "trial", "n_write", "cond", "text")}
                expected.update(session=session, session_name=path.parent.name, row=row, ok=valid, T=len(signal))
                if cursor >= len(meta) or meta[cursor] != expected or not np.array_equal(signal, data[off[row]:off[row+1]]):
                    raise ValueError("cached example differs from original")
                if valid and cursor not in test:
                    norm_rows.append(signal)
                cursor += 1
            values = np.concatenate(norm_rows).astype(np.float64)
            if (not np.array_equal(stats["mean"][session], values.mean(0).astype(np.float32))
                    or not np.array_equal(stats["std"][session], np.maximum(values.std(0), 0.1).astype(np.float32))):
                raise ValueError("cached normalization differs from original")
        if len(stats["mean"]) != len(actual) or len(stats["std"]) != len(actual) or cursor != len(meta):
            raise ValueError("unmatched cache rows or sessions")
    cached("DONE.json")
    order = {p: [(meta[i]["session_name"], meta[i]["block"], meta[i]["trial"]) for i in splits[p]]
             for p in ("pool", "val", "test")}
    return {"format": 1, "study": STUDY, "generated": False, "sha256": hashes,
            "order_sha256": digest(order), "vocab_sha256": digest(e1.VOCAB),
            "original_evidence_sha256": digest(pins)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trusted-pins", required=True, type=Path)
    args = parser.parse_args()
    base = Path.home() / "bci-data"
    root = base / "derived"
    raw = base / "raw/willett-handwriting/extracted/handwritingBCIData/Datasets"
    receipt = reconcile(root, raw, read(args.trusted_pins), e1.load_willett_session)
    path = root / "p15-62-admission" / "inputs.json"
    # Never replace accepted evidence, even before the first training attempt.
    path.parent.mkdir(exist_ok=True)
    from state import exclusive
    with exclusive(path.parent):
        if path.exists() and read(path) != receipt:
            raise ValueError("conflicting private admission receipt")
        # Validate the full registered counts and loader before publishing the receipt.
        verify(root, False, receipt)
        write(path, receipt)
    print("Verified source-bound private inputs.")


if __name__ == "__main__":
    main()

