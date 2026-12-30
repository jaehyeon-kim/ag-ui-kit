"""Every widget, every setting that changes its look and every part of the chat has pictures
and code. The settings are read from the models, so a new one cannot be left out."""

import inspect
import json
import re
from collections import defaultdict
from functools import cache
from types import UnionType
from typing import Any, Literal, Union, get_args, get_origin

import pytest
import yaml
from docs_helpers import FENCE, REPO, guide, load, section
from pydantic import BaseModel
from snippet_runs import SNIPPETS, press, run_file
from textual.widgets import Input

from ag_ui_kit import terminal, web
from ag_ui_kit.client import items
from ag_ui_kit.models import WIDGETS, CustomWidget
from ag_ui_kit.models.card import UnknownWidget
from ag_ui_kit.terminal import ChatApp
from ag_ui_kit.web.app import Layout

DOCS = REPO / "docs"
widget_pages = load("widget_pages", REPO / "scripts" / "widget_pages.py")
FILES = {file.stem: file for file in widget_pages.example_files()}
STEMS = {widget: widget.model_fields["type"].default for widget in WIDGETS}
NOTES = json.loads((REPO / "tests" / "docs" / "pictures.json").read_text())
MODES = ("light", "dark", "terminal")
CHAT_PAGE = (DOCS / "components" / "chat.md").read_text(encoding="utf-8")

# Where the page Chat shows an option of `web.chat`, as `<file>:<heading>`
CHAT_PARTS = {
    "agent": ("agents", "Agent Chooser"),
    "layout": ("panel", "Side Panel and Pop-Up Button"),
    "is_open": ("panel", "Side Panel and Pop-Up Button"),
    "conversations": ("conversations", "Conversation List"),
    "inspector": ("inspector", "Inspector"),
    "labels": ("welcome", "Welcome Screen and Suggestions"),
    "suggestions": ("welcome", "Welcome Screen and Suggestions"),
    "attachments": ("attachments", "Attachments"),
    "commands": ("commands", "Command Menu"),
    "voice": ("voice", "Voice"),
    "cards": ("tool_calls", "Tool Calls"),
    "title": ("page", "Page"),
}
# An option that adds no part of its own, or whose look the application makes, with the guide
# or the page that shows it
CHAT_GUIDES = {
    "theme": "configuration/theme-and-icons.md",
    "brand": "configuration/theme-and-icons.md",
    "parts": "configuration/theme-and-icons.md",
    "times": "configuration/options.md",
    "components": "web-channel",
    "tools": "front-end-tools",
    "context": "connect-an-agent",
    "actions": "cards-and-widgets",
    "state": "shared-state",
    "headers": "connect-an-agent",
    "message_actions": "web-channel",
    "on_rating": "web-channel",
    "on_error": "web-channel",
    "user": "conversations",
    "keep_running": "conversations",
    "notices": "web-channel",
    "a2ui": "agent-interfaces",
    "apps": "agent-pages",
    "media": "configuration/options.md",
    "settings": "web-channel",
    "forwarded_props": "web-channel",
    "on_usage": "web-channel",
    "show_usage": "web-channel",
}
# What stands in a conversation, with the heading or the guide that shows it
ITEM_PARTS = {
    "message": "Page",
    "reasoning": "Reasoning",
    "tool": "Tool Calls",
    "approval": "Approval",
    "subagent": "several-agents",
    "state": "shared-state",
    "activity": "cards-and-widgets",
    # Says that a run failed or was stopped
    "notice": "web-channel",
}


def _choices(annotation: Any) -> set[Any]:
    """The values that a field can have, when its type names them."""
    if annotation is bool:
        return {True, False}
    if get_origin(annotation) is Literal:
        return set(get_args(annotation))
    if get_origin(annotation) in (Union, UnionType):
        kinds = [one for one in get_args(annotation) if one is not type(None)]
        # A value that may be a text, a number or a bool is no switch
        kinds = [one for one in kinds if one is not bool or len(kinds) == 1]
        return set().union(*(_choices(one) for one in kinds))
    return set()


