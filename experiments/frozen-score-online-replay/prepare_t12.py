"""Build a private T12 candidate from the two historical decision archives and test inputs."""

import argparse
import hashlib
import io
import json
import math
import os
import re
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from fidetype.adapters.b2t25 import normalize_words
from fidetype.trust.content import CommitGate
from fidetype.trust.policy import Action, DecisionPolicy, PolicyConfig, PolicyInputs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import replay

V2 = "2026-11-13-confirmatory-t12-v2"
REGISTRATION = HERE.parent / V2
REPLICA = HERE.parent / "2026-11-18-p5-24-prefix-commits/results"
PRIMARY_ROWS = "p5-23/decisions-p5-23-t12-v2-learned.json"
REPLICA_ROWS = "p5-24/decisions-p5-24-t12-v2-sentence.json"
EVIDENCE_FIELDS = ("i", "score", "p_top1", "guard_risk", "action", "raw", "top1", "text", "truth")
PROTOCOL = "43c88bacf8870c8c65b276fef3fc046e81d83e71"
GUARD_ID = "tcfg-4131ce53f292693c"


def read(path):
    return json.loads(path.read_bytes())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def archive_members(root, names, expected_md5):
    """Identify original test MATs by their bytes inside the registered CC0 deposit."""
    wanted = {f"competitionData/test/{name}.mat": name for name in names}
    digests = {}
    with (root / "raw/b2t24/competitionData.tar.gz").open("rb") as source:
        require(hashlib.file_digest(source, "md5").hexdigest() == expected_md5,
                "original archive checksum mismatch")
        source.seek(0)
        with tarfile.open(fileobj=source, mode="r|gz") as archive:
            for entry in archive:
                name = wanted.get(entry.name.removeprefix("./"))
                if name is not None:
                    require(entry.isfile() and name not in digests, "unexpected test archive member")
                    digest = hashlib.sha256()
                    with archive.extractfile(entry) as member:
                        for chunk in iter(lambda: member.read(1024 * 1024), b""):
                            digest.update(chunk)
                    digests[name] = digest.digest()
    require(set(digests) == set(names), "original test archive membership mismatch")
    return digests


def pool_bins(z, idx, part="pool"):
    # Inspect the historical input's NPY header without loading neural samples.
    with z.open(f"{part}_X{idx}.npy") as member:
        require(np.lib.format.read_magic(member) == (1, 0), "unexpected pool array format")
        shape, _, dtype = np.lib.format.read_array_header_1_0(member)
        require(len(shape) == 2 and shape[1] == 512 and dtype == np.float16, "invalid pool features")
        require(member.tell() + math.prod(shape)*dtype.itemsize == z.getinfo(member.name).file_size,
                "pool array length mismatch")
        return shape[0]


