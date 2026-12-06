"""Hardly MCP server — a thin, stateless layer over the Hardly API. It holds no data and no secrets:
every call carries the user's own key (Authorization: Bearer hf_…) and the API decides what that key may do."""

# One version for the whole repository: the server, the skill and the plugin are released together.
# Keep it equal to `.claude-plugin/plugin.json` (tests check) and tag the commit `v<version>`. See CHANGELOG.md.
__version__ = "0.4.0"
