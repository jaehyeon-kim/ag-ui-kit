"""Every set of tabs has the names and the order that the other pages use.

`content.tabs.link` changes every set of the site when a reader picks a tab, so a set with
another name or order would not follow the choice.
"""

import re

from docs_helpers import REPO, pages

# A choice that a reader makes once, for the whole site
SETS = [["uv", "pip"], ["Web", "Terminal"]]
# A choice of one page only
OTHERS = {
    "ai/agent-skill.md": [["Claude Code", "Antigravity"]],
    "guides/agents/connect-an-agent.md": [
        ["LangGraph", "CrewAI", "Google ADK", "Strands", "OpenAI Agents SDK"]
    ],
}


def tab_sets(text: str) -> list[list[str]]:
    """The titles of each set of tabs. A set inside a tab is a set of its own."""
    sets: list[list[str]] = []
    still_open: dict[int, list[str]] = {}
    for line in text.splitlines():
        indent = len(line) - len(line.lstrip(" "))
        tab = re.match(r'^ *=== "([^"]+)"', line)
        if tab:
            for deeper in [i for i in still_open if i > indent]:
                sets.append(still_open.pop(deeper))
            still_open.setdefault(indent, []).append(tab[1])
        elif line.strip():
            for ended in [i for i in still_open if indent <= i]:
                sets.append(still_open.pop(ended))
    return [*sets, *still_open.values()]


def test_the_sets_of_a_page_are_read():
    text = '=== "A"\n\n    === "uv"\n\n        x\n\n    === "pip"\n\n        y\n\n=== "B"\n\nEnd\n'
    assert tab_sets(text) == [["uv", "pip"], ["A", "B"]]


def test_each_set_of_tabs_is_known_and_in_order():
    wrong = []
    for page in [*pages(), REPO / "README.md"]:
        name = page.relative_to(
            page.parents[0] if page.name == "README.md" else REPO / "docs"
        )
        known = [*SETS, *OTHERS.get(name.as_posix(), [])]
        found = tab_sets(page.read_text(encoding="utf-8"))
        wrong += [f"{name.as_posix()}: {one}" for one in found if one not in known]
    assert wrong == []


def test_a_command_for_pip_has_one_for_uv():
    """uv comes first, also where the commands stand below each other."""
    for page in [*pages(), REPO / "README.md"]:
        text = page.read_text(encoding="utf-8")
        for command in re.finditer(
            r"^( *)(?:\S*python3? -m )?pip install ", text, re.MULTILINE
        ):
            before = text[: command.start()]
            assert re.search(
                r"\buv (?:add|pip install|run|tool|sync|venv)\b", before
            ), page


def test_a_choice_changes_every_set():
    assert "    - content.tabs.link\n" in (REPO / "mkdocs.yml").read_text(
        encoding="utf-8"
    )
