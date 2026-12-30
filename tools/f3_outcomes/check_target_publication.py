"""Opt-in generated P15-67 test. Only the parent retains the accepted pin."""

from hashlib import file_digest
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
STUDY = "b" * 64


def initial():
    # One-character generated roster. Start just before the last three C2 slots.
    def rows(items, edits):
        return tuple(row._replace(uid=uid, ref=n, edits=int(i < edits))
                     for i, (row, (uid, n)) in enumerate(zip(items, t.roster)))

    history = []
    for a in gen.study("tie"):
        m = a.result
        if m["attempt"] or m["j"] not in (None, 0):
            continue
        edits = 30 if a.c1 else 49
        m.update(test_cer_final=edits / 50, trained=True, final_train_loss=0.1)
        if a.c1:
            m["c1_shuffled_cer"] = 0.86
        history.append(gen.Attempt(m, rows(a.trials, edits), rows(a.c1, 43)))
        if len(history) == 87:
            break
    data = run.session_archive.encode(history, roster=t.roster, source_sha256=t.SOURCE, reason="interruption")
    return run.Boundary(data, dict(source_ns=1, total_ns=5, phase="target"), None, False)


def pool():
    sessions = t.held["sessions"]
    labels = {x.key: "az"[x.key.row % 2] for s in sessions for x in s.trials[:24]}
    return t.prepare(sessions, 24, lambda k: (k, labels[k]), t.held["read_bins"],
                     metadata_sha256=t.held["metadata_sha256"],
                     prefix_sha256=t.h.reference_digest(tuple(labels.items())), f3=t.f3)


def simulate(store, prior, phase):
    saved = store.resume(prior)
    assert saved.pin(STUDY) == prior
    now = 0
    stamp = saved.clock.copy()
    if phase in ("crash", "unretained", "resume"):
        assert saved.active is not None and saved.active.clock == stamp
    # The parent accounts for one active save interval per failed process.
    stamp["total_ns"] += {"unretained": 1, "resume": 2}.get(phase, 0) * SAVE_NS
    clock = Clock(lambda: now, state=stamp)
    opened, updates = [], []
    step = run.restart.Target.step

    def near_end(_, p, source, controls, f3):
        # Adapt the 12-per-session fixture to the registered final budget.
        assert (p["budget"], p["seed"]) == (24, 64)
        key = p["arm"], p["j"], p["attempt"]
        opened.append(key)
        k = 1096 if p["attempt"] else 1100
        model, opt, progress = t.resumed(p, source, k=k, failed=key == ("R", 0, 0))
        progress["draw"] = controls.assignment(24, 64, p["j"])
        for group in opt.param_groups:
            group["lr"] = t.e1.lr_at(k - 1, 1100, 0.001, 1e-6, 100)
        return model, opt, progress

    def update(job):
        nonlocal now
        if job.progress["step"] == 1097:
            with patch.object(torch.nn.functional, "ctc_loss", return_value=torch.tensor(float("nan"))):
                result = step(job)
            assert result.loss is None and result.skipped == 2
            if phase == "pause":
                clock.request("pause")
        else:
            result = step(job)
        updates.append(result.step)
        if result.step == 1099:
            assert result.skipped == 2 and result.loss is not None
            if phase in ("crash", "unretained"):
                assert not opened
                now += SAVE_NS
        return result

    def interrupt(src, dst, *, log):
        # Die after replacing the working tensor, before Store.publish or cleanup.
        assert phase == "crash" and updates == [1099] and not opened
        replace(src, dst, log=log)
        with Path(dst).open("rb") as f:
            assert file_digest(f, "sha256").hexdigest() != saved.active.file_sha256
        os._exit(41)

    with patch.object(run, "_fresh", near_end), patch.object(run.restart.Target, "step", update):
        code, text, md = run.run(
            (clock, None), study_sha256=STUDY, source_sha256=t.SOURCE, roster=t.roster,
            pools={24: pool()}, held=t.held, controls=gen.controls, rules=gen.rules, f3=t.f3,
            path_for=store.path_for, replace_retry=interrupt if phase == "crash" else replace,
            publish=store.publish, resume=saved, expected_sha256=prior)
    first = [("R", 0, 0), ("R", 0, 1)]
    rest = [(a, j, 0) for a in ("R", "E0", "E") for j in range(3) if (a, j) != ("R", 0)]
    report = json.loads(text)
    if phase == "pause":
        assert code == 3 and opened == first and updates == [1097, 1098]
        assert report["status"] == "incomplete" and report["counts"]["attempts"] == 88
    else:
        assert opened == (rest if phase == "resume" else first + rest)
        assert updates == ([1099, 1100] if phase == "resume" else [1097, 1098, 1099, 1100])
        assert code is None and report["status"] == "complete"
        assert report["counts"]["attempts"] == 97 and report["counts"]["extras"] == 6
    return code, text, md