def _parts(annotation: Any) -> list[type[BaseModel]]:
    """The models that a field holds, without the widgets, which have a page each."""
    if inspect.isclass(annotation) and issubclass(annotation, BaseModel):
        return (
            []
            if annotation in (*WIDGETS, CustomWidget, UnknownWidget)
            else [annotation]
        )
    return [part for one in get_args(annotation) for part in _parts(one)]


def _settings(model: type[BaseModel], holder: str = "") -> Any:
    """Each field of a widget and of its parts, with the field of the widget that holds it."""
    for name, field in model.model_fields.items():
        if name == "type":
            continue
        yield model, name, field, holder or name
        for part in _parts(field.annotation):
            if part is not model:
                yield from _settings(part, holder or name)


def _owner(model: type[BaseModel], name: str) -> str:
    """The class that brings a field, so that an example of one widget counts for all that
    share it."""
    classes = [one for one in model.__mro__ if name in getattr(one, "model_fields", {})]
    return classes[-1].__name__


@cache
def _used(stem: str) -> dict[tuple[str, str], set[Any]]:
    """The values that the examples of a file give to each field."""
    found: dict[tuple[str, str], set[Any]] = defaultdict(set)

    def read(value: Any) -> None:
        if isinstance(value, BaseModel):
            for owner in type(value).__mro__:
                for name in getattr(owner, "model_fields", {}):
                    one = getattr(value, name)
                    is_plain = isinstance(one, (str, int, bool, float))
                    if name in value.model_fields_set or is_plain:
                        found[owner.__name__, name].add(one if is_plain else "set")
            for name in type(value).model_fields:
                read(getattr(value, name))
        elif isinstance(value, dict):
            for one in value.values():
                read(one)
        elif isinstance(value, list):
            for one in value:
                read(one)

    for example in FILES[stem].examples:
        read(example.card)
    return found


@pytest.mark.parametrize("widget", WIDGETS, ids=lambda widget: widget.__name__)
def test_each_setting_of_a_widget_has_an_example(widget):
    """A setting with named values has a heading of its own, which shows every value."""
    group = widget_pages.group_of(widget)
    names = [STEMS[widget]]
    if group in widget_pages.SHARED:
        names.append(widget_pages.SHARED[group][1].stem)
    missing = []
    for model, name, field, holder in _settings(widget):
        if field.is_required() and not _choices(field.annotation):
            continue
        places = [
            stem
            for stem in names
            if {name, holder} & {example.name for example in FILES[stem].examples}
        ]
        shown = set().union(*(_used(stem)[_owner(model, name), name] for stem in names))
        # A ticked box is an answer, and no setting
        if name != "value" and (choices := _choices(field.annotation)):
            if not places:
                missing.append(f"{model.__name__}.{name} has no section")
            if left := choices - shown:
                missing.append(f"{model.__name__}.{name} is never {left}")
        elif not shown:
            missing.append(f"{model.__name__}.{name} is in no example")
    assert missing == []


@pytest.mark.parametrize("stem", FILES)
def test_each_example_has_its_pictures(stem):
    """Take them again with scripts/still_pictures.py after a change of an example."""
    still = load("still_pictures", REPO / "scripts" / "still_pictures.py")
    file = FILES[stem]
    for example in file.examples:
        name = f"{stem}-{example.name}"
        for mode in MODES:
            assert (DOCS / "assets" / "widgets" / f"{name}-{mode}.png").exists(), name
        assert NOTES.get(name) == still.digest(example.card), f"{name} has changed"


def test_no_picture_is_left_over():
    names = {
        f"{s}-{e.name}-{m}" for s, f in FILES.items() for e in f.examples for m in MODES
    }
    pictures = {path.stem for path in (DOCS / "assets" / "widgets").glob("*.png")}
    # The parcels stand in the examples of the images, and the clothes in the carousel
    parcels = {"parcel-front", "parcel-top", "parcel-label"}
    clothes = {"shirt", "jacket", "scarf", "bag"}
    assert pictures == names | parcels | clothes


