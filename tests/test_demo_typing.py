"""Generated live typing examples using the SDK and the in-memory typing session."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

from fidetype.demo import typing
from fidetype.fast_ctc import CTCScorer
from fidetype.typing_decoder import TypingDecoder


def test_cli_no_wait(tmp_path: Path) -> None:
    run = subprocess.run(
        [sys.executable, "-I", "-B", "-m", "fidetype.demo.typing", "--no-wait"],
        cwd=tmp_path, capture_output=True, text=True, check=True, timeout=30,
    )
    assert not run.stderr
    assert "Simulated live typing" in run.stdout and "Backend  numpy" in run.stdout
    assert "uncalibrated" in run.stdout
    assert "m -> me -> mee -> meet" in run.stdout
    assert "m -> mo -> moo -> moon" in run.stdout
    assert "Simulated correction   moon -> noon" in run.stdout
    assert run.stdout.rstrip().endswith("Final text   meet at noon")
    assert not list(tmp_path.iterdir())


def test_share_decisions_and_correction(capsys: pytest.CaptureFixture[str]) -> None:
    with CTCScorer() as scorer, patch.object(typing, "sleep") as pause:
        session = typing._simulate(scorer, no_wait=True)
        pause.assert_not_called()
        output = capsys.readouterr().out
        # Re-score the two streams and check that the display uses the SDK's shares.
        for text, alternate in (("meet at", None), ("moon", "n")):
            decoder = TypingDecoder(scorer=scorer)
            for chunk in typing._chunks(text, alternate):
                np.testing.assert_allclose(np.exp(chunk).sum(axis=1), 1.0)
                decoder.push(chunk)
            ranked = decoder.finish()
            assert ranked[0].text == text
            if alternate is None:
                assert ranked[0].share >= typing._COMMIT_SHARE
                assert f"Commit    meet at  {ranked[0].share:.1%}" in output
            else:
                assert ranked[1].text == "noon"
                assert 0.4 < ranked[1].share < ranked[0].share < 0.6
                assert ranked[0].share < typing._COMMIT_SHARE
                assert f"Hold      moon  {ranked[0].share:.1%}  |  noon  {ranked[1].share:.1%}" in output

    first, second = session.entries
    assert first.action == "COMMIT" and first.committed == "meet at"
    assert second.action == "OFFER" and second.committed is None
    assert second.choices == ["moon", "noon"] and second.state == "corrected"
    assert [a["op"] for a in session.actions] == ["correct"]
    assert not session.feedback_status()["saving"]
    assert output.count("Text      meet at\n") == 2
    assert session.text() == "meet at noon"
    session.act("restore", second.id)
    assert second.needs_user and session.text() == "meet at"


def test_pacing_and_decisions_follow_the_rule() -> None:
    with patch.object(typing, "sleep") as pause, patch.object(CTCScorer, "compile") as compile_scorer:
        assert typing.main([]) == 0
        assert pause.call_count > 1
        compile_scorer.assert_not_called()
    with CTCScorer() as scorer, patch.object(typing, "_COMMIT_SHARE", 0.0):
        # No held guess means no correction, even on the ambiguous example.
        session = typing._simulate(scorer, no_wait=True)
        assert session.text() == "meet at moon"
        assert not session.actions


def test_compiler_is_explicit(capsys: pytest.CaptureFixture[str]) -> None:
    with patch.object(CTCScorer, "compile", side_effect=OSError("private detail")) as build:
        with pytest.raises(SystemExit, match="2"):
            typing.main(["--compiler", "example"])
        build.assert_not_called()
        assert "--compiler requires --native" in capsys.readouterr().err
        with pytest.raises(SystemExit, match="2"):
            typing.main(["--native", "--compiler", "example", "--no-wait"])
        build.assert_called_once_with(compiler="example")
        error = capsys.readouterr()
        assert "omit --native" in error.err and "private detail" not in error.err
        assert not error.out
