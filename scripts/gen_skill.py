"""Generate the ag-ui-kit skill and the plugin that installs it, for AI coding assistants.

The skill follows the Agent Skills specification (https://agentskills.io/specification): a
folder with a `SKILL.md` and files it links to. The instructions are written by hand in
`scripts/skill/`. The code in them is copied from the examples by this script, and the
references on widgets, commands and the Python API come from the code, so the skill and the
documentation cannot disagree.

Run it after a change to the instructions, the examples, the widgets, the commands or the
docstrings of the public names:

    uv run --all-extras python scripts/gen_skill.py

The skill is written to two folders with the same files: `skills/ag-ui-kit/`, where a copy by
hand takes it from, and `plugin/skills/ag-ui-kit/`, inside the plugin folder that Claude Code,
Codex and Antigravity copy on install. The script also writes the plugin's manifests, its
marketplace files and its MCP entry (`plugin_files`).

`tests/docs/test_skill.py` and `tests/docs/test_plugin.py` fail when a committed file differs
from this output. The skill and every manifest carry the version from `pyproject.toml` and no
date, so a release changes only the lines that hold the version.
"""

import importlib
import importlib.util
import inspect
import json
import re
import tomllib
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
NAME = "ag-ui-kit"
SKILL = ROOT / "skills" / NAME
# Each tool copies only the plugin folder on install, and Antigravity refuses a symlink that
# points outside it, so the plugin holds its own copy of the skill
PLUGIN = ROOT / "plugin"
SKILL_FOLDERS = (SKILL, PLUGIN / "skills" / NAME)
SOURCE = ROOT / "scripts" / "skill"
# scripts/skill/evals/ is the skill's evaluation, which the skill does not ship
WRITTEN = ("references/pydantic-ai.md", "references/testing.md")

_CODE = re.compile(r"<!-- code: ([^:\s]+)(?::(\S+))? -->")


def _load(name: str) -> ModuleType:
    """Import another script of this folder."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gen_pages = _load("gen_pages")
public_api = _load("public_api")


def version() -> str:
    """Read the version in `pyproject.toml`.

    Returns:
        str: The version, such as `0.1.0`.
    """
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    return str(tomllib.loads(text)["project"]["version"])


def code(path: str, section: str | None) -> str:
    """Copy a Python file, or the part between its marks for the docs, as a code block.

    Args:
        path (str): The file, from the root of the repository.
        section (str | None): The name of the part, or None for the whole file.

    Returns:
        str: The Markdown block, with the file named in its first line.

    Raises:
        ValueError: The file has no such part.
    """
    lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
    if section is not None:
        start, end = f"--8<-- [start:{section}]", f"--8<-- [end:{section}]"
        marks = [n for n, line in enumerate(lines) if start in line or end in line]
        if len(marks) != 2:
            raise ValueError(f"{path} has no section {section}")
        lines = lines[marks[0] + 1 : marks[1]]
    body = "\n".join(line for line in lines if "--8<-- [" not in line).strip("\n")
    return f"```python\n# {path}\n{body}\n```"


def written(name: str) -> str:
    """Read a page written by hand, and fill in the version, the links and the code.

    Links to a file of the skill are written `](skill:references/...)` in the template. Each
    becomes a path from `${CLAUDE_SKILL_DIR}`, which Claude Code replaces with the skill's
    folder, because an agent reads a relative path from its own working folder.

    Args:
        name (str): The file, from `scripts/skill/`.

    Returns:
        str: The page.
    """
    text = (SOURCE / name).read_text(encoding="utf-8")
    text = text.replace("{{version}}", version())
    text = text.replace("](skill:", "](${CLAUDE_SKILL_DIR}/")
    return _CODE.sub(lambda match: code(match[1], match[2]), text)


def api() -> str:
    """Write `references/api.md` from the signatures and docstrings of the public names.

    Returns:
        str: The Markdown of the page.
    """
    lines = [
        "# Python API",
        "",
        (
            "Every public name with its signature and its docstring, grouped by the "
            "module to import it from. The widgets are in [widgets.md](widgets.md)."
        ),
    ]
    signatures = {}
    for line in public_api.snapshot().splitlines():
        found = re.match(r"[\w.]+", line)
        if found:
            signatures[found[0]] = line
    widgets = {widget.__name__ for widget in _widgets()}
    for package in public_api.PACKAGES:
        module = importlib.import_module(package)
        names = [
            name
            for name in sorted(module.__all__)
            if name not in widgets
            and " = ag_ui_kit" not in signatures[f"{package}.{name}"]
        ]
        if names:
            lines += ["", f"## {package}"]
        for name in names:
            lines += ["", f"### {name}", "", "```text"]
            lines += _described(getattr(module, name), f"{package}.{name}", signatures)
            lines += ["```"]
    return "\n".join(lines) + "\n"


def _widgets() -> tuple[type, ...]:
    """Return the widget classes, which have a page of their own."""
    from ag_ui_kit.models import WIDGETS

    return tuple(WIDGETS)


def _described(value: object, path: str, signatures: dict[str, str]) -> list[str]:
    """Write the signature and the docstring of a name, and one line for each member."""
    parts = [signatures[path].removeprefix(f"{path.rsplit('.', 1)[0]}.")]
    parts.append(inspect.getdoc(value) or "")
    if inspect.isclass(value):
        # The first line of an __init__ only says that the object is made
        own = inspect.getdoc(vars(value).get("__init__")) or ""
        parts.append(own.partition("\n\n")[2])
        members = [
            f"    {line.removeprefix(f'{path}.')}{_about(value, name.rpartition('.')[2])}"
            for name, line in signatures.items()
            if name.startswith(f"{path}.")
        ]
        parts.append("\n".join(["Members:", *members]) if members else "")
    return "\n\n".join(part.strip("\n") for part in parts if part).splitlines()


def _about(owner: type, name: str) -> str:
    """Return what a member is for: the description of a field, or a docstring's start."""
    field = getattr(owner, "model_fields", {}).get(name)
    text = field.description if field else inspect.getdoc(getattr(owner, name))
    return f": {text.splitlines()[0]}" if text else ""


