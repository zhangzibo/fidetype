"""Synthetic labels and shape-only datasets. No measured inputs or decoder outputs."""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import h5py

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repeats as r

original_sessions = r._sessions


def generated_sessions():
    return [dict(session=f"gen-{i:02}", n_train=179 + int(i < 17), n_train_oov=int(i < 7))
            for i in range(45)]


class Repeats(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.root = self.home / "extraction"
        self.cmu = self.home / "dictionary"
        raw = b"one(2) W AH1 N # note\none W\ncan't K AE1 N T\nother AH0\nmissing # no phones\n"
        self.cmu.write_bytes(raw)
        manifest = self.home / "manifest"
        manifest.write_text(json.dumps(dict(files=[dict(role="text", name="cmudict.dict",
                                                      size=len(raw), sha256=sha256(raw).hexdigest())])))
        self.enterContext(patch.object(r, "MANIFEST", manifest))
        self.enterContext(patch.object(r, "MANIFEST_SHA", sha256(manifest.read_bytes()).hexdigest()))
        self.expected = {"generated-a": (3, 2), "generated-b": (1, 1)}
        self.enterContext(patch.object(r, "_sessions", return_value=self.expected))
        self.first = self.write("generated-a", ["ONE,   can't!", b"one can't", "one missing"])
        self.second = self.write("generated-b", ["other"])
        texts = ["one can't", "one can't", "one missing", "other", "new", "new", "new"]
        self.units = [r.v.tracks.LocalUnit("trial", str(i), "group", "payload", "test",
                                           {"hash": sha256(t.encode()).hexdigest()[:16]})
                      for i, t in enumerate(texts)]
        self.enterContext(patch.object(r.v, "_roster", return_value=self.units))
        self.split = self.home / "split"
        self.split.write_text(json.dumps(r.v._split(self.units)))
        self.enterContext(patch.object(r.v, "SPLIT", self.split))
        self.archive = self.home / "generated.zip"
        self.pack()
        self.args = ["--extraction-dir", str(self.root), "--cmu", str(self.cmu),
                     "--archive", str(self.archive)]

    def pack(self, names=None, *, extra=None):
        with ZipFile(self.archive, "w", compression=ZIP_DEFLATED) as archive:
            for name in self.expected if names is None else names:
                for part in ("train", "val", "test"):
                    filename = f"data_{part}.hdf5"
                    archive.write(self.root / name / filename, f"hdf5_data_final/{name}/{filename}")
            if extra is not None:
                archive.writestr(extra, b"unexpected")
        self.enterContext(patch.object(r, "ARCHIVE_SIZE", self.archive.stat().st_size))
        self.enterContext(patch.object(r, "ARCHIVE_SHA256", sha256(self.archive.read_bytes()).hexdigest()))

    def write(self, name, labels, bins=None):
        directory = self.root / name
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "data_train.hdf5"
        with h5py.File(path, "w", track_order=True) as f:
            for i in reversed(range(len(labels))):
                group = f.create_group(str(i))
                group.attrs["sentence_label"] = labels[i]
                group.create_dataset("input_features", shape=(bins[i] if bins else 64, 512), dtype="f4")
        for part in ("val", "test"):
            (directory / f"data_{part}.hdf5").write_bytes(b"never open")
        return path

    def reject(self, args=None):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as caught:
            r.main(self.args if args is None else args)
        self.assertEqual(str(caught.exception), "training-label overlap unavailable or invalid")
        self.assertIsNone(caught.exception.__context__)
        self.assertEqual(out.getvalue() + err.getvalue(), "")

    def test_legacy_public_hash(self):
        controls = r.v.hb.ControlSet(0, .05, [], [], [], [], [])
        text = "one\t  can't "
        doc = r.v.hb.split_definition("generated", ["unit"], [text], controls, licence="", rule="")
        self.assertEqual(r._fingerprint(text), doc["trials"][0]["text_sha256"])
        self.assertNotEqual(r._fingerprint(text), doc["trials"][0]["h"])

    def test_aggregate_only_sorted_training_labels(self):
        opened, labels, members = [], [], []
        old_open, old_attr = Path.open, h5py.AttributeManager.__getitem__
        member_open = ZipFile.open

        def trace_member(archive, member, *a, **kw):
            members.append(member.filename)
            return member_open(archive, member, *a, **kw)

        def trace(path, *a, **kw):
            if path.suffix == ".hdf5":
                opened.append(path)
            return old_open(path, *a, **kw)

        def read(attrs, name):
            self.assertEqual(name, "sentence_label")
            result = old_attr(attrs, name)
            labels.append(result)
            return result

        out = StringIO()
        with (patch.object(Path, "open", trace), patch.object(h5py.AttributeManager, "__getitem__", read),
              patch.object(h5py.Dataset, "__getitem__", side_effect=AssertionError),
              patch.object(h5py.Dataset, "__array__", side_effect=AssertionError),
              patch.object(h5py.Dataset, "read_direct", side_effect=AssertionError),
              patch.object(ZipFile, "open", trace_member), redirect_stdout(out)):
            r.main(self.args)
        self.assertEqual(members, [f"hdf5_data_final/{s}/data_train.hdf5" for s in self.expected])
        self.assertEqual(opened, [self.first, self.second])
        self.assertEqual(labels, ["ONE,   can't!", "one can't", "one missing", "other"])
        self.assertEqual(json.loads(out.getvalue()), dict(
            candidate_units=7,
            all_train=dict(train_rows=4, matching_candidate_units=4, distinct_matching_prompts=3),
            known_train=dict(train_rows=3, matching_candidate_units=3, distinct_matching_prompts=2),
            post_filter_train=dict(train_rows=3, matching_candidate_units=3, distinct_matching_prompts=2),
            within_candidate=dict(repeated_groups=2, affected_rows=5, excess_copies=3)))

    def test_filter_boundaries_and_first_pronunciation(self):
        # 3 + SIL + 4 phones need 45 bins after accounting for the maximum
        # cut. The second pronunciation of "one" is shorter and must lose.
        for bins, other, result in [((44, 44), 16, (0, 0, 0)),
                                    ((44, 45), 16, (1, 2, 1)),
                                    ((45, 46), 17, (3, 3, 2))]:
            with self.subTest(bins=bins, other=other):
                self.write("generated-a", ["one can't", "one can't", "one missing"], (*bins, 64))
                self.write("generated-b", ["other"], [other])
                self.pack()
                report = r.report(self.root, self.cmu, self.archive)
                self.assertEqual(report["all_train"]["train_rows"], 4)
                self.assertEqual(report["known_train"]["train_rows"], 3)
                rows, units, prompts = result
                self.assertEqual(report["post_filter_train"], dict(
                    train_rows=rows, matching_candidate_units=units, distinct_matching_prompts=prompts))

    def test_feature_shape_and_links(self):
        for case in ("absent", "group", "soft", "external", "alias", "storage", "virtual",
                     None, (), (512,), (1, 512, 1), (0, 512), (64, 511), (r.MAX_TRAIN_BINS + 1, 512)):
            with self.subTest(case=case), h5py.File(self.first, "r+") as f:
                g = f["0"]
                key = "input_features"
                if g.get(key, getlink=True) is not None:
                    del g[key]
                if case == "group":
                    g.create_group(key)
                elif case == "soft":
                    g[key] = h5py.SoftLink("/1/input_features")
                elif case == "external":
                    g[key] = h5py.ExternalLink("never-open", "/forbidden")
                elif case == "alias":
                    g[key] = f["1/input_features"]
                elif case == "storage":
                    g.create_dataset(key, (64, 512), "f4", external=[("never-open", 0, 64*512*4)])
                elif case == "virtual":
                    layout = h5py.VirtualLayout((64, 512), dtype="f4")
                    layout[:] = h5py.VirtualSource("never-open", "forbidden", shape=(64, 512))
                    g.create_virtual_dataset(key, layout)
                elif case != "absent":
                    g.create_dataset(key, shape=case, dtype="f4")
            self.pack()
            self.reject()

    def test_each_trainer_config_is_pinned(self):
        self.assertEqual(r._length_rule(), (3, 14, 4))
        for i in range(2):
            configs = list(r.TRAIN_CONFIGS)
            configs[i] = (configs[i][0], "0"*64)
            with patch.object(r, "TRAIN_CONFIGS", configs):
                self.reject()

    def test_session_totals_cannot_compensate(self):
        self.write("generated-a", ["one", "one", "other"])
        self.write("generated-b", ["missing"])
        self.pack()
        self.reject()

    def test_roster_and_counts(self):
        self.write("extra", ["other"])
        self.reject()
        (self.root / "extra").rename(self.home / "away")
        self.write("generated-b", ["other", "other"])
        self.pack()
        self.reject()
        self.second.unlink()
        self.reject()
        self.second.parent.rename(self.home / "missing")
        self.reject()

    def test_bad_attributes(self):
        for label in (None, 7, "   ", b"one\xff"):
            with h5py.File(self.first, "r+") as f:
                if "sentence_label" in f["0"].attrs:
                    del f["0"].attrs["sentence_label"]
                if label is not None:
                    f["0"].attrs["sentence_label"] = label
            self.pack()
            self.reject()

    def test_links(self):
        for link in (h5py.ExternalLink("never-open", "/label"), h5py.SoftLink("/1"), None):
            with h5py.File(self.first, "r+") as f:
                del f["0"]
                f["0"] = f["1"] if link is None else link
            self.pack()
            self.reject()
        self.write("generated-a", ["one", "one", "missing"])
        self.pack()
        (self.home / "alias").hardlink_to(self.first)
        self.reject()

    def test_changed_dictionary_or_split_and_invalid_cli(self):
        self.reject([])
        self.reject(self.args[:-2])
        self.reject(self.args + ["--sha256", "0"*64])
        self.reject(self.args + ["private"])
        self.reject(["--cmu", str(self.cmu)] * 2)
        raw = self.cmu.read_bytes()
        self.cmu.write_bytes(raw.replace(b"AH1", b"AH2"))
        self.reject()
        self.cmu.write_bytes(raw)
        self.split.write_text("{}")
        self.reject()

    def test_nested_training_tree(self):
        self.write("generated-a/copy/generated-a", ["one", "one", "missing"])
        self.reject()

    def test_same_counts_different_session_before_any_labels(self):
        size = self.second.stat().st_size
        self.write("generated-b", ["one"])
        self.assertEqual(self.second.stat().st_size, size)
        with patch.object(h5py, "File") as parse:
            self.reject()
            parse.assert_not_called()

    def test_archive_required_and_verified_before_zip(self):
        with patch.object(r, "ZipFile") as parse:
            with patch.object(r, "ARCHIVE_SIZE", r.ARCHIVE_SIZE + 1):
                self.reject()
            with patch.object(r, "ARCHIVE_SHA256", None):
                self.reject()
            raw = self.archive.read_bytes()
            self.archive.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            self.reject()
            self.archive.unlink()
            self.reject()
            parse.assert_not_called()

    def test_exact_archive_roster(self):
        self.pack(["generated-a"])
        self.reject()
        with self.assertWarns(UserWarning):
            self.pack(["generated-a", "generated-b", "generated-b"])
        self.reject()
        for extra in ("other/data_train.hdf5", "hdf5_data_final/generated-b/copy/data_train.hdf5"):
            self.pack(extra=extra)
            self.reject()
        link = ZipInfo("hdf5_data_final/generated-b/alias")
        link.external_attr = 0o120777 << 16
        self.pack(extra=link)
        self.reject()

    def test_changed_while_reading(self):
        original = r._labels

        def changed(stream, count):
            yield from original(stream, count)
            info = self.first.stat()
            os.utime(self.first, ns=(info.st_atime_ns, info.st_mtime_ns + 5_000_000_000))

        with patch.object(r, "_labels", changed):
            self.reject()

    def test_exact_roster_and_eligible_totals(self):
        rows = generated_sessions()
        prep = dict(sessions=rows, n_sessions=45, n_train=8072, n_train_used=8065)
        with patch.object(r.v, "_pinned", return_value=prep):
            self.assertEqual(len(original_sessions()), 45)
            rows[0]["n_train_oov"] = 0
            with self.assertRaises(ValueError):
                original_sessions()
            rows[0]["n_train_oov"] = 1
            rows[1]["session"] = rows[0]["session"]
            with self.assertRaises(ValueError):
                original_sessions()

    def test_full_generated_layout(self):
        self.root = self.home / "wrapper" / "hdf5_data_final"
        rows = generated_sessions()
        for row in rows:
            count, unknown = row["n_train"], row["n_train_oov"]
            self.write(row["session"], ["one missing"] * unknown + ["other"] * (count - unknown))
        self.pack([row["session"] for row in rows])
        prep = self.home / "prep"
        raw = json.dumps(dict(sessions=rows, n_sessions=45, n_train=8072, n_train_used=8065),
                         indent=1).encode()
        prep.write_bytes(raw.replace(b"\n", b"\r\n"))
        self.units.extend(replace(self.units[3], id=str(i)) for i in range(7, 701))
        self.split.write_text(json.dumps(r.v._split(self.units)))
        with (patch.object(r, "_sessions", original_sessions), patch.object(r, "PREP", prep),
              patch.object(r, "PREP_SHA", sha256(raw).hexdigest())):
            result = r.report(self.root.parent, self.cmu, self.archive)
            self.assertEqual(result, dict(
                candidate_units=701,
                all_train=dict(train_rows=8072, matching_candidate_units=696, distinct_matching_prompts=2),
                known_train=dict(train_rows=8065, matching_candidate_units=695, distinct_matching_prompts=1),
                post_filter_train=dict(train_rows=8065, matching_candidate_units=695, distinct_matching_prompts=1),
                within_candidate=dict(repeated_groups=3, affected_rows=700, excess_copies=697)))
            prep.write_bytes(raw + b" ")
            with self.assertRaises(ValueError):
                r.report(self.root.parent, self.cmu, self.archive)


if __name__ == "__main__":
    unittest.main()
