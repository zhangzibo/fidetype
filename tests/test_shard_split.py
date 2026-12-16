"""P2-14 (gap 154): the CI shard split in tests/conftest.py covers every test file exactly once."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import conftest
from conftest import DEFAULT_SECONDS_PER_TEST, assign_shards, load_weights, parse_shard

TESTS = Path(__file__).parent


def test_parse_shard() -> None:
    assert parse_shard("1/2") == (1, 2)
    assert parse_shard("3/3") == (3, 3)
    for bad in ("0/2", "3/2", "1/0", "x", "1/2/3", ""):
        with pytest.raises(pytest.UsageError):
            parse_shard(bad)


def test_assign_is_a_partition_and_deterministic() -> None:
    weights = {f"tests/test_{i}.py": float((i * 37) % 11 + 1) for i in range(40)}
    for n in (1, 2, 3, 5):
        a = assign_shards(weights, n)
        assert set(a) == set(weights)
        assert set(a.values()) <= set(range(1, n + 1))
        assert a == assign_shards(dict(reversed(list(weights.items()))), n)


def test_assign_balances_lpt() -> None:
    a = assign_shards({"a": 10.0, "b": 6.0, "c": 5.0, "d": 1.0}, 2)
    totals = {1: 0.0, 2: 0.0}
    for f, s in a.items():
        totals[s] += {"a": 10.0, "b": 6.0, "c": 5.0, "d": 1.0}[f]
    assert sorted(totals.values()) == [11.0, 11.0]


@pytest.mark.parametrize("platform", ["win32", "linux", "darwin"])
def test_platform_weights_keep_shared_fallback(tmp_path, monkeypatch, platform):
    table = tmp_path / "weights.json"
    shared = {"a": 9.0, "b": 5.0, "c": 1.0}
    mac = {"a": 0.0, "c": 7.0}
    ubuntu = {"a": 3.0, "b": 0.0}
    table.write_text(json.dumps({"seconds": shared, "macos": {"seconds": mac},
                                 "ubuntu": {"seconds": ubuntu}}), encoding="utf-8")
    monkeypatch.setattr(conftest, "sys", SimpleNamespace(platform=platform))
    expected = shared | {"darwin": mac, "linux": ubuntu}.get(platform, {})
    assert load_weights(table) == expected
    table.write_text(json.dumps({"seconds": shared}), encoding="utf-8")
    assert load_weights(table) == shared


@pytest.mark.parametrize("platform, table, n", [("darwin", "macos", 3), ("linux", "ubuntu", 2)])
def test_measured_files_balance_across_shards(monkeypatch, platform, table, n):
    measured = json.loads(conftest.WEIGHTS_PATH.read_text(encoding="utf-8"))[table]["seconds"]
    monkeypatch.setattr(conftest, "sys", SimpleNamespace(platform=platform))
    weights = load_weights()
    assert measured.items() <= weights.items()
    mapping = assign_shards({name: weights[name] for name in measured}, n)
    totals = [sum(measured[f] for f in mapping if mapping[f] == k) for k in range(1, n + 1)]
    assert min(totals) > 0 and max(totals) / min(totals) <= 1.10


def test_real_suite_split_covers_every_file() -> None:
    files = sorted(conftest.suite_file_keys(TESTS))
    known = load_weights()
    weights = {f: known.get(f, DEFAULT_SECONDS_PER_TEST) for f in files}
    a = assign_shards(weights, 2)
    assert sorted(a) == files
    assert {1, 2} == set(a.values())


def test_missing_weights_warn_without_losing_tests(tmp_path, monkeypatch):
    tests = tmp_path / "tests"
    (tests / "nested").mkdir(parents=True)
    (tests / "nested" / "optional_test.py").write_text("raise AssertionError\n", encoding="utf-8")
    monkeypatch.setattr(conftest, "WEIGHTS_PATH", tests / "shard_weights.json")
    monkeypatch.setattr(conftest, "load_weights", lambda: {"tests/test_known.py": 0.75})
    nodeids = ["tests/test_known.py::test_a", "tests\\test_new.py::test_b", "tests\\test_new.py::test_c"]
    selected = []
    for k in (1, 2):
        config = SimpleNamespace(_fidetype_shard=(k, 2), getoption=lambda _: False,
                                 hook=SimpleNamespace(pytest_deselected=lambda items: None))
        items = [SimpleNamespace(nodeid=nodeid) for nodeid in reversed(nodeids)]
        conftest.pytest_collection_modifyitems(config, items)
        selected.append(sorted(item.nodeid for item in items))
        messages = []
        conftest.pytest_terminal_summary(SimpleNamespace(write_line=messages.append), 0, config)
        assert len(messages) == 1 and messages[0].startswith("::warning::")
        assert messages[0].endswith("tests/nested/optional_test.py, tests/test_new.py")
    # Two collected cases weigh 1.0 s together, so the new file goes first.
    assert selected == [nodeids[1:], nodeids[:1]]


def test_weights_table_is_usable() -> None:
    # Entries for removed files are harmless (only collected files are split), so they are not an error.
    known = load_weights()
    assert known, "tests/shard_weights.json is missing or empty"
    assert all(v >= 0 for v in known.values())
