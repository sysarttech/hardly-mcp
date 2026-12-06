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
