# Carry a Fidetype stream on ROS 2

Use the bridge to send a decoder stream or a trust decision log to a ROS 2 subscriber. In the other direction, it writes the messages from one ROS topic as UTF-8 JSON Lines. Both directions carry data events only.

| Default topic | ROS message type | Content of `data` |
|---|---|---|
| `/fidetype/nts` | `std_msgs/msg/String` | One NTS JSON object per message. The header comes first, followed by frames and other events in file order. |
| `/fidetype/decisions` | `std_msgs/msg/String` | One `trust_decision` JSON object per message, including interim decisions. A decision log has no header. |

The bridge preserves the source timestamps, clock domain, extension fields, decision action and commit extent. A JSON `null` in a frame keeps its NTS meaning of zero probability. Use `is_final`, `action` and the commit extent to interpret decisions. The bridge checks the topic, event envelope and frame timestamp order. Use the conformance checker for a full stream check. [NTS file format](../spec/neuraltextstream-v0.1.md#62-json-lines-streaming-form-development) · [Trust decisions](../spec/feps/0001-streaming-trust-events.md) · [Conformance](conformance.md)

## Try a local round trip

Use a Python environment that imports Fidetype, `rclpy` and `std_msgs.msg`. For example, on a Linux system with ROS 2 Jazzy, source `/opt/ros/jazzy/setup.bash` in both terminals and use the matching Python interpreter. Run the commands below from the Fidetype checkout. To limit discovery to this computer, set `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` in both terminals. Use the same ROS domain in both.

Start the receiver in the first terminal. Choose a new output filename.

```sh
python -m fidetype.adapters.ros2 receive nts --output received.nts.jsonl
```

Send a generated decoder stream from the second terminal. The receiver stops at the `end` event.

```sh
python -m fidetype.adapters.ros2 publish nts --input spec/conformance/v0.1/v02-char-valid.jsonl
```

To try the decision topic, start a new receiver and send the two decisions from the example log.

```sh
# Terminal 1
python -m fidetype.adapters.ros2 receive decisions --count 2 --output received.decisions.jsonl
# Terminal 2
python -m fidetype.adapters.ros2 publish decisions --input spec/conformance/kit/fep-0001/k16-text-decision-log.jsonl
```

Omit `--input` to publish JSON Lines from standard input as they arrive. Omit `--output` to write each received line to standard output. For a stream without an end event, stop the receiver with Ctrl+C or set `--count N`. For simultaneous streams, use a separate `--topic NAME` for each publisher and its receivers.

## Delivery

Both endpoints request reliable delivery, volatile durability and keep-all history, subject to middleware resource limits. Start the receiver first. The publisher waits up to 10 seconds for a matched subscriber and up to 10 seconds for final delivery acknowledgements. Set `--timeout SECONDS` on the publisher to change both waits. A late subscriber can miss earlier messages, including the NTS header. Start a new replay to capture the complete stream. File replay sends events in order as fast as the transport accepts them.

A regular input file is checked before publication. A malformed live event stops the bridge, and a capture keeps the valid lines already received. The generated loopback tests exercise both directions when the Python environment includes ROS 2. Run `python -m pytest tests/test_ros2.py -k real_dds` in that environment. [ROS publisher acknowledgements](https://docs.ros.org/en/jazzy/p/rclpy/rclpy.publisher.html)
