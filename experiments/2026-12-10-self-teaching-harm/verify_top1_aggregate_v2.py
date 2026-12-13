"""Private, in-memory constraint on F-U1-s2 top-1s; no file discovery or study entry point.

Supply phase-C projections of the frozen rows for the seven v2 sessions, and a
separately reconstructed, ordered (item ID, reference text) roster for each.
Use only for source verification, outside training. Returns aggregate counts.

At d90ef618, commit-guard-v2/results/notes-2026-12-06-fixed-cutoff-comparison.md
reports 13 eligible, zero wrong at .99 across 4,495 F phase-C items. At
1e944799, results/results.json runs.F-U1-s2.shadows.floor_only gives 231/34
(eligible/wrong) at .90. Both use pre-certification eligibility. Their
difference constrains the disjoint [.90,.99) band to 184 right and 34 wrong.
These are previously published summaries of archived decisions, not an
independent decode. Membership is conditional on the selected score/gate
metadata. The published tables do not identify the individual members.

The seven sessions had zero deployed phase-C commits. Shadow eligibility
still applies to offers. The earlier self-teaching summary's pool WER
covers different sessions; its preregistration gives approximate ranges
for whole sessions. Neither supplies a training occurrence or an ordered
label digest. A consistent result with training_at_099 == 0 yields no
training-row check from the zero-error band. Even with positive coverage,
a multiword candidate can change its suffix and retain the same loss.
Keep references and rows in the private audit caller, outside the preparer.
"""
import math

from fidetype.trust.commit_score import prefix_right


PHASE_C = {17: 130, 19: 56, 20: 11, 22: 193, 23: 179, 25: 96, 26: 179}
PUBLIC_BANDS = {"high_right": 13, "high_wrong": 0, "middle_right": 184, "middle_wrong": 34}


def require(condition):
    if not condition:
        raise ValueError("Invalid comparison inputs")


def compare(rows_by_session, references_by_session):
    """Compare the seven-session subset to population bounds, without exporting labels."""
    require(set(rows_by_session) == set(references_by_session) == set(PHASE_C))
    counts = dict.fromkeys(PUBLIC_BANDS, 0)
    n_training = training_high = training_singletons = 0
    seen = set()
    for session, size in PHASE_C.items():
        rows = rows_by_session[session]
        refs = references_by_session[session]
        require(len(rows) == len(refs) == size)
        for offset, (row, (key, truth)) in enumerate(zip(rows, refs)):
            require(isinstance(key, str) and key and key not in seen and row.get("id") == key)
            seen.add(key)
            require(row.get("phase") == "C" and row.get("shown") == "base"
                    and type(row.get("idx")) is int and row["idx"] == 69 + offset
                    and type(row.get("si")) is int and row["si"] == session)
            require(isinstance(truth, str) and truth.split() and isinstance(row.get("top1"), str))
            # Draft removes the 48-item S17 bank, then alternates C, training first.
            start = 48 if session == 17 else 0
            training = offset >= start and (offset - start) % 2 == 0
            n_training += training
            score, gate = row.get("score"), row.get("gate_ok")
            require(type(gate) is bool)
            # E2 jsonable serializes the writer's missing prefix score as "-inf".
            if score == "-inf":
                continue
            require(type(score) in (float, int) and 0 <= score <= 1 and math.isfinite(score))
            if not gate or score < .90:
                continue
            words = row["top1"].split()
            # Finite eligible scores in prefix_out require a matching word route.
            require(words and row.get("word_mismatch") is False
                    and type(row.get("words_n")) is int and row["words_n"] == len(words))
            right = bool(prefix_right(words, truth.split())[0])
            band = "high" if score >= .99 else "middle"
            counts[band + ("_right" if right else "_wrong")] += 1
            if training and band == "high":
                training_high += 1
                training_singletons += len(words) == 1
    return {
        "consistent_with_published_bounds": all(counts[k] <= n for k, n in PUBLIC_BANDS.items()),
        "subset_counts": counts, "phase_c_rows": len(seen), "training_candidates": n_training,
        "training_at_099": training_high, "training_single_word_at_099": training_singletons,
    }
