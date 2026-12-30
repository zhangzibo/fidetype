"""Generated in-memory records only. Exercise both curator procedures separately."""
from hashlib import sha256
from io import StringIO
from itertools import combinations
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.precision_transfer import counterbalanced as cb

_path = sys.path.copy()
try:
    sys.path.insert(0, str(ROOT / "experiments/2026-12-07-precision-transfer"))
    import fit_counterbalanced as old
    import run_counterbalanced as curator
finally:
    sys.path[:] = _path


def pin(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def rule(library, **changes):
    return pin(dict(library=library, max_epochs=120, patience=20,
                    checkpoint="strictly-lower-pooled-greedy-PER",
                    beta="maximum-visible-sentence-exact-count") | changes)


class Memory:
    def __init__(self, bundle, name):
        self.bundle, self.name = bundle, name

    def __truediv__(self, part):
        return Memory(self.bundle, self.name + "/" + part)

    def open(self, *, encoding):
        assert encoding == "utf-8"
        self.bundle.reads.append(self.name)
        if self.name not in self.bundle.files:
            raise FileNotFoundError("private-marker")
        value = self.bundle.files[self.name]
        return StringIO(value if isinstance(value, str) else json.dumps(value))


GRID = ("0", "0.5", "1", "2")


def path(arm, item, candidate):
    return f"evidence_{arm}/{item}/{candidate}.json"


def generated(winners=(("0.5", "2"), ("1", "2")), *, historical=False, horizon=22):
    epochs = [dict(checkpoint=pin(i), artifacts={w: pin([i, w]) for w in reversed(GRID)})
              for i in range(horizon)]
    library = dict(training=pin("training"), epochs=epochs)
    proc = rule(library) if historical else rule(library, beta_tie="lowest-weight")
    assignment, settings = {}, {}
    for role in ("x", "y", "untouched"):
        settings[role] = {k: pin(k) for k in ("population", "decoder", "partition", "loss", "score", "gate")}
        settings[role]["role"] = pin(role)
        assignment[role] = []
        for j in range(2):
            ids = [pin([role, j, i]) for i in range(2)]
            assignment[role].append(dict(block=pin(["block", j]), ids=ids, roster=pin(ids)))
    reg = dict(registration=pin("registration"), assignment=pin(assignment), procedure=proc, settings=settings)
    files = dict(settings=reg, assignment=assignment, library=library)
    b = SimpleNamespace(files=files, reads=[], expected={}, packets={}, roots={}, ids={}, requested=[])
    for arm, tied in zip(("a", "b"), winners, strict=True):
        packet = files["packet_" + arm] = b.packets[arm] = curator.prepare(assignment, arm)
        ids = b.ids[arm] = sum(packet["visible_ids"], [])
        chosen = 0 if arm == "a" else 1
        b.roots[arm] = Memory(b, "evidence_" + arm)
        for j, epoch in enumerate(epochs[:chosen + 21]):
            for i, item in enumerate(ids):
                # B improves by pooled edits at epoch 2 despite a worse mean item PER.
                edits = 0 if arm == "a" else (3 * (i == 0) if not j else 2 * (i == 1))
                key = path(arm, item, epoch["checkpoint"])
                files[key] = dict(item=item, candidate=epoch["checkpoint"], phones=30 if not i else 2, edits=edits)
                b.requested.append(key)
        artifacts = epochs[chosen]["artifacts"]
        for w in GRID:
            for i, item in enumerate(ids):
                key = path(arm, item, artifacts[w])
                files[key] = dict(item=item, candidate=artifacts[w], exact=w in tied and i < 2)
                b.requested.append(key)
        winner = artifacts[min(tied or GRID, key=float)]
        b.expected[arm] = dict(procedure=proc, artifact=winner, visible_ids=packet["visible_ids"])
        binding = pin(dict(procedure=proc, artifact=winner, visible_rosters=packet["visible_rosters"]))
        scored = files["scored_" + arm] = dict(registration=reg["registration"], arm=arm, assessments={})
        for role, blocks in assignment.items():
            rows = []
            for block in blocks:
                decisions = [dict(id=item, score=.99, gate=True, wrong=arm == "b", alarm_clear=True)
                             for item in block["ids"]]
                rows.append(dict(block=block["block"], artifact=winner, threshold=.99, decisions=decisions))
            scored["assessments"][role] = dict(settings=dict(settings[role], selection=binding), blocks=rows)
    b.args = SimpleNamespace(**{k: Memory(b, k) for k in files if "/" not in k},
                             evidence_a=b.roots["a"], evidence_b=b.roots["b"])
    return b


@pytest.mark.parametrize("tied", [s for n in range(5) for s in combinations(GRID, n)])
def test_every_maximum_set_and_zero_hits(tied):
    b = generated((tied, tuple(reversed(tied))))
    assert cb.fit_pair(b.files["library"], b.packets, b.roots) == b.expected
    assert b.reads == b.requested  # only assigned IDs, through each stop, then all four chosen routes


@pytest.mark.parametrize("arm", ["a", "b"])
def test_pooled_sentence_counts_across_blocks(arm):
    b = generated((("1",), ("1",)))
    epoch = b.files["library"]["epochs"][int(arm == "b")]
    # First block alone favors zero. Full visible counts are 2, 1, 3, 3.
    for weight, hits in zip(GRID, ("1100", "0001", "1011", "0111"), strict=True):
        for item, hit in zip(b.ids[arm], hits, strict=True):
            b.files[path(arm, item, epoch["artifacts"][weight])]["exact"] = hit == "1"
    assert cb.fit_pair(b.files["library"], b.packets, b.roots) == b.expected
    assert cb.run(b.args)["pooled"]["assessments"]["untouched"]["items"] == 4


@pytest.mark.parametrize("fault", ["overlap", "repeat", "budgets", "roster", "grid", "digest", "horizon"])
def test_fitter_preflight_without_candidate_access(fault):
    b = generated()
    lib = b.files["library"]
    packet = b.packets["b"]
    blocks = packet["visible_ids"]
    if fault == "overlap":
        blocks[0][0] = b.ids["a"][0]
    elif fault == "repeat":
        blocks[1][0] = blocks[0][0]
    elif fault == "budgets":
        blocks[0].append(blocks[1].pop())  # same total, different matched budgets
    elif fault == "grid":
        lib["epochs"][-1]["artifacts"].pop("0.5")
    elif fault == "digest":
        lib["epochs"][0]["checkpoint"] = "../invalid"
    elif fault == "horizon":
        lib["epochs"] *= 6
    packet["visible_rosters"] = list(map(pin, blocks))
    if fault == "roster":
        blocks[-1].reverse()
    with pytest.raises(ValueError):
        cb.fit_pair(lib, b.packets, b.roots)
    assert b.reads == []


def test_curator_consumes_both_ties_and_exports_no_items():
    b = generated()
    report = cb.run(b.args)
    assert [k for k in b.reads if k.startswith("evidence_")] == b.requested
    assert b.reads[-2:] == ["scored_a", "scored_b"]
    assert len(report["per_block"]) == 2
    for role, blocks in b.files["assignment"].items():
        assert report["pooled"]["assessments"][role]["common"] == 4
        assert report["pooled"]["assessments"][role]["common_error_difference"] == 1
        assert all(item not in json.dumps(report) for block in blocks for item in block["ids"])
    with pytest.raises(old.PendingSelection):
        old.fit_pair(b.files["library"], b.packets, b.roots)


def test_unique_winners_same_artifacts_new_procedure_and_scoring_bindings():
    unique = (("2",), ("0.5",))
    b, prior = generated(unique), generated(unique, historical=True)
    pair = cb.fit_pair(b.files["library"], b.packets, b.roots)
    original = old.fit_pair(prior.files["library"], prior.packets, prior.roots)
    assert pair == b.expected and original == prior.expected
    for arm in cb.ARMS:
        assert pair[arm]["artifact"] == original[arm]["artifact"]
        assert pair[arm]["procedure"] != original[arm]["procedure"]
    assert cb.run(b.args) == curator.run(prior.args)
    for runner, bundle in ((cb.run, prior), (curator.run, b)):
        bundle.reads.clear()
        with pytest.raises(ValueError, match="procedure"):
            runner(bundle.args)
        assert not any(k.startswith(("evidence_", "scored_")) for k in bundle.reads)


@pytest.mark.parametrize("arm", ["a", "b"])
def test_stale_scored_binding_even_for_unique_winners(arm):
    unique = (("0",), ("1",))
    b = generated(unique)
    name = "scored_" + arm
    b.files[name] = generated(unique, historical=True).files[name]
    with pytest.raises(ValueError, match="settings"):
        cb.run(b.args)


@pytest.mark.parametrize("fault", ["legacy", "higher", "patience", "training", "unused_epoch", "packet", "assignment"])
def test_substitution_before_any_lookup(fault):
    b = generated(horizon=23)
    lib, reg = b.files["library"], b.files["settings"]
    if fault == "legacy":
        reg["procedure"] = rule(lib)
    elif fault == "higher":
        reg["procedure"] = rule(lib, beta_tie="highest-weight")
    elif fault == "patience":
        reg["procedure"] = rule(lib, beta_tie="lowest-weight", patience=21)
    elif fault == "training":
        lib["training"] = pin("changed")
    elif fault == "unused_epoch":
        lib["epochs"][-1]["checkpoint"] = pin("changed")
    elif fault == "packet":
        b.files["packet_a"] = b.files["packet_b"]
    else:
        reg["assignment"] = pin("changed")
    with pytest.raises(ValueError):
        cb.run(b.args)
    assert not any(k.startswith(("evidence_", "scored_")) for k in b.reads)


@pytest.mark.parametrize("arm", ["a", "b"])
@pytest.mark.parametrize("fault", ["boolean_edits", "phones", "negative", "missing", "exact", "item",
                                   "candidate", "duplicate", "extra"])
def test_ties_never_mask_bad_evidence(arm, fault, capsys):
    b = generated()
    keys = [k for k in b.requested if k.startswith("evidence_" + arm)]
    last = b.files[keys[-1]]
    if fault == "boolean_edits":
        b.files[keys[0]]["edits"] = False
    elif fault == "phones":
        b.files[keys[4]]["phones"] += 1
    elif fault == "negative":
        b.files[keys[0]]["edits"] = -1
    elif fault == "missing":
        del b.files[keys[-1]]
    elif fault == "exact":
        last["exact"] = 1
    elif fault in ("item", "candidate"):
        last[fault] = pin("other")
    elif fault == "duplicate":
        b.files[keys[-1]] = json.dumps(last)[:-1] + ', "exact": true}'
    else:
        last["extra"] = "private-marker"
    with pytest.raises(ValueError) as exc:
        cb.run(b.args)
    assert "private-marker" not in str(exc.value) and not any(k.startswith("scored_") for k in b.reads)
    assert capsys.readouterr() == ("", "")


def test_incomplete_second_history_blocks_both():
    b = generated(horizon=21)
    with pytest.raises(ValueError, match="stopping"):
        cb.run(b.args)
    assert not any(k.startswith("scored_") for k in b.reads)


def test_strict_improvement_through_120_and_zero_reference_floor():
    b = generated(horizon=120)
    lib = b.files["library"]
    for arm, ids in b.ids.items():
        for j, epoch in enumerate(lib["epochs"]):
            key = epoch["checkpoint"]
            for item in ids:
                b.files[path(arm, item, key)] = dict(item=item, candidate=key, phones=0, edits=120-j)
        for beta, key in epoch["artifacts"].items():
            for item in ids:
                b.files[path(arm, item, key)] = dict(item=item, candidate=key, exact=beta in ("1", "2"))
    pair = cb.fit_pair(lib, b.packets, b.roots)
    assert all(s["artifact"] == lib["epochs"][-1]["artifacts"]["1"] for s in pair.values())
    assert len(b.reads) == 2 * 4 * (120 + 4)


@pytest.mark.parametrize("fault", ["arm", "registration", "block", "artifact", "decision", "loss", "role"])
def test_curator_preserves_assessment_checks(fault):
    b = generated()
    scored = b.files["scored_b"]
    assessment = scored["assessments"]["untouched"]
    block = assessment["blocks"][-1]
    if fault in ("arm", "registration"):
        scored[fault] = pin("other")
    elif fault in ("block", "artifact"):
        block[fault] = pin("other")
    elif fault == "decision":
        block["decisions"].reverse()
    elif fault == "loss":
        block["decisions"][0]["wrong"] = None
    else:
        assessment["settings"]["role"] = pin("other")
    with pytest.raises(ValueError):
        cb.run(b.args)
