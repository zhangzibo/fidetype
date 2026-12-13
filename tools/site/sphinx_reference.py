"""Build optional Sphinx API pages from an isolated copy of the public SDK."""
from enum import Enum
from importlib.util import find_spec
import importlib
import inspect
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def generate(site):
    """Add the Python reference to a fresh private site preview."""
    sphinx = find_spec("sphinx")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        for path in (ROOT / "src/fidetype").rglob("*.py"):
            dest = work / path.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
        scripts = work / "tools/site"
        scripts.mkdir(parents=True)
        for name in ("sphinx_reference.py", "python_reference.py"):
            shutil.copyfile(HERE / name, scripts / name)
        deps = str(Path(sphinx.origin).resolve().parents[1]) if sphinx and sphinx.origin else ""
        command = ("import runpy, sys; "
                   "runpy.run_path(sys.argv[1])['build_snapshot'](sys.argv[2], sys.argv[3])")
        subprocess.check_call([sys.executable, "-I", "-B", "-c", command,
                               scripts / "sphinx_reference.py", site.resolve(), deps], cwd=work)


def directive(name, obj):
    if inspect.isclass(obj):
        return "autoclass"
    if "." in name:
        if isinstance(obj, (property, Enum)):
            return "autoattribute"
        return "automethod"
    return "autofunction" if inspect.isroutine(obj) else "autodata"


def render(site, reference):
    from sphinx.application import Sphinx

    src = ROOT / "rst"
    src.mkdir()
    (src / "conf.py").write_text(
        "project = 'Fidetype'\nextensions = ['sphinx.ext.autodoc', 'sphinx.ext.napoleon']\n"
        "html_theme = 'basic'\ntemplates_path = ['templates']\nhtml_permalinks = False\n"
        "autodoc_inherit_docstrings = False\n"
        "autodoc_typehints = 'signature'\n", encoding="utf-8")
    modules = reference["MODULES"]
    (src / "index.rst").write_text("Python SDK\n==========\n\n.. toctree::\n\n" +
                                   "".join(f"   {short}\n" for short in modules), encoding="utf-8")
    spec, = (site / "spec").glob("nts-1.0-rc*.html")
    expected = {}
    for short in modules:
        mod = importlib.import_module(f"fidetype.{short}")
        # Raw named anchors preserve the inspect renderer's public fragments.
        lines = [f".. automodule:: {mod.__name__}", ""]
        expected[short] = []
        for name, obj in reference["symbols"](mod):
            expected[short].append(name)
            lines.extend([".. raw:: html", "", f'   <h2 id="{name}">{name}</h2>', "",
                          f".. {directive(name, obj)}:: {mod.__name__}.{name}", ""])
            for rule in reference["RULES"].get(f"{short}.{name}", ()):
                lines.extend([f"Implements rule: `{rule} <../../../spec/{spec.name}#{rule}>`__.", ""])
        (src / f"{short}.rst").write_text("\n".join(lines), encoding="utf-8")

    # Keep native HTML page URLs for cross-references and use the site's navigation.
    templates = src / "templates"
    templates.mkdir()
    (templates / "layout.html").write_text("{{ body }}", encoding="utf-8")
    out = ROOT / "rendered"
    app = Sphinx(src, src, out, ROOT / "doctrees", "html", status=None, warningiserror=True)

    def clean_doc(app, what, name, obj, options, lines):
        if what == "data" and not inspect.isroutine(obj):
            # Builtin container docstrings describe their type rather than this constant.
            if inspect.getdoc(obj) == inspect.getdoc(type(obj)):
                lines[:] = ["Module constant."]
        for i, line in enumerate(lines):
            lines[i] = re.sub(r"\(?\b[PM]\d+-\d+[a-z]?\b\)?", "", line)
        if not any(line.strip() for line in lines):
            lines.append("No source docstring available.")
    app.connect("autodoc-process-docstring", clean_doc)
    app.build()
    if app.statuscode:
        raise ValueError("Sphinx reported documentation errors")
    for short in modules:
        body = (out / f"{short}.html").read_text(encoding="utf-8")
        for name in expected[short]:
            if f'id="fidetype.{short}.{name}"' not in body:
                raise ValueError(f"Sphinx omitted fidetype.{short}.{name}")
        (site / f"sdk/python/api/{short}.html").write_text(
            reference["page"](f"fidetype.{short}", body), encoding="utf-8")


def build_snapshot(site, deps):
    """Run inside the fresh interpreter with only the copied SDK on the import path."""
    site = Path(site)
    if deps:
        sys.path.insert(0, deps)
    sys.path.insert(0, str(ROOT / "src"))
    reference = runpy.run_path(str(HERE / "python_reference.py"))
    # Both renderers use the same verified definition anchors, guide link and index.
    reference["generate"](site)
    if deps:
        render(site, reference)
    else:
        print("Sphinx unavailable; generated Python API with inspect.", file=sys.stderr)
