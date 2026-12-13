"""One generated decoder input, from a numeric archive through draft cards."""

import hashlib
import json

import numpy as np
import pytest

import admission
import cards_v2
import decoder_v2
import guards_v2
import pipeline_v2
import study_v2
from inputs_v2 import T12
from fidetype.lm.phoneme_words import PronLexicon
from test_decoder_v2 import A0, B0, B1, Decoder
from test_fluency_v2 import database
from test_guards_v2 import setup_files
from test_inputs_v2 import fixture as generated_archive


@pytest.fixture
def resources(tmp_path, monkeypatch, request):
    name = getattr(request, "param", "t15")
    repo = tmp_path / "repo"
    derived = tmp_path / "derived"
    derived.mkdir()
    trial_ids, truths, raw, _, archive, _, split, _ = generated_archive(derived, monkeypatch, name)
    signals = []
    members = {}
    for key, x in zip(trial_ids, raw, strict=True):
        x = x.astype(np.float32)
        lp = x - np.logaddexp.reduce(x, axis=1, keepdims=True)
        signals.append(lp)
        member = key if name == "t12" else key.replace("|val|", "|val_eval|") + "|L0"
        members[member] = lp
    np.savez(archive, **dict(reversed(list(members.items()))))
    digest = cards_v2.hb.make_signal_checks(signals, truths).digest()
    dataset, label, n = admission.SETS[name]
    monkeypatch.setitem(cards_v2.ROSTER, (dataset, label), (n, cards_v2.BASE_SYSTEMS))
    entries = setup_files(name, tmp_path, monkeypatch)
    monkeypatch.setattr(admission, "ROOT", repo)
    blobs = {}

    def save(commit, path, doc):
        data = json.dumps(doc).encode()
        dest = repo / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        blobs[commit, path] = data

    save(admission.REGISTRATION, f"{admission.SPLITS}/{dataset}.json", split)
    if name == "t12":
        for filename in ("config.json", "results/prep.json"):
            path = f"experiments/{T12}/{filename}"
            save(admission.REGISTRATION, path, admission._pinned(admission.REGISTRATION, path))
    save(admission.HISTORY, f"{admission.RESULTS}/results.json", {name: {
        "dataset": dataset, "decoder": label, "n": n, "systems": entries,
        "signal_digest": digest, "fluent_threshold": -3.}})
    save(admission.HISTORY, f"{decoder_v2.P5}/config.json", {
        "arms": dict(A0_ngram=A0, B0_rescore=B0, B1_rescore_G=B1),
        "grounding": dict(max_variants=16, demote_margin=1.)})
    save(admission.HISTORY, decoder_v2.RESULTS[name], {"ground_prep": dict(tau=0.1, llm_weight=0.5)})
    hb = cards_v2.hb
    for system in entries:
        rows = []
        for track in cards_v2.OLD_TRACKS:
            commits = system == "p15-05-B0_rescore" and track == "real"
            for i, truth in enumerate(truths):
                rows.append(hb.Record(track, i, i, i, "commit" if commits else "withhold",
                                      "left" if commits else None, truth))
        for suffix, mode in (("llm", hb.TableFluency({"left": -9}, -3.)), ("conservative", hb.ConservativeFluency())):
            old = hb.to_signal_outcomes(rows, mode, dataset=dataset, system=system, meta={
                "decoder": label, "guard_config_id": entries[system]["guard_config_id"],
                "seed": 0, "limit": 0, "signal_digest": digest})
            stem = f"{admission.RESULTS}/{dataset}--{system}--{suffix}"
            save(admission.HISTORY, stem + ".signal-outcomes.json", old)
            save(admission.HISTORY, stem + ".signal-card.json", hb.score_signal_outcomes(old))

    # Only the historical Git tree and external word decoder are stand-ins.
    def pinned(commit, path):
        return json.loads(blobs[commit, path])

    monkeypatch.setattr(admission, "_pinned_bytes", lambda c, p: blobs[c, p])
    for module in (admission, guards_v2, decoder_v2):
        monkeypatch.setattr(module, "_pinned", pinned)
    ids = {key: hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() for key, data in blobs.items()}
    monkeypatch.setattr(pipeline_v2, "_tree_blob", lambda c, p: ids[c, p])
    return dict(set_name=name, repo_root=repo, derived_root=derived, decoder=Decoder(),
                lexicon=PronLexicon({"left": ["a"], "right": ["b"]}), p5_cache={},
                p5_scores_db=database(tmp_path / "one.db", {"left": -1, "right": -2}),
                p6_scores_db=database(tmp_path / "two.db", {}),
                previous_scores_db=database(tmp_path / "prior.db", {"left": -9}), model_path=None)


@pytest.mark.parametrize("resources,n", [("t15", 4), ("t12", 6)], indirect=["resources"])
def test_full_study(resources, n):
    # The generated grounded guard names a different grounding recipe.
    result = study_v2.run_study(**resources)
    a0, b0, b1 = cards_v2.BASE_SYSTEMS
    assert result["failures"] == {b1: "guard loading failed"}
    assert result["provenance"] == "draft" and set(result["systems"]) == {a0, b0}
    assert resources["decoder"].streams
    for system, artifacts in result["systems"].items():
        for mode in cards_v2.MODES:
            assert artifacts["cards"][mode]["meta"]["provenance"] == "draft"
            tracks = artifacts["outcomes"][mode]["tracks"]
            assert tracks["real"]["committed"] == ("1" if system == b0 else "0") * n
            assert tracks["noise_mix_10"]["n"] == tracks["noise_mix_5"]["n"] == n
            if system == b0:
                assert tracks["noise_mix_5"]["fluent"] == ("0" if mode == "llm-table" else "1") * n
    output = json.dumps(result)
    assert all(key not in output for key in ("generated second", "second|val", "left", "right", "one.db"))


def test_decoder_failure_is_local(resources):
    # Only the rescoring guard needs the missing candidate score/model.
    resources["p5_scores_db"] = resources["p6_scores_db"]
    result = study_v2.run_study(**resources)
    a0, b0, b1 = cards_v2.BASE_SYSTEMS
    assert set(result["systems"]) == {a0}
    assert result["failures"] == {b0: "guard evaluation failed", b1: "guard loading failed"}


@pytest.mark.parametrize("stage", ["ordered input", "n-best cache", "fluency cache"])
def test_private_shared_failure(resources, stage):
    marker = "private exception marker"
    if stage == "ordered input":
        def broken(_):
            raise RuntimeError(marker)
        resources["archive_reader"] = broken
    elif stage == "n-best cache":
        resources["previous_nbest"] = {marker: []}
    else:
        resources["p6_scores_db"] = resources["derived_root"] / marker
    with pytest.raises(ValueError) as caught:
        study_v2.run_study(**resources)
    assert str(caught.value) == f"study {stage} failed"
    assert caught.value.__context__ is None and not resources["decoder"].streams


def test_memory_exhaustion_aborts_without_private_chain(resources, monkeypatch):
    def exhausted(_):
        try:
            raise OSError("private reader path")
        except OSError as cause:
            raise MemoryError("private allocation detail") from cause

    monkeypatch.setattr(study_v2, "run_pipeline", lambda *args: pytest.fail("replay started"))
    resources["archive_reader"] = exhausted
    with pytest.raises(MemoryError) as caught:
        study_v2.run_study(**resources)
    assert caught.value.args == ("study ordered input failed",)
    assert caught.value.__cause__ is None and caught.value.__context__ is None
    assert not resources["decoder"].streams
