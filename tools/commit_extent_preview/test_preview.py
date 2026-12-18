"""Offline design examples. Since NTS 1.0 RC5 (FEP-0013, TD-16) the reference consumer follows the "counted" column."""

import itertools
import json
from pathlib import Path
import re
import unittest

from fidetype.conformance.profiles import fep0001


HERE = Path(__file__).resolve().parent
FINAL = {"type": "trust_decision", "is_final": True, "action": "COMMIT"}
K, M = "n_words_committed", "n_words_top1"
LIMIT = 2**53 - 1


def candidate(event, *, require_count):
    shown = event.get("shown")
    if not isinstance(shown, list) or not shown or not isinstance(shown[0], str):
        return None
    text = shown[0]
    ends = [word.end() for word in re.finditer(r"\S+", text)]
    if not ends:
        return None
    for field in (K, M):
        if field in event and (type(event[field]) is not int or not 0 <= event[field] <= LIMIT):
            return None
    complete = event.get("complete")
    if "complete" in event and type(complete) is not bool:
        return None
    k, m = event.get(K), event.get(M)
    if m is not None and len(ends) > m:
        return None
    if k is None:
        if require_count or complete is False:
            return None
        if m is not None and (complete is not True or len(ends) != m):
            return None
        return text
    if not 0 < k <= len(ends):
        return None
    if complete is True and k < len(ends):
        return None
    if complete is not None and m is not None and complete != (k == m):
        return None
    return text if k == len(ends) else text[:ends[k - 1]]


def preview(events, *, require_count):
    return [candidate(e, require_count=require_count) for e in events
            if e.get("type") == "trust_decision" and e.get("is_final") is True
            and e.get("action") == "COMMIT" and e.get("profile", "text") == "text"]


class PreviewTests(unittest.TestCase):
    def test_vectors(self):
        # Check the local Python implementation, even if another SDK is installed.
        source = HERE.parents[1] / "src/fidetype/conformance/profiles/fep0001.py"
        self.assertEqual(Path(fep0001.__file__).resolve(), source.resolve())
        rows = [json.loads(line) for line in (HERE / "vectors.jsonl").read_text("utf-8").splitlines()]
        self.assertTrue(rows)
        self.assertEqual(len(rows), len({row["id"] for row in rows}))
        events = []
        for row in rows:
            event = {**FINAL, **row["fields"]}
            events.append(event)
            with self.subTest(case=row["id"]):
                self.assertEqual(fep0001.acted_texts([event]), row["counted"])  # RC5 TD-16
                self.assertEqual(preview([event], require_count=False), row["fallback"])
                self.assertEqual(preview([event], require_count=True), row["counted"])
        # The mixed stream also checks slot order, including nulls and exclusions.
        for key, actual in (("counted", fep0001.acted_texts(events)),
                            ("fallback", preview(events, require_count=False)),
                            ("counted", preview(events, require_count=True))):
            self.assertEqual(actual, [item for row in rows for item in row[key]])

    def test_invalid_fields_cannot_fall_back(self):
        for key in (K, M, "complete"):
            invalid = [None, "1", [], {}, 1.0, 0.5, -1, LIMIT + 1]
            invalid += [0, 1] if key == "complete" else [False, True]
            for value in invalid:
                event = {**FINAL, "shown": ["a b"], K: 1, M: 2, "complete": False, key: value}
                for strict in (False, True):
                    with self.subTest(field=key, value=value, strict=strict):
                        self.assertEqual(preview([event], require_count=strict), [None])

    def test_generated_prefixes(self):
        # Compare a long display and a producer that already removed the suffix.
        words = ["a,", "二", "c", "d"]
        for separator, k in itertools.product([" ", "\t ", "\u0085", "\u2028", "\x1f"], range(1, 5)):
            expected = separator.join(words[:k])
            for text in (expected, separator.join(words)):
                event = {**FINAL, "shown": [text, "unused"], K: k, M: 4, "complete": k == 4}
                with self.subTest(separator=separator, k=k, text=text):
                    self.assertEqual(fep0001.acted_texts([event]), [expected])  # RC5 TD-16
                    for strict in (False, True):
                        self.assertEqual(preview([event], require_count=strict), [expected])


if __name__ == "__main__":
    unittest.main()
