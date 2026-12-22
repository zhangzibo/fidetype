"""Recreate only the registered test scores missing from the parent archives."""
import hashlib
import json

import numpy as np

from shift_inputs import aggregate, anchors, module
from shift_stats import Rows, near, require, same

MEMORY = "2026-12-21-ghost-mattered"
ONLINE = MEMORY + "-online"
LAPSE = "2026-12-21-ghost-attention-lapse"


def memory_scores(old, analysis, data):
    order = analysis._silent_order(data)
    suffix = order[:, 60:]
    label = data["lab"]
    require(np.isin(label[suffix], (old.R, old.F, old.K, old.NA)).all())
    scored = np.zeros(len(label), bool)
    scored[suffix] = np.isin(label[suffix], [old.R, old.F])
    y = np.zeros(len(label), int)
    y[scored] = label[scored] == old.R
    raw = np.concatenate([data[k][order] for k in ("A", "E")], axis=2).astype(float, copy=False)
    p, ab, _ = analysis._predict(old, data, order, raw, y, scored)["fixed60"]
    return Rows(p[scored], y[scored], ab[scored], data["person"][scored])


def mattered(ctx):
    old = module(MEMORY)
    analysis = module(ONLINE, "analysis")
    module(ONLINE).verify()
    old.DATA, old.RAW = ctx.root, ctx.root / "raw/ds009147"
    old.OUT = ctx.folder / "memory"
    old.OUT.mkdir()
    old.log = lambda _: None
    old.check_hashes()
    manifest = old.load_sha_list()
    subjects = sorted(p.name for p in old.RAW.glob("sub-*"))
    require(len(subjects) == 38)
    inputs = [f"{s}/eeg/{s}_task-productioneffect_{suffix}" for s in subjects
              for suffix in ("events.tsv", "eeg.vhdr", "eeg.eeg")]

    def recheck():
        old.check_hashes()
        same(subjects, sorted(p.name for p in old.RAW.glob("sub-*")))
        for name in inputs:
            old.checked(name, manifest)

    # load_all checks the frozen list as it reads. The new directory has no cache.
    data = old.load_all(manifest)
    ctx.bind("memory", [manifest[key] for key in inputs], recheck)
    rows = memory_scores(old, analysis, data)
    anchors(rows, aggregate(ONLINE)["metrics"]["models"]["fixed60"], 5)
    return rows


def completed(base):
    expected = {f"part-{i:02d}.npz" for i in range(56)}
    complete = []
    for folder in base.iterdir() if base.exists() else ():
        if folder.is_dir():
            parts = {p.name for p in folder.glob("part-*.npz")}
            if len(parts) >= 56:
                require(parts == expected)
                complete.append(folder)
    require(len(complete) <= 1)
    return complete[0] if complete else None


def part(ctx, path, i, signature):
    with ctx.npz(path) as z:
        require(z["index"].dtype.kind in "iu")
        same(z["index"], i)
        same(z["signature"], signature)
        return json.loads(str(z["counts"])), z["segments"], z["y"], z["x"]


def attention_inputs(ctx):
    from fidetype.ghost.detectors import attention

    parent = module(LAPSE)
    recording = module(LAPSE, "recordings")
    scoring = module(LAPSE, "scoring")
    require(recording.CHANNELS == attention.CHANNELS)
    ref = aggregate(LAPSE)
    prov = ref["provenance"]
    pin = json.loads((parent.HERE / "freeze.json").read_bytes())["data"]
    require(parent.code_hashes() == prov["sources_sha256_lf"]
            and pin["manifest_sha256"] == prov["manifest_sha256"])
    signature = hashlib.sha256(json.dumps(prov, sort_keys=True).encode()).hexdigest()
    root = ctx.root / "raw/attlapse/extracted/BIDS"
    paths = parent.verify_inputs(root, pin)
    events = sorted((p for p in paths if p.name.endswith("_events.tsv")), key=lambda p: p.name)
    names = np.array([p.name.split("_")[0] for p in events])
    require(len(paths) == 224 and len(names) == 56)
    same(names, np.unique(names))
    require({p.with_name(p.name.removesuffix("_events.tsv") + suffix) for p in events
             for suffix in pin["suffixes"]} == set(paths))
    strata, folds = scoring._folds(names)
    base = ctx.root / "derived" / LAPSE
    folder = completed(base)

    def recheck():
        require(completed(base) == folder and parent.verify_inputs(root, pin) == paths)

    ctx.bind("attention", pin["manifest_sha256"], recheck)
    rows = []
    for i, event in enumerate(events):
        if folder is None:
            row = parent.extract(event, recording.recording, attention.features)
        else:
            row = part(ctx, folder / f"part-{i:02d}.npz", i, signature)
        counts, seg, y, x = row
        n = len(y)
        require(n and y.shape == seg.shape == (n,) and y.dtype.kind in "biu"
                and np.isin(y, [0, 1]).all() and seg.dtype.kind in "iu"
                and 0 <= seg[0] and seg[-1] < 15 and (seg[1:] >= seg[:-1]).all()
                and x.shape == (n, 92) and x.dtype == np.float64 and np.isfinite(x).all()
                and n + sum(counts[k] for k in parent.REASONS) == counts["complete"])
        rows.append(row)
    require(all(parent.stamp(p) == stamp for p, stamp in paths.items()))
    require(ref["data_gate"]["pass"] and parent.data_report(rows) == ref["data_gate"])
    sizes = np.array([len(y) for _, _, y, _ in rows])
    person = np.repeat(np.arange(56), sizes)
    y = np.concatenate([r[2] for r in rows])
    x = np.concatenate([r[3] for r in rows])
    cases = np.bincount(person, weights=y)
    groups = strata[(cases >= 10) & (sizes - cases >= 10)]
    a = ref["analysis"]
    by_prefix = {k: int((groups == k).sum()) for k in "PT"}
    require(a["eligibility_pass"] and a["status"] == "scored"
            and a["eligible"] == len(groups) >= 36
            and a["eligible_by_prefix"] == by_prefix and min(by_prefix.values()) >= 14)
    return attention.AttentionDetector, person, folds, x, y, a


def forecast(inputs, arm):
    detector, person, folds, x, y, ref = inputs
    same(np.sort(folds), np.repeat(np.arange(7), 8))
    assignment = folds[person]
    p = np.full(len(y), np.nan)
    ab = np.zeros(len(y), bool)
    x = x[:, :28 if arm == 6 else 92]
    for k in range(7):
        test, cal = assignment == k, assignment == (k + 1) % 7
        fit = ~(test | cal)
        require(np.unique(y[fit]).size == np.unique(y[cal]).size == 2)
        fitted = detector.fit(x[fit], y[fit], x[cal], y[cal])
        near(fitted.threshold, y[fit].mean(), 0.)
        require(0 <= fitted.abstain_band <= 1)
        q = fitted.probabilities(x[test])
        require(q.shape == (int(test.sum()),))
        p[test] = q
        ab[test] = np.abs(q - fitted.threshold) < fitted.abstain_band
    rows = Rows(p, y, ab, person)
    anchors(rows, ref, arm)
    return rows
