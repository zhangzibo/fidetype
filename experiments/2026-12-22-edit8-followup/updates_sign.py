"""Offline amendment 2. Reuse the registered runner, isolating the P15-03 sign policy."""
import argparse
from contextlib import contextmanager
import hashlib
from pathlib import Path
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import control
import recipes
from inputs import EXP, require

OUTPUT = "2026-12-23-edit8-updates-sign"
HISTORICAL = EXP / "2026-11-17-p15-03-f1-m4-13"
TRUST = EXP.parent / "src/fidetype/trust"
# LF-normalized Git blob IDs. The 97a2fc4f proposal script changed only its
# documentation at 442c3e4f. Pin the current executable and the registered gate.
PINS = {
    HISTORICAL / "plan.md": "2c4cb1704f74a6ec69eac05cb4d5a8fd10f66fdf",
    HISTORICAL / "run.py": "e60fbf13a85837300980370c09ad88b1ac6414b9",
    HISTORICAL / "results/results.json": "56fc9fee9202a981e8cd427ec3980e3247013056",
    TRUST / "adaptive.py": "f8a3d7d3b686d9d0dfaebac6d95c71467121e47b",
    TRUST / "update_hooks.py": "f3a69e682b94de4b73d7d7468f830acb5f8b5120",
    TRUST / "session_risk.py": "272659c9df763cb7e6b9eb2d23b271e12b0c29fc",
    HERE / "plan.md": "30503d2d7073acfbd07e376316e6c4daf7d6ae82",
    HERE / "amendment-1.md": "f8d3dbe4f6d5182d9c49acb62b9b98c61b849383",
    HERE / "run.py": "40f763bc5bd545175905235527e96423eab48fd8",
    HERE / "control.py": "c79072054391fdbb060aef6afd5c58e5c7e9377a",
    HERE / "inputs.py": "60b52a7a9292c3e2ee7caa321a12816b0c29e286",
    HERE / "recipes.py": "611f1a95ebbfec5b26832d6816d485ca091139cb",
    HERE / "compare.py": "ba50fa87419ba1a89a2cffc2c9787aabc113209c",
}
AMENDMENT = (HERE / "updates_sign.py", HERE / "test_updates_sign.py", HERE / "amendments-2-updates.md")


def binding():
    h = hashlib.sha256(control.encode([OUTPUT, "updates", "sign", 0.05]))
    for path in (*PINS, *AMENDMENT):
        data = path.read_bytes()
        if path in PINS:
            raw = data.replace(b"\r\n", b"\n")
            blob = hashlib.sha1(b"blob %d\0" % len(raw) + raw, usedforsecurity=False)
            require(blob.hexdigest() == PINS[path], "registered method mismatch")
        h.update(hashlib.sha256(data).digest())
    return h.hexdigest()


def original():
    r = recipes.original()
    u = r.updates
    require(Path(u.__file__).resolve() == HISTORICAL / "run.py", "unexpected proposal runner")
    constructor = u.GuardedUpdateLoop

    def sign_loop(*, alpha, delta, n_check, ledger, ledger_chain):
        require((alpha, delta, n_check) == (0.05, 0.1, 48), "historical loop parameters")
        return constructor(alpha=alpha, delta=delta, n_check=n_check, ledger=ledger,
                           ledger_chain=ledger_chain, challenger_test="sign", challenger_level=0.05)

    # Only the freshly loaded experiment's local import changes. SDK callers
    # and the other families retain their own constructor and policy.
    u.GuardedUpdateLoop = sign_loop
    return r


def verify_sign(rows):
    """Check the original eight-field serialization, including on cached edit 8."""
    from fidetype.trust.session_risk import binomial_upper_pvalue

    require(set(rows) == {f"s{s}-{user}" for s in (0, 1) for user in ("oracle", "feedback-r0.3")},
            "update runs")
    for run in rows.values():
        require(len(run["rows"]) == 7, "proposal count")
        for block in run["rows"]:
            t = block["challenger_test"]
            require(isinstance(t, dict) and set(t) == {
                "n", "challenger_wrong", "champion_wrong", "worse_only", "better_only",
                "level", "p_value", "refused"}, "expected historical sign report")
            w, b = t["worse_only"], t["better_only"]
            both = t["challenger_wrong"] - w
            require(all(type(t[k]) is int for k in ("n", "challenger_wrong", "champion_wrong",
                                                     "worse_only", "better_only"))
                    and t["n"] == 48 and min(w, b, both) >= 0 and both + w + b <= 48
                    and both == t["champion_wrong"] - b, "paired sign counts")
            p = binomial_upper_pvalue(w, w + b, 0.5) if w + b else 1.0
            require(t["level"] == 0.05 and t["p_value"] == p and t["refused"] is (p <= 0.05)
                    and not (t["refused"] and block["accepted"]), "historical sign decision")


def configured_runner(base):
    """Private module instance. Retain the registered batch, checkpoint and pair code."""
    initial = binding()
    identity, pair = base.identity, base.pair
    base.recipes = SimpleNamespace(**vars(recipes))
    base.recipes.original = original

    def signed_identity(r, family, projection):
        require(family == "updates" and binding() == initial, "amendment drift")
        return hashlib.sha256(control.encode([initial, identity(r, family, projection)])).hexdigest()

    def signed_pair(family, evaluate, comparator, checkpoint):
        def reference(key, before):
            verify_sign(before)
            comparator.reference(key, before)

        def compare(key, before, after):
            verify_sign(after)
            return comparator.compare(key, before, after)

        pair(family, evaluate, SimpleNamespace(reference=reference, compare=compare), checkpoint)

    base.identity, base.pair = signed_identity, signed_pair
    return base


@contextmanager
def original_lock(previous):
    """Coordinate with every original family without creating or writing an old file."""
    import msvcrt
    path = previous / "runner.lock"
    require(path.resolve() == path, "redirected lock")
    with path.open("rb") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        yield


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "status", "stop"))
    args = parser.parse_args(argv)
    previous = control.output()
    root = previous.with_name(OUTPUT)
    require(root != previous and root.resolve() == root, "private sibling required")
    runner = recipes.module("edit8_sign_batch", HERE / "run.py")
    runner.check_env()
    if args.action == "run":
        with original_lock(previous), control.exclusive(root):
            configured_runner(runner).batch(root, ("updates",))
    print(control.status(root, stop=args.action == "stop"))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Stopped", type(exc).__name__, "check private amendment status", file=sys.stderr)
        sys.exit(2)
