"""Every feature has an example a reader can copy, a reference entry and a place in the
skill, so a new command, option, widget, extra or public name cannot ship without them."""

import importlib
import inspect
import re
import tomllib

import pytest
from docs_helpers import FENCE, REPO, load, pages
from typer.main import get_command

from ag_ui_kit.cli import app
from ag_ui_kit.models import WIDGETS

SKILL = REPO / "skills" / "ag-ui-kit"
# Shown by the help and the completion of every Typer command
_COMMON = {"--help", "--install-completion", "--show-completion"}
CHAT_OPTIONS = ["title", "cards", "components", "tools", "suggestions", "context"]
CHAT_OPTIONS += ["actions", "state", "headers"]


@pytest.fixture(scope="module")
def site():
    """The text of the written pages."""
    return "\n".join(page.read_text() for page in pages())


@pytest.fixture(scope="module")
def examples(site):
    """The code blocks of the pages, and the files that they come from."""
    folders = [REPO / "docs" / "snippets", REPO / "examples"]
    files = [p.read_text() for f in folders for p in f.rglob("*.py")]
    return "\n".join([body for _, _, body in FENCE.findall(site)] + files)


@pytest.fixture(scope="module")
def skill():
    """The text of the skill and its references."""
    return "\n".join(path.read_text() for path in sorted(SKILL.rglob("*.md")))


@pytest.fixture(scope="module")
def commands():
    """The options of each visible command."""
    found = {}
    listed = dict(get_command(app).commands)
    for group in ("examples", "apps"):
        for part, command in listed[group].commands.items():
            listed[f"{group} {part}"] = command
    for name, command in listed.items():
        if not command.hidden:
            options = {o for p in command.params for o in p.opts if o.startswith("--")}
            found[name] = options - _COMMON
    return found


def _missing(names, text):
    return [
        n for n in names if not re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", text)
    ]


def test_commands(commands, examples, site, skill):
    names = [f"ag-ui-kit {name}" for name in commands]
    assert _missing(names, examples + site) == []
    assert _missing(names, skill) == []


def test_command_options(commands, skill):
    reference = load("gen_pages", REPO / "scripts" / "gen_pages.py").cli_reference()
    options = sorted(set().union(*commands.values()))
    assert _missing(options, reference) == []
    assert _missing(options, skill) == []


def test_widgets(examples, skill):
    names = [widget.__name__ for widget in WIDGETS]
    assert _missing(names, skill) == []
    # Widgets holds a tested example of each, and the guides use the common ones
    assert _missing(["Table", "Header", "Fields", "Button", "Input"], examples) == []


def test_extras(site, skill):
    project = tomllib.loads((REPO / "pyproject.toml").read_text())["project"]
    names = [f"ag-ui-kit[{extra}]" for extra in project["optional-dependencies"]]
    assert [name for name in names if name not in site] == []
    assert [name for name in names if name not in skill] == []


@pytest.mark.parametrize("package", ["ag_ui_kit.web", "ag_ui_kit.terminal"])
def test_chat_options(package, examples, skill):
    parameters = inspect.signature(importlib.import_module(package).run).parameters
    assert [name for name in CHAT_OPTIONS if name not in parameters] == []
    used = [n for n in CHAT_OPTIONS if not re.search(rf"\b{n}=|\"{n}\":", examples)]
    assert used == []
    assert _missing(CHAT_OPTIONS, skill) == []


def test_web_options(site):
    from ag_ui_kit import web

    parameters = inspect.signature(web.run).parameters
    own = [name for name in parameters if name not in [*CHAT_OPTIONS, "agent"]]
    for name in own:
        default = parameters[name].default
        shown = f'"{default}"' if isinstance(default, str) else str(default)
        assert f"| `{name}` | `{shown}` |" in site, name


def test_steps_of_a_scripted_agent(skill):
    scripted = importlib.import_module("ag_ui_kit.client.scripted")
    steps = [
        name
        for name, value in vars(scripted).items()
        if inspect.isfunction(value)
        and value.__module__ == scripted.__name__
        and not name.startswith("_")
    ]
    api = (REPO / "docs/reference/api/scripted.md").read_text(encoding="utf-8")
    assert [s for s in steps if f"::: ag_ui_kit.client.scripted.{s}\n" not in api] == []
    assert _missing(steps, skill) == []


def test_tools_of_the_mcp_server():
    from ag_ui_kit import mcp_server

    page = (REPO / "docs" / "ai" / "mcp-server.md").read_text()
    source = inspect.getsource(mcp_server)
    tools = ["list_widgets", "show_example", "validate_card", "check_stream"]
    assert _missing(tools, source) == []
    assert _missing(tools, page) == []
