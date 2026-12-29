"""A GitHub release's text is its version's section of the docs Changelog."""

import pytest
from docs_helpers import REPO, load

release_notes = load("release_notes", REPO / "scripts" / "release_notes.py")

CHANGELOG = """# Changelog

Intro.

## Version 0.2.0

See [Widgets](../widgets/data/table.md#fields), [home](../index.md), [AI](../ai/index.md "AI") and ![a](../assets/x.png).

### Upgrading

- One line.

## Version 0.1.0

The first one.
"""


def test_a_section_ends_at_the_next_version():
    """The heading of the version is left out, and its own headings stay."""
    body = release_notes.section("0.2.0", CHANGELOG)
    assert body.startswith("See [Widgets]")
    assert body.endswith("### Upgrading\n\n- One line.\n")
    assert release_notes.section("0.1.0", CHANGELOG) == "The first one.\n"


def test_relative_links_point_at_the_latest_docs():
    """GitHub shows the notes outside the docs site."""
    body = release_notes.section("0.2.0", CHANGELOG)
    url = "https://jaehyeon.me/ag-ui-kit/latest/"
    assert f"[Widgets]({url}widgets/data/table/#fields), [home]({url}), " in body
    assert f'[AI]({url}ai/ "AI") and ![a]({url}assets/x.png)' in body


def test_mistakes_are_errors():
    """A link out of the docs, and a version with no section."""
    with pytest.raises(ValueError, match=r"\.\./\.\./outside\.md"):
        release_notes.section("1.0.0", "## Version 1.0.0\n\n[a](../../outside.md)\n")
    with pytest.raises(ValueError, match="No '## Version 9.9.9' section"):
        release_notes.section("9.9.9", CHANGELOG)


def test_the_notes_end_with_a_comparison_with_the_release_before():
    """Versions compare as numbers, and the first release has none before it."""
    tags = ["v0.9.0", "v0.10.0", "v0.2.0", "v0.1.0", "other"]
    assert release_notes.previous_tag("0.10.0", tags) == "v0.9.0"
    assert release_notes.notes("0.2.0", CHANGELOG, tags).endswith(
        "\n**Full Changelog**: "
        "https://github.com/jaehyeon-kim/ag-ui-kit/compare/v0.1.0...v0.2.0\n"
    )
    assert release_notes.notes("0.1.0", CHANGELOG, tags) == "The first one.\n"


def test_the_changelog_has_the_current_version():
    """A release without notes stops here, before its tag."""
    skill = load("gen_skill", REPO / "scripts" / "gen_skill.py")
    assert release_notes.section(skill.version(), release_notes.CHANGELOG.read_text())
