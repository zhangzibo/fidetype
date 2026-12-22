"""ATTLAPSE clock checks and unfiltered, pre-stimulus BDF windows."""
import csv
import json
import math
from pathlib import Path

import numpy as np


FS = 2048
WINDOW = 8192
GAP = 205
OUTCOME = 3072
CHANNELS = ("eog_up", "eog_down", "eog_left", "eog_right", "left_ear", "right_ear",
            "Fz", "FCz", "Cz", "CPz", "Pz", "POz", "O1", "O2")
_PREFIX = [f"{bank}{i}" for bank, n in (("A", 32), ("B", 32), ("EXG", 8)) for i in range(1, n + 1)]
_CODES = {"stimulus_go": 1, "stimulus_no_go": 2, "response": 4, "start_probe": 8, "end_probe": 16}


def _tsv(path, required):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        keys = reader.fieldnames or []
        if len(set(keys)) != len(keys) or not set(required) <= set(keys):
            raise ValueError("invalid sidecar columns")
        for row in reader:
            if None in row or any(row[k] is None for k in required):
                raise ValueError("incomplete sidecar row")
            yield row


def _layout(bdf, channels):
    # BDF stores each header field across all channels before the next field.
    with bdf.open("rb", buffering=0) as f:
        if f.read(8) != b"\xffBIOSEMI":
            raise ValueError("expected BioSemi BDF")
        f.seek(184)
        offset, fmt = int(f.read(8)), f.read(44).strip()
        records, duration, width = int(f.read(8)), float(f.read(8)), int(f.read(4))
        if (width not in (73, 80) or offset != 256 * (width + 1) or fmt != b"24BIT"
                or records <= 0 or duration != 1 or bdf.stat().st_size != offset + records * width * FS * 3):
            raise ValueError("invalid BDF layout or length")
        header = f.read(offset - 256)

    def field(start, size):
        return [header[start * width + i * size:start * width + (i + 1) * size].strip()
                for i in range(width)]

    names = [s.decode("ascii") for s in field(0, 16)]
    if names[:72] != _PREFIX or names[-1] != "Status" or any(int(n) != FS for n in field(216, 8)):
        raise ValueError("unexpected BDF channels or sample rate")
    info = json.loads(bdf.with_suffix(".json").read_text(encoding="utf-8-sig"))
    if (info["SamplingFrequency"] != FS or info["EEGChannelCount"] != 64 or info["EOGChannelCount"] != 4
            or round(info["RecordingDuration"] * FS) != records * FS - 1):
        raise ValueError("recording metadata mismatch")
    rows = list(_tsv(channels, ("name", "type", "units", "sampling_frequency")))
    if len(rows) != 73 or len({r["name"] for r in rows}) != 73:
        raise ValueError("invalid channel table")
    # The 73-row sidecar maps the common prefix, even for the wider BDF.
    indices = [66, 67, 68, 69, 64, 65, 37, 46, 47, 31, 30, 29, 26, 63]
    units = field(96, 8)
    for i, name, kind in zip(indices, CHANNELS, ["EOG"] * 4 + ["MISC"] * 2 + ["EEG"] * 8, strict=True):
        r = rows[i]
        if (r["name"] != name or r["type"] != kind or float(r["sampling_frequency"]) != FS
                or r["units"] not in ("µV", "uV") or units[i] not in (b"uV", b"\xb5V")):
            raise ValueError("channel mapping or unit mismatch")
    lo, hi, dmin, dmax = (np.array(field(pos, 8))[indices].astype(float) for pos in (104, 112, 120, 128))
    if not (np.isfinite([lo, hi]).all() and (lo < hi).all()
            and (dmin == -(1 << 23)).all() and (dmax == (1 << 23) - 1).all()):
        raise ValueError("invalid BDF calibration")
    gain = (hi - lo) / (dmax - dmin)
    return records, width, offset, indices, gain, lo - dmin * gain


