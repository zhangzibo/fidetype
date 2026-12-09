"""Exercise documented component entry points with generated inputs and private outputs."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_collector_guide(tmp_path):
    config = Path("examples/collector/collector.toml")
    vector = Path("spec/conformance/fep-0001/f01-segments.jsonl")
    for asset in (config, config.with_name("trust-example.json"), vector):
        (tmp_path / asset.parent).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / asset, tmp_path / asset)
    command = [sys.executable, "-m", "fidetype", "collector", "--config", str(config)]
    for args in (["--check"], []):
        subprocess.run(command + args, cwd=tmp_path, check=True, capture_output=True)
    output = tmp_path / config.parent / "out"
    metrics = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["state"] == "stopped"
    rows = (output / "decisions.jsonl").read_text(encoding="utf-8").splitlines()
    assert rows and all(json.loads(row)["type"] == "trust_decision" for row in rows)


def test_pretrained_guide_empty_cache(tmp_path, monkeypatch):
    import fidetype.pretrained as ftp

    monkeypatch.setenv(ftp.ENV_DIR, str(tmp_path))
    # First call in the guide, before opening a dataset. A hosted release changes this assessment.
    model = "t15-m4-13"
    assert not any(f.url for f in ftp.info(model).files if f.role == "weights")
    with pytest.raises(ftp.WeightsNotFound, match=model):
        ftp.load(model)


def guide_example(path, heading, language):
    section = (ROOT / path).read_text(encoding="utf-8").split(heading, 1)[1]
    return section.split(f"```{language}\n", 1)[1].split("\n```", 1)[0]


@pytest.fixture
def rust_consumer(tmp_path):
    cargo = shutil.which("cargo")
    if not cargo:
        if sys.platform == "linux" and os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("Linux CI needs cargo to exercise the Rust guide examples")
        pytest.skip("Rust toolchain required for the guide consumer")
    (tmp_path / "src").mkdir()
    crate = json.dumps((ROOT / "sdk/rust").as_posix())
    (tmp_path / "Cargo.toml").write_text(
        '[package]\nname="guide-consumer"\nversion="0.0.0"\nedition="2021"\n'
        f'[dependencies]\nfidetype={{path={crate}, default-features=false}}\n', encoding="utf-8")

    def run(source):
        (tmp_path / "src/main.rs").write_text(source, encoding="utf-8")
        env = {**os.environ, "CARGO_TARGET_DIR": str(tmp_path / "target")}
        return subprocess.run([cargo, "run", "--quiet", "-j", "1"], cwd=tmp_path, check=True,
                              stdout=subprocess.PIPE, text=True, env=env).stdout

    return run


def test_rust_sdk_writer_guide(rust_consumer):
    example = guide_example("sdk/rust/README.md", "### Write a stream", "rust")
    output = rust_consumer(
        'fn main() -> Result<(), fidetype::Error> {\nlet row_of_28_probabilities = [1.0/28.0; 28];\n'
        + example + '\nprint!("{}", out);\nOk(())\n}\n')
    events = [json.loads(line) for line in output.splitlines()]
    assert [event["type"] for event in events] == ["header", "frame", "hypothesis", "segment_end", "end"]


def test_on_device_guide(tmp_path, rust_consumer):
    from fidetype.trust.dropin import COMMIT_GATE, TrustGuard, _Codec
    from fidetype.trust.frozen import FrozenTrustConfig

    guard = TrustGuard(FrozenTrustConfig(conformal_q=0.8, commit_gate=dict(COMMIT_GATE)),
                       _Codec("nbest", {"name": "example", "version": "0", "modality": "other"}))
    guard.save(tmp_path / "my-guard.json")
    subprocess.run([sys.executable, "-m", "fidetype.trust.core_export", "my-guard.json",
                    "-o", "my-guard.core.json"], cwd=tmp_path, check=True)

    example = guide_example("docs/on-device-trust.md", "## Step 2: decide on the device", "rust")
    # Supply only the host callbacks and the bundle that Step 1 produced.
    source = '''
const BUNDLE_TEXT: &str = include_str!("../my-guard.core.json");
fn type_text(text: &str) { assert_eq!(text, "hello world"); }
fn show_choices(choices: &[String]) { assert!(!choices.is_empty()); }
fn log(id: &str, action: &str, probability: f64, risk: f64) {
    assert!((0.0..=1.0).contains(&probability) && risk.is_finite());
    println!("{} {}", id, action);
}
fn main() -> Result<(), fidetype::trust_core::CoreError> {
''' + example + "\nOk(())\n}\n"
    guard_id, action = rust_consumer(source).strip().split()
    assert guard_id == guard.guard_id
    assert action == "COMMIT"
