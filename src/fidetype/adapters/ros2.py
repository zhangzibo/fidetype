"""Relay NTS JSON Lines or a trust decision log on a ROS 2 String topic."""

from __future__ import annotations

import argparse
from contextlib import nullcontext
import math
import os
from pathlib import Path
import sys
import time

from fidetype.adapters.ws import parse_message


ADAPTER_INFO = {
    "id": "ros2", "kind": "transport", "signal": "any", "status": "experimental",
    "target": "NTS or trust decision JSON Lines on separate ROS 2 std_msgs/String topics",
    "licence": "Adapter Apache-2.0. Requires a separately installed ROS 2 environment.",
    "tests": ["tests/test_ros2.py"], "docs": "docs/ros2.md",
    "support": "synthetic-only", "transport": ["ros2"], "real_data_evidence": [],
    "test_covers": "Generated NTS and decision records through mocked ROS publishers and subscribers.",
    "frame_clock": "The NTS topic carries the original frame time through the bridge to the output file. "
                   "Checked file replay can use it. The decisions topic carries no logit frames.",
    "limits": "Native DDS delivery still needs a run with rclpy and std_msgs.",
}


TOPICS = {"nts": "/fidetype/nts", "decisions": "/fidetype/decisions"}


class _Stream:
    """Check the transport envelope and frame clock without retaining the events."""

    def __init__(self, kind):
        self.kind = kind
        self.count = 0
        self.ended = False
        self.last_frame = -math.inf

    def accept(self, text):
        line = text.strip(" \t\r\n")
        if "\n" in line or "\r" in line:
            raise ValueError("expected a single JSON line per message")
        event = parse_message(line)
        tag = event["type"]
        if (tag == "trust_decision") != (self.kind == "decisions"):
            raise ValueError(f"event belongs on the other topic (expected {self.kind})")
        if self.kind == "nts":
            if self.ended:
                raise ValueError("unexpected event after end")
            if (self.count == 0) != (tag == "header"):
                raise ValueError("expected one NTS header at the start")
            if tag == "frame":
                t = event.get("t")
                if type(t) not in (int, float) or not math.isfinite(t) or t <= self.last_frame:
                    raise ValueError("frame timestamps must be finite and strictly increasing")
                self.last_frame = t
            self.ended = tag == "end"
        self.count += 1
        return line


def _lines(source, kind):
    stream = _Stream(kind)
    for number, text in enumerate(source, 1):
        if text.strip():
            try:
                yield stream.accept(text)
            except ValueError as error:
                raise ValueError(f"line {number}: {error}") from error
    if kind == "nts" and not stream.count:
        raise ValueError("missing NTS header")


def _publish(node, message_type, qos, args, source):
    from rclpy.duration import Duration

    publisher = node.create_publisher(message_type, args.topic, qos)
    deadline = time.monotonic() + args.timeout
    while not publisher.get_subscription_count():
        if time.monotonic() >= deadline:
            raise TimeoutError("no matching ROS subscriber before timeout")
        time.sleep(0.05)
    for line in _lines(source, args.kind):
        publisher.publish(message_type(data=line))
    if not publisher.wait_for_all_acked(Duration(seconds=args.timeout)):
        raise TimeoutError("timed out waiting for ROS delivery acknowledgements")


def _receive(node, message_type, qos, args, sink):
    import rclpy

    stream = _Stream(args.kind)

    def on_message(message):
        line = stream.accept(message.data)
        sink.write(line + "\n")
        sink.flush()

    node.create_subscription(message_type, args.topic, on_message, qos)
    while rclpy.ok() and not stream.ended and stream.count != args.count:
        rclpy.spin_once(node, timeout_sec=0.25)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pub = commands.add_parser("publish", help="send UTF-8 JSON Lines to ROS")
    sub = commands.add_parser("receive", help="write ROS messages as UTF-8 JSON Lines")
    for command in (pub, sub):
        command.add_argument("kind", choices=TOPICS)
        command.add_argument("--topic", help="override the default ROS topic name")
    pub.add_argument("--input", type=Path, help="JSON Lines file (default: stdin)")
    pub.add_argument("--timeout", type=float, default=10.0,
                     help="seconds for subscriber discovery and final acknowledgements")
    sub.add_argument("--output", type=Path, help="create a new JSON Lines file (default: stdout)")
    sub.add_argument("--count", type=int, help="stop after this many messages")
    args = parser.parse_args(argv)
    args.topic = args.topic or TOPICS[args.kind]
    if args.command == "receive" and args.count is not None and args.count < 1:
        parser.error("--count must be positive")
    if args.command == "publish" and (not math.isfinite(args.timeout) or args.timeout <= 0):
        parser.error("--timeout must be finite and positive")

    try:
        import rclpy
        from rclpy.executors import ExternalShutdownException
        from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
        from std_msgs.msg import String
    except ImportError:
        parser.exit(2, "Source a ROS 2 environment with rclpy and std_msgs for this Python.\n")

    qos = QoSProfile(history=HistoryPolicy.KEEP_ALL, reliability=ReliabilityPolicy.RELIABLE,
                     durability=DurabilityPolicy.VOLATILE)
    rclpy.init(args=[])
    try:
        node = rclpy.create_node(f"fidetype_{args.command}_{os.getpid()}")
        try:
            if args.command == "publish":
                with (args.input.open(encoding="utf-8") if args.input else nullcontext(sys.stdin)) as source:
                    if args.input and source.seekable():
                        for _ in _lines(source, args.kind):
                            pass
                        source.seek(0)
                    _publish(node, String, qos, args, source)
            else:
                with (args.output.open("x", encoding="utf-8") if args.output else nullcontext(sys.stdout)) as sink:
                    _receive(node, String, qos, args, sink)
        finally:
            node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        return 130
    except (ValueError, OSError, OverflowError) as error:
        parser.exit(2, f"ROS bridge: {error}\n")
    finally:
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
