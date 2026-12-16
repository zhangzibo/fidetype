"""Fresh interpreters for the three generated F3 restart tests."""

import multiprocessing
import sys

import pytest
import torch


def compare_restart(case, root, pauses=("pause",)):
    """Wait for each writer to exit before inspecting or resuming its checkpoint."""
    control, restart = root / "control", root / "restart"

    def run(out, phase, expected):
        out.mkdir(exist_ok=True)
        proc = multiprocessing.get_context("spawn").Process(target=_worker, args=(case, out, phase))
        with pytest.MonkeyPatch.context() as mp:
            mp.setenv("OMP_NUM_THREADS", "1")
            mp.setenv("HIP_VISIBLE_DEVICES", "-1")
            mp.setenv("CUDA_VISIBLE_DEVICES", "-1")
            proc.start()
        proc.join(120)
        if proc.is_alive():
            proc.kill()
            proc.join()
            pytest.fail(f"{phase} timed out")
        assert proc.exitcode == expected

    run(control, "control", 0)
    for phase in pauses:
        run(restart, phase, 3)
        latest, = restart.rglob("latest.pt")
        ck = torch.load(latest, weights_only=True)
        assert ck["step"] == 1 and ck["opt"]["state"] and len(ck["recent"]) == 1
        assert not (latest.parent / "final.pt").exists()
        assert not (restart / "DONE").exists()
        if phase == "pretrain":
            assert latest.parent.name.startswith("pretrain-")
        elif phase == "target":
            assert latest.parent.parent.name in {"F", "O"}
        (restart / ("pause" if phase == "pause" else "stop")).unlink()
    run(restart, "resume", 0)
    assert not list(restart.rglob("latest.pt"))
    finals = {p.relative_to(control) for p in control.rglob("final.pt")}
    assert finals and finals == {p.relative_to(restart) for p in restart.rglob("final.pt")}
    for path in finals:
        torch.testing.assert_close(torch.load(control / path, weights_only=True),
                                   torch.load(restart / path, weights_only=True), rtol=0, atol=0)
    return control, restart


def _worker(case, out, phase):
    import f3s

    restored = []
    if phase in ("resume", "target"):
        latest, = out.rglob("latest.pt")
        saved = torch.load(latest, weights_only=True)
        log = out / "run.log"
        offset = log.stat().st_size
        make = f3s.R8.make_optim

        # Observe the actual restore before the next update. A deterministic
        # replay from step zero would also give matching final tensors.
        def observed(model, *args, **kwargs):
            opt = make(model, *args, **kwargs)

            def check(loaded):
                torch.testing.assert_close(model.state_dict(), saved["model"], rtol=0, atol=0)
                torch.testing.assert_close(loaded.state_dict(), saved["opt"], rtol=0, atol=0)
                restored.append(True)

            opt.register_load_state_dict_post_hook(check)
            return opt

        f3s.R8.make_optim = observed
    if phase == "pause":
        (out / "pause").touch()
    try:
        case(out, phase)
    except f3s.R8.Paused:
        code = 3
    else:
        code = 0
    if phase in ("resume", "target"):
        assert restored == [True]
        assert b"resume at step 1" in log.read_bytes()[offset:]
    sys.exit(code)