def test_each_widget_has_a_page_with_all_its_parts():
    pages = widget_pages.pages()
    for widget in WIDGETS:
        file = FILES[STEMS[widget]]
        group = widget_pages.group_of(widget)
        name = widget.__name__
        page = pages[f"{widget_pages.SECTION}/{group}/{widget_pages.slug(name)}.md"]
        assert page.startswith(f"# {name}\n"), name
        assert file.keyboard, name
        assert file.terminal, name
        for heading in ("Fields", "Keyboard", "In the Terminal", "Runnable Example"):
            assert f"\n## {heading}\n" in page, f"{name}: {heading}"
        for example in file.examples:
            assert example.code in page, f"{name}: {example.name}"
            assert example.name == "example" or f"\n## {example.title}\n" in page
            for mode in MODES:
                assert f"{file.stem}-{example.name}-{mode}.png" in page
        for field in set(widget.model_fields) - {"type"}:
            assert f"| `{field}` |" in page, f"{name}.{field}"
        assert (
            f"{file.stem}-example-light.png"
            in pages[f"{widget_pages.SECTION}/{group}/index.md"]
        )


def test_an_old_address_opens_the_new_page():
    """`widgets/#barchart` was the heading of a widget before each had a page."""
    index = widget_pages.pages()[f"{widget_pages.SECTION}/index.md"]
    for widget in WIDGETS:
        name = widget.__name__
        page = f"{widget_pages.group_of(widget)}/{widget_pages.slug(name)}.md"
        assert f"[`{name}`]({page}){{ #{name.lower()} .moved }}" in index
    script = "javascripts/moved-headings.js"
    assert "a.moved" in (DOCS / script).read_text()
    assert script in (REPO / "mkdocs.yml").read_text()


def test_the_menu_lists_every_page():
    text = (REPO / "mkdocs.yml").read_text().replace("!!python/name:", "")
    menu = yaml.safe_load(text)["nav"]
    components = next(item["Components"] for item in menu if "Components" in item)
    nav = next(item for item in components if "Widgets" in item)

    def paths(entry):
        if isinstance(entry, str):
            return [entry]
        entries = entry.values() if isinstance(entry, dict) else entry
        return [path for one in entries for path in paths(one)]

    listed = paths(nav)
    assert len(listed) == len(set(listed))
    assert set(listed) == set(widget_pages.pages())


def test_the_pages_keep_within_the_heading_limits():
    for name, page in widget_pages.pages().items():
        headings = re.findall(r"^#{2,6} .+$", FENCE.sub("", page), re.MULTILINE)
        assert len([h for h in headings if h.startswith("## ")]) <= 10, name
        assert len(headings) <= 15, name
        assert not [h for h in headings if re.match(r"#+ +(\d|The\b)", h)], name


@pytest.mark.parametrize("channel", ["web", "terminal"])
@pytest.mark.parametrize("stem", FILES)
def test_the_examples_of_a_widget_open(stem, channel, monkeypatch):
    assert len(run_file(FILES[stem].path, channel, monkeypatch=monkeypatch)) == 1


async def test_the_examples_answer_with_what_a_button_sends(monkeypatch):
    monkeypatch.syspath_prepend(SNIPPETS / "widgets")
    show = load("widgets_show", SNIPPETS / "widgets" / "show.py")
    file = FILES["form_fields"]
    agent, options = show.chat_of(vars(file.module))
    chat = ChatApp(agent, **options)
    async with chat.run_test(size=(100, 120)) as pilot:
        await press(chat, show.QUESTION)
        await pilot.pause()
        assert len(chat.session.items) > len(file.examples)
        assert chat.query(Input)


# --------------------------------------------------------------------- Parts of the chat


