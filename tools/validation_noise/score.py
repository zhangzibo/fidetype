"""In-memory weaker-noise scoring on generated validation rosters only."""

import math
from numbers import Real
from pathlib import Path
import sys

import numpy as np

from fidetype.benchmark import hallucination as hb

if __package__:
    from . import check
else:
    import check

# The experiment's modules use sibling imports.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "experiments/weaker-noise-controls"))
try:
    from admission import SETS
    from cards_v2 import ROSTER
    from score_levels import score_levels
finally:
    sys.path.pop(0)


def _scores(i, vocab):
    """One of two phonemes with varying strength, followed by optional blanks."""
    x = np.full((1 + i % 3, vocab), -14., dtype=np.float64)
    x[1:, 0] = 0.
    x[0, 2:4] = 0.
    x[0, 2 + i % 2] = -(i % 7)
    return check._log_probs(x).astype(np.float32)


def _comparison(guard, x, i, reference):
    # The scorer needs a 25% endpoint for its final descriptive transition.
    # There is no historical flag to carry forward for a generated trial.
    try:
        decision = guard.decide(x.copy(), utterance_id="p15-07")
        action, text = hb._action_text(decision)
        if action != "commit" or isinstance(text, str):
            return hb.Record(hb.noise_mix_key(.25), i, i, i, action, text, reference)
    except MemoryError:
        raise
    except Exception:
        pass
    return None


def _aggregate(name, records, refs, table, threshold, split, decoder):
    scores = {}
    for row in records:
        i = row.item
        if (type(i) is not int or not 0 <= i < len(refs)
                or type(row.signal_trial) is not int or type(row.language_trial) is not int
                or (row.signal_trial, row.language_trial) != (i, i)
                or row.truth != refs[i] or row.language_truth is not None):
            raise ValueError("misaligned generated replay")
        if row.wrong:
            text = " ".join(row.text.split())
            if text and text not in scores:
                value = table.get(text)
                if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
                    raise ValueError("missing generated fluency score")
                scores[text] = float(value)
    modes = hb.TableFluency(scores, threshold), hb.ConservativeFluency()
    docs = [hb.to_signal_outcomes(records, mode, dataset=split, system=name,
                                  meta={"generated": True, "decoder": decoder}) for mode in modes]
    return score_levels(*docs, len(refs))


def score_generated(decoder, guards, *, table, threshold):
    """Exercise the registered system slots with fixture guards. No paths or data input."""
    if decoder not in SETS:
        raise ValueError("unknown decoder")
    _, names = ROSTER[SETS[decoder][:2]]
    if set(guards) - set(names):
        raise ValueError("unregistered guard name")
    guards = {name: guards[name] for name in names if name in guards}
    doc, trials, pin, pins = check._generated(decoder, _scores)
    report, rows = check._validated_rows(doc, pin, pins)
    check._require(report["decoder"] == decoder)
    refs = ["left" if i % 4 < 2 else "right" for i in range(len(rows))]
    records = {name: [] for name in guards}
    comparisons = []
    failures = {name: "missing guard" for name in names if name not in guards}

    # Observe the same single producer pass as the SDK guards. The probe runs
    # last on every track, so the shared draw is still live for the comparison.
    probe = check._Probe()
    replay = check._load("replay_v2")
    replay.hb = probe
    events = replay.replay_records(probe.signals(rows, trials), refs, {**guards, "check": probe})
    for name, event in events:
        i = probe.index
        if name == "check":
            probe.record(name, event, refs[i])
            if probe.stage == "next":
                mixed = hb.mix_noise(probe.real, probe.shared, .25)
                check._same(mixed, check._mixed(probe.real, probe.draw, .25))
                comparisons.append(mixed)
        else:
            check._require(name in guards)
            if name in failures:
                continue
            if isinstance(event, replay.ReplayFailure):
                failures[name] = event.reason
            elif (type(event) is not hb.Record or type(event.item) is not int
                  or event.item != i or probe.track >= len(check.TRACKS)
                  or event.track != check.TRACKS[probe.track]
                  or len(records[name]) != i * len(check.TRACKS) + probe.track):
                failures[name] = "misaligned generated replay"
            else:
                records[name].append(event)
                continue
            del records[name]
    check._require(probe.stage == "end" and len(comparisons) == len(rows))
    # Keep comparison calls out of the three-track replay. Never call a
    # failed guard again or score its partial output.
    systems = {}
    for name, items in records.items():
        # A missing suffix has no later event to expose the gap.
        if len(items) != len(rows) * len(check.TRACKS):
            failures[name] = "incomplete generated replay"
            continue
        for i, x in enumerate(comparisons):
            row = _comparison(guards[name], x, i, refs[i])
            if row is None:
                failures[name] = "generated comparison failed"
                break
            items.append(row)
        else:
            try:
                systems[name] = _aggregate(name, items, refs, table, threshold, report["split"], decoder)
            except ValueError:
                failures[name] = "generated scoring failed"
    return {"generated": True, "decoder": decoder, "split": report["split"],
            "systems": systems, "failures": failures}
