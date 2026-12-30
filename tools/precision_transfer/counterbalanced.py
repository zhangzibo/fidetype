"""Prospective P15-103 selector and curator for D-38 (2026-12-16).

Use fit_pair with the historical packet/library schema and private evidence
roots. run takes the same path namespace as run_counterbalanced.run, with a
separately fixed D-38 procedure in settings and newly bound assessment records.
Only the curator sees both exposures. Keep the selector manifests private.

Assumes an isolated process, immutable authenticated inputs and restricted
lookup roots. No historical migration, study admission or measured caller.
"""
from pathlib import Path
import sys

# The reviewed scripts import siblings by bare name. Never silently resolve
# them to an unrelated experiment's cached compare or selector.
_HERE = Path(__file__).resolve().parents[2] / "experiments/2026-12-07-precision-transfer"
for _name in ("compare", "produce_counterbalanced", "prepare_selector_inputs", "fit_counterbalanced"):
    if _name in sys.modules and Path(getattr(sys.modules[_name], "__file__", "")).resolve() != _HERE / (_name + ".py"):
        raise ImportError("expected isolated precision-transfer imports")
_path = sys.path.copy()
try:
    sys.path.insert(0, str(_HERE))
    from compare import FACTORS, analyze
    from fit_counterbalanced import BETAS, MAX_EPOCHS, PATIENCE, read_json, visible
    from prepare_selector_inputs import prepare
    from produce_counterbalanced import ARMS, ROLES, digest, fingerprint, keys, produce, require
finally:
    sys.path[:] = _path


def _read(path):
    try:
        return read_json(path)
    except (OSError, ValueError, RecursionError):
        pass
    raise ValueError("missing or invalid private evidence")


def procedure(library):
    """Fingerprint the complete common library and rules, independent of outcomes."""
    keys(library, ("training", "epochs"))
    epochs = library["epochs"]
    require(digest(library["training"]) and isinstance(epochs, list) and 0 < len(epochs) <= MAX_EPOCHS,
            "invalid common training manifest or epoch library")
    for epoch in epochs:
        keys(epoch, ("checkpoint", "artifacts"))
        keys(epoch["artifacts"], BETAS)
        require(digest(epoch["checkpoint"]) and all(map(digest, epoch["artifacts"].values())),
                "invalid candidate identity")
    return fingerprint(dict(library=library, max_epochs=MAX_EPOCHS, patience=PATIENCE,
                            checkpoint="strictly-lower-pooled-greedy-PER",
                            beta="maximum-visible-sentence-exact-count", beta_tie="lowest-weight"))


def _select(epochs, ids, root):
    def observation(item, candidate, *fields):
        row = _read(root / item / (candidate + ".json"))
        keys(row, ("item", "candidate", *fields))
        require(row["item"] == item and row["candidate"] == candidate, "candidate evidence mismatch")
        return row

    # Historical strict pooled greedy PER and stopping point, separately per arm.
    lengths = {}
    best = float("inf")
    for number, epoch in enumerate(epochs, 1):
        edits = phones = 0
        for item in ids:
            row = observation(item, epoch["checkpoint"], "edits", "phones")
            require(all(type(row[k]) is int and row[k] >= 0 for k in ("edits", "phones")),
                    "invalid phoneme counts")
            require(lengths.setdefault(item, row["phones"]) == row["phones"], "reference length changed")
            edits += row["edits"]
            phones += row["phones"]
        per = edits / max(1, phones)
        if per < best:
            best, chosen = per, number
        if number - chosen >= PATIENCE or number == MAX_EPOCHS:
            break
    else:
        raise ValueError("candidate library ends before historical stopping condition")

    artifacts = epochs[chosen - 1]["artifacts"]
    counts = {}
    for beta in BETAS:
        hits = 0
        for item in ids:
            exact = observation(item, artifacts[beta], "exact")["exact"]
            require(type(exact) is bool, "missing sentence exactness")
            hits += exact
        counts[beta] = hits
    return artifacts[min(BETAS, key=lambda b: (-counts[b], float(b)))]


def fit_pair(library, packets, roots):
    """Return both private manifests only after both arms validate."""
    rule = procedure(library)
    keys(packets, ARMS)
    keys(roots, ARMS)
    ids = {arm: visible(packets[arm]) for arm in ARMS}
    require(set(ids["a"]).isdisjoint(ids["b"]), "overlapping selector packets")
    blocks = {arm: packets[arm]["visible_ids"] for arm in ARMS}
    require(list(map(len, blocks["a"])) == list(map(len, blocks["b"])), "unequal block budgets")
    return {arm: dict(procedure=rule, visible_ids=blocks[arm],
                      artifact=_select(library["epochs"], ids[arm], roots[arm])) for arm in ARMS}


def run(args):
    """Check registration before any candidate reads. Return only the paired report."""
    registered = _read(args.settings)
    keys(registered, ("registration", "assignment", "procedure", "settings"))
    require(all(digest(registered[k]) for k in ("registration", "assignment", "procedure")), "missing identity")
    keys(registered["settings"], ROLES)
    for settings in registered["settings"].values():
        keys(settings, FACTORS - {"selection"})
        require(all(map(digest, settings.values())), "missing setting")

    assignment = _read(args.assignment)
    require(fingerprint(assignment) == registered["assignment"], "assignment changed")
    packets = {}
    for arm in ARMS:
        packets[arm] = _read(getattr(args, "packet_" + arm))
        require(packets[arm] == prepare(assignment, arm), "packet differs from assignment")
    library = _read(args.library)
    require(procedure(library) == registered["procedure"], "selector procedure changed")
    selectors = fit_pair(library, packets, {arm: getattr(args, "evidence_" + arm) for arm in ARMS})
    require(all(selectors[a]["procedure"] == registered["procedure"] for a in ARMS), "selector procedure changed")

    assessments = {r: dict(settings={}, blocks=[dict(block=b["block"], ids=b["ids"]) for b in assignment[r]])
                   for r in ROLES}
    for arm, selector in selectors.items():
        selection = fingerprint(dict(procedure=selector["procedure"], artifact=selector["artifact"],
                                     visible_rosters=packets[arm]["visible_rosters"]))
        scored = _read(getattr(args, "scored_" + arm))
        keys(scored, ("registration", "arm", "assessments"))
        require(scored["registration"] == registered["registration"] and scored["arm"] == arm,
                "wrong assessment source")
        keys(scored["assessments"], ROLES)
        for role, target in assessments.items():
            record = scored["assessments"][role]
            keys(record, ("settings", "blocks"))
            require(record["settings"] == dict(registered["settings"][role], selection=selection),
                    "scored settings differ")
            target["settings"][arm] = record["settings"]
            require(isinstance(record["blocks"], list), "invalid scored blocks")
            for block, row in zip(target["blocks"], record["blocks"], strict=True):
                keys(row, ("block", "artifact", "threshold", "decisions"))
                require(row["block"] == block["block"], "scored block mismatch")
                block[arm] = {k: row[k] for k in ("artifact", "threshold", "decisions")}

    return analyze(produce(dict(registration=registered["registration"], selectors=selectors,
                                assessments=assessments)))
