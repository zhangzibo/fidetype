"""In-memory descriptive comparison on the primary P11-09 replay roster."""

import hashlib
import math
import re

import numpy as np

from fidetype.adapters import emg2qwerty as emg
from fidetype.benchmark.scorecard import E2Q_MIN_KEYS
from fidetype.benchmark.tracks import id_hash
from fidetype.collector.exporters import committed_text
from fidetype.commits import FULL, commit_extent
from fidetype.utils.binomial import clopper_pearson


def require(condition):
    if not condition:
        raise ValueError("Incomplete or incompatible P11 comparison inputs.")


def split_digest(units):
    return hashlib.sha256("\n".join(sorted(units)).encode()).hexdigest()[:16]


def measures(outcomes):
    n = len(outcomes)
    commits = outcomes.count("right") + outcomes.count("wrong")
    wrong = outcomes.count("wrong")
    return {
        "prompts": n, "commits": commits, "wrong": wrong,
        "offers": outcomes.count("offer"), "abstentions": outcomes.count("abstain"),
        "commit_rate": commits / n, "wrong_commit_rate": wrong / n,
        "wrong_commit_cp95": clopper_pearson(wrong, n, 0.95),
        "precision": (commits - wrong) / commits if commits else None,
        "precision_cp95": clopper_pearson(commits - wrong, commits, 0.95) if commits else None,
        "precision_status": "observed" if commits else "insufficient evidence",
    }


def offline_outcome(row, codes):
    require(row["score_semantics"] == "calibrated_prob")
    first = row["nbest"][0]
    score = first["score"]
    require(type(score) in (float, int) and math.isfinite(score) and 0 <= score <= 1)
    action = row["action"]
    require(action in ("commit", "offer", "abstain"))
    if action != "commit":
        return action
    require(row.get("complete", True) is True)
    require(isinstance(first["text"], str) and first["text"].strip())
    return "right" if first["text"] == codes else "wrong"


def online_outcome(event, codes):
    action = event["action"]
    if action == "COMMIT":
        text = committed_text(event)
        require(text is not None and commit_extent(event) == FULL)
        return "right" if emg.key_text_to_codes(text) == codes else "wrong"
    if action in ("OFFER", "OFFER_WORDS"):
        return "offer"
    require(action in ("ABSTAIN", "ASK"))
    return "abstain"