def _part(heading: str) -> str:
    """The text below a heading of the page Chat."""
    _, found, rest = CHAT_PAGE.partition(f"\n### {heading}\n")
    assert found, f"Chat has no heading {heading}"
    return re.split(r"\n#{2,3} ", rest, maxsplit=1)[0]


def test_each_option_of_a_chat_is_shown():
    """A new option of the chat needs a part on the page, or a guide."""
    options = set(inspect.signature(web.chat).parameters)
    options |= set(inspect.signature(terminal.run).parameters)
    assert options - set(CHAT_PARTS) - set(CHAT_GUIDES) == set()
    assert set(CHAT_PARTS) & set(CHAT_GUIDES) == set()
    for option, (file, heading) in CHAT_PARTS.items():
        assert f"docs/snippets/chat-components/{file}.py:" in _part(heading), option
        code = (SNIPPETS / "chat-components" / f"{file}.py").read_text()
        assert re.search(rf"\b{option}\b", code), option
    for option, page in CHAT_GUIDES.items():
        path = page if "/" in page else guide(page)
        text = (DOCS / path).read_text(encoding="utf-8")
        assert re.search(rf"\b{option}\b", text), f"{page} does not show {option}"


def test_each_layout_is_shown():
    code = (SNIPPETS / "chat-components" / "panel.py").read_text()
    shown = set(re.findall(r'layout="(\w+)"', code))
    # The page itself is the first one
    assert set(get_args(Layout)) == shown | {"inline"}


def test_each_item_of_a_conversation_is_shown():
    kinds = {
        one.kind
        for _, one in inspect.getmembers(items, inspect.isclass)
        if issubclass(one, items.Item) and one is not items.Item
    }
    assert kinds == set(ITEM_PARTS)
    for kind, place in ITEM_PARTS.items():
        if place[0].isupper():
            assert "assets/chat/" in _part(place), kind
        else:
            assert guide(place), kind


def test_each_part_of_the_chat_has_its_pictures():
    """Each heading has code, a picture in light and dark, and one of the terminal."""
    chat = load("chat_pictures", REPO / "scripts" / "chat_pictures.py")
    names = set()
    for name, scene in chat.SCENES.items():
        modes = MODES if scene.terminal is not None else MODES[:2]
        names |= {f"{name}-{mode}" for mode in modes}
        assert NOTES.get(f"chat-{name}") == chat.digest(name), f"{name} has changed"
    assert {path.stem for path in (DOCS / "assets" / "chat").glob("*.png")} == names
    shown = re.findall(r"!\[([^\]]+)\]\(\.\./assets/chat/([\w-]+)\.png", CHAT_PAGE)
    assert {name for _, name in shown} == names
    for heading in re.findall(r"^### (.+)$", CHAT_PAGE, re.MULTILINE):
        part = _part(heading)
        assert "-light.png#only-light" in part, heading
        assert "-dark.png#only-dark" in part, heading
        assert "-terminal.png" in part or "terminal has no" in part, heading
        assert "docs/snippets/chat-components/" in part, heading


@pytest.mark.parametrize("channel", ["web", "terminal"])
@pytest.mark.parametrize(
    "file",
    sorted(
        path.stem
        for path in (SNIPPETS / "chat-components").glob("*.py")
        if path.stem != "open_chat"
    ),
)
def test_a_part_of_the_chat_opens(file, channel, monkeypatch, tmp_path):
    if channel == "terminal" and file in {"panel", "voice"}:
        pytest.skip("only the web has it")
    # One keeps a file in the current folder
    monkeypatch.chdir(tmp_path)
    path = SNIPPETS / "chat-components" / f"{file}.py"
    assert len(run_file(path, channel, monkeypatch=monkeypatch)) == 1


def test_the_sections_of_the_files_are_whole():
    """The page shows each part from its first import on, so a reader can copy it."""
    for path in (SNIPPETS / "chat-components").glob("*.py"):
        if "[start:example]" in path.read_text():
            assert section(path, "example").startswith("from ag_ui_kit import"), path
