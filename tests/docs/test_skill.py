"""The skill in `skills/ag-ui-kit/` follows the code and the Agent Skills specification
(https://agentskills.io/specification).

`scripts/gen_skill.py` writes the folder, and the same files to the plugin's copy.
"""

import re

import pytest
import yaml
from docs_helpers import FENCE, REPO, load, section

from ag_ui_kit.cli import app
from ag_ui_kit.client.check import check_stream
from ag_ui_kit.models import WIDGETS

gen_skill = load("gen_skill", REPO / "scripts" / "gen_skill.py")
SKILL = REPO / "skills" / "ag-ui-kit"
EVALS = REPO / "scripts" / "skill" / "evals"


@pytest.mark.parametrize("folder", gen_skill.SKILL_FOLDERS, ids=["skills", "plugin"])
def test_the_committed_skill_is_current(folder):
    """Both folders hold exactly what the generator writes."""
    wanted = gen_skill.files()
    for name, text in wanted.items():
        assert (folder / name).read_text(encoding="utf-8") == text, (
            f"{name} is out of date; run "
            "`uv run --all-extras python scripts/gen_skill.py`"
        )
    committed = {
        p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()
    }
    assert committed == set(wanted)


def test_every_widget_and_command_is_in_the_skill():
    """The instructions name each widget, and the references describe it."""
    instructions = (SKILL / "SKILL.md").read_text()
    widgets = (SKILL / "references" / "widgets.md").read_text()
    commands = (SKILL / "references" / "cli.md").read_text()
    for widget in WIDGETS:
        assert f"`{widget.__name__}`" in instructions
        assert f"\n## {widget.__name__}\n" in widgets
    names = [command.name for command in app.registered_commands]
    for name in [*names, "examples list", "examples get"]:
        assert f"\n## ag-ui-kit {name}\n" in commands


def test_the_frontmatter_follows_the_specification():
    """A tool reads the name and the description before it loads the skill."""
    text = (SKILL / "SKILL.md").read_text()
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    assert match
    meta = yaml.safe_load(match[1])
    assert meta["name"] == SKILL.name
    assert 1 <= len(meta["description"]) <= 1024
    assert 1 <= len(meta["compatibility"]) <= 500
    assert meta["metadata"] == {"ag-ui-kit-version": gen_skill.version()}
    # Antigravity loads only this much of what follows the frontmatter
    assert len(text[match.end() :].encode()) <= 24_000


def test_the_linked_files_exist():
    """`SKILL.md` links from the skill's folder, and a reference from its own."""
    for page in SKILL.rglob("*.md"):
        for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", page.read_text()):
            if "://" in target:
                continue
            if page.name == "SKILL.md":
                assert target.startswith("${CLAUDE_SKILL_DIR}/"), target
                target = target.removeprefix("${CLAUDE_SKILL_DIR}/")
            assert (page.parent / target).exists(), f"{page.name}: {target}"


def test_the_code_of_the_references_is_that_of_the_examples():
    """The first line of a block names its file, and the block is a copy of a part of it."""
    copied = 0
    for name in gen_skill.WRITTEN:
        for language, _, body in FENCE.findall((SKILL / name).read_text()):
            path, _, code = body.partition("\n")
            if language == "python" and path.startswith("# "):
                source = (REPO / path.removeprefix("# ")).read_text()
                lines = [x for x in source.splitlines() if "--8<-- [" not in x]
                assert code.strip("\n") in "\n".join(lines), path
                copied += 1
    assert copied == 12


def test_the_python_code_of_the_instructions_compiles():
    """An assistant copies it."""
    for page in [SKILL / "SKILL.md", *(SKILL / n for n in gen_skill.WRITTEN)]:
        for language, _, body in FENCE.findall(page.read_text()):
            if language == "python":
                compile(body, page.name, "exec")


async def test_the_request_of_the_testing_page_is_a_run():
    """An agent accepts the request that the page sends with curl."""
    import httpx

    from ag_ui_kit import ScriptedAgent
    from ag_ui_kit.client.scripted import say

    page = (SKILL / "references" / "testing.md").read_text()
    request = re.search(r"-d '(\{.*\})'", page)
    assert request
    transport = httpx.ASGITransport(app=ScriptedAgent([say("Two.")]).app)
    async with httpx.AsyncClient(transport=transport) as client:
        answer = await client.post("http://agent/", content=request[1])
    assert check_stream(answer.text).valid


def test_the_cases_of_the_evaluation_are_complete():
    """`claude plugin eval` fails to load a case with a missing part."""
    cases = [path for path in EVALS.iterdir() if path.is_dir()]
    assert len(cases) == 8
    for case in cases:
        settings = yaml.safe_load((case / "case.yaml").read_text())
        assert settings["name"] == case.name
        assert (case / settings["context"]["scaffold_script"]).exists()
        assert (case / "prompt.md").read_text().startswith("---\n")
        for grader in (case / "graders").iterdir():
            assert yaml.safe_load(grader.read_text().split("---\n")[1])["type"]


def test_a_missing_section_is_an_error():
    """A renamed part of an example cannot leave an empty block."""
    with pytest.raises(ValueError, match="has no section nothing"):
        gen_skill.code("docker/shop_agent.py", "nothing")
    path = REPO / "docker" / "shop_agent.py"
    assert section(path, "agent") in gen_skill.code(
        str(path.relative_to(REPO)), "agent"
    )
