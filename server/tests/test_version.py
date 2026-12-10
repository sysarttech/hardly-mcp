"""One version for the server, the skill and the plugin."""
import json
import re
from pathlib import Path

import pytest

from hardly_mcp import __version__

ROOT = Path(__file__).resolve().parents[2]


def test_the_version_is_semantic():
    assert re.fullmatch(r"\d+\.\d+\.\d+", __version__)


def test_plugin_skill_and_changelog_carry_the_same_version():
    manifest = ROOT / ".claude-plugin" / "plugin.json"
    if not manifest.exists():
        pytest.skip("only the server directory is here (the Docker image)")
    assert json.loads(manifest.read_text())["version"] == __version__
    assert f"version: {__version__}" in (ROOT / "skills" / "hardly" / "SKILL.md").read_text()
    assert f"## {__version__} " in (ROOT / "CHANGELOG.md").read_text()


def test_the_registry_entry_carries_the_same_version_and_fits_the_registry():
    """`server.json` is what the official MCP Registry lists (published with `mcp-publisher`). A published version
    cannot be changed, so the file must say the version being released; the description is capped at 100 characters."""
    entry = ROOT / "server.json"
    if not entry.exists():
        pytest.skip("only the server directory is here (the Docker image)")
    data = json.loads(entry.read_text())
    assert data["version"] == __version__
    assert data["name"] == "fit.hardly/hardly" and len(data["description"]) <= 100
    assert data["remotes"] == [{"type": "streamable-http", "url": "https://mcp.hardly.fit/mcp"}] and "packages" not in data


def test_the_skill_can_be_uploaded_to_claude_ai():
    """claude.ai takes a skill as a ZIP of its folder; its help article caps `name` at 64 and `description` at 200
    characters and refuses frontmatter fields it does not know (checked 2026-12-06)."""
    skill = ROOT / "skills" / "hardly" / "SKILL.md"
    if not skill.exists():
        pytest.skip("only the server directory is here (the Docker image)")
    text = skill.read_text()
    assert text.startswith("---\n")
    front = dict(line.split(": ", 1) for line in text.split("---\n")[1].strip().splitlines())
    assert set(front) <= {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
    assert front["name"] == "hardly" == skill.parent.name and len(front["name"]) <= 64
    assert 40 <= len(front["description"]) <= 200, len(front["description"])
