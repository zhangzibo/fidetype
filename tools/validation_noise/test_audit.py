"""Generated caches only. Use the real frame checker with reduced roster sizes."""

from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np

import audit


class CacheChecks(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, FIDETYPE_BCI_DATA=str(home)))
        self.root = home / "derived"
        self.enterContext(patch.dict(audit.PREP))
        self.enterContext(patch.dict(audit.check.metadata.SPLITS))

    def fixture(self, decoder, *, full_pool=False):
        self.decoder = decoder
        small = decoder == "t12"
        split, _, roles = audit.check.metadata.SPLITS[decoder]
        if not full_pool:
            audit.check.metadata.SPLITS[decoder] = (split, 3, roles)
        kind = "pool" if small else "val_select"
        folder = audit.T12 if small else audit.T15
        features = self.root / folder
        features.mkdir(parents=True, exist_ok=True)
        directory, name, sidecar = audit.CACHE[decoder]
        dst = self.root / directory
        dst.mkdir(exist_ok=True)
        self.cache, self.sidecar = dst / name, dst / sidecar
        self.parts = dst / ("parts-m4-13-long0-val_select-" + audit.CHECKPOINT[decoder][:12])
        if decoder == "m413":
            self.parts.mkdir()
        sessions = ["synthetic-Z", "synthetic-A"]
        (features / "sessions.json").write_text(json.dumps(sessions))
        self.keys, self.pins, self.signals, rows = [], {}, {}, []
        self.allowed = set()
        for j, s in enumerate(sessions):
            count = 240 if full_pool else 2 - j
            rows.append(dict(session=s, role=("fit_a", "calibration")[j], n_pool=count,
                             n_val_select=count, n_val_select_oov=0))
            inputs, part = {}, {}
            for i in range(count):
                bins = ([7, 36, 39] if small else [14, 18, 21])[min(len(self.keys), 2)]
                x = np.zeros((bins, 512), dtype=np.float16)
                inputs[f"{kind}_X{i}"] = np.asfortranarray(x) if small else x
                raw = f"{s}|{kind}|{i}" + ("" if small else "|L0")
                scores = np.full((1 if not self.keys else 2, 41), -4., np.float32)
                scores[:, 0] = len(self.keys)
                self.keys.append(raw)
                binding = ":".join([decoder, audit.CHECKPOINT[decoder], raw]).encode()
                self.pins[sha256(binding).hexdigest()] = sha256(scores.tobytes()).hexdigest()
                part[raw] = scores
            self.allowed.update(k + ".npy" for k in [*inputs, *part])
            np.savez(features / (s + ".npz"), **inputs, other=np.zeros(1))
            self.signals.update(part)
            if decoder == "m413":
                np.savez(self.parts / f"{j:02d}-{s}.npz", **part)
        if small:
            rows.insert(1, dict(session="excluded", role="test", n_pool=1))
            self.signals["excluded|pool|0"] = np.zeros(1)
            self.signals["synthetic-Z|val|0"] = np.zeros(1)
        elif decoder == "t15":
            self.signals["synthetic-Z|val_eval|0|L0"] = np.zeros(1)
        prep = features / "results"
        prep.mkdir(exist_ok=True)
        raw = json.dumps(dict(sessions=rows)).encode()
        (prep / "prep.json").write_bytes(raw)
        audit.PREP[folder] = (features, sha256(raw).hexdigest())
        self.meta = dict(checkpoint_sha256=audit.CHECKPOINT[decoder])
        if small:
            self.meta.update(config=dict(audit.T12_MODEL), parts=["val", "pool"],
                             n_streams=len(self.signals), epoch=102)
        else:
            cfg = dict(audit.M4_MODEL)
            self.meta.update(model_config=cfg, lookahead_bins=[0])
            if decoder == "m413":
                self.meta.update(run="m4-13-long0", part="val_select", device="cpu", limit=0,
                                 sessions=None, n_items=3, script=audit.PRODUCER, step=115000, threads=4)
                self.pins = dict(checkpoint_sha256=audit.CHECKPOINT[decoder],
                                 parts=[sha256(p.read_bytes()).hexdigest() for p in sorted(self.parts.glob("*.npz"))])
            else:
                self.meta.update(run="m4-12-fixed0", parts=dict(val_select=3, val_eval=1), device="cuda", epoch=98)
        self.save()

    def save(self):
        self.sidecar.write_text(json.dumps(self.meta))
        np.savez(self.cache, **dict(reversed(self.signals.items())))

    def reject(self, stage):
        with self.assertRaisesRegex(ValueError, stage) as error:
            audit.audit(self.decoder, signal_sha256=self.pins)
        self.assertIsNone(error.exception.__context__)

    def test_all_cli_routes_exact_members_only(self):
        original = ZipFile.open

        def verify(z, item, *args, **kwargs):
            if z.mode == "r":
                self.assertIn(item.filename, self.allowed)
            return original(z, item, *args, **kwargs)

        for decoder in ("t15", "m413", "t12"):
            self.fixture(decoder)
            stdin = io.TextIOWrapper(io.BytesIO(json.dumps(self.pins).encode()))
            out = io.StringIO()
            with stdin, patch("sys.stdin", stdin), patch.object(ZipFile, "open", verify), redirect_stdout(out):
                audit.main([decoder, "--pins-stdin"])
            self.assertEqual(json.loads(out.getvalue()), dict(paired_rows=3, frames_per_track=5, matrices_checked=9))

    def test_external_pins_required(self):
        for decoder in ("t15", "t12"):
            self.fixture(decoder)
            with self.assertRaisesRegex(ValueError, "independent"):
                audit.audit(decoder)
            self.pins.popitem()
            self.reject("independent")

    def historical_fixture(self, *, full_pool=False):
        self.fixture("t12", full_pool=full_pool)
        pin = sha256(self.cache.read_bytes()).hexdigest()
        self.enterContext(patch.object(audit, "T12_ARCHIVE_SHA256", pin))

    def test_historical_cli_uses_only_authenticated_validation_members(self):
        self.historical_fixture(full_pool=True)
        original, opened = ZipFile.open, []

        def verify(z, item, *args, **kwargs):
            if z.mode == "r":
                self.assertIn(item.filename, self.allowed)
                if isinstance(z.fp, io.BytesIO):
                    opened.append((id(z), item.filename))
            return original(z, item, *args, **kwargs)

        out = io.StringIO()
        with (patch("sys.stdin", None), redirect_stdout(out), patch.object(ZipFile, "open", verify),
              patch.object(audit.check, "check", wraps=audit.check.check) as check):
            audit.main(["t12", "--historical-archive"])
        self.assertEqual(len({z for z, _ in opened}), 1)
        self.assertEqual([name for _, name in opened], [k + ".npy" for k in self.keys] * 2)
        self.assertEqual(check.call_args.kwargs["signal_sha256"], self.pins)
        self.assertEqual(json.loads(out.getvalue()), dict(paired_rows=480, frames_per_track=959, matrices_checked=1440))

    def test_historical_tamper_before_any_zip_parsing(self):
        self.historical_fixture()
        for key in ("excluded|pool|0", "synthetic-Z|val|0", self.keys[0]):
            with self.subTest(key=key):
                self.signals[key].flat[0] += 1
                self.save()
                self.signals[key].flat[0] -= 1
                with patch.object(audit, "ZipFile") as parse:
                    with self.assertRaisesRegex(ValueError, "historical T12 archive"):
                        audit.audit("t12", historical_archive=True)
                    parse.assert_not_called()

    def test_historical_snapshot_survives_path_replacement(self):
        self.historical_fixture()
        sessions = audit._sessions

        def swap(*args):
            self.cache.write_bytes(b"replacement")
            return sessions(*args)

        with patch.object(audit, "_sessions", swap):
            report = audit.audit("t12", historical_archive=True)
        self.assertEqual(report["matrices_checked"], 9)
        with self.assertRaisesRegex(ValueError, "historical T12 archive"):
            audit.audit("t12", historical_archive=True)

    def test_historical_size_bound_and_provenance(self):
        self.historical_fixture()
        self.assertEqual(audit.T12_ARCHIVE_LIMIT, 32 * 1024 * 1024)
        with patch.object(audit, "T12_ARCHIVE_LIMIT", self.cache.stat().st_size - 1):
            with self.assertRaisesRegex(ValueError, "historical T12 archive"):
                audit.audit("t12", historical_archive=True)
        self.sidecar.write_text(json.dumps(dict(self.meta, epoch=101)))
        with self.assertRaisesRegex(ValueError, "provenance"):
            audit.audit("t12", historical_archive=True)

    def test_historical_mode_is_exclusive(self):
        flag = "--historical-archive"
        with patch.object(audit, "audit") as run, patch("sys.stdin", None):
            for args in (["t15", flag], ["m413", flag], ["t12", flag, "--pins-stdin"],
                         ["t12", "--pins-stdin", flag], ["t12", flag, "0"*64], ["t12", flag, flag]):
                with self.assertRaisesRegex(SystemExit, "expected a validation decoder"):
                    audit.main(args)
            run.assert_not_called()
        for decoder, pins in (("t15", None), ("m413", None), ("t12", {})):
            with self.assertRaisesRegex(ValueError, "binding mode"):
                audit.audit(decoder, historical_archive=True, signal_sha256=pins)

    def test_no_self_binding_on_same_shape_swap(self):
        for decoder in ("t15", "m413", "t12"):
            self.fixture(decoder)
            _, a, b = self.keys
            self.signals[a], self.signals[b] = self.signals[b], self.signals[a]
            self.save()
            self.reject("verification failed")

    def test_wrong_decoder_binding(self):
        self.fixture("t15")
        self.pins = {sha256(f"m413:{audit.CHECKPOINT['m413']}:{k}".encode()).hexdigest():
                     sha256(self.signals[k].tobytes()).hexdigest() for k in self.keys}
        self.reject("independent")

    def test_upstream_parts_mandatory(self):
        self.fixture("m413")
        np.savez(self.parts / "00-synthetic-Z.npz", other=np.zeros(1))
        self.reject("independent")

    def test_coordinated_replacement(self):
        self.fixture("m413")
        self.signals[self.keys[0]][0, 0] = -9.
        np.savez(self.parts / "00-synthetic-Z.npz", **{k: self.signals[k] for k in self.keys[:2]})
        self.save()
        self.reject("independent")

    def test_missing_or_wrong_source_pin(self):
        self.fixture("m413")
        with self.assertRaisesRegex(ValueError, "independent"):
            audit.audit("m413")
        self.pins["checkpoint_sha256"] = audit.CHECKPOINT["t15"]
        self.reject("independent")

    def test_changed_producer_or_config(self):
        self.fixture("m413")
        for field, value in [("script", "other"), ("step", 1), ("threads", 7),
                             ("model_config", dict(audit.M4_MODEL, hidden=12))]:
            with patch.dict(self.meta, {field: value}):
                self.save()
                self.reject("provenance")

    def test_bad_checkpoint(self):
        self.fixture("t12")
        self.meta["checkpoint_sha256"] = "0" * 64
        self.save()
        self.reject("provenance")

    def test_roster_drift(self):
        self.fixture("t12")
        (self.root / audit.T12 / "results/prep.json").write_bytes(b"{}")
        self.reject("roster")

    def test_session_order(self):
        self.fixture("t15")
        (self.root / audit.T15 / "sessions.json").write_bytes(b"[]")
        self.reject("roster")

    def test_cache_reported_missing_even_without_pins(self):
        self.fixture("t12")
        with patch.dict(audit.CACHE, t12=(audit.T12, "missing.npz", self.sidecar.name)):
            self.pins = None
            self.reject("cache")

    def test_wrong_frames_even_with_matching_signal_pin(self):
        self.fixture("t15")
        key = self.keys[0]
        self.signals[key] = np.zeros((2, 41), np.float32)
        self.pins[next(iter(self.pins))] = sha256(self.signals[key].tobytes()).hexdigest()
        self.save()
        self.reject("inventory")

    def test_substituted_or_extra_pool_member(self):
        self.fixture("t12")
        self.signals["excluded|pool|1"] = self.signals.pop(self.keys[0])
        self.save()
        self.reject("inventory")

    def test_duplicate_member(self):
        self.fixture("t15")
        with self.assertWarns(UserWarning), ZipFile(self.cache, "a") as z:
            z.writestr(self.keys[0] + ".npy", b"")
        self.reject("inventory")

    def test_duplicate_or_oversize_private_input(self):
        for raw in (b'{"a":1,"a":2}', b"{}" + b" " * 131071):
            with io.TextIOWrapper(io.BytesIO(raw)) as stdin, patch("sys.stdin", stdin):
                with self.assertRaisesRegex(SystemExit, "invalid private signal bindings"):
                    audit.main(["t12", "--pins-stdin"])
