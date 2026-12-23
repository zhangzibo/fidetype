"""Read only T15 validation references and the corresponding archived L0 frames."""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import h5py
import numpy as np

from fidetype.adapters import b2t25
from fidetype.benchmark import hallucination as hb

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
ARCHIVE = "brain-to-text-25/neural/t15_copyTask_neuralData.zip"
PREP = EXP / "2026-11-13-m4-01-02-lookahead"
SPLIT = EXP.parent / "src/fidetype/benchmark/splits/halluc-v0.1/b2t25-t15-val-eval.json"
PARTS = {"cal": "val_select", "held": "val_eval"}
COUNTS = {"val_select": 722, "val_eval": 701}
WORDS = 4675


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_bytes())


def labels(val, session, phonemize, eligible):
    """The original prep sorted group names before splitting and removing OOVs."""
    keys = sorted(val.keys())
    for parity, part in enumerate(PARTS.values()):
        selected = keys[parity::2]
        n = session["n_" + part]
        require(len(selected) == n, "validation membership")
        identities = [f"{session['session']}|{part}|{i}|L0" for i in range(n)]
        kept = [(key, identity) for key, identity in zip(selected, identities) if identity in eligible[part]]
        require(len(kept) == n - session["n_" + part + "_oov"], "split and decoder disagree")
        for key, identity in kept:
            require(isinstance(val.get(key, getlink=True), h5py.HardLink), "external group")
            group = val[key]
            require(isinstance(group, h5py.Group), "expected trial group")
            label = group.attrs["sentence_label"]
            if isinstance(label, bytes):
                label = label.decode("utf-8")
            require(isinstance(label, str), "invalid validation label")
            truth = b2t25.normalize_words(label)
            phones, known = phonemize(truth)
            require(known and phones and truth, "reference dictionary mismatch")
            yield part, identity, truth, b2t25.phonemes_to_symbols(phones)


def references(archive, roster, phonemize, eligible):
    names = [row["session"] for row in roster]
    require(names == sorted(set(names)), "roster order")
    members = {}
    for entry in archive.infolist():
        path = PurePosixPath(entry.filename)
        name = path.parent.name
        if path.name == "data_val.hdf5" and name in names:
            require(name not in members and entry.file_size <= 512 * 1024**2, "invalid validation member")
            members[name] = entry
    rows = {part: [] for part in PARTS.values()}
    for session in roster:
        if not (session["n_val_select"] or session["n_val_eval"]):
            continue
        s = session["session"]
        # Only open the named validation member. Never dereference input_features.
        with io.BytesIO(archive.read(members[s])) as buf, h5py.File(buf, "r") as val:
            for part, key, t, ph in labels(val, session, phonemize, eligible):
                rows[part].append((key, t, ph))
    return rows


def frames(path, part, refs):
    keys, ts, ph = map(list, zip(*refs))
    with np.load(path, allow_pickle=False) as z:
        selected = [k for k in z.files if f"|{part}|" in k]
        require(len(keys) == len(selected) == len(set(keys)) and set(selected) == set(keys),
                "L0 validation keys")
        xs = [z[k] for k in keys]
    require(all(x.dtype == np.float32 and x.ndim == 2 and x.shape[1] == 41 and len(x) and np.isfinite(x).all()
                and np.allclose(np.exp(x).sum(1), 1, atol=0.003) for x in xs), "invalid log probabilities")
    return xs, ts, ph, keys


def metadata(meta, source, part, sha):
    expected = "m4-12-fixed0" if source == "m4-12" else "m4-13-long0"
    require(meta["run"] == expected and meta["checkpoint_sha256"] == sha
            and meta["lookahead_bins"] == [0] and meta.get("limit") in (None, 0), "decoder identity")
    if source == "m4-12" and part == "val_select":
        require(meta["parts"] == COUNTS, "calibration counts")
    else:
        require(meta["n_items"] == COUNTS[part] and meta.get("part", "val_eval") == part,
                "decoder split")
    if part == "val_eval":
        require(meta["which"] == "dedicated_0", "wrong decoder")


def roster_keys(common, provenance):
    eligible = {}
    for source in ("m4-12", "m4-13"):
        src = common.SOURCES[source]
        if source == "m4-13":
            require(src["held"].parent == common.M413_OWN, "fallback disabled")
        prov = provenance if source == "m4-12" else provenance[source]
        for role, part in PARTS.items():
            meta = read(src[role + "_meta"])
            metadata(meta, source, part, prov[role]["checkpoint_sha256"])
            with np.load(src[role], allow_pickle=False) as archive:
                keys = [k for k in archive.files if f"|{part}|" in k]
            require(len(keys) == len(set(keys)) == COUNTS[part]
                    and all(k.endswith("|L0") for k in keys)
                    and eligible.setdefault(part, set(keys)) == set(keys), "archive roster mismatch")
    return eligible


def project(common, t15):
    require(common.DATA_ROOT.resolve() == ROOT.resolve(), "root mismatch")
    provenance = read(EXP / "2026-11-17-p15-03-f1-m4-13/results/results.json")["provenance"]
    eligible = roster_keys(common, provenance)
    roster = read(PREP / "results/prep.json")["sessions"]
    split = read(SPLIT)
    # Calibration has no OOVs. The public benchmark lists the three held-out
    # exclusions. No private session metadata or feature NPZ is needed.
    select = {f"{s['session']}|val_select|{i}|L0" for s in roster for i in range(s["n_val_select"])}
    ids = [trial for trial, _ in hb.ids_from_rule(split)]
    held = [trial.replace("|val|", "|val_eval|") + "|L0" for trial in ids]
    require(select == eligible["val_select"] and set(held) == eligible["val_eval"], "public split mismatch")
    cmu = t15.load_cmudict(t15.CONFIG["cmudict"])
    with ZipFile(ROOT / ARCHIVE) as archive:
        refs = references(archive, roster, lambda text: t15.phonemize(text, cmu), eligible)
    require({p: len(rows) for p, rows in refs.items()} == COUNTS, "validation counts")
    data = {}
    digest = hashlib.sha256(json.dumps(refs).encode())
    for source in ("m4-12", "m4-13"):
        src = common.SOURCES[source]
        pair = []
        for role, part in PARTS.items():
            pair.append(frames(src[role], part, refs[part]))
            for x in pair[-1][0]:
                digest.update(len(x).to_bytes(8, "little"))
                digest.update(np.ascontiguousarray(x))
        data[source] = tuple(pair)
    xs, ts, _, keys = data["m4-12"][1]
    controls = hb.make_controls(xs, ts, seed=0, n_null=300, vocab_size=41)
    require(keys == held and sum(len(t.split()) for t in ts) == WORDS
            and not hb.verify_split(split, ids, ts, controls), "benchmark split or control mismatch")
    return data, ids, controls, digest.hexdigest()
