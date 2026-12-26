"""Generated attempt metadata, with the frozen schedule and complete validator."""
from copy import deepcopy
import math
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.f3_outcomes.session_prefix import prefix  # noqa: E402
from test_session_report import SOURCE, controls, study  # noqa: E402


def replay(rows, source=SOURCE):
    return prefix(rows, controls=controls, source_sha256=source)


@pytest.fixture(scope="module")
def mixed():
    return tuple(a.result for a in study())


def all_extras():
    # Every slot takes all three attempts. Only attempt zero would trigger
    # both extra draws. Include third-attempt successes on the extra slots.
    for slot in controls.schedule("emg"):
        j = slot["j"]
        for attempt in range(3):
            trained = j in (1, 2) and attempt == 2
            row = {k: slot[k] for k in ("stage", "arm", "sessions", "budget", "lr", "seed", "j", "steps")}
            row.update(run=slot["dir"] + (f"-a{attempt}" if attempt else ""), attempt=attempt,
                       init_seed=slot["seed"] + 1000 * attempt, label_deranged=j is not None,
                       n_train=slot["budget"] * 5, blank_bias=9.6, copy_head=slot["copy_head"],
                       source_sha256=None if slot["arm"] == "R" else SOURCE, prior_loss=3.,
                       final_train_loss=4. if trained else math.nextafter(4., math.inf), trained=trained,
                       test_cer_final=0.97 if attempt else (0.60 if j is None else 0.75))
            if j is None and not attempt:
                row["c1_shuffled_cer"] = 0.90
            yield row


@pytest.mark.parametrize("maximum", [False, True])
def test_frozen_retention_and_object_identity_at_every_cut(mixed, maximum):
    rows = tuple(all_extras()) if maximum else mixed
    before = deepcopy(rows)
    full = controls.validate_attempts("emg", rows, source_sha256=SOURCE)
    assert (len(rows), len(full)) == ((540, 180) if maximum else (123, 120))
    completed = {}
    for cut in range(len(rows) + 1):
        retained, pending = replay(rows[:cut])
        assert list(retained) == list(completed)
        assert all(retained[k] is full[k] for k in retained)
        if cut == len(rows):
            assert pending is None and retained == full
            break
        next_row = rows[cut]
        assert type(pending) is dict
        assert pending == {k: next_row[k] for k in ("arm", "budget", "seed", "j", "attempt")}
        if next_row["attempt"] == 0:
            name = next_row["run"]
        if next_row["trained"] or next_row["attempt"] == 2:
            completed[name] = full[name]
    assert rows == before


@pytest.mark.parametrize("arm", ["R", "E0", "E"])
def test_trigger_uses_own_retained_normal_and_inclusive_band(mixed, arm):
    # Establish the first three normals and advance to this arm's first draw.
    i = next(i for i, r in enumerate(mixed) if r["arm"] == arm and r["j"] == 0)
    rows = mixed[:i+1]
    normal = next(r for r in rows if r["arm"] == arm and r["j"] is None and r["trained"])
    need = max(0.75, normal["test_cer_final"] + 0.10)
    for offset, trigger in [(0.03, True), (-0.03, True), (0.03 + 2e-12, False), (-0.03 - 2e-12, False)]:
        draw = dict(rows[-1], test_cer_final=need + offset)
        retained, pending = replay((*rows[:-1], draw))
        assert retained[draw["run"]] is draw
        assert (pending["j"] == 1 and pending["arm"] == arm) is trigger


def test_missing_and_mutated_fields_on_unfinished_retry(mixed):
    first, failed = mixed[:2]
    assert not failed["trained"]
    for key in failed:
        changed = failed.copy()
        del changed[key]
        with pytest.raises(ValueError):
            replay((first, changed))
    for change in (
        dict(stage="other"), dict(arm="R"), dict(sessions=failed["sessions"][::-1]), dict(seed=61),
        dict(budget=12.), dict(lr=0.), dict(j=0), dict(steps=500), dict(run="other"),
        dict(attempt=False), dict(init_seed=1060), dict(label_deranged=0), dict(n_train=59),
        dict(blank_bias=None), dict(source_sha256="b"*64), dict(copy_head=True),
        dict(test_cer_final=math.nan), dict(test_cer_final=-1), dict(c1_shuffled_cer=math.inf),
        dict(prior_loss=3.1), dict(prior_loss=-1), dict(final_train_loss=False), dict(trained=0),
        dict(final_train_loss=4.), dict(unknown=True),
    ):
        with pytest.raises(ValueError):
            replay((first, dict(failed, **change)))


def test_no_gaps_substitutions_or_excess_attempts(mixed):
    extra = next(i for i, r in enumerate(mixed) if r["j"] == 1)
    for rows in (
        mixed[1:3], mixed[:2] + mixed[3:4], mixed[:1] * 2, mixed + mixed[-1:],
        mixed[:extra] + mixed[extra+1:extra+2], mixed[:2] + (dict(mixed[2], prior_loss=4.),),
        (dict(mixed[0], source_sha256=SOURCE),), (None,), list(mixed),
    ):
        with pytest.raises(ValueError):
            replay(rows)
    for source in (None, "A"*64, "a"*63, "g"*64):
        with pytest.raises(ValueError):
            replay((), source)


def test_changed_earlier_result_invalidates_replay_without_mutating_prior_output(mixed):
    rows = deepcopy(mixed[:4])
    retained, pending = replay(rows)
    assert retained[rows[1]["run"]] is rows[2]
    pending.clear()
    retained.clear()
    assert replay(rows)[1]["j"] == 0
    rows[1].update(trained=True, final_train_loss=4.)
    with pytest.raises(ValueError):
        replay(rows)
