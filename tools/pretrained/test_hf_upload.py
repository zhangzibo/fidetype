"""Tests of the Hugging Face upload tool: dry run, checks and the URL writer. No network."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import shutil
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("hf_upload", Path(__file__).with_name("hf_upload.py"))
hf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hf)

from fidetype.pretrained import _cnn  # noqa: E402
from fidetype.pretrained.manifest import load_manifest  # noqa: E402

COMMIT = "0123456789abcdef0123456789abcdef01234567"
MODEL = "toronto-semg-cnn"
WEIGHTS = "toronto-semg-cnn.weights.npz"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Every network path of the tool fails the test."""
    def boom(*a, **k):
        raise AssertionError("network or token access in a test")

    for name in ("upload", "fetch", "login_token"):
        monkeypatch.setattr(hf, name, boom)
    monkeypatch.setattr("urllib.request.urlopen", boom)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def cnn_params(seed: int = 0) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    p = {}
    for i, (ci, co, k) in enumerate(zip(_cnn.CHANNELS[:-1], _cnn.CHANNELS[1:], _cnn.KERNELS)):
        p[f"body.{3 * i}.weight"] = (rng.standard_normal((co, ci, k)) / math.sqrt(ci * k)).astype(np.float32)
        p[f"body.{3 * i + 1}.weight"] = (1 + 0.1 * rng.standard_normal(co)).astype(np.float32)
        p[f"body.{3 * i + 1}.bias"] = (0.1 * rng.standard_normal(co)).astype(np.float32)
        p[f"body.{3 * i + 1}.running_mean"] = (0.1 * rng.standard_normal(co)).astype(np.float32)
        p[f"body.{3 * i + 1}.running_var"] = rng.uniform(0.5, 2.0, co).astype(np.float32)
    p["head.weight"] = (rng.standard_normal((27, 256)) / 16).astype(np.float32)
    p["head.bias"] = (0.1 * rng.standard_normal(27)).astype(np.float32)
    return p


def synthetic_release(tmp: Path, params: dict[str, np.ndarray] | None = None) -> dict[str, Path]:
    """A synthetic copy of the toronto-semg-cnn release: random weights, its manifest and its card."""
    src = tmp / "src"
    src.mkdir()
    w = src / WEIGHTS
    np.savez(w, **(params or cnn_params()))
    doc = json.loads((hf.MANIFEST_DIR / f"{MODEL}.json").read_text(encoding="utf-8"))
    real = dict(doc["files"][0])
    doc["files"][0].update(sha256=sha(w), size=w.stat().st_size)
    manifest = tmp / f"{MODEL}.json"
    manifest.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    card_text = (hf.CARD_DIR / MODEL / "README.md").read_text(encoding="utf-8")
    card_text = card_text.replace(real["sha256"], sha(w)).replace(str(real["size"]), str(w.stat().st_size))
    card = tmp / "README.md"
    card.write_text(card_text, encoding="utf-8")
    empty = tmp / "data"
    empty.mkdir()
    return {"src": src, "weights": w, "manifest": manifest, "card": card, "data": empty}


def dry(r: dict[str, Path], org: str = hf.DEFAULT_ORG) -> dict:
    return hf.run(MODEL, org, dry_run=True, extra_dirs=[r["src"]], manifest_path=r["manifest"],
                  card_path=r["card"], data=r["data"])


def test_dry_run_passes_and_uses_no_network(tmp_path, capsys):
    r = synthetic_release(tmp_path)
    out = dry(r)
    assert out["repo_id"] == "fidetype/toronto-semg-cnn" and out["commit"] == "0" * 40
    assert out["urls"] == {WEIGHTS: f"https://huggingface.co/fidetype/{MODEL}/resolve/{'0' * 40}/{WEIGHTS}"}
    text = capsys.readouterr().out
    assert "all checks passed. Nothing was uploaded" in text and "reproduces the reference output" in text
    assert dry(r)["reference_sha256"] == out["reference_sha256"]  # generated input is fixed


def test_dry_run_refuses_a_changed_file(tmp_path):
    r = synthetic_release(tmp_path)
    b = bytearray(r["weights"].read_bytes())
    b[-10] ^= 1
    r["weights"].write_bytes(bytes(b))
    with pytest.raises(hf.ReleaseError, match="no local copy"):
        dry(r)


def test_dry_run_refuses_a_tensor_off_the_allowlist(tmp_path):
    p = cnn_params()
    p["optimizer.state"] = np.zeros(3, np.float32)
    r = synthetic_release(tmp_path, p)  # the manifest matches the file, but the payload is not allowed
    with pytest.raises(hf.ReleaseError, match="allowlist"):
        dry(r)


def test_dry_run_refuses_a_non_float32_tensor(tmp_path):
    p = cnn_params()
    p["head.bias"] = p["head.bias"].astype(np.float64)
    with pytest.raises(hf.ReleaseError, match="float64"):
        dry(synthetic_release(tmp_path, p))


