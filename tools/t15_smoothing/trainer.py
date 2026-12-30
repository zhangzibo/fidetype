"""P14-27 static M4-13 preflight and model factory. No trainer import or launch.

In a separately approved integration replace only the build_torch_model
callable at train.py:354 with the returned factory. Preserve the surrounding
manual_seed, .to(dev), patch_model and optimizer calls. checkpoint.build
already applies the patch on CPU, so using it here would patch twice and
initialize on the wrong device. Never reuse the trainer's _EPOCHS cache
between inputs. Use a fresh run, no smoke overrides or historical output.

The caller authenticates the prepared bytes, known masks, even-index
val_select mapping and exact runtime joins before supplying metadata. Keep
the live TC and inputs immutable. A metadata pin cannot prove those joins,
device eligibility, nonfinite supervision, a compute cap or run authorization.
"""
import ast
from hashlib import sha1
import json

from . import checkpoint, paired, selection
from .comparison import ROOT, require

_BASE = ROOT / "experiments/2026-11-15-m4-13-long-train"


def _source(path, expected):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    require(sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == expected)
    return raw


def _recipe():
    raw = _source(_BASE / "train.py", "2fd3ce2fa185f1a002154674254aefac0f614a56")
    _source(ROOT / "tools/t15_smoothing/checkpoint.py", "940a339e5ee64c67b4c16f1a5188b440da55f3d1")
    _source(ROOT / "tools/t15_smoothing/comparison.py", "57d0fdc5c4ef70a5076eb960158a67aff461dfc8")
    _source(_BASE / "t15.py", "1afcaa237eb58f078094d7696789a5cdf8450718")
    _source(ROOT / "src/fidetype/decoders/lookahead_gru.py", "0b16616b0c814d8c88a586a636e44d4409a50c42")
    cfg = json.loads(_source(_BASE / "config.json", "18cabd5b577a3b961b73bf584502f6de4091cb9f"))
    require(cfg["runs"]["dedicated_0"]["lookahead_bins"] == 0
            and dict(cfg["model"], n_sessions=45) == checkpoint._CFG.to_dict())
    tc = cfg["train"]
    require(selection._digest(tc) == checkpoint._TRAIN and tc["sampler"] == "bucket")
    # Verify the actual call site and the clocks on either side of the update.
    nodes = {s.lineno: s for s in ast.walk(ast.parse(raw)) if isinstance(s, ast.stmt)}
    bucket = nodes[232].value.args[0].generators[0].iter
    require(ast.unparse(bucket) == ("batches(tr, TC['batch'], np.random.default_rng([TC['seed'], "
                                    "len(_EPOCHS)]), TC['max_batch_bins'])")
            and ast.unparse(nodes[240].value.elts[1]) == "np.random.default_rng([TC['seed'], 9, step])"
            and ast.unparse(nodes[204].iter) == "batches(items, 32, None, TC['max_batch_bins'])"
            and ast.unparse(nodes[326].value) == "max(1, int(round(total * TC['eval_fraction'])))"
            and ast.unparse(nodes[342]) == "va = T.load_part('val_select', args.limit_val)"
            and ast.unparse(nodes[353]) == "torch.manual_seed(TC['seed'])"
            and ast.unparse(nodes[354]) == "model = build_torch_model(cfg).to(dev)"
            and ast.unparse(nodes[355]) == "diff = patch_model(model)"
            and ast.unparse(nodes[436].value.test) == "TC['sampler'] == 'bucket'"
            and ast.unparse(nodes[436].value.body) == "bucket_batch(tr, state['step'])"
            and ast.unparse(nodes[441]) == "state['step'] += 1"
            and ast.unparse(nodes[450].test) == "state['step'] % eval_every == 0 or done"
            and ast.unparse(nodes[452]) == "ev = evaluate(model, va, dev, la)"
            and ast.unparse(nodes[460].test) == "ev['per'] < state['best_per']")
    every = max(1, round(tc["total_steps"] * tc["eval_fraction"]))
    steps = range(every, tc["total_steps"] + 1, every)
    require(steps == selection.STEPS and steps[-1] == tc["total_steps"])
    return tc


def input_digest(sessions, train, val_select):
    """Retain independently at preparation, never self-pin a proposed load.

    sessions is the ordered tuple of session names. Both partitions contain
    ordered (session index, prepared part index, bins, phones, payload SHA256)
    tuples for known rows from t15.load_part. Hashes cover the feature and
    target bytes in load order (C-order float16 then int64).
    Unknown rows can leave gaps in the prepared part indices.
    """
    return selection._digest(["P14-27-input-v1", sessions, train, val_select])


def preflight(smoothing, *, sessions, train, val_select, expected_sha256, train_config):
    """Bind the M4-13 factory to the verified arm, input order and live TC."""
    tc = _recipe()
    require(type(smoothing) is str and smoothing in ("causal", "centered"))
    require(type(train_config) is dict and selection._digest(train_config) == checkpoint._TRAIN)
    require(type(sessions) is tuple and len(sessions) == 45 and all(type(s) is str and s for s in sessions)
            and len(set(sessions)) == 45)
    for rows, count, cut in ((train, 8065, tc["random_cut_bins"]), (val_select, 722, 0)):
        require(type(rows) is tuple and len(rows) == count)
        previous = (-1, -1)
        for row in rows:
            require(type(row) is tuple and len(row) == 5)
            day, index, bins, phones, pin = row
            require(all(map(paired._integer, row[:4])) and day < 45 and previous < (day, index)
                    and paired._is_digest(pin) and phones > 0)
            # The original length filter precedes bucket sampling. Never
            # silently shrink the required cohort or filter validation rows.
            require(bins >= checkpoint._CFG.patch and
                    (not cut or checkpoint._CFG.n_steps(bins - cut) >= phones))
            previous = day, index
    require(len({r[0] for r in train}) == 45 and paired._is_digest(expected_sha256)
            and input_digest(sessions, train, val_select) == expected_sha256)

    def build_torch_model(cfg):
        require(type(cfg) is type(checkpoint._CFG)
                and selection._digest(cfg.to_dict()) == selection._digest(checkpoint._CFG.to_dict())
                and selection._digest(train_config) == checkpoint._TRAIN)
        return checkpoint._model(smoothing)

    return build_torch_model