def project(root, score_hash):
    derived = root / "derived"
    cfg = read(REGISTRATION / "config.json")
    roster = read(REGISTRATION / "results/prep.json")["sessions"]
    sessions = [s for s in roster if s["role"] == "test"]
    require(len(sessions) == 10 and all(s["n_pool"] == 40 for s in sessions), "wrong test cohort")
    names = [s["session"] for s in sessions]
    require(names == sorted(set(names)), "unexpected session order")
    cache = derived / V2
    pin = cfg["decoder_checkpoint_sha256"]
    with (root / "runs/t12-v2-final/best.pt").open("rb") as checkpoint:
        require(hashlib.file_digest(checkpoint, "sha256").hexdigest() == pin, "decoder checkpoint mismatch")
    require(read(cache / "logprobs-meta.json")["checkpoint_sha256"] == pin, "decoder cache mismatch")

    guard = read(replay.BASE / "guard-p5-23-t12-v2-learned.json")
    replica = read(REPLICA / "guard-p5-24-t12-v2-sentence.json")
    a, b = guard["config"], replica["config"]
    require({k:v for k,v in a.items() if k not in ("name", "recipe")} ==
            {k:v for k,v in b.items() if k not in ("name", "recipe")}, "replica config differs")
    require({k:v for k,v in a["recipe"].items() if k != "decoder_id"} ==
            {k:v for k,v in b["recipe"].items() if k != "decoder_id"}, "replica recipe differs")
    sheet = guard["sheet"]
    require(sheet["config_id"] == GUARD_ID and sheet["commit_threshold"] == 0.28,
            "unexpected learned guard")
    pc = a["policy"]
    require(pc["commit_p"] == "inf" and not pc["offer_words"] and pc["final_fallback"] == "offer"
            and pc["offer_max_k"] == 1 and pc["abstain_risk"] > 1 and a["use_guard"],
            "fallback is not identifiable from the archived fields")
    policy = DecisionPolicy(PolicyConfig(**{**pc, "commit_p": math.inf}))
    gate = CommitGate.from_dict(a["commit_gate"])
    primary, check = read(derived / PRIMARY_ROWS), read(derived / REPLICA_ROWS)
    require(len(primary) == len(check) == 400, "wrong decision count")
    original = archive_members(root, names, cfg["archive_md5"])
    rows = []
    for session in sessions:
        name, count = session["session"], session["n_pool"]
        path = root / "raw/b2t24/extracted/competitionData/test" / (name + ".mat")
        content = path.read_bytes()
        require(hashlib.sha256(content).digest() == original[name], "extracted test source mismatch")
        mat = loadmat(io.BytesIO(content), variable_names=["sentenceText", "blockIdx", "tx1"])
        del content
        cues = mat["sentenceText"]
        signals = mat["tx1"].ravel()
        blocks = mat["blockIdx"].ravel()
        require(len(cues) == len(signals) == len(blocks) == count and
                np.all(np.diff(blocks.astype(np.int64)) >= 0), "test source membership or order mismatch")
        with zipfile.ZipFile(cache / (name + ".npz")) as z:
            members = [p for p in z.namelist() if p.startswith("pool_X")]
            require(sorted(members) == sorted(f"pool_X{i}.npy" for i in range(count)), "pool roster mismatch")
            for i in range(count):
                ordinal = len(rows)
                row, other = primary[ordinal], check[ordinal]
                require(all(row[k] == other[k] for k in EVIDENCE_FIELDS) and
                        type(row["i"]) is int and row["i"] == ordinal, "independent decision row mismatch")
                truth = normalize_words(str(cues[i]).rstrip())
                require(row["truth"] == truth, "original reference join mismatch")
                top = row["top1"]
                require(isinstance(top, str) and top == " ".join(top.split()), "top choice format mismatch")
                bins = pool_bins(z, i)
                require(bins == signals[i].shape[0] and bins > 0, "measured duration mismatch")
                s, risk, prob = (row[k] for k in ("score", "guard_risk", "p_top1"))
                require(all(type(x) in (int, float) and 0 <= x <= 1 for x in (s, risk, prob)),
                        "invalid archived score")
                commit = bool(top) and s >= sheet["commit_threshold"] and gate.violation(top, risk) is None
                require(commit == (row["action"] == "commit") and
                        (not commit or " ".join(row["text"].split()) == top), "offline commit mismatch")
                # With this config both set branches offer on a final nonempty candidate.
                inputs = PolicyInputs((top,) if top else (), prob, (), guard_risk=risk)
                fallback = policy.decide(inputs, final_attempt=True).action
                require(row["raw"] == (Action.COMMIT if commit else fallback).value, "fallback decision mismatch")
                key = f"b2t24/t12-v2/{name}/pool/{i}".encode("ascii")
                item_id = hashlib.sha256(key).hexdigest()
                score_hash.update(f"{ordinal} {item_id} {float(s).hex()} {int(commit)}\n".encode("ascii"))
                rows.append(dict(ordinal=ordinal, item_sha256=item_id,
                                 score=s if commit else None, fallback_offer=fallback == Action.OFFER,
                                 exact=top == truth, truth_words=len(truth.split()), truth_chars=len(truth),
                                 top_words=len(top.split()), neural_bins=bins))
    replay.validate(rows, sheet["commit_threshold"])
    return {"dataset":"t12", "config_id":sheet["config_id"], "rows":rows}