def _targets(path, length):
    go, responses, starts, ends = [], [], [], []
    nogo = 0
    previous, stimulus = -1, -OUTCOME
    for row in _tsv(path, ("trial_type", "value", "sample", "onset")):
        code = _CODES.get(row["trial_type"])
        if code is None or float(row["value"]) != code:
            raise ValueError("unexpected event type or code")
        s, onset = int(row["sample"]), float(row["onset"])
        if not (previous < s < length and math.isfinite(onset) and round(onset * FS) == s):
            raise ValueError("invalid event clock or order")
        previous = s
        inside = len(starts) != len(ends)
        if code in (1, 2):
            if inside or s - stimulus < OUTCOME:
                raise ValueError("stimulus inside probe or too close to another stimulus")
            stimulus = s
            if code == 1:
                go.append(s)
            else:
                nogo += 1
        elif code == 4:
            responses.append(s)
        elif code == 8 and not inside:
            starts.append(s)
        elif code == 16 and inside:
            ends.append(s)
        else:
            raise ValueError("unpaired probe")
    if len(go) not in (719, 720) or nogo != 90 or len(starts) != 15 or len(ends) != 15:
        raise ValueError("unexpected stimulus or probe count")

    samples = np.asarray(go, dtype=np.int64)
    segments = np.searchsorted(starts, samples)
    tail = segments == len(starts)
    samples, segments = samples[~tail], segments[~tail]
    history = samples - WINDOW - GAP >= np.asarray([0, *ends[:-1]])[segments]
    outcome = samples + OUTCOME <= np.asarray(starts)[segments]
    keep = history & outcome
    samples, segments = samples[keep], segments[keep]

    presses = np.asarray(responses, dtype=np.int64)
    begin, valid, stop = np.searchsorted(presses, [samples, samples + GAP, samples + OUTCOME])
    hit = valid < stop
    timely = np.zeros(len(samples), dtype=bool)
    timely[hit] = presses[valid[hit]] - samples[hit] < 1024
    counts = dict(go=len(go), nogo=nogo, response=len(responses), probes=len(starts),
                  excluded_tail=int(tail.sum()), excluded_history=int((~history).sum()),
                  excluded_outcome=int((history & ~outcome).sum()), complete=len(samples),
                  anticipations=int((begin < valid).sum()), multiple=int((stop - valid >= 2).sum()),
                  miss=int((~hit).sum()), slow=int((hit & ~timely).sum()), timely=int(timely.sum()))
    return counts, samples, segments, (~timely).astype(int)


def _batches(bdf, layout, samples, segments, y):
    records, width, offset, indices, gain, bias = layout
    raw = np.memmap(bdf, mode="r", offset=offset, dtype=np.uint8, shape=(records, width, FS, 3))
    for start in range(0, len(samples), 32):
        batch = slice(start, start + 32)
        packed = np.empty((len(samples[batch]), len(indices), WINDOW, 3), dtype=np.uint8)
        for dest, s in zip(packed, samples[batch], strict=True):
            record, pos = divmod(int(s) - WINDOW - GAP, FS)
            used = 0
            while used < WINDOW:
                n = min(FS - pos, WINDOW - used)
                dest[:, used:used + n] = raw[record, indices, pos:pos + n]
                used += n
                record, pos = record + 1, 0
        # Sign-extend the high byte before appending the other little-endian bytes.
        codes = packed[..., 2].view(np.int8).astype(np.int32)
        for byte in (1, 0):
            codes <<= 8
            codes |= packed[..., byte]
        data = codes * gain[:, None]
        data += bias[:, None]
        yield samples[batch], segments[batch], y[batch], data


def recording(events_path: Path):
    """Validate one recording, then yield chronological batches with zero-based segments."""
    if not events_path.name.endswith("_events.tsv"):
        raise ValueError("expected a BIDS events path")
    prefix = events_path.name.removesuffix("_events.tsv")
    bdf = events_path.with_name(prefix + "_eeg.bdf")
    layout = _layout(bdf, events_path.with_name(prefix + "_channels.tsv"))
    counts, samples, segments, y = _targets(events_path, layout[0] * FS)
    counts["channels"] = layout[1]
    return counts, _batches(bdf, layout, samples, segments, y)
