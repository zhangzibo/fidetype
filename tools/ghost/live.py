"""Run the local BrainFlow and LSL path with an abstaining test detector."""
import argparse
import json

from fidetype.ghost.contract import ConstantDetector
from fidetype.ghost.io.live import BOARDS, live
from fidetype.ghost.io.privacy import Consent, NOTICE


def main():
    parser = argparse.ArgumentParser(description=NOTICE, allow_abbrev=False)
    parser.add_argument("--board", required=True, choices=BOARDS)
    parser.add_argument("--allow-eeg-lsl", required=True, action="store_true",
                        help="allow live acquisition and local EEG streaming for this run")
    parser.add_argument("--seconds", type=float, default=2., help="1 to 30 seconds")
    parser.add_argument("--transport", choices=("native", "bled112", "serial"))
    parser.add_argument("--serial-port", default="")
    parser.add_argument("--mac-address", default="")
    parser.add_argument("--serial-number", default="")
    args = parser.parse_args()
    source = "synthetic" if args.board == "synthetic" else "eeg"
    try:
        results = live(args.board, ConstantDetector(), Consent({source, "synthetic"}),
                       seconds=args.seconds, transport=args.transport, serial_port=args.serial_port,
                       mac_address=args.mac_address, serial_number=args.serial_number)
    except ValueError as exc:
        parser.error(str(exc))
    except Exception:
        parser.exit(1, "Live stream failed. Check dependencies, device and local LSL access.\n")
    for result in results:
        event = result.event
        print(json.dumps({"model": event.model, "input": event.provenance["input"],
                          "quality": event.provenance["quality"], "reason": event.provenance.get("reason"),
                          "decision": result.decision, "abstain": event.abstain,
                          "delay_ms": round(result.delay_ms, 3)}))


if __name__ == "__main__":
    main()
