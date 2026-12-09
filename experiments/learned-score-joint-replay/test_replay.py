import dataclasses
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay


def test_cli_generated_decisions_and_exact_denominators():
    run = subprocess.run([sys.executable, "-IB", replay.__file__, "--demo"], capture_output=True,
                         text=True, check=True, timeout=15)
    report = json.loads(run.stdout)
    assert report["basis"] == "generated fixture"
    for name, arm in report["arms"].items():
        assert arm["ltt"]["feasible"]
        cal = arm["certification_counts"]
        held = arm["evaluation"]
        assert (cal["all"], held["all"]) == (250, 40)
        expected = (26, 3) if name == "precision" else (23, 0)
        assert (held["commits"], held["wrong"]) == expected
        assert sum(r["commits"] for r in arm["nulls"].values()) == 0
        for risk, bound in arm["tested_bounds"].items():
            n = cal["commits"] if risk == "wrong_per_commit" else cal["all"]
            losses = cal["fluent_wrong"] if risk == "fluent_wrong_per_all" else cal["wrong"]
            p = bound["limit"]
            tail = sum(math.comb(n, k) * p ** k * (1 - p) ** (n-k) for k in range(losses + 1))
            assert bound["pvalue"] == pytest.approx(tail, abs=1e-13)
            assert tail <= replay.DELTA


def test_empty_precision_and_null_control():
    head = replay.frozen_head()
    parts = replay.generated(head, -7.0)
    for role in ("policy", "ltt"):
        parts[role] = [dataclasses.replace(item, can_commit=False) for item in parts[role]]
    result = replay.compare(parts, head.threshold, historical=False)
    for name in ("precision", "joint_with_precision"):
        arm = result["arms"][name]
        assert not arm["ltt"]["feasible"]
        assert arm["tested_bounds"]["wrong_per_commit"]["pvalue"] is None
        assert arm["evaluation"]["commits"] == 0 and arm["evaluation"]["wrong_per_commit"] is None
    parts["uniform"][0] = replay.H.ItemStats(True, 1.0, False)
    with pytest.raises(ValueError, match="null control"):
        replay.compare(parts, head.threshold, historical=False)


def test_registered_split_isolation_and_identity(tmp_path):
    # Positions are public. Keys and numeric fields are entirely artificial.
    head = replay.frozen_head()
    perm = np.random.default_rng(0).permutation(722)
    sizes = (perm[:180], perm[180:451], perm[451:], range(701), range(300), range(300))
    data = {"config_id": replay.CONFIG_ID, "schema": "t15-learned-bounds/1", "parts": {}}
    for role, positions in zip(replay.ROLES, sizes, strict=True):
        rows = []
        for i, position in enumerate(positions):
            key = hashlib.sha256(f"fabricated-{role}-{i}".encode()).hexdigest()
            row = {"key": key, "position": int(position)}
            if role == "fit":
                row["reference_logp_per_word"] = -10 if i < 90 else -6
            else:
                row.update(features=list(head.mean), can_commit=i % 3 != 0)
                if role in ("policy", "ltt", "eval"):
                    row.update(logp_per_word=-8., wrong=i % 5 == 0, sentence_deficit=0, max_word_deficit=0)
            rows.append(row)
        data["parts"][role] = rows
    parts, cutoff = replay.partitions(data, head)
    assert cutoff == -8. and parts["policy"][0].fluent
    assert parts["eval"][1].p_top1 == head.score(head.mean)
    row = data["parts"]["eval"][0]
    row.update(logp_per_word=None, wrong=not row["wrong"])
    data["parts"]["ltt"][0]["logp_per_word"] = -50
    changed, cutoff = replay.partitions(data, head)
    assert cutoff == -8. and changed["eval"][0].fluent and not changed["ltt"][0].fluent
    assert changed["policy"] == parts["policy"]

    # A changed central fit reference moves the cutoff; policy candidates at
    # the old boundary now fall below it, even with the same LTT/eval rows.
    data["parts"]["fit"][0]["reference_logp_per_word"] = -6
    shifted, cutoff = replay.partitions(data, head)
    assert cutoff == -6. and not shifted["policy"][0].fluent
    data["parts"]["fit"][0]["reference_logp_per_word"] = None
    with pytest.raises(ValueError, match="180 finite fit reference scores"):
        replay.partitions(data, head)
    data["parts"]["fit"][0]["reference_logp_per_word"] = -10

    path = tmp_path / "generated.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(SystemExit):
        replay.main(["--projection", str(path), "--sha256", "0"*64])
    with pytest.raises(ValueError, match="historical LTT control"):
        replay.main(["--projection", str(path), "--sha256", hashlib.sha256(path.read_bytes()).hexdigest()])
    data["parts"]["eval"][0]["key"] = data["parts"]["fit"][0]["key"]
    with pytest.raises(ValueError, match="duplicated identity"):
        replay.partitions(data, head)
    data["parts"]["policy"], data["parts"]["ltt"] = data["parts"]["ltt"], data["parts"]["policy"]
    with pytest.raises(ValueError, match="split position"):
        replay.partitions(data, head)