def files() -> dict[str, str]:
    """Write every file of the skill.

    Returns:
        dict[str, str]: Each file by its path inside the skill's folder.
    """
    return {
        "SKILL.md": written("SKILL.template.md"),
        **{name: written(name) for name in WRITTEN},
        "references/widgets.md": gen_pages.widgets_reference(),
        "references/cli.md": gen_pages.cli_reference(),
        "references/api.md": api(),
    }


REPOSITORY = "https://github.com/jaehyeon-kim/ag-ui-kit"
AUTHOR = "Jaehyeon Kim"
DESCRIPTION = (
    "Adds the ag-ui-kit agent skill and an MCP server with tools that only read. Both need "
    "ag-ui-kit installed: uv tool install 'ag-ui-kit[mcp]>={version}'."
)
# The logo's path from the plugin folder. Antigravity leaves out a path with a part that
# starts with a dot; Claude Code's docs and Codex give the `./` in front
LOGO = "./assets/logo.png"
# The one MCP server entry. It has no --allow-changes, so no tool reaches a live agent. Claude
# Code and Codex read it inline from their plugin.json, and Antigravity from mcp_config.json
# at the plugin root. A root .mcp.json would also be the repository's own project MCP file.
MCP = {"mcpServers": {NAME: {"command": "ag-ui-kit", "args": ["mcp"]}}}


def plugin_files(release: str = "") -> dict[str, str]:
    """Write the manifests, marketplace files and MCP entry of the plugin.

    The manifests and the MCP entry sit in `plugin/`, the folder each tool copies on install.
    The marketplace files sit at the repository root, where `marketplace add` reads them, and
    point at `plugin/`.

    Args:
        release (str): The version to write. Without it, the one in `pyproject.toml`.

    Returns:
        dict[str, str]: Each file's path from the repository root and its content.
    """
    release = release or version()
    described = DESCRIPTION.format(version=release)
    base: dict[str, object] = {
        "name": NAME,
        "version": release,
        "description": described,
        "author": {"name": AUTHOR},
        "homepage": REPOSITORY,
        "repository": REPOSITORY,
        "license": "MIT",
        "keywords": ["ag-ui", "agents", "chat", "generative-ui", "mcp", "skill"],
    }
    # A marketplace entry with its own version would differ from the manifest's, which Claude
    # Code's validate reports as a mismatch
    entry = {"name": NAME, "source": "./plugin"}
    documents: dict[str, object] = {
        "plugin/.claude-plugin/plugin.json": {**base, "icon": LOGO, **MCP},
        "plugin/.codex-plugin/plugin.json": {
            **base,
            **MCP,
            "interface": {
                "displayName": NAME,
                "shortDescription": "Put an AG-UI agent on the web and in the terminal",
                "category": "Coding",
                "logo": LOGO,
            },
        },
        "plugin/.antigravity-plugin/plugin.json": {
            "name": NAME,
            "version": release,
            "description": described,
            "logo": LOGO.removeprefix("./"),
        },
        "plugin/mcp_config.json": MCP,
        ".claude-plugin/marketplace.json": {
            "name": NAME,
            "description": described,
            "owner": {"name": AUTHOR},
            "plugins": [{**entry, "description": described}],
        },
        ".agents/plugins/marketplace.json": {"name": NAME, "plugins": [entry]},
    }
    return {
        path: json.dumps(document, indent=2) + "\n"
        for path, document in documents.items()
    }


def main() -> None:
    """Write the skill to both folders, removing files it no longer has, and the plugin."""
    wanted = files()
    for folder in SKILL_FOLDERS:
        for path in sorted(folder.rglob("*")) if folder.exists() else []:
            if path.is_file() and path.relative_to(folder).as_posix() not in wanted:
                path.unlink()
        _write(folder, wanted)
        print(f"Wrote {len(wanted)} files to {folder.relative_to(ROOT)}")
    plugin = plugin_files()
    _write(ROOT, plugin)
    print(f"Wrote {len(plugin)} plugin files")


def _write(folder: Path, texts: dict[str, str]) -> None:
    """Write files into a folder."""
    for name, text in texts.items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
