"""Generate the Python SDK reference inside a freshly built local site."""
from enum import Enum
from html import escape
import importlib
import inspect
from pathlib import Path
import re
import typing


ROOT = Path(__file__).resolve().parents[2]
MODULES = ("api", "writer", "streams", "trust")
# Cite individual operations. In particular, a raw writer event is not a full validator.
RULES = {
    "api.validate": ("TD-4",),
    "writer.StreamWriter.frame": ("HDR-12", "FRM-3", "FRM-4"),
    "writer.StreamWriter.segment_end": ("SEG-5",),
    "streams.NeuralTextStream.validate": ("FRM-3", "FRM-4"),
    "trust.StreamingTrustLayer.push": ("TD-14",),
}


def docstring(obj):
    text = inspect.cleandoc(obj.__doc__ or "")
    # Omit internal roadmap references from public prose; retain protocol and rule identifiers.
    text = re.sub(r" ?\([PM]\d+-\d+[a-z]?\)", "", text)
    text = re.sub(r", [PM]\d+-\d+[a-z]?\)", ")", text)
    text = re.sub(r"\b[PM]\d+-\d+[a-z]?\b(?:[,;] )?", "", text)
    text = re.sub(r":(?:class|func|mod|meth|data|attr):`~?([^`]+)`", r"\1", text)
    body = re.sub(r"``([^`]+)``", r"<code>\1</code>", escape(text.strip()))
    return f'<div style="white-space:pre-wrap">{body}</div>' if body else "<p>No source docstring available.</p>"


def signature(obj):
    try:
        return str(inspect.signature(obj))
    except ValueError:
        if inspect.isclass(obj) and issubclass(obj, BaseException):
            return ""
        raise


def symbols(module):
    for name in module.__all__:
        obj = getattr(module, name)  # includes the trust package's lazy public exports
        yield name, obj
        if not inspect.isclass(obj):
            continue
        for attr, raw in inspect.getmembers_static(obj):
            if attr.startswith("_"):
                continue
            owner = next((c for c in obj.__mro__ if attr in vars(c)), None)
            if owner is None or not owner.__module__.startswith("fidetype."):
                continue
            if isinstance(raw, (staticmethod, classmethod)):
                raw = getattr(obj, attr)
            if inspect.isroutine(raw) or isinstance(raw, (property, Enum)):
                yield f"{name}.{attr}", raw


def page(title, content):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{escape(title)} | Fidetype</title><link rel="stylesheet" href="../../../assets/site.css">'
            f'</head><body><main class="doc"><nav><a href="../../../docs/sdks.html#python-sdk-guide">'
            f'Python SDK guide</a> · <a href="index.html">Python API reference</a></nav>'
            f'<h1>{escape(title)}</h1>{content}</main></body></html>\n')


def generate(site):
    """Add API pages, definition anchors and a guide link to the private preview tree."""
    spec, = (site / "spec").glob("nts-1.0-rc*.html")
    normative = spec.read_text(encoding="utf-8")
    ids = {rule for rules in RULES.values() for rule in rules}
    # Only list items starting with a rule definition qualify. Mentions in examples,
    # tables or introductory text (including the bold FRM-4 example) are not anchors.
    def anchor(match):
        return re.sub(r"<strong>\[([A-Z]+-\d+)\]</strong>",
                      lambda m: f'<strong id="{m[1]}">[{m[1]}]</strong>' if m[1] in ids else m[0], match[0])

    normative = re.sub(r"<li><strong>\[[A-Z]+-\d+\]</strong>(?:(?!</li>).)*</li>", anchor, normative, flags=re.S)
    for rule in ids:
        if normative.count(f'id="{rule}"') != 1:
            raise ValueError(f"expected one definition of {rule} in {spec.name}")
    pages = {}
    found = set()
    for short in MODULES:
        module = importlib.import_module("fidetype." + short)
        if not Path(module.__file__).resolve().is_relative_to(ROOT / "src/fidetype"):
            raise RuntimeError("build the reference with the SDK from this checkout")
        contents = " · ".join(f'<a href="#{name}">{name}</a>' for name in sorted(module.__all__))
        parts = [docstring(module), f'<nav aria-label="Public symbols">{contents}</nav>']
        for name, obj in symbols(module):
            public = f"{short}.{name}"
            heading = "h3" if "." in name else "h2"
            parts.append(f'<{heading} id="{name}"><a href="#{name}">{name}</a></{heading}>')
            if isinstance(obj, property):
                parts.append(docstring(obj))
            elif isinstance(obj, Enum):
                parts.append(f'<code>{escape(repr(obj.value))}</code>')
            elif inspect.isclass(obj) and issubclass(obj, Enum):
                parts.append(docstring(obj))
            elif callable(obj):
                overloads = typing.get_overloads(obj) if inspect.isfunction(obj) else []
                for variant in overloads or [obj]:
                    parts.append(f'<pre><code>{escape(name + signature(variant))}</code></pre>')
                parts.append(docstring(obj))
            else:
                parts.append("<p>Module constant.</p>")
            if public in RULES:
                found.add(public)
                links = [f'<a href="../../../spec/{spec.name}#{rule}">{rule}</a>' for rule in RULES[public]]
                parts.append("<p>Implements rule: " + ", ".join(links) + "</p>")
        pages[short + ".html"] = page(module.__name__, "\n".join(parts))
    if found != RULES.keys():
        raise ValueError(f"rule mapping names missing SDK symbols: {RULES.keys() - found}")
    links = "".join(f'<li><a href="{name}.html">fidetype.{name}</a></li>' for name in MODULES)
    pages["index.html"] = page("Python API reference", f"<ul>{links}</ul>")
    guide = site / "docs/sdks.html"
    html = guide.read_text(encoding="utf-8")
    heading = html.index("</h2>", html.index('id="python-sdk-guide"')) + len("</h2>")
    out = site / "sdk/python/api"
    out.mkdir(parents=True)
    for filename, body in pages.items():
        (out / filename).write_text(body, encoding="utf-8")
    spec.write_text(normative, encoding="utf-8")
    guide.write_text(html[:heading] + '<p><a href="../sdk/python/api/index.html">Python API reference</a></p>'
                     + html[heading:], encoding="utf-8")