def child():
    name, phase, prior = json.loads(input())
    temp = Path(gettempdir()).resolve()
    root = (temp / name).resolve()
    assert root.parent == temp and root.name.startswith("p1567-publication-") and not root.is_relative_to(ROOT)
    assert phase in ("pause", "crash", "unretained", "resume")

    def retain(pin, previous):
        if phase == "unretained":
            # The replacement and boundary objects now exist. No authority
            # has accepted the new boundary, so it must not win recovery.
            assert previous == prior and pin != previous
            os._exit(42)
        print(json.dumps([pin, previous]), flush=True)
        return input()

    with Store(root, study_sha256=STUDY, replace_retry=replace, retain=retain) as store:
        code, text, md = simulate(store, prior, phase)
    print(json.dumps([digest([text, md])]), flush=True)
    raise SystemExit(code or 0)


class Publication(unittest.TestCase):
    def process(self, phase, code):
        boot = ("import sys, runpy; sys.path.insert(0, sys.argv.pop(1)); "
                "import torch; torch.set_num_threads(1); torch.set_num_interop_threads(1); "
                "runpy.run_path(sys.argv.pop(1), run_name='__main__')")
        cmd = [sys.executable, "-I", "-B", "-c", boot, str(Path(torch.__file__).resolve().parents[1]),
               str(Path(__file__).resolve()), "--child"]
        output = None
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
            print(json.dumps([self.root.name, phase, self.pin]), file=proc.stdin, flush=True)
            for line in proc.stdout:
                values = json.loads(line)
                if len(values) == 1:
                    output, = values
                    continue
                ack = self.accept(*values)
                print(ack, file=proc.stdin, flush=True)
            self.assertEqual(proc.wait(timeout=60), code)
        return output

    def accept(self, pin, previous):
        if previous != self.pin:
            raise ValueError("stale publication")
        self.pin = pin
        return pin

    def store(self):
        return Store(self.root, study_sha256=STUDY, replace_retry=replace, retain=self.accept)

    def test_restart_from_last_accepted_boundary(self):
        for phase in ("straight", "pause"):
            self.root = Path(self.enterContext(TemporaryDirectory(prefix="p1567-publication-"))).resolve()
            self.assertFalse(self.root.is_relative_to(ROOT))
            self.pin = None
            with self.store() as store:
                store.publish(initial(), None)
            if phase == "straight":
                with self.store() as store:
                    _, text, md = simulate(store, self.pin, phase)
                with self.store() as store:
                    expected = store.resume(self.pin)
        self.assertIsNotNone(self.process("pause", 3))
        accepted = self.pin
        for phase, status in (("crash", 41), ("unretained", 42)):
            self.assertIsNone(self.process(phase, status))
            self.assertEqual(self.pin, accepted)
        self.assertEqual(self.process("resume", 0), digest([text, md]))
        with self.store() as store:
            final = store.resume(self.pin)
        self.assertTrue(final.archive == expected.archive)
        self.assertEqual(final.clock["total_ns"], expected.clock["total_ns"] + 2 * SAVE_NS)
        self.assertEqual(run.render(final, expected_sha256=self.pin, study_sha256=STUDY,
                                    source_sha256=t.SOURCE, controls=gen.controls, rules=gen.rules), (text, md))


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import torch

    if (not __debug__ or torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(ROOT))
    from tools.f3_outcomes import target_run as run, test_session_report as gen
    from tools.f3_outcomes.check_session_restart import fixtures
    from tools.f3_outcomes.session_clock import Clock, SAVE_NS
    from tools.f3_outcomes.source_admission import digest
    from tools.f3_outcomes.target_store import Store

    t = fixtures("check_target_attempt.py")
    replace = runpy.run_path(str(ROOT / "src/fidetype/utils/atomic.py"))["replace_retry"]
    if sys.argv[1:] == ["--child"]:
        child()
    unittest.main(argv=["check_target_publication"])