def _compare(sessions, prompts, guard_rows, guard_status, manifest, replay_summary, runs, replay_prompts, letter_unit):
    require(letter_unit == emg.KEY_VOCAB_ID and type(replay_prompts) is int and replay_prompts >= 0)
    require(guard_status["arm"] == "P" and guard_status["status"] == "guard" and guard_status["config_id"])
    guarantee = manifest["guarantee"]
    require(manifest["track"] == "emg2qwerty" and manifest["regime"] == "personalised"
            and guarantee["config_id"] == guard_status["config_id"] and guarantee["method"] == "ltt"
            and guarantee["calibration_split"] == "val")
    require(replay_summary["guard"]["config_id"] == guard_status["config_id"]
            and replay_summary["guard"]["online"] == "aci")
    owners = {}
    weights = {}
    users = {}
    for row in sessions:
        i, name, split = row["i"], row["session"], row["split"]
        require(type(i) is int and split in ("val", "test") and name not in owners)
        require(row["j"] == (0 if split == "val" else 1))
        user, parts = users.setdefault(i, (row["user"], {}))
        require(user == row["user"] and split not in parts)
        owners[name] = i, split
        parts[split] = name
        if split == "test":
            sha = row["weights_sha256"]
            require(isinstance(sha, str) and re.fullmatch("[0-9a-f]{64}", sha))
            weights[name] = sha
    require(set(users) == set(range(8)) and len({user for user, _ in users.values()}) == 8)
    require(all(set(parts) == {"val", "test"} for _, parts in users.values()))
    require(len(set(weights.values())) == len(users))

    rosters = {name: [] for name in owners}
    units = set()
    by_split = {"val": [], "test": []}
    for row in prompts:
        name, unit, index = row["session"], row["unit"], row["prompt_index"]
        require(owners.get(name) == (row["i"], row["split"]) and type(index) is int and index >= 0)
        require(unit == f"{id_hash('emg2qwerty', name)}#{index}" and unit not in units)
        ordered = rosters[name]
        require(not ordered or ordered[-1]["prompt_index"] < index)
        if row["split"] == "test":
            codes = row["codes"]
            require(isinstance(codes, str))
            keys = codes.split()
            require(len(keys) >= E2Q_MIN_KEYS and all(k in emg.KEY_VOCAB for k in keys)
                    and codes == " ".join(keys))
        ordered.append(row)
        units.add(unit)
        by_split[row["split"]].append(unit)
    require(all(rosters.values()))
    for split, key in (("val", "cal"), ("test", "eval")):
        require(guard_status[f"n_{key}"] == len(by_split[split]))
        require(guard_status[f"{key}_digest"] == split_digest(by_split[split]))

    offline = {}
    for row in guard_rows:
        require(row["unit"] not in offline)
        offline[row["unit"]] = row
    require(set(offline) == set(by_split["test"]))
    offline = {row["unit"]: offline_outcome(offline[row["unit"]], row["codes"])
               for row in prompts if row["split"] == "test"}
    require(set(runs) == {parts["test"] for _, parts in users.values()})
    histories = {"offline": [], "online": []}
    transitions = {}
    per = max(1, replay_prompts // len(users)) if replay_prompts else 0
    for i, (_, parts) in users.items():
        name = parts["test"]
        rows = rosters[name]
        # P11-09 pick_even uses numpy.linspace and ties-to-even rounding.
        indices = (range(len(rows)) if per == 0 or per >= len(rows)
                   else sorted({int(round(x)) for x in np.linspace(0, len(rows) - 1, per)}))
        run = runs[name]
        require(run["i"] == i and run["session"] == name)
        require(run["header"]["type"] == "header"
                and run["header"]["meta"]["decoder.weights_sha256"] == weights[name]
                and run["header"]["vocab"] == emg.key_ctc_vocab())
        require(run["units"] == [rows[j]["unit"] for j in indices])
        events = run["finals"]
        require(len(events) == len(indices))
        for ordinal, (j, event) in enumerate(zip(indices, events)):
            require(event["type"] == "trust_decision" and event["is_final"] is True
                    and event.get("profile", "text") == "text"
                    and type(event["utterance"]) is int and event["utterance"] == ordinal
                    and event["config_id"] == guard_status["config_id"]
                    and event["session"] == run["collector_session"])
            row = rows[j]
            codes = row["codes"]
            a = offline[row["unit"]]
            b = online_outcome(event, codes)
            histories["offline"].append(a)
            histories["online"].append(b)
            transition = a + "_to_" + b
            transitions[transition] = transitions.get(transition, 0) + 1
    require(replay_summary["runs"] == len(runs)
            and replay_summary["prompts"] == replay_summary["decisions"] == len(histories["online"]))
    wrong = histories["online"].count("wrong")
    online_commits = histories["online"].count("right") + wrong
    commits = {"right", "wrong"}
    same = sum((a in commits) == (b in commits) for a, b in zip(histories["offline"], histories["online"]))
    agreement = replay_summary["commit_agreement_with_offline"]
    for actual, expected in ((replay_summary["committed"], online_commits), (replay_summary["wrong_commits"], wrong),
                             (agreement["same"], same), (agreement["of"], len(histories["online"]))):
        require(type(actual) is int and actual == expected)
    return {"data.licence": emg.LICENCE, "data.research_only": True,
            "unit": "replayed prompt", "precision_ltt": "insufficient evidence",
            "paired_counts": transitions, **{k: measures(v) for k, v in histories.items()}}


def compare(sessions, prompts, guard_rows, guard_status, manifest, replay_summary, runs, *, replay_prompts, letter_unit):
    """Summarize existing decisions. The caller binds each replay to its source session."""
    try:
        return _compare(sessions, prompts, guard_rows, guard_status, manifest, replay_summary, runs,
                        replay_prompts, letter_unit)
    except (KeyError, IndexError, TypeError, ValueError, OverflowError):
        pass
    raise ValueError("Incomplete or incompatible P11 comparison inputs.")
