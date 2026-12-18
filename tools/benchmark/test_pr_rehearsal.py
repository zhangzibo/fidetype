"""Local pipeline checks with generated answers only."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import pytest

spec = importlib.util.spec_from_file_location("pr_rehearsal", Path(__file__).with_name("pr_rehearsal.py"))
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("unexpected external transport")

    monkeypatch.setattr(tool.pr, "GitHub", forbidden)
    monkeypatch.setattr(tool.pr, "download_outputs", forbidden)


def test_fixed_public_fixture_and_offline_evidence(tmp_path, monkeypatch, capsys):
    out = tmp_path / "retained"
    monkeypatch.setattr(sys, "argv", ["pr_rehearsal.py", "--out", str(out)])
    tool.main()
    report = json.loads(capsys.readouterr().out)
    assert report["live_verified"] is False
    assert report["public_split"]["offline_gate"] == "passed"
    assert report["synthetic"] == {
        "gate": "passed", "fetch-truth": "generated transport", "score": "scored: controls failed",
        "report": "comment verified locally", "positive_control": True,
        "leak_hits": dict(card=0, text=0, result=0, comment=0, log=0)}
    paths = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
    assert paths == {f"{tool.BASE}/submission.json", f"{tool.BASE}/outputs.json",
                     "outputs/units.jsonl", "outputs/controls/shuffled.jsonl", "outputs/controls/zeros.jsonl"}
    ptr = tool.pr.parse_pointer((out / tool.BASE / "outputs.json").read_bytes())
    assert ptr == report["public_split"]["files"]
    ids = list(tool.sc.scored_entries(tool.sc.TR.load_split("kt-semg")))
    assert len(ids) == report["public_split"]["units"] == 172
    for name, item in ptr.items():
        data = (out / "outputs" / name).read_bytes()
        assert item == {"url": f"https://example.invalid/{name}", "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest()}
        assert [json.loads(line) for line in data.splitlines()[1:]] == [
            {"unit": unit, "action": "abstain", "nbest": []} for unit in ids]
    assert ptr["units.jsonl"]["sha256"] == "a7e8778c6bb392322613292c902d1e79bb4bac0dcd11cabbf4ddf7c68e84219d"
    again = tmp_path / "repeat"
    assert tool.rehearse(again) == report
    assert all((out / rel).read_bytes() == (again / rel).read_bytes() for rel in paths)
    with pytest.raises(FileExistsError):
        tool.rehearse(out)


def test_gate_rechecks_download_before_fetch(tmp_path, monkeypatch):
    prepare = tool.pr.prepare

    def corrupt(repo, changes, artifact, **kwargs):
        prepare(repo, changes, artifact, **kwargs)
        (artifact / "outputs/units.jsonl").write_bytes(b"changed")

    monkeypatch.setattr(tool.pr, "prepare", corrupt)
    monkeypatch.setattr(tool.pr, "fetch_truth", lambda *a, **k: pytest.fail("fetch after refused gate"))
    with pytest.raises(ValueError, match="gate failed"):
        tool.rehearse(tmp_path / "refused")
    assert not (tmp_path / "refused").exists()


@pytest.mark.parametrize("where", ["card", "text", "comment", "log", "hash", "report", "score"])
def test_rejects_leaks_or_incomplete_stages(tmp_path, monkeypatch, capsys, where):
    score = tool.pr.score_pr
    sentinel = []

    def altered(track, entry, folder, path, out, **kwargs):
        result = score(track, entry, folder, path, out, **kwargs)
        truth = tool.sc.read_truth(path, track, kwargs["split"])
        text = next(iter(truth.values()))["text"]
        sentinel.append(text)
        card = out / "card" / result["card"]
        if where == "score":
            result["scored"] = False
        elif where == "report":
            (out / "comment.md").write_text("wrong comment", encoding="utf-8")
        elif where in ("log", "hash"):
            from fidetype.benchmark.overlap import text_hash
            print(text if where == "log" else text_hash(track, text), file=sys.stderr)
        else:
            p = {"card": card, "text": card.with_suffix(".txt"), "comment": out / "comment.md"}[where]
            with p.open("a", encoding="utf-8") as handle:
                handle.write(text)
        return result

    monkeypatch.setattr(tool.pr, "score_pr", altered)
    out = tmp_path / "forbidden"
    monkeypatch.setattr(sys, "argv", ["pr_rehearsal.py", "--out", str(out)])
    with pytest.raises(SystemExit) as exc:
        tool.main()
    captured = capsys.readouterr()
    assert exc.value.code == 2 and captured.out == "" and not out.exists()
    assert sentinel and sentinel[0] not in captured.err
    assert "offline rehearsal failed" in captured.err
