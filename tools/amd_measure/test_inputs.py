"""Generated caches only. Run with the masked CPU interpreter, -I -B."""

import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np

spec = importlib.util.spec_from_file_location("amd_inputs", Path(__file__).with_name("inputs.py"))
inputs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inputs)
SOURCE = inputs._EXPERIMENTS / inputs._BENCH / "bench.py"


def archive(n):
    data = dict(train_n=np.array(n, "<i8"), train_known=np.ones(n, dtype=bool))
    for i in range(n):
        data[f"train_X{i}"] = np.full((17, 512), i, "<f2")
        data[f"train_ph{i}"] = np.array([i + 1], "<i2")
    return data


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        cls.root = cls.folder / "derived" / "m4-01-02-lookahead"
        cls.root.mkdir(parents=True)
        cls.names = [f"day{i:02}" for i in range(45)]
        for name in cls.names[1:]:
            np.savez(cls.root / (name + ".npz"), **archive(1))
        for directory in (inputs._BENCH, inputs._RECIPE):
            (cls.folder / directory).mkdir()
        cls.bench = cls.folder / inputs._BENCH / "config.json"
        cls.recipe = cls.folder / inputs._RECIPE / "config.json"
        cls.enterClassContext(patch.object(inputs, "_EXPERIMENTS", cls.folder))

    def setUp(self):
        self.config = dict(out=str(self.root.parent / "speed-bench"), data=dict(item_stride=4),
                           recipe=f"experiments/{inputs._RECIPE} (generated)")
        self.bench.write_text(json.dumps(self.config))
        self.recipe.write_text(json.dumps(dict(derived_dir=str(self.root), train=dict(random_cut_bins=3),
                                               model=dict(n_in=512, n_out=41, patch=14, stride=4))))
        self.roster = self.root / "sessions.json"
        self.roster.write_text(json.dumps(self.names))
        self.first = self.root / (self.names[0] + ".npz")
        self.data = archive(17)
        self.data["train_known"][4] = False
        for i, frames in ((8, 20), (12, 21), (16, 260)):
            self.data[f"train_X{i}"] = np.full((frames, 512), i, "<f2")
            self.data[f"train_ph{i}"] = np.array([1, 40], "<i2")
        self.data["other_split"] = np.array([object()], dtype=object)
        self.save()

    def save(self):
        np.savez(self.first, **self.data)

    def reject(self):
        with self.assertRaisesRegex(ValueError, "^training input snapshot failed$") as caught:
            inputs.snapshot()
        self.assertIsNone(caught.exception.__context__)

    def test_matches_benchmark_order_filter_and_widening(self):
        # Only compile the pure loader, never execute trainer imports.
        tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
        tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "load_items"]
        env = dict(np=np, T=SimpleNamespace(sessions=lambda: self.names, DERIVED=self.root),
                   TC=dict(random_cut_bins=3))
        exec(compile(tree, "bench.py", "exec"), env)
        items = env["load_items"](4, None)
        self.assertEqual(len(items), 47)
        expected = hashlib.sha256(b"fidetype/amd/train/v1\0")
        size = 0
        prev = None
        for si, x, targets, key in items:
            name, _, index = key.split("|")
            if si != prev:
                expected.update(struct.pack("<II", si, len(name)) + name.encode())
                prev = si
            expected.update(b"item" + struct.pack("<QQQ", int(index), len(x), len(targets)))
            expected.update(x.tobytes())
            expected.update(targets.tobytes())
            size += x.nbytes + targets.nbytes
        self.assertEqual(inputs.snapshot(), dict(sha256=expected.hexdigest(), sessions=45, items=47, bytes=size))

    def test_only_stride_and_known_training_members(self):
        original = ZipFile.open
        seen = set()

        def observe(z, entry, *args, **kwargs):
            seen.add(entry.filename)
            return original(z, entry, *args, **kwargs)

        with patch.object(ZipFile, "open", observe):
            before = inputs.snapshot()
        self.assertEqual(seen, {"train_n.npy", "train_known.npy"} |
                         {f"train_{field}{i}.npy" for field in ("X", "ph") for i in (0, 8, 12, 16)})
        for i in (1, 4, 8):
            self.data[f"train_X{i}"][0, 0] += 1
        self.data["other_split"] = np.zeros(3)
        self.save()
        self.assertEqual(inputs.snapshot(), before)

    def test_content_in_last_block_and_target_both_bound(self):
        base = inputs.snapshot()
        for key in ("train_X16", "train_ph12"):
            a = self.data[key]
            a.flat[-1] -= 1
            self.save()
            self.assertNotEqual(inputs.snapshot()["sha256"], base["sha256"])
            a.flat[-1] += 1

    def test_identity_includes_original_index(self):
        base = inputs.snapshot()
        for field in ("X", "ph"):
            self.data[f"train_{field}4"] = self.data[f"train_{field}0"]
        self.data["train_known"][[0, 4]] = [False, True]
        self.save()
        changed = inputs.snapshot()
        self.assertEqual(changed["bytes"], base["bytes"])
        self.assertNotEqual(changed["sha256"], base["sha256"])

    def test_invalid_inputs(self):
        for key, invalid in (("train_known", np.ones(17, np.uint8)), ("train_n", np.array(16, "<i8")),
                             ("train_X0", np.zeros((17, 511), "<f2")), ("train_X0", np.zeros((17, 512), "<f4")),
                             ("train_X0", np.full((17, 512), np.nan, "<f2")),
                             ("train_X0", np.asfortranarray(self.data["train_X0"])),
                             ("train_ph0", np.array([1], "<i8")), ("train_ph0", np.array([0], "<i2")),
                             ("train_ph0", np.array([41], "<i2")), ("train_ph0", np.array([object()]))):
            with self.subTest(field=key), patch.dict(self.data, {key: invalid}):
                self.save()
                self.reject()
        self.data.pop("train_ph0")
        self.save()
        self.reject()

    def test_extensionless_shadow_key(self):
        with ZipFile(self.first, "a") as z:
            z.writestr("train_X0", b"shadow")
        self.reject()

    def test_empty_selection(self):
        # All 45 sessions are present but none can pass the cut.
        recipe = json.loads(self.recipe.read_text())
        recipe["train"]["random_cut_bins"] = 260
        self.recipe.write_text(json.dumps(recipe))
        self.reject()

    def test_invalid_session_roster(self):
        for names in (self.names[::-1], self.names[:-1], [self.names[1], *self.names[1:]],
                      ["../invalid", *self.names[1:]], ["absent", *self.names[1:]]):
            self.roster.write_text(json.dumps(names))
            self.reject()

    def test_config_drift(self):
        self.config["data"]["item_stride"] = 1
        self.bench.write_text(json.dumps(self.config))
        self.reject()


if __name__ == "__main__":
    unittest.main()
