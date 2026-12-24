"""Offline rebuild plus generated migration and failure cases."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import variant as v  # noqa: E402


def fixture():
    source = dict(dataset="generated", id_sessions=[dict(session="x", n_val_eval=4, excluded=[1])])
    source["trials"] = [
        dict(h=v.hb.trial_hash("generated", f"x|val|{i}"), text_sha256=f"{i:016x}")
        for i in (0, 2, 3)
    ]
    return source


class Variant(unittest.TestCase):
    def test_published_roster_and_digest(self):
        doc = v.build()
        self.assertEqual(doc, json.loads(v.SPLIT.read_bytes()))
        self.assertEqual(doc["counts"], {"trial": {"test": 701}})
        self.assertEqual(doc["digest"], "7125b26ab1281ea32164b828211c9c5957494a541eb6216e3267135c60cf8300")
        self.assertEqual(doc["digest"], v.tracks.entries_digest(reversed(doc["entries"])))
        self.assertTrue(all(set(e) == {"u", "h", "s", "g", "fp"} for e in doc["entries"]))
        self.assertEqual(len({e["g"] for e in doc["entries"]}), 41)

    def test_exclusions_keep_odd_positions_and_track_salt(self):
        units = list(v._units(fixture()))
        self.assertEqual([u.payload.split("|")[1] for u in units], ["1", "5", "7"])
        row = v._split(units)["entries"][1]
        salt = "fidetype/tracks/0.3/b2t25-t15-hdf5-val-eval"

        def digest(s):
            return sha256((salt + "|" + s).encode()).hexdigest()

        self.assertEqual(row["h"], digest("x|val_eval|2")[:16])
        self.assertEqual(row["g"], digest("group|x")[:12])
        self.assertEqual(row["fp"], digest("fp|x|val_eval|2|val|5|0000000000000002")[:16])

    def test_legacy_order(self):
        source = fixture()
        source["trials"].reverse()
        with self.assertRaises(ValueError):
            list(v._units(source))

    def test_audit_required_for_both_decoders(self):
        for prefix in v.DECODERS.values():
            for field in ("keys_on_a_train_trial", "non_val_select_keys_on_a_val_select_trial"):
                audit = json.loads(v.AUDIT.read_bytes())
                key = next(k for k in audit["decoder_outputs"] if k.startswith(prefix))
                audit["decoder_outputs"][key][field] = 1
                with self.assertRaises(ValueError):
                    v._audit(audit)
        audit = json.loads(v.AUDIT.read_bytes())
        audit["hdf5_block_trial_in_two_parts"] = 1
        with self.assertRaises(ValueError):
            v._audit(audit)

    def test_migration_preserves_input_offsets(self):
        units = list(v._units(fixture()))
        doc = v._split(units)
        records = [(f"x|val_eval|{i}|L0", f"{i:016x}") for i in (3, 0, 2)]
        with patch.object(v, "_roster", return_value=units), patch.object(v, "SPLIT") as path:
            path.read_bytes.return_value = json.dumps(doc).encode()
            for decoder in v.DECODERS:
                index = v.migration_index(decoder, iter(records))
                self.assertEqual([index[e["h"]] for e in doc["entries"]], [1, 2, 0])
            path.read_bytes.return_value = b"{}"
            with self.assertRaises(ValueError):
                v.migration_index("m4-12", records)

    def test_no_partial_or_aliased_entry(self):
        units = list(v._units(fixture()))
        keys = [(f"x|val_eval|{i}|L0", f"{i:016x}") for i in (0, 2, 3)]
        for bad in ("x|train|0|L0", "x|val_select|0|L0", "x|val|0|L0",
                    "x|val_eval|1|L0", "x|val_eval|0|L25"):
            with self.assertRaises(ValueError):
                v._index(units, [(bad, keys[0][1]), *keys[1:]])
        for records in (keys[:-1], keys + keys[:1], [(keys[0][0], keys[1][1]), *keys[1:]]):
            with self.assertRaises(ValueError):
                v._index(units, records)


if __name__ == "__main__":
    unittest.main()
