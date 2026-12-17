"""Read-only admission checks. No signal decoding, fitting, or private index writes."""
from collections import Counter
import importlib.util
import json
import os
from pathlib import Path

from fidetype.benchmark import scorecard, tracks
from fidetype.benchmark.timing_evidence import run_binding
from fidetype.decoders.keystroke import key_class

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent / "2026-11-08-m2-real-keystroke"


def local(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def meg_roster(cache):
    index = local("original_meg_index")
    blocks = index.select(cache)["blocks"]
    report = json.loads((ORIGINAL / "results/decoder.json").read_bytes())
    people, totals, per_subject = {}, Counter(), Counter()
    for row in blocks:
        side = json.loads(Path(row["npz"]).with_suffix(".json").read_bytes())
        s, person = row["subject"], side["participant"]
        if not person or people.setdefault(s, person) != person:
            raise ValueError("inconsistent participant")
        for seg in side["segments"]:
            if seg["is_training"]:
                continue
            n = sum(key_class(c) is not None for _, c in zip(seg["key_samples"], seg["key_chars"], strict=True))
            if n:
                part = seg["split"]
                totals[part] += n
                per_subject[s, part] += 1
                if part == "train":
                    per_subject[s, "keys"] += n
    if len(set(people.values())) != 10 or set(people) != set(report["subjects"]):
        raise ValueError("unexpected historical cohort")
    for s, old in report["subjects"].items():
        if (any(per_subject[s, part] != old[f"n_{part}_trials"] for part in ("train", "val", "test"))
                or per_subject[s, "keys"] != old["n_train_keys"]):
            raise ValueError("historical MEG trial counts changed")
    for part in ("val", "test"):
        if totals[part] != report["decoder_metrics"]["real"][part]["all"]["n_keys"]:
            raise ValueError("historical key count changed")
    return blocks, people, totals


def verify_truth(track, units, truth):
    by_id = {tracks.id_hash(track, u.id): u for u in units}
    if len(units) != len(by_id) or by_id.keys() != truth.keys():
        raise ValueError("scored roster differs")
    groups = Counter()
    for key, u in by_id.items():
        text = u.payload if track == "kt-semg" else u.payload.rsplit("|", 1)[0]
        if text != truth[key]["text"] or u.group != truth[key]["group"]:
            raise ValueError("reference mismatch")
        groups[u.group] += sum(c != "?" for c in text.split()) if track == "kt-semg" else len(text)
    return dict(units=len(units), keys=sum(groups.values()), clusters=sum(n > 0 for n in groups.values()))


def emg(root, track):
    kt = track == "kt-semg"
    split = tracks.load_split(track)
    derived = root / "derived" / ("p6-02-scorer" if kt else "p6-02b-v02-entries")
    data = root / "raw" / track
    opts = {}
    if not kt:
        data /= "extracted"
        opts = dict(cache=str(root / "cache/toronto-semg/v1"), sentences=str(root / "lm/eng_tatoeba_heldout.txt"))
    units = local("emg_card").checked_units(split, data, **opts)
    truth = scorecard.read_truth(derived / "truth" / (track + ".jsonl"), track)
    result = verify_truth(track, tracks.select_units(split, units, "test"), truth)
    if kt:
        sizes = [Path(u.ref["csv"]).stat().st_size for u in units if u.set == "run"]
        result.update(csv_bytes=sum(sizes), max_csv_bytes=max(sizes))
    regimes = {"lda-oracle": "cross-session"} if kt else {
        "cnn-xsession": "cross-session", "cnn-calib": "session-calibrated", "cnn-xsubject": "cross-subject"}
    policies = ("guard", "always-commit") if kt else ("crc", "trust", "always-commit")
    expected = {f"{track}__{decoder}__{policy}": regime for decoder, regime in regimes.items() for policy in policies}
    cards = HERE.parents[1] / "benchmark/results/v0.2"
    if {p.stem for p in cards.glob(track + "__*.json")} != set(expected):
        raise ValueError("public card inventory changed")
    bindings = set()
    for stem, regime in expected.items():
        path = derived / "submissions" / stem
        binding = run_binding(path, split)
        checked = scorecard.check_submission(track, path, split)
        if binding["regime"] != regime or not checked["controls_complete"] or run_binding(path, split) != binding:
            raise ValueError("submission or control mismatch")
        bindings.add(binding["submission_sha256"])
    if len(bindings) != len(expected):
        raise ValueError("duplicate submission bindings")
    return dict(result, bindings=len(bindings), verified_units=len(units))


def main():
    root = Path(os.environ.get("FIDETYPE_BCI_DATA", "").strip() or "~/bci-data").expanduser()
    blocks, people, totals = meg_roster(root / "cache/spanishbcbl/v1")
    print(json.dumps(dict(meg=dict(blocks=len(blocks), subjects=len(people), participants=len(set(people.values())),
                                   keys=totals), kt=emg(root, "kt-semg"), toronto=emg(root, "toronto-semg")), indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit(f"Admission failed ({type(exc).__name__})") from None
