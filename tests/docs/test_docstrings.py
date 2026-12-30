"""Every public name has a complete docstring, because Python API is built from them."""

import ast
import importlib
import re

from docs_helpers import REPO

SOURCE = REPO / "src" / "ag_ui_kit"
PACKAGES = ["ag_ui_kit", "ag_ui_kit.client", "ag_ui_kit.client.items"]
PACKAGES += ["ag_ui_kit.channels", "ag_ui_kit.web", "ag_ui_kit.terminal"]


def _gaps(node, prefix, path, found):
    for child in ast.iter_child_nodes(node):
        if not isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            continue
        if child.name.startswith("_"):
            continue
        # The signatures of an overloaded function share the docstring of the last one
        if any(ast.unparse(d) == "overload" for d in child.decorator_list):
            continue
        # A property has the docstring of its getter
        if any(ast.unparse(d).endswith(".setter") for d in child.decorator_list):
            continue
        name = f"{prefix}{child.name}"
        where = f"{path.relative_to(SOURCE)}:{child.lineno} {name}"
        doc = ast.get_docstring(child)
        if not doc:
            found.append(f"{where}: no docstring")
        elif not isinstance(child, ast.ClassDef):
            every = child.args
            arguments = [*every.posonlyargs, *every.args, *every.kwonlyargs]
            arguments += [a for a in (every.vararg, every.kwarg) if a is not None]
            named = [a.arg for a in arguments if a.arg not in ("self", "cls")]
            decorators = {ast.unparse(d) for d in child.decorator_list}
            if named and "property" not in decorators and "Args:" not in doc:
                found.append(f"{where}: no Args section")
        if isinstance(child, ast.ClassDef):
            _gaps(child, f"{name}.", path, found)


def test_every_public_definition_has_a_docstring_with_its_args():
    found = []
    for path in sorted(SOURCE.rglob("*.py")):
        if path.name.startswith("_") and path.name != "__init__.py":
            continue
        # A command's docstring is its help, which lists the options itself
        if "cli" in path.parts:
            continue
        _gaps(ast.parse(path.read_text()), "", path, found)
    assert not found, "\n".join(found)


def api_entries() -> list[str]:
    """Each entry of the pages of Python API."""
    folder = REPO / "docs" / "reference" / "api"
    text = "\n".join(p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.md")))
    return re.findall(r"^::: (\S+)$", text, re.MULTILINE)


def test_each_name_has_one_entry_and_a_line_in_the_overview():
    entries = api_entries()
    assert len(entries) == len(set(entries))
    folder = REPO / "docs" / "reference" / "api"
    overview = (folder / "index.md").read_text(encoding="utf-8")
    table = overview.partition("\n## All Names\n")[2]
    row = re.compile(r"^\| \[`[\w.]+`\]\((\w+)\.md#([\w.]+)\) \| ", re.MULTILINE)
    lines = {name: page for page, name in row.findall(table)}
    assert set(lines) == set(entries)
    for name, page in lines.items():
        text = (folder / f"{page}.md").read_text(encoding="utf-8")
        assert f"\n::: {name}\n" in text, name


def test_every_exported_name_is_on_the_api_page():
    entries = set(api_entries())
    shown = {
        getattr(importlib.import_module(p), n, None)
        for p, _, n in (entry.rpartition(".") for entry in entries)
    }
    missing = [
        f"{package}.{name}"
        for package in PACKAGES
        for name in importlib.import_module(package).__all__
        if not isinstance(
            value := getattr(importlib.import_module(package), name), type(re)
        )
        and callable(value)
        and value not in shown
    ]
    assert missing == []
