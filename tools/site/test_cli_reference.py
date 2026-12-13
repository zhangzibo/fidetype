"""Parser-only fixtures and public CLI reference checks."""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import runpy
import shutil
import subprocess

import pytest


MODULE = runpy.run_path(str(Path(__file__).with_name("cli_reference.py")))


class Index(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.targets = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "a" and attrs["href"].startswith("#"):
            self.targets.append(attrs["href"][1:])


def test_capture_stops_before_execution():
    def entry(argv):
        parser = argparse.ArgumentParser()
        child = parser.add_subparsers().add_parser("selected")
        child.add_argument("--local-only")
        parser.parse_args(["selected", *argv])
        pytest.fail("ran the command")

    parser = MODULE["capture"](entry, [])
    assert "--local-only" in parser.format_help()


def test_generated_site_and_tree(tmp_path, monkeypatch):
    from fidetype import cli

    def sample(argv):
        parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter)
        for conversion in "sra":
            parser.add_argument("--key-" + conversion, default="private-canary-not-for-output",
                                help="key: %(default)-40.35" + conversion)
        for conversion in "diouxXeEfFgGc":
            parser.add_argument("--number-" + conversion, default=65,
                                help="number: %(default)#08.2l" + conversion)
        parser.add_argument("--literal", default="private-canary-not-for-output",
                            help="literal %%(default)r and actual %%%(default)r")
        parser.parse_args(argv)
        pytest.fail("fixture command executed")

    monkeypatch.setitem(cli.COMMANDS, "sample", (sample, "synthetic parser fixture", ""))
    guide = tmp_path / "docs/sdks.html"
    guide.parent.mkdir()
    guide.write_text("<h1>SDK guides</h1><p>Existing reference</p>", encoding="utf-8")
    entries = MODULE["commands"]()
    assert {key.split()[1] for key in entries if len(key.split()) == 2} == cli.COMMANDS.keys()
    for command, option in [("live run", "--source"), ("demo live", "--help"), ("collector consume", "--quiet"),
                            ("live make-synthetic", "--help"), ("benchmark verify", "--data"),
                            ("hub replay", "--out"), ("replay", "--config"), ("validate", "--level"),
                            ("lsl brainflow-bridge", "--board"), ("ledger keygen", "--help")]:
        assert option in entries["fidetype " + command]
    assert "fidetype validate check" not in entries
    page = MODULE["generate"](tmp_path)
    first = page.read_text(encoding="utf-8")
    assert "private-canary-not-for-output" not in first
    assert first.count("key: (configured default)") == 3
    assert first.count("number: (configured default)") == len("diouxXeEfFgGc")
    assert "literal %(default)r and actual %(configured default)" in first
    assert not re.search(r"\b[PM]\d+-\d+", first)
    index = Index()
    index.feed(first)
    assert len(index.ids) == len(set(index.ids))
    assert set(index.targets) <= set(index.ids)
    assert {key.replace(" ", "-") for key in entries} <= set(index.targets)
    assert MODULE["generate"](tmp_path).read_text(encoding="utf-8") == first
    assert guide.read_text(encoding="utf-8").count("../sdk/cli/index.html") == 1
    assert "Existing reference" in guide.read_text(encoding="utf-8")


def test_benchmark_verify_help_through_console_entry(capsys, monkeypatch):
    from fidetype import cli
    from fidetype.benchmark import tracks

    monkeypatch.setattr(tracks, "cmd_verify", lambda _: pytest.fail("attempted dataset verification"))
    command = ["benchmark", "verify"]
    assert cli.main([*command, "--help"]) == 2
    assert "--data" not in capsys.readouterr().out
    assert cli.main([*command, next(iter(tracks.TRACKS)), "--help"]) == 0
    actual = capsys.readouterr().out
    reference = MODULE["commands"]()["fidetype benchmark verify"]
    assert "fidetype benchmark verify <track> --help" in reference
    assert "fidetype benchmark verify <track> --data DATA" in reference
    assert set(re.findall(r"--[\w-]+", reference)) == set(re.findall(r"--[\w-]+", actual))


def test_help_is_public_and_escaped():
    clean = MODULE["public_help"]
    assert clean("Tool (P19-08, FEP-0004)") == "Tool (FEP-0004)"
    for private in (PureWindowsPath("C:/", "Users", "fixture", "private"),
                    PurePosixPath("/", "home", "fixture", "private")):
        with pytest.raises(ValueError, match="absolute local path"):
            clean(str(private))
    html = MODULE["render"]({"fidetype": "usage: --file <input> & <script>example</script>"})
    assert "&lt;script&gt;example&lt;/script&gt;" in html


@pytest.mark.skipif(not shutil.which("node"), reason="interactive filter check needs JavaScript")
def test_filter_matches_options_and_retains_working_anchors():
    entries = {"fidetype send": "--example-option", "fidetype list": "--verbose"}
    html = MODULE["render"](entries)
    script = html.split("<script>")[1].split("</script>")[0]
    harness = """
const queryElement = {value: '', addEventListener: (_, fn) => queryElement.search = fn};
const elements = {query:queryElement, filter:{}, matches:{}};
const items = Object.entries(ENTRIES).map(([name, body]) => {
  const id = name.replaceAll(' ', '-');
  elements[id] = {textContent:name+' '+body};
  return {hash:'#'+id, parentElement:{}};
});
const document = {querySelectorAll: () => items, getElementById: id => elements[id]};
""".replace("ENTRIES", json.dumps(entries))
    checks = """
for (const [value, visibility] of [[' SEND --example ', [true,false]], ['missing',[false,false]],
                                    ['', [true,true]]]) {
  queryElement.value=value; queryElement.search();
  if (items.some((link,i) => !link.parentElement.hidden !== visibility[i])) throw Error('filter');
}
"""
    subprocess.run([shutil.which("node"), "-"], input=harness + script + checks, text=True, check=True)
