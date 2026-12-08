"""Publish a generated numeric LSL signal in the shape of a Designer signal outlet."""

import argparse
import math
import time
import uuid


def main():
    import pylsl

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stream-name", default="example-signal")
    args = parser.parse_args()
    rate, channels = 250, 16
    info = pylsl.StreamInfo(args.stream_name, "EEG", channels, rate, "float32", uuid.uuid4().hex)
    outlet = pylsl.StreamOutlet(info)
    if not outlet.wait_for_consumers(20):
        parser.exit(1, "No signal consumer connected within 20 seconds.\n")
    origin = pylsl.local_clock()
    for first in range(0, rate * 3, 25):
        indices = range(first, first + 25)
        samples = [[math.sin(2 * math.pi * (ch + 1) * i / rate) for ch in range(channels)] for i in indices]
        time.sleep(max(0, origin + (first + 25) / rate - pylsl.local_clock()))
        outlet.push_chunk(samples, timestamp=origin + (first + 24) / rate)
    time.sleep(0.2)


if __name__ == "__main__":
    main()