def attestation(path, trusted_sha):
    require(re.fullmatch("[a-f0-9]{64}", trusted_sha or "") is not None, "trusted attestation digest required")
    content = path.read_bytes()
    require(hashlib.sha256(content).hexdigest() == trusted_sha, "attestation digest mismatch")
    proof = json.loads(content)
    cfg = read(REGISTRATION / "config.json")
    fixed = {"schema": "t12-frozen-scores-attestation/1", "protocol": PROTOCOL,
             "config_id": GUARD_ID, "n_trials": 400, "archive_md5": cfg["archive_md5"],
             "checkpoint_sha256": cfg["decoder_checkpoint_sha256"]}
    require(isinstance(proof, dict) and set(proof) == set(fixed) | {
        "basis", "ordered_scores_sha256", "projection_sha256"
    } and all(proof[k] == v for k, v in fixed.items()), "attestation source or protocol mismatch")
    require(proof["basis"] in ("independent-decoder-reconstruction", "authenticated-historical-score-record"),
            "independent score provenance required")
    for field in ("ordered_scores_sha256", "projection_sha256"):
        require(isinstance(proof[field], str) and re.fullmatch("[a-f0-9]{64}", proof[field]),
                "invalid attested digest")
    return proof


def store_candidate(out, data, *, verify):
    """Verify exact bytes or publish a complete private candidate without replacement."""
    if verify:
        require(out.read_bytes() == data, "candidate differs from reconstruction")
        return
    out.parent.mkdir(exist_ok=True)
    path = None
    try:
        with tempfile.NamedTemporaryFile(dir=out.parent, delete=False) as staged:
            path = Path(staged.name)
            staged.write(data)
        os.link(path, out)
    finally:
        if path is not None:
            path.unlink(missing_ok=True)


def private_directory(root, scratch):
    """Keep optional scratch outside both the source tree and the repository."""
    if scratch is None:
        return root / "derived/p5-25"
    path = scratch.resolve(strict=True)
    temp = Path(tempfile.gettempdir()).resolve()
    require(path.is_dir() and path != temp and path.is_relative_to(temp)
            and not path.is_relative_to(root) and not path.is_relative_to(HERE.parents[1]),
            "scratch must be a private TEMP subdirectory outside the data root and repo")
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-root", type=Path, required=True, help="private BCI data root")
    p.add_argument("--scratch", type=Path, help="existing private TEMP subdirectory for the projection")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="reconstruction only; supplies no admission")
    mode.add_argument("--admit", action="store_true", help="check an independently authenticated attestation")
    p.add_argument("--attestation", type=Path)
    p.add_argument("--attestation-sha256", help="digest received from the independent source verifier")
    args = p.parse_args()
    if args.admit and not (args.attestation and args.attestation_sha256):
        p.error("admission requires an independent attestation and its trusted digest")
    if not args.admit and (args.attestation or args.attestation_sha256):
        p.error("attestation arguments require --admit")
    proof = attestation(args.attestation, args.attestation_sha256) if args.admit else None
    root = args.data_root.resolve()
    out = private_directory(root, args.scratch) / "t12-candidate.json"
    require(not out.resolve().is_relative_to(HERE.parents[1]) and out.resolve() == out and not out.is_symlink(),
            "output must be in private storage")
    score_hash = hashlib.sha256()
    data = json.dumps(project(root, score_hash), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    digest = hashlib.sha256(data).hexdigest()
    if proof is not None:
        require(score_hash.hexdigest() == proof["ordered_scores_sha256"], "independently bound scores differ")
        require(digest == proof["projection_sha256"], "independently bound projection differs")
    store_candidate(out, data, verify=args.verify or args.admit)
    print("Admitted projection SHA-256" if args.admit else "Unattested candidate SHA-256", digest)


if __name__ == "__main__":
    main()
