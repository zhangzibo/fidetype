"""Compare pinned F-U1-s2 training labels privately, in the draft's M4 source order."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import warnings

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_m4_v2 import PARTS, TABLE, unique_object
from pin_sources_v2 import committed, local
from static_policy_v2 import _definitions, SOURCES
from verify_top1_aggregate_v2 import PHASE_C
from fidetype.adapters.b2t25 import VOCAB, normalize_words

HERE = Path(__file__).resolve().parent
M4 = "derived/m4-01-02-lookahead"
FROZEN = "derived/p15-cg2/runs/F-U1-s2/items"
LEXICON = "lexicon/cmudict/cmudict.dict"
RELEASE = "src/fidetype/pretrained/manifests/t15-m4-13.json"
SEED_MAPPING = "38c107bbe6d853c126921e9442c8b2dbaedb5fc86d346c1d919ab88668678b8d"


def checked(path, pin, identities=None):
    require(isinstance(pin, str) and re.fullmatch("[0-9a-f]{64}", pin))
    with path.open("rb") as stream:
        if identities is not None:
            stat = os.fstat(stream.fileno())
            identity = stat.st_dev, stat.st_ino
            require(identity not in identities)
            identities.add(identity)
        data = stream.read()
    require(hashlib.sha256(data).hexdigest() == pin)
    return data


def parse(data):
    return json.loads(data, object_pairs_hook=unique_object)


def exact_keys(obj, keys):
    require(isinstance(obj, dict) and obj.keys() == set(keys))


def inventory(names, release):
    cg = committed("experiments/2026-12-04-commit-guard-v2/config.json")["frozen"]["sha256"]
    base = "derived/p15-49/base/final.pt"
    guard = "derived/p15-cg/guard/start_guard.json"
    fixed = {key: cg["<bci-data>/" + key] for key in (base, guard)}
    fixed[f"{M4}/sessions.json"] = hashlib.sha256(json.dumps(names).encode()).hexdigest()
    for row in release["files"]:
        if row["role"] == "text":
            key = LEXICON if row["name"] == "cmudict.dict" else "lm/" + row["name"]
            fixed[key] = row["sha256"]
    files = {*fixed, f"{M4}/texts.json"}
    for s in PHASE_C:
        files.update((f"{M4}/{names[s]}.npz", f"{FROZEN}/S{s}.jsonl"))
    require(len(files) == 21 and LEXICON in fixed)
    return files, fixed


def require(condition):
    if not condition:
        raise ValueError("invalid comparison inputs")


def member(root, name):
    path = local(root / name)
    require(path == root / name and path.is_file())
    return path


def pinned_source(path, blob):
    source = path.read_bytes().replace(b"\r\n", b"\n")
    header = f"blob {len(source)}\0".encode()
    require(hashlib.sha1(header + source).hexdigest() == blob)
    return source


def verified_permutations(donors):
    """Freeze the permutations used below and check the same serialized grid as preparation."""
    grid = []
    permutations = {}
    for session, size in PHASE_C.items():
        positions = tuple(range((size - (48 if session == 17 else 0) + 1) // 2))
        permutations[session] = []
        for seed in range(11, 16):
            for arm_index, arm in enumerate(("CL", "PZ")):
                mapping = donors(positions, session, seed, arm)
                perm = [mapping[i] for i in positions]
                dropout_seed = int(np.random.default_rng([seed, session, arm_index]).integers(2**31))
                grid.append([session, seed, arm, dropout_seed, perm])
                if arm == "PZ":
                    permutations[session].append(perm)
    require(hashlib.sha256(json.dumps(grid, separators=(",", ":")).encode()).hexdigest() == SEED_MAPPING)
    return permutations


def source_order(archive, session, counts, order):
    sizes, known = [], {}
    for part in PARTS:
        n = counts["n_" + part]
        if part + "_n" in archive:
            count = archive[part + "_n"]
            require(count.shape == () and count.dtype.kind in "iu" and int(count) == n)
        else:
            require(n == 0)
        flags = archive[part + "_known"] if n else np.zeros(0, bool)
        require(flags.shape == (n,) and np.isin(flags, (0, 1)).all()
                and n - int(flags.sum()) == counts["n_" + part + "_oov"])
        sizes.append(n)
        known[part] = flags
    return [(f"{session}|{part}|{i}", part, i) for part, i in order(*sizes) if known[part][i]]


def compare(root, manifest, pin, other, other_manifest, other_pin):
    root, other = local(root), local(other)
    manifest, other_manifest = local(manifest), local(other_manifest)
    paths_seen = set()
    pins = parse(checked(manifest, pin, paths_seen))
    independent = parse(checked(other_manifest, other_pin, paths_seen))
    counts = committed(TABLE)["sessions"]
    names = [r["session"] for r in counts]
    release = committed(RELEASE)
    files, expected = inventory(names, release)
    exact_keys(pins, files)
    require(all(isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v) for v in pins.values()))
    require(all(pins[k] == v for k, v in expected.items()))
    exact_keys(independent, ("run", "basis", "files"))
    require(independent["run"] == "F-U1-s2" and independent["basis"] in ("historical-copy", "reproduced"))
    exact_keys(independent["files"], [f"S{s}.jsonl" for s in PHASE_C])

    def read(name):
        return checked(member(root, name), pins[name])

    require(parse(read(f"{M4}/sessions.json")) == names)
    texts = parse(read(f"{M4}/texts.json"))
    lex_bytes = read(LEXICON)
    # Give the original parser the exact verified bytes, without reopening or staging a private file.
    t15 = pinned_source(HERE.parent / "2026-11-15-m4-13-long-train/t15.py", "1afcaa237eb58f078094d7696789a5cdf8450718")
    cmu = _definitions(t15, ("load_cmudict", "phonemize"),
                       {"re": re, "open": lambda *a, **kw: io.StringIO(lex_bytes.decode("utf-8"))})
    lex = cmu.load_cmudict(None)
    e2 = _definitions(pinned_source(SOURCES["e2"], "67f75bb30f6ce3c50420b8981f1a9004f07a8b27"),
                      ("norm", "stream_order"), {})
    arch = release["architecture"]
    donors = _definitions(pinned_source(HERE / "producer_v2.py", "53f22c976527549e4f7fc17dc51d111be2579442"), ("_donors",),
                          {"np": np, "ARMS": ("CL", "PZ")})._donors
    permutations = verified_permutations(donors)
    totals = dict(files=len(PHASE_C), byte_matches=0, source_rows=0, training_rows=0,
                  text_differences=0, phone_label_differences=0,
                  selected_eligible=0, independent_eligible=0, eligibility_differences=0,
                  permuted_eligibility_differences=0)
    for s in PHASE_C:
        filename = f"S{s}.jsonl"
        key = f"{FROZEN}/{filename}"
        left = map(parse, checked(member(root, key), pins[key], paths_seen).splitlines())
        right_pin = independent["files"][filename]
        right = map(parse, checked(member(other, filename), right_pin, paths_seen).splitlines())
        totals["byte_matches"] += pins[key] == right_pin
        session = names[s]
        exact_keys(texts[session], PARTS)
        for part in PARTS:
            require(isinstance(texts[session][part], list) and len(texts[session][part]) == counts[s]["n_" + part])
        lengths, targets = {}, {}
        with np.load(io.BytesIO(read(f"{M4}/{session}.npz")), allow_pickle=False) as archive:
            require(len(archive.files) == len(set(archive.files)))
            order = source_order(archive, session, counts[s], e2.stream_order)
            require(len(order) == 69 + PHASE_C[s])
            start = 69 + (48 if s == 17 else 0)
            training = [key for key, _, _ in order[start::2]]
            for idx, ((key, part, i), a, b) in enumerate(zip(order, left, right, strict=True)):
                phase = "A" if idx < 24 else "B" if idx < 69 else "C"
                for row in (a, b):
                    require(all(type(row[k]) is int for k in ("si", "idx", "i", "n_bins")))
                    require((row["si"], row["idx"], row["id"], row["part"], row["i"], row["phase"], row["shown"])
                            == (s, idx, key, part, i, phase, "base"))
                totals["source_rows"] += 1
                require(a["n_bins"] == b["n_bins"] > 0)
                if key not in training:
                    if phase != "B":
                        truth = texts[session][part][i]
                        require(isinstance(truth, str) and truth.split() and
                                normalize_words(truth) == truth == a["truth"] == b["truth"])
                        phones, known = cmu.phonemize(truth, lex)
                        ref = archive[f"{part}_ph{i}"]
                        require(known and phones and ref.ndim == 1 and ref.dtype.kind in "iu"
                                and [VOCAB.index(ph) for ph in phones] == ref.tolist())
                    continue
                signal = archive[f"{part}_X{i}"]
                require(signal.ndim == 2 and signal.shape[0] == a["n_bins"])
                lengths[key] = max(0, (a["n_bins"] - arch["patch"]) // arch["stride"] + 1)
                totals["training_rows"] += 1
                require(isinstance(a["top1"], str) and isinstance(b["top1"], str))
                totals["text_differences"] += a["top1"] != b["top1"]
                labels = []
                for row in (a, b):
                    phones, known = cmu.phonemize(e2.norm(row["top1"]), lex)
                    if known:
                        require(all(ph in VOCAB[1:] for ph in phones))
                    labels.append(phones if known and phones else None)
                totals["phone_label_differences"] += labels[0] != labels[1]
                targets[key] = [None if ph is None else len(ph) + sum(x == y for x, y in zip(ph, ph[1:]))
                                for ph in labels]
        def eligible(donor, recipient):
            return [n is not None and n <= lengths[recipient] for n in targets[donor]]

        for key in training:
            a_ok, b_ok = eligible(key, key)
            totals["selected_eligible"] += a_ok
            totals["independent_eligible"] += b_ok
            totals["eligibility_differences"] += a_ok != b_ok
        for perm in permutations[s]:
            for recipient, donor_index in zip(training, perm, strict=True):
                a_ok, b_ok = eligible(training[donor_index], recipient)
                totals["permuted_eligibility_differences"] += a_ok != b_ok
    return totals


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid comparison arguments.\n")


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    for name in ("root", "manifest", "independent", "independent_manifest"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--independent-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            result = compare(args.root, args.manifest, args.source_sha256, args.independent,
                             args.independent_manifest, args.independent_sha256)
    except Exception:
        print("Invalid or unverified comparison inputs.", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return int(any(result[k] for k in ("text_differences", "phone_label_differences",
                                       "eligibility_differences", "permuted_eligibility_differences")))


if __name__ == "__main__":
    raise SystemExit(main())
