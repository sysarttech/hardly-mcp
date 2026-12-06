"""Hardly MCP server — a thin, stateless layer over the Hardly API. It holds no data and no secrets:
every call carries the user's own key (Authorization: Bearer hf_…) and the API decides what that key may do."""
