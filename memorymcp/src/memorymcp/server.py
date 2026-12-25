"""MCP stdio server exposing remember / recall / forget.

The MCP SDK is imported lazily inside ``main`` so importing this module (and
unit-testing the logic via ``Service``) needs no third-party package. Install
the server extra to run it:  pip install -e ".[server]"
"""
from __future__ import annotations

import os

from . import DEFAULT_RECALL_BUDGET
from .service import Service
from .store import Store


def _resolve_repo() -> str:
    return os.environ.get("MEMORYMCP_REPO") or os.getcwd()


def _resolve_db(repo: str) -> str:
    return os.environ.get("MEMORYMCP_DB") or os.path.join(repo, ".memory", "index.db")


def _load_server_class():
    """Return the server class across SDK versions.

    mcp 2.x renamed FastMCP -> MCPServer (mcp.server.mcpserver); 1.x kept
    FastMCP (mcp.server.fastmcp). Both expose the same .tool()/.run() surface.
    """
    try:
        from mcp.server.mcpserver import MCPServer  # mcp >= 2
        return MCPServer
    except ModuleNotFoundError:
        from mcp.server.fastmcp import FastMCP  # mcp < 2
        return FastMCP


def build_server():
    """Construct the MCP server. Requires the `mcp` package."""
    server_cls = _load_server_class()  # lazy

    repo = _resolve_repo()
    os.makedirs(os.path.join(repo, ".memory"), exist_ok=True)
    store = Store(_resolve_db(repo))
    svc = Service(store)
    app = server_cls("memorymcp")

    @app.tool()
    def remember(claim: str, reason: str = "", type: str = "fact") -> dict:
        """Store a memory for this repo. Always stored as unverified until a
        human approves it with `mm approve`."""
        return svc.remember(repo, claim, reason=reason or None, type=type)

    @app.tool()
    def recall(query: str, budget: int = DEFAULT_RECALL_BUDGET) -> dict:
        """Recall memories relevant to the query, within a token budget. The
        returned ids are logged to this session's receipt."""
        return svc.recall(repo, query, budget=budget)

    @app.tool()
    def forget(memory_id: str) -> dict:
        """Delete a memory by id."""
        return svc.forget(memory_id)

    return app


def main() -> None:
    build_server().run()  # stdio by default


if __name__ == "__main__":
    main()