def test_card_checks_and_org(tmp_path):
    r = synthetic_release(tmp_path)
    m = hf.load_release_manifest(MODEL, r["manifest"])
    card = hf.render_card(m, "someone-else", r["card"]).decode("utf-8")
    assert "someone-else/toronto-semg-cnn" in card and "fidetype/toronto-semg-cnn" not in card
    good = r["card"].read_text(encoding="utf-8")
    for bad, msg in ((good.replace(m.files[0].sha256, "0" * 64), "SHA-256"),
                     (good.replace("license: cc-by-4.0", "license: cc0-1.0"), "license"),
                     (good + "\nSee P14-02.\n", "internal codes"),
                     (good.split("---", 2)[2], "front matter")):
        r["card"].write_text(bad, encoding="utf-8")
        with pytest.raises(hf.ReleaseError, match=msg):
            hf.render_card(m, hf.DEFAULT_ORG, r["card"])


def test_verify_folder_rejects_an_extra_file(tmp_path):
    r = synthetic_release(tmp_path)
    m = hf.load_release_manifest(MODEL, r["manifest"])
    card = hf.render_card(m, hf.DEFAULT_ORG, r["card"])
    ref = hf.reference_output(MODEL, r["src"], tmp_path / "c1", r["manifest"])
    got = tmp_path / "fetched"
    got.mkdir()
    shutil.copy(r["weights"], got / WEIGHTS)
    (got / "README.md").write_bytes(card)
    (got / ".gitattributes").write_text("*.npz filter=lfs\n")
    (got / ".cache" / "huggingface").mkdir(parents=True)
    (got / ".cache" / "huggingface" / "x.lock").write_text("")
    assert hf.verify_folder(got, m, card, ref, tmp_path / "c2", r["manifest"])[-1].startswith("model loads")
    (got / "notes.txt").write_text("x")
    with pytest.raises(hf.ReleaseError, match="extra"):
        hf.verify_folder(got, m, card, ref, tmp_path / "c3", r["manifest"])


def test_only_released_models(tmp_path):
    for name in ("emg2qwerty-p11-01", "t15-m4-13", "willett-hw"):
        with pytest.raises(hf.ReleaseError, match="not a released model"):
            hf.run(name, dry_run=True)
    with pytest.raises(SystemExit):
        hf.main(["--model", "emg2qwerty-p11-01", "--dry-run"])
    with pytest.raises(hf.ReleaseError, match="bad repository"):
        hf.repo_id("a/b", MODEL)


@pytest.mark.parametrize("model", sorted(hf.RELEASE))
def test_set_manifest_urls(tmp_path, model):
    src = hf.MANIFEST_DIR / f"{model}.json"
    before = src.read_bytes()
    out = tmp_path / f"{model}.json"
    doc = hf.set_manifest_urls(src, "fidetype", model, COMMIT, out_path=out)
    assert src.read_bytes() == before  # the packaged manifest is not changed
    m = load_manifest(str(out))
    assert [f.url for f in m.files] == [f"https://huggingface.co/fidetype/{model}/resolve/{COMMIT}/{f.name}"
                                        for f in m.files]
    assert [(f.sha256, f.size) for f in m.files] == [(f.sha256, f.size) for f in load_manifest(model).files]
    assert doc["hosting"]["host"] == "huggingface" and COMMIT in doc["hosting"]["release"]
    raw = out.read_bytes()
    assert b"\r\n" not in raw and raw.endswith(b"}\n") and raw.startswith(b'{\n "schema"')
    # everything except files[].url and hosting stays byte-for-byte in the manifest format
    old = json.loads(before)
    for f in old["files"]:
        f["url"] = f"https://huggingface.co/fidetype/{model}/resolve/{COMMIT}/{f['name']}"
    old["hosting"] = doc["hosting"]
    assert raw.decode("utf-8") == json.dumps(old, indent=1, ensure_ascii=False) + "\n"


def test_set_manifest_urls_refuses_bad_input(tmp_path):
    src = hf.MANIFEST_DIR / f"{MODEL}.json"
    for commit in ("main", "0123abc", COMMIT.upper(), COMMIT + "0"):
        with pytest.raises(hf.ReleaseError, match="40-character"):
            hf.set_manifest_urls(src, "fidetype", MODEL, commit, out_path=tmp_path / "x.json")
    with pytest.raises(hf.ReleaseError, match="is not"):
        hf.set_manifest_urls(src, "fidetype", "willett-hw-v2", COMMIT, out_path=tmp_path / "x.json")
    assert not (tmp_path / "x.json").exists()


def _local_release(model: str) -> bool:
    m = load_manifest(model)
    dirs = hf.search_dirs(model)
    return all(any((d / f.name).is_file() for d in dirs) for f in m.files)


@pytest.mark.parametrize("model", sorted(hf.RELEASE))
def test_dry_run_on_the_real_release_files(model):
    if not _local_release(model):
        pytest.skip(f"{model} release files are local only")
    out = hf.run(model, dry_run=True)
    assert out["repo_id"] == f"fidetype/{model}" and len(out["urls"]) == len(load_manifest(model).files)
