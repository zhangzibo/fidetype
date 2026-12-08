"""Validate the keys for a tune-only smoke before opening any trial or decoder.

With no arguments, select the complete tune set. To check a subset, pass
--keys KEY [KEY ...]. Supply --split-sha256 from a separate verification of
the registered assignment, or prepare the canonical projection with
holdout.py write --tune-labels. That writer derives both partitions from
train and val_select metadata. The smoke trusts its local projection and
checks its source version. Neither route opens trial arrays or val_eval.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import holdout as H


def _train_keys(split, field):
    keys = split.get(field)
    if not isinstance(keys, list) or not all(
        isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*\|train\|(?:0|[1-9][0-9]*)", key)
        for key in keys
    ):
        raise ValueError("invalid training keys in split manifest")
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate keys in split manifest")
    return keys


def _check_projection(root, digest, tune):
    path = root / "t15-calho" / "tune-labels.json"
    if path.resolve() != path:
        raise ValueError("redirected tune references")
    if not path.is_file():
        raise ValueError("need independently verified --split-sha256 or prepared tune references")
    ref = json.loads(path.read_bytes())
    if not isinstance(ref, dict) or ref.get("split_sha256") != digest:
        raise ValueError("tune references differ from the split")
    labels = ref.get("texts")
    if not isinstance(labels, dict) or set(labels) != tune or not all(isinstance(v, str) for v in labels.values()):
        raise ValueError("tune references differ from the tune partition")
    version = H.tune_source_version(root / "m4-01-02-lookahead")
    if ref.get("source_labels_sha256") != H.tune_label_digest(version, digest, labels):
        raise ValueError("tune references differ from the prepared source")


def validated_tune_keys(requested=None, *, expected_split_sha256=None):
    """Return the whole validated batch in request order, or manifest order for the full set."""
    root = H.DERIVED_ROOT.resolve()
    path = root / "t15-calho" / "split.json"
    if path.resolve() != path:
        raise ValueError("redirected split manifest")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected_split_sha256 is not None and digest != expected_split_sha256:
        raise ValueError("split differs from the independently verified SHA-256")
    split = json.loads(raw)
    rule = split.get("rule") if isinstance(split, dict) else None
    expected = {"tune_rule": 5, "salt": H.SALT, "q": H.Q, "n_tune": H.N_TUNE,
                "tune": 250, "holdout_to_calibration": 1966, "holdout": 2216}
    if not isinstance(rule, dict) or any(rule.get(k) != v for k, v in expected.items()):
        raise ValueError("expected the registered rule-5 split")
    tune = _train_keys(split, "tune")
    cal = _train_keys(split, "calibration_holdout")
    held = _train_keys(split, "holdout")
    allowed = set(tune)
    if (len(tune) != rule["tune"] or len(cal) != rule["holdout_to_calibration"]
            or len(held) != rule["holdout"] or allowed.intersection(cal)
            or allowed.union(cal) != set(held)):
        raise ValueError("inconsistent tune and calibration partitions")

    batch = tuple(tune if requested is None else requested)
    if not batch or any(not isinstance(key, str) or key not in allowed for key in batch):
        raise ValueError("smoke input must contain only registered tune keys")
    if len(set(batch)) != len(batch):
        raise ValueError("duplicate smoke input keys")
    if expected_split_sha256 is None:
        _check_projection(root, digest, allowed)
    return batch


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keys", nargs="+", metavar="KEY", help="check a subset of the tune set")
    parser.add_argument("--split-sha256", metavar="DIGEST",
                        help="expected SHA-256 from independent rule-5 verification")
    args = parser.parse_args(argv)
    try:
        batch = validated_tune_keys(args.keys, expected_split_sha256=args.split_sha256)
    except (ValueError, OSError) as exc:
        # Avoid printing trial identifiers or local filesystem paths.
        message = "split manifest unavailable" if isinstance(exc, OSError) else str(exc)
        print(f"refused: {message}", file=sys.stderr)
        return 2
    print(f"validated {len(batch)} tune keys")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
