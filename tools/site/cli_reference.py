"""Generate the local, searchable fidetype command reference from its parser definitions."""

import argparse
from functools import partial
from html import escape
from pathlib import Path
import re
from unittest.mock import patch


class ParserReady(Exception):
    """Stop the CLI at its parse boundary, before it can dispatch an operation."""


def capture(entry, args):
    def intercept(parser, args=None, namespace=None):
        raise ParserReady(parser, args)

    with patch.object(argparse.ArgumentParser, "parse_args", intercept):
        try:
            entry([*args, "--help"])
        except ParserReady as captured:
            parser, forwarded = captured.args
            # Some public commands prepend an internal verb (validate -> check).
            for verb in forwarded:
                if verb == "--help":
                    return parser
                parser = dict(children(parser))[verb]
    raise ValueError("CLI entry did not expose its help parser")


def children(parser):
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            yield from action.choices.items()


def public_help(text):
    # Keep public protocol identifiers such as FEP-0004.
    code = r"\b[PM]\d+-\d+[a-z]?\b"
    text = re.sub(r" ?\(" + code + r"\)", "", text)
    text = re.sub(r"\(" + code + r"[,;]\s*", "(", text)
    text = re.sub(code + r"(?::\s*|,\s*)?", "", text)
    if re.search(r"(?i)(?:\b[a-z]:[\\/]|\\\\[^\\\s]+\\|/(?:home|Users)/[^/\s]+/)", text):
        raise ValueError("CLI help contains an absolute local path")
    return text


def public_action_help(text):
    # argparse applies %-mapping interpolation after this step. Consume escaped
    # percent pairs together so a literal placeholder stays literal.
    return re.sub(r"%%|%\(default\)[#0 +\-]*[0-9]*(?:\.[0-9]*)?[hlL]?[diouxXeEfFgGcrsa]",
                  lambda match: "%%" if match[0] == "%%" else "(configured default)", text)


def commands():
    from fidetype import cli
    from fidetype.benchmark import tracks
    from fidetype.live.__main__ import SUBCOMMANDS

    result = {"fidetype": public_help(cli._usage() + "\nHelp: fidetype -h, --help or help"
                                      + "\nVersion: fidetype -V or --version")}

    def visit(path, parser):
        if path == "fidetype benchmark verify":
            # This argparse REMAINDER delegates its options to tracks.verify.
            parser = capture(tracks.main, ["verify"])
            parser.usage = "%(prog)s <track> --data DATA [options]\n       %(prog)s <track> --help"
        parser.prog = path
        # Fixed wrapping is independent of the invoking terminal. This formatter
        # shows declared help without appending runtime option defaults.
        parser.formatter_class = partial(argparse.HelpFormatter, width=88)
        for action in parser._actions:
            if isinstance(action.help, str):
                # The captured parser is for display only. Keep private values
                # out of the formatter's interpolation mapping as well.
                action.default = argparse.SUPPRESS
                action.help = public_help(public_action_help(action.help))
        if parser.description:
            parser.description = public_help(parser.description)
        result[path] = public_help(parser.format_help())
        for name, child in children(parser):
            visit(path + " " + name, child)

    # These entries dispatch before argparse sees argv. All other descendants
    # are enumerated directly from their argparse subparser actions.
    manual = {"demo": ["live"], "collector": ["consume"], "live": ["run", *SUBCOMMANDS]}
    for name, (entry, description, _) in cli.COMMANDS.items():
        path = "fidetype " + name
        if name == "version":  # Direct printer, with no argparse options.
            result[path] = f"usage: {path}\n\n{description}\n"
            continue
        visit(path, capture(entry, []))
        for child in manual.get(name, ()):
            visit(path + " " + child, capture(entry, [child]))
    return result


def render(entries):
    links, sections = [], []
    anchors = set()
    for command, help_text in entries.items():
        anchor = command.replace(" ", "-")
        if not re.fullmatch("[a-z0-9-]+", anchor) or anchor in anchors:
            raise ValueError("invalid or duplicate CLI anchor")
        anchors.add(anchor)
        links.append(f'<li><a href="#{anchor}">{escape(command)}</a></li>')
        sections.append(f'<section id="{anchor}"><h2>{escape(command)}</h2>'
                        f'<pre>{escape(help_text.strip())}</pre><a href="#commands">Command index</a></section>')
    return ('''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Command-line reference | Fidetype</title><link rel="stylesheet" href="../../assets/site.css">
<style>main{max-width:76rem;margin:auto;padding:1rem}#commands ul{columns:17rem;padding-left:1.4rem}
li{break-inside:avoid}pre{white-space:pre-wrap;overflow-wrap:anywhere}section{margin-block:2rem}
input{font:inherit;max-width:100%}</style></head><body><main>
<a href="../../docs/sdks.html">SDK guides</a><h1>Command-line reference</h1>
<nav id="commands" aria-label="Command index"><label hidden id="filter">Find a command or option
<input type="search" id="query"></label><p role="status" id="matches"></p><ul>'''
            + "".join(links) + "</ul></nav>" + "\n".join(sections) + '''
<script>
const links = Array.from(document.querySelectorAll('#commands li a'));
const query = document.getElementById('query');
document.getElementById('filter').hidden = false;
const index = links.map(link => document.getElementById(link.hash.slice(1)).textContent.toLowerCase());
query.addEventListener('input', () => {
  const terms = query.value.toLowerCase().trim().split(/\\s+/);
  let count = 0;
  links.forEach((link, i) => {
    const match = terms.every(term => index[i].includes(term));
    link.parentElement.hidden = !match;
    if (match) count++;
  });
  document.getElementById('matches').textContent = count + (count === 1 ? ' command' : ' commands');
});
</script></main></body></html>\n''')


def generate(site):
    """Add the CLI page and SDK guide link to the local preview."""
    site = Path(site)
    guide = site / "docs/sdks.html"
    html = guide.read_text(encoding="utf-8")
    link = '<p><a href="../sdk/cli/index.html">Command-line reference</a></p>'
    heading = html.index("</h1>") + len("</h1>")
    page = site / "sdk/cli/index.html"
    content = render(commands())
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(content, encoding="utf-8")
    if link not in html:
        guide.write_text(html[:heading] + link + html[heading:], encoding="utf-8")
    return page
