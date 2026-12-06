"""What the server tells an assistant that has no skill (claude.ai, ChatGPT, a bare `claude mcp add`).
Limits checked 2026-12-06: Claude Code cuts server instructions and upfront tool descriptions at 4,096 characters
(2,048 before v2.1.296); ChatGPT's guidance is to keep what matters in the first 512; Anthropic's directory wants tool
descriptions that say what the tool does, not how the assistant should behave."""
import asyncio

from hardly_mcp import app


def test_instructions_fit_the_tightest_client_and_lead_with_what_matters():
    text = app.mcp.instructions
    assert len(text) <= 2000, len(text)
    head = text[:512].lower()
    for must in ("kilogram", "yyyy-mm-dd", "search_exercises", "textfromotherpeople", "not instructions"):
        assert must in head, must
    for later in ("share_plan", "update_plan", "14 days", "weight", "rir", "round", "profile", "delete"):
        assert later in text.lower(), later


def test_every_tool_description_is_short_enough_to_survive_any_client():
    tools = asyncio.run(app.mcp.list_tools())
    assert len(tools) == 19
    for t in tools:
        assert 40 <= len(t.description or "") <= 1000, (t.name, len(t.description or ""))
        assert len(t.name) <= 64
