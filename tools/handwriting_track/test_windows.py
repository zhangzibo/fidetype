"""Generated MATLAB timing metadata only. No reader for original inputs."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from scipy.io import savemat

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.handwriting_track import windows as w  # noqa: E402


def metadata(n, excluded):
    go = np.arange(n) * 120 + 1
    labels = np.full(n, 2)
    labels[0] = 1
    blocks = np.full(int(go[-1]) + 24, 2)
    blocks[:15] = 1
    end = go + 10
    end[0] -= 1
    return dict(goCueOnsetTimeBin=go, delayCueOnsetTimeBin=go.copy(), sentenceEndTimeBin=end,
                numTimeBinsPerSentence=np.full(n, 10), sentenceBlockNums=labels,
                blockNumsTimeSeries=blocks, excludedSentences=np.isin(np.arange(n), excluded))


def write_session(path, fields, **kwargs):
    # Synthetic placeholder for whosmat. It must never be on the loadmat allowlist.
    extent = (len(fields["blockNumsTimeSeries"]), 192)
    savemat(path, dict(fields, neuralActivityTimeSeries=np.zeros(extent, np.uint8)),
            do_compression=True, **kwargs)


def hashed(local):
    return sha256(f"fidetype/tracks/0.2/willett-hw|{local}".encode()).hexdigest()


class Windows(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, FIDETYPE_BCI_DATA=str(root)))
        self.enterContext(patch.object(sys, "argv", ["windows.py"]))
        self.files, self.entries = [], []
        for k, (n, head) in enumerate([(99, 89), (80, 72), (83, 74), (82, 73), (84, 75),
                                       (84, 75), (77, 69), (83, 27), (146, 48), (149, 49)]):
            name = f"generated{k}"
            f = root / w._LAYOUT / name / "sentences.mat"
            f.parent.mkdir(parents=True)
            self.files.append(f)
            skip = [2, 3, 5, 8] if k < 3 else [2, 3, 5]
            m = metadata(n + len(skip), skip)
            if not k:
                self.first = m
            write_session(f, m, oned_as="column")
            early, late = ("train", "val") if k < 7 else ("cal", "test")
            for rank, i in enumerate(np.flatnonzero(~m["excludedSentences"])):
                self.entries.append(dict(u="trial", h=hashed(f"{name}|{i}")[:16],
                                         g=hashed("group|" + name)[:12], s=early if rank < head else late))
        self.enterContext(patch.object(w, "_entries", return_value=self.entries))
        self.enterContext(patch.object(w, "_MAT", self.pin()))

    def pin(self):
        return sha256(b"".join(sha256(f.read_bytes()).digest() for f in self.files)).hexdigest()

    def cli(self, success=False):
        with redirect_stdout(StringIO()) as buf:
            self.assertEqual(w.main(), 0 if success else 1)
        self.assertNotIn("generated", buf.getvalue())
        self.assertNotIn(str(self.files[0].parent), buf.getvalue())
        report = json.loads(buf.getvalue())
        self.assertIs(report["windows_ok"], success)
        return report

    def rewrite(self):
        write_session(self.files[0], self.first)
        w._MAT = self.pin()

    def test_exact_metadata_only(self):
        fields = set(self.first)
        original = w.loadmat

        class Guard(dict):
            def get(self, key):
                if key not in fields:
                    raise AssertionError
                return super().get(key)

        def selective(f, **kw):
            self.assertEqual(set(kw["variable_names"]), fields)
            return Guard(original(f, **kw))

        with patch.object(w, "loadmat", side_effect=selective) as read:
            result = self.cli(True)
            self.assertEqual(read.call_count, 10)
        rows = result["roles"]
        self.assertEqual([rows[k]["trials"] for k in w._ROLES], [527, 62, 124, 254, 33])
        train = rows["train"]
        self.assertEqual((train["full"], train["block_end"], train["session_end"]), (520, 7, 0))
        self.assertEqual(train["cut_bins"], 520 * 110 + 7 * 15)
        self.assertEqual(train["sdk_bins"], 5270 - 7)
        self.assertEqual(train["writing_bins"], 5270)
        self.assertEqual(train["inclusive_end"], 7)
        self.assertEqual(rows["test"]["session_end"], 3)
        self.assertEqual(rows["val"]["session_end"], 7)
        self.assertEqual(sum(result["overlap_pairs"].values()), 0)
        self.assertEqual(sum(result["delay_overlap_pairs"].values()), 0)

    def test_pin_before_any_parse_and_order(self):
        a, b = self.files[-2:]
        x, y = a.read_bytes(), b.read_bytes()
        a.write_bytes(y)
        b.write_bytes(x)
        with patch.object(w, "loadmat") as read:
            self.assertEqual(self.cli()["error"], "mat_pin")
            b.unlink()
            self.assertEqual(self.cli()["error"], "file_count")
            read.assert_not_called()

    def test_later_file_substitution(self):
        original = w.loadmat

        def swap(f, **kw):
            self.files[1].write_bytes(self.files[0].read_bytes())
            return original(f, **kw)

        with patch.object(w, "loadmat", side_effect=swap) as read:
            self.assertEqual(self.cli()["error"], "changed_file")
            self.assertEqual(read.call_count, 1)

    def test_substitution_during_metadata_read(self):
        original = w.loadmat

        def change(f, **kw):
            fields = original(f, **kw)
            with self.files[0].open("ab") as out:
                out.write(b"changed")
            return fields

        with patch.object(w, "loadmat", side_effect=change):
            self.assertEqual(self.cli()["error"], "changed_file")

    def test_no_pin_override_or_private_errors(self):
        with patch.object(sys, "argv", ["windows.py", "--pin", "generated"]):
            self.assertEqual(self.cli()["error"], "unexpected_arguments")
        with patch.object(w, "loadmat", side_effect=ValueError("generated private error")):
            self.assertEqual(self.cli()["error"], "input_or_split_error")

    def test_roster_drift(self):
        for key in ("s", "h", "g", "u"):
            with self.subTest(key=key), patch.dict(self.entries[2], {key: "wrong"}):
                self.assertEqual(self.cli()["error"], "roster")
        self.first["excludedSentences"][[2, 4]] = [False, True]
        self.rewrite()
        self.assertEqual(self.cli()["error"], "roster")

    def test_unconsumed_and_missing_entries(self):
        for entries in (self.entries + self.entries[-1:], self.entries[:-1]):
            with patch.object(w, "_entries", return_value=entries):
                self.assertEqual(self.cli()["error"], "roster")

    def test_train_tail_reaches_validation_and_exclusion(self):
        # Last train index 92. Never trim the 100-bin tail to make this pass.
        for i in (2, 93):
            self.first["goCueOnsetTimeBin"][i] -= 11
            self.first["delayCueOnsetTimeBin"][i] -= 11
            self.first["sentenceEndTimeBin"][i] -= 11
        self.rewrite()
        result = self.cli()
        self.assertEqual(result["overlap_pairs"], dict(train=0, val=1, cal=0, test=0, excluded=1))
        self.assertEqual(result["roles"]["train"]["cut_bins"], 520 * 110 + 7 * 15)

    def test_touching_is_disjoint_but_earlier_excluded_tail_counts(self):
        self.first["goCueOnsetTimeBin"][4] -= 10
        self.first["delayCueOnsetTimeBin"][4] -= 10
        self.first["sentenceEndTimeBin"][4] -= 10
        self.rewrite()
        self.cli(True)
        self.first["goCueOnsetTimeBin"][4] -= 1
        self.first["delayCueOnsetTimeBin"][4] -= 1
        self.first["sentenceEndTimeBin"][4] -= 1
        self.rewrite()
        self.assertEqual(self.cli()["overlap_pairs"]["excluded"], 1)

    def test_nested_nonadjacent_overlap(self):
        self.first["numTimeBinsPerSentence"][1] = 381
        self.first["sentenceEndTimeBin"][1] += 371
        self.rewrite()
        pairs = self.cli()["overlap_pairs"]
        self.assertEqual((pairs["train"], pairs["excluded"]), (1, 3))

    def test_block_boundary_does_not_hide_inclusive_sdk_end(self):
        # Adjacent E1 cuts but the previous SDK end marker is in the next cut.
        self.first["goCueOnsetTimeBin"][1] = 16
        self.first["delayCueOnsetTimeBin"][1] = 16
        self.first["sentenceEndTimeBin"][1] = 26
        self.first["numTimeBinsPerSentence"][0] = 15
        self.first["sentenceEndTimeBin"][0] = 16
        self.rewrite()
        self.assertEqual(self.cli()["overlap_pairs"]["train"], 1)

    def test_delay_only_overlap_and_touching_boundary(self):
        # Each preceding training cut ends ten bins before the next go cue.
        delay = self.first["delayCueOnsetTimeBin"]
        delay[[2, 7, 93]] -= 10
        self.rewrite()
        self.cli(True)
        delay[[2, 7, 93]] -= 1
        self.rewrite()
        report = self.cli()
        self.assertEqual(sum(report["overlap_pairs"].values()), 0)
        self.assertEqual(report["delay_overlap_pairs"], dict(train=1, excluded=1, val=1, cal=0, test=0))

    def test_both_overlap_types_count_independently(self):
        for key in ("goCueOnsetTimeBin", "sentenceEndTimeBin"):
            self.first[key][93] -= 11
        self.first["delayCueOnsetTimeBin"][93] -= 12
        self.rewrite()
        report = self.cli()
        self.assertEqual(report["overlap_pairs"]["val"], 1)
        self.assertEqual(report["delay_overlap_pairs"]["val"], 1)

    def test_invalid_delay_even_when_excluded(self):
        for value in (0, -1, 1.5, np.nan, self.first["goCueOnsetTimeBin"][2] + 1):
            delay = self.first["delayCueOnsetTimeBin"].astype(float)
            delay[2] = value
            with self.subTest(value=value), patch.dict(self.first, delayCueOnsetTimeBin=delay):
                self.rewrite()
                self.assertIn(self.cli()["error"], ("metadata_value", "delay_bounds"))
        del self.first["delayCueOnsetTimeBin"]
        self.rewrite()
        self.assertEqual(self.cli()["error"], "metadata_vector")

    def test_header_extent(self):
        n = len(self.first["blockNumsTimeSeries"])
        for shape in (None, (n - 1, 192), (n, 191), (192, n), (n, 192, 1)):
            fields = dict(self.first)
            if shape:
                fields["neuralActivityTimeSeries"] = np.zeros(shape, np.uint8)
            savemat(self.files[0], fields, do_compression=True)
            w._MAT = self.pin()
            self.assertEqual(self.cli()["error"], "signal_extent")

    def test_duplicate_headers_block_metadata_load(self):
        # Append another MATLAB v5 element without the enclosing 128-byte file header.
        original = self.files[0].read_bytes()
        for key in [*self.first, "neuralActivityTimeSeries"]:
            extra = BytesIO()
            savemat(extra, {key: np.ones(1)})
            self.files[0].write_bytes(original + extra.getvalue()[128:])
            w._MAT = self.pin()
            with self.subTest(key=key), patch.object(w, "loadmat") as read:
                self.assertEqual(self.cli()["error"], "duplicate_field")
                read.assert_not_called()

    def test_timing_disagreement(self):
        self.first["sentenceEndTimeBin"][2] += 2
        self.rewrite()
        self.assertEqual(self.cli()["roles"]["excluded"]["timing_conflicts"], 1)

    def test_unknown_or_malformed_boundaries(self):
        for field, value in (("sentenceBlockNums", 1), ("numTimeBinsPerSentence", 0),
                             ("goCueOnsetTimeBin", 0), ("sentenceEndTimeBin", 999999),
                             ("excludedSentences", 2), ("sentenceEndTimeBin", np.nan),
                             ("blockNumsTimeSeries", 1.5)):
            changed = self.first[field].astype(float)
            changed[2] = value
            with self.subTest(field=field), patch.dict(self.first, {field: changed}):
                self.rewrite()
                self.assertIn("error", self.cli())
        for bad in (np.ones((2, 2)), np.ones(5), np.zeros(0)):
            with patch.dict(self.first, sentenceEndTimeBin=bad):
                self.rewrite()
                self.assertIn("error", self.cli())
        del self.first["sentenceEndTimeBin"]
        self.rewrite()
        self.assertEqual(self.cli()["error"], "metadata_vector")


if __name__ == "__main__":
    unittest.main()
