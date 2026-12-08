"""Generated traffic for the ROS 2 JSON Lines bridge."""

import json
import os
import subprocess
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from fidetype.adapters import ros2


NTS = [
    {"type": "header", "spec_version": "0.1", "vocab_type": "char",
     "vocab": ["_", "a"], "blank_id": 0, "source": "synthetic", "clock_domain": "trial"},
    {"type": "frame", "t": 0.01, "log_probs": [0.0, None]},
    {"type": "frame", "t": 0.02, "top_ids": [1], "top_log_probs": [0.0], "rest_log_prob": None},
    {"type": "segment_end", "t": 0.03},
    {"type": "future_extension", "extra": {"text": "λ"}},
    {"type": "end"},
]
DECISIONS = [
    {"type": "trust_decision", "is_final": False, "action": "OFFER", "shown": ["a", "b"],
     "p_top1": 0.65, "score_semantics": "calibrated_prob", "seq": 1},
    {"type": "trust_decision", "is_final": True, "action": "COMMIT", "shown": ["a"],
     "p_top1": 0.9, "score_semantics": "calibrated_prob", "complete": False,
     "n_words_committed": 1, "seq": 2},
]


def jsonl(events):
    return "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events)


@pytest.fixture
def transport(monkeypatch):
    """A test double for the optional modules, including discovery and delivery."""
    client = Mock()
    node = client.create_node.return_value
    publisher = node.create_publisher.return_value
    publisher.get_subscription_count.return_value = 1
    publisher.wait_for_all_acked.return_value = True
    messages = []
    publisher.publish.side_effect = messages.append

    def deliver(*args, **kwargs):
        callback = node.create_subscription.call_args.args[2]
        callback(messages.pop(0))

    client.spin_once.side_effect = deliver
    client.ok.return_value = True
    modules = {
        "rclpy": client, "rclpy.qos": Mock(), "rclpy.duration": Mock(),
        "rclpy.executors": SimpleNamespace(ExternalShutdownException=InterruptedError),
        "std_msgs": ModuleType("std_msgs"), "std_msgs.msg": SimpleNamespace(String=SimpleNamespace),
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    return node, messages


@pytest.mark.parametrize(("kind", "events"), [("nts", NTS), ("decisions", DECISIONS)])
def test_cli_round_trip(transport, tmp_path, kind, events):
    node, messages = transport
    source, capture = tmp_path / "source", tmp_path / "capture"
    source.write_text(jsonl(events), encoding="utf-8")
    assert ros2.main(["publish", kind, "--input", str(source)]) == 0
    assert [m.data for m in messages] == jsonl(events).splitlines()
    limit = ["--count", str(len(events))] if kind == "decisions" else []
    assert ros2.main(["receive", kind, "--output", str(capture), *limit]) == 0
    assert capture.read_text(encoding="utf-8") == jsonl(events)
    assert node.create_publisher.call_args.args[1] == node.create_subscription.call_args.args[1] == ros2.TOPICS[kind]


@pytest.mark.parametrize("events", [
    [], NTS[1:], [*NTS[:2], NTS[1]], [*NTS, NTS[0]], [NTS[0], *DECISIONS],
])
def test_bad_nts_file_publishes_nothing(transport, tmp_path, events):
    path = tmp_path / "source"
    path.write_text(jsonl(events), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        ros2.main(["publish", "nts", "--input", str(path)])
    assert exc.value.code == 2
    assert transport[1] == []


def test_receive_rejects_wrong_topic_and_preserves_existing_file(transport, tmp_path):
    _, messages = transport
    messages.append(Mock(data=json.dumps(NTS[0])))
    path = tmp_path / "capture"
    with pytest.raises(SystemExit):
        ros2.main(["receive", "decisions", "--output", str(path)])
    assert path.read_bytes() == b""
    path.write_bytes(b"existing")
    with pytest.raises(SystemExit):
        ros2.main(["receive", "nts", "--output", str(path)])
    assert path.read_bytes() == b"existing"


@pytest.mark.parametrize("discovered", [False, True])
def test_publish_reports_unmatched_or_unacknowledged(transport, tmp_path, discovered, capsys):
    node, messages = transport
    pub = node.create_publisher.return_value
    pub.get_subscription_count.return_value = int(discovered)
    pub.wait_for_all_acked.return_value = False
    path = tmp_path / "source"
    path.write_text(jsonl(DECISIONS), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        ros2.main(["publish", "decisions", "--input", str(path), "--timeout", "0.001"])
    assert exc.value.code == 2
    assert len(messages) == (len(DECISIONS) if discovered else 0)
    expected = "delivery acknowledgements" if discovered else "no matching ROS subscriber"
    assert expected in capsys.readouterr().err


@pytest.mark.parametrize(("kind", "events"), [("nts", NTS), ("decisions", DECISIONS)])
def test_real_dds_module_round_trip(tmp_path, kind, events):
    pytest.importorskip("rclpy", reason="ROS 2 rclpy unavailable in this Python")
    pytest.importorskip("std_msgs.msg", reason="ROS 2 std_msgs unavailable in this Python")
    topic = "/fidetype_test_" + uuid4().hex
    env = dict(os.environ, ROS_LOCALHOST_ONLY="1", ROS_AUTOMATIC_DISCOVERY_RANGE="LOCALHOST",
               ROS_LOG_DIR=str(tmp_path / "logs"), PYTHONUTF8="1")
    cmd = [sys.executable, "-B", "-m", "fidetype.adapters.ros2"]
    opts = [kind, "--topic", topic]
    capture = tmp_path / "received.jsonl"
    receiver = subprocess.Popen([*cmd, "receive", *opts, "--output", str(capture),
                                 "--count", str(len(events))], env=env)
    try:
        subprocess.run([*cmd, "publish", *opts], input=jsonl(events), env=env,
                       encoding="utf-8", check=True, timeout=25)
        assert receiver.wait(timeout=15) == 0
        assert capture.read_text(encoding="utf-8") == jsonl(events)
    finally:
        if receiver.poll() is None:
            receiver.kill()
            receiver.wait()
