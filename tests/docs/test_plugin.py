"""The plugin for Claude Code, Codex and Antigravity, which `scripts/gen_skill.py` writes.

Codex has no command that validates a plugin, so these tests are its check. The CI job
`plugin` validates the Claude Code and Antigravity files with each tool's own command.
"""

import json
import struct

import pytest
from docs_helpers import REPO, load

from ag_ui_kit.cli import app

gen_skill = load("gen_skill", REPO / "scripts" / "gen_skill.py")
PLUGIN = REPO / "plugin"
MANIFESTS = [
    "plugin/.claude-plugin/plugin.json",
    "plugin/.codex-plugin/plugin.json",
    "plugin/.antigravity-plugin/plugin.json",
]
MARKETPLACES = [".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json"]
# Claude Code and Codex read the MCP entry inline, Antigravity from a file of its own
MCP_ENTRIES = [*MANIFESTS[:2], "plugin/mcp_config.json"]


def _json(path):
    return json.loads((REPO / path).read_text(encoding="utf-8"))


def test_the_committed_files_are_generated():
    """No file is edited by hand, so each manifest has the version of pyproject.toml."""
    for path, content in gen_skill.plugin_files().items():
        assert (REPO / path).read_text(encoding="utf-8") == content, (
            f"{path} is out of date; run "
            "`uv run --all-extras python scripts/gen_skill.py`"
        )


def test_every_manifest_carries_the_version_it_is_given():
    """A marketplace entry has none, because it could differ from the manifest's."""
    files = gen_skill.plugin_files("9.8.7")
    for path in MANIFESTS:
        assert json.loads(files[path])["version"] == "9.8.7"
    for path in MARKETPLACES:
        assert all("version" not in e for e in json.loads(files[path])["plugins"])


def test_every_tool_starts_the_server_without_allow_changes():
    """The entry runs a registered command, and no tool reaches a live agent."""
    entry = {"ag-ui-kit": {"command": "ag-ui-kit", "args": ["mcp"]}}
    for path in MCP_ENTRIES:
        assert _json(path)["mcpServers"] == entry
    # It would be the project MCP file of every Claude Code session in this repository
    assert not (REPO / ".mcp.json").exists()
    assert "mcp" in [command.name for command in app.registered_commands]


def test_every_marketplace_names_the_plugin_folder():
    """Each tool copies only that folder on install."""
    for path in MANIFESTS + MARKETPLACES:
        assert _json(path)["name"] == "ag-ui-kit"
    for path in MARKETPLACES:
        plugins = [(p["name"], p["source"]) for p in _json(path)["plugins"]]
        assert plugins == [("ag-ui-kit", "./plugin")]


def test_the_folder_holds_only_the_plugin_and_no_symlink():
    """Antigravity fails on a symlink that points outside the folder."""
    assert {p.name for p in PLUGIN.iterdir() if p.name != ".DS_Store"} == {
        ".claude-plugin",
        ".codex-plugin",
        ".antigravity-plugin",
        "mcp_config.json",
        "assets",
        "skills",
    }
    assert not any(p.is_symlink() for p in PLUGIN.rglob("*"))


@pytest.mark.parametrize("manifest", MANIFESTS)
def test_the_logo_is_a_square_picture(manifest):
    """Claude Code's plugin directory asks for 512 to 2048 pixels."""
    data = _json(manifest)
    logo = data.get("icon") or data.get("logo") or data["interface"]["logo"]
    # Antigravity leaves out a path with a part that starts with a dot
    assert logo.startswith("./") == ("antigravity" not in manifest)
    header = (PLUGIN / logo).read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", header[16:24])
    assert width == height
    assert 512 <= width <= 2048
