"""Short, in-memory BrainFlow sessions with local EEG and StateEvent streams."""
from __future__ import annotations

from contextlib import ExitStack
import math
import re
import time
from uuid import uuid4

import numpy as np

from fidetype.ghost.contract import Detector, Epoch
from fidetype.ghost.io import pipeline
from fidetype.ghost.io.events import dumps, loads
from fidetype.ghost.io.privacy import Consent
from fidetype.ghost.io.quality import sample_bounds
from fidetype.ghost.io.webcam import local_lsl


# The first transport for each model is its default. No arbitrary board IDs,
# streamer strings, network endpoints or board configuration commands.
BOARDS = {
    "synthetic": {"synthetic": "SYNTHETIC_BOARD"},
    "cyton": {"serial": "CYTON_BOARD"},
    "ganglion": {"native": "GANGLION_NATIVE_BOARD", "bled112": "GANGLION_BOARD"},
    "muse-2": {"native": "MUSE_2_BOARD", "bled112": "MUSE_2_BLED_BOARD"},
    "muse-s": {"native": "MUSE_S_BOARD", "bled112": "MUSE_S_BLED_BOARD"},
    "muse-2016": {"native": "MUSE_2016_BOARD", "bled112": "MUSE_2016_BLED_BOARD"},
}


def _config(board, transport=None, serial_port="", mac_address="", serial_number=""):
    options = BOARDS.get(board, {})
    if transport is None:
        transport = next(iter(options), None)
    if transport not in options:
        raise ValueError("unsupported board or transport")
    if transport in ("serial", "bled112"):
        if not re.fullmatch(r"COM[1-9][0-9]{0,3}|/dev/(?:tty|cu\.)[\w.-]{1,64}", serial_port, re.ASCII):
            raise ValueError("a local serial port is required")
    elif serial_port:
        raise ValueError("unexpected serial port")
    if mac_address and (transport not in ("native", "bled112") or not re.fullmatch(
            r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", mac_address)):
        raise ValueError("expected a Bluetooth address")
    if serial_number and (transport != "native" or not board.startswith("muse-")
                          or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", serial_number)):
        raise ValueError("expected a native Muse identifier")
    if serial_number and mac_address:
        raise ValueError("select one Bluetooth device identifier")
    return options[transport], dict(serial_port=serial_port, mac_address=mac_address,
                                    serial_number=serial_number)


def _pair(lsl, stack, session, kind, channels=(), rate=0):
    info = lsl.StreamInfo("ghost-" + kind, kind, len(channels) or 1, rate,
                          "double64" if channels else "string", session + kind)
    if channels:
        metadata = info.desc().append_child("channels")
        for name in channels:
            channel = metadata.append_child("channel")
            channel.append_child_value("label", name)
            channel.append_child_value("unit", "uV")
    outlet = lsl.StreamOutlet(info)
    stack.callback(lambda ref=outlet: None)  # Keep alive through inlet close.
    streams = lsl.resolve_byprop("source_id", info.source_id(), timeout=3)
    if len(streams) != 1:
        raise RuntimeError("expected one local stream")
    inlet = lsl.StreamInlet(streams[0], recover=False)
    stack.callback(inlet.close_stream)
    inlet.open_stream(timeout=3)
    if not outlet.wait_for_consumers(3):
        raise TimeoutError("local inlet unavailable")
    return outlet, inlet


def _timing(board, stamps, counters, fs, previous):
    """Include the boundary tick when checking for lost packets."""
    times = np.asarray(stamps, dtype=float)
    ids = np.asarray(counters, dtype=float)
    if previous is not None:
        times = np.r_[previous[0], times]
        ids = np.r_[previous[1], ids]
    if len(times) < 2 or not np.isfinite(times).all():
        return {"packet_loss": 1.}, stamps
    if board in ("cyton", "synthetic"):
        if (not np.all((0 <= ids) & (ids < 256) & (ids == np.floor(ids)))
                or np.any(np.diff(ids) % 256 != 1)):
            return {"packet_loss": 1.}, stamps
    steps = np.diff(times) * fs
    if np.any(steps <= 0):
        return {"packet_loss": 1.}, stamps
    # BrainFlow's software generator can wake in bursts on coarse OS timers.
    # Only for that generator with an intact counter, estimate the tick rate
    # from measured times, allowing for scheduling noise in the fitted slope.
    if board == "synthetic" and np.any(steps < .5) and len(times) > 2:
        x = np.arange(len(times), dtype=float)
        x -= x.mean()
        y = (times - times.mean()) * fs
        rate = (x @ y) / (x @ x)
        residual = y - rate * x
        if steps.max() > .05 * fs or np.ptp(residual) > .05 * fs:
            return {"packet_loss": 1.}, stamps
        noise = math.sqrt((residual @ residual) / ((len(times) - 2) * (x @ x)))
        return {"clock_drift_ppm": max(0., abs(rate - 1) - 4 * noise) * 1e6}, None
    if previous is not None:
        if steps[0] > 1.5:
            return {"packet_loss": 1.}, stamps
        if steps[0] < .5:
            return {"clock_drift_ppm": 1e6}, stamps
    return {}, stamps


def _receive(board, desc, rows, pair, count, deadline, offset=0., *, synthetic_origin=None):
    """Relay samples as they arrive. Only the inlet's rows go to the detector."""
    outlet, inlet = pair
    values: list[list[float]] = []
    stamps: list[float] = []
    counters: list[float] = []
    tick_zero = None
    while len(values) < count and time.monotonic() < deadline:
        available = board.get_board_data_count()
        if not available:
            time.sleep(.004)
            continue
        batch = board.get_board_data(min(available, count - len(values)))
        for sample in batch.T:
            native = float(sample[desc["timestamp_channel"]])
            if synthetic_origin is not None:
                # A triggered generator starts at tick zero. Preserve its
                # measured intervals, including bursts and dropped ticks.
                if not math.isfinite(native) or native <= 0:
                    return values, stamps, counters
                if tick_zero is None:
                    tick_zero = native
                stamp = synthetic_origin + (native - tick_zero)
            else:
                stamp = native + offset
            if not math.isfinite(stamp) or stamp <= 0:
                return values, stamps, counters
            outlet.push_sample(sample[rows].tolist(), stamp)
            row, when = inlet.pull_sample(timeout=max(0., min(.25, deadline - time.monotonic())))
            if row is None or when != stamp:
                return values, stamps, counters
            values.append(row)
            stamps.append(when)
            counter = desc.get("package_num_channel")
            counters.append(sample[counter] if counter is not None else math.nan)
    return values, stamps, counters


def _deliver(event, states, events, deadline=None):
    """Require a matching StateEvent from the receiving side of LSL."""
    states.push_sample([dumps(event)], event.t_emit)
    timeout = 1. if deadline is None else max(0., min(1., deadline - time.monotonic()))
    row, when = events.pull_sample(timeout=timeout)
    if row is None or when != event.t_emit:
        raise RuntimeError("missing state event")
    delivered = loads(row[0])
    if delivered != event:
        raise RuntimeError("mismatched state event")
    return delivered


def _run(device, desc, board, seconds, detector, consent, lsl, stack):
    fs = float(desc["sampling_rate"])
    rows = list(desc["eeg_channels"])
    if board == "synthetic":
        # Fixed test montage. Higher-numbered generator channels simulate
        # amplitudes above the live EEG quality limits.
        rows = rows[:4]
    names = tuple(s.strip() for s in desc.get("eeg_names", "").split(","))[:len(rows)]
    if len(names) != len(rows) or not all(names) or len(set(names)) != len(names):
        names = tuple(f"EEG{i + 1}" for i in range(len(rows)))
    first, count = sample_bounds(detector.window, fs)
    if not rows or first != 0 or count < 2 or count > int(seconds * fs):
        raise ValueError("invalid live window or EEG layout")
    chosen = tuple(name for name in detector.channels if name in names) if detector.channels else names
    selection = [names.index(name) for name in chosen]
    session = uuid4().hex
    eeg = _pair(lsl, stack, session, "EEG", names, fs)
    states, events = _pair(lsl, stack, session, "StateEvent")
    clock = lsl.local_clock
    source = "synthetic" if board == "synthetic" else "eeg"
    results = []
    previous = None
    capture = stack.enter_context(ExitStack())
    device.prepare_session()
    capture.callback(device.release_session)
    device.start_stream(int((seconds + 1) * fs))
    capture.callback(device.stop_stream)
    deadline = time.monotonic() + seconds
    offset = clock() - time.time()
    windows = int(seconds * fs) // count
    for index in range(windows):
        values, stamps, counters = _receive(device, desc, rows, eeg, count, deadline, offset)
        extra, measured = _timing(board, stamps, counters, fs, previous)
        now = clock()
        finished = len(stamps) < count or index + 1 == windows or time.monotonic() >= deadline
        if finished:
            capture.close()
        duration = detector.window[1]
        origin = stamps[0] if stamps else now - duration
        if stamps and (abs(stamps[-1] - now) > .5 or origin + duration - now > .05):
            extra["clock_drift_ppm"] = 1e6
            origin = now - duration
        if len(stamps) < count:
            extra["packet_loss"] = 1.
            origin = now - duration
        data = np.asarray(values, dtype=float).reshape(-1, len(rows)).T[selection]
        epoch = Epoch(data, fs, chosen, origin, origin + duration, extra=extra)
        # Wait out the final sample interval without trusting a future device clock.
        time.sleep(max(0., epoch.t1 - clock()))
        event = pipeline.evaluate(detector, epoch, consent, clock, {"input": source, "mode": "live"},
                                  timestamps=measured, eeg_stream=True)
        delivered = _deliver(event, states, events, None if finished else deadline)
        decision = pipeline.guard(delivered)
        done = clock()
        results.append(pipeline.Result(delivered, decision, max(0., done - epoch.t1) * 1000,
                                       (done - epoch.t0) * 1000))
        if finished:
            break
        previous = stamps[-1], counters[-1]
    return results


def live(board: str, detector: Detector, consent: Consent, *, seconds: float = 2.,
         transport: str | None = None, serial_port: str = "", mac_address: str = "",
         serial_number: str = "") -> list[pipeline.Result]:
    """Run once in a fresh process. Use consecutive windows starting at zero."""
    model, fields = _config(board, transport, serial_port, mac_address, serial_number)
    source = "synthetic" if board == "synthetic" else "eeg"
    consent.require(source)
    consent.require(*detector.sources)
    if not set(detector.sources) <= {source, "synthetic"}:
        raise ValueError("unsupported detector sources")
    if type(seconds) not in (float, int) or not 1 <= seconds <= 30:
        raise ValueError("seconds must be in [1, 30]")
    if detector.window[0] != 0 or not 0 < detector.window[1] <= seconds:
        raise ValueError("expected a sliding window starting at zero")
    lsl = local_lsl()
    from brainflow.board_shim import BoardIds, BoardShim, BrainFlowInputParams  # type: ignore[import-not-found]

    BoardShim.disable_board_logger()
    board_id = BoardIds[model].value
    params = BrainFlowInputParams()
    params.timeout = 5
    for key, value in fields.items():
        setattr(params, key, value)
    desc = BoardShim.get_board_descr(board_id)
    with ExitStack() as stack:
        return _run(BoardShim(board_id, params), desc, board, seconds, detector, consent, lsl, stack)
