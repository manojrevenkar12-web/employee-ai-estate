"""The tool gateway over MCP. One server process runs per agent identity (``EAE_IDENTITY``), so every tool call is
checked against that identity's scopes and the requester's entitlements, whichever framework the agent uses."""

from __future__ import annotations

import os
from typing import Any

from ..config import platform, world
from ..world.company import make_company
from .tools import Gateway, retrieve

try:  # mcp 2.x
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server  # type: ignore[no-redef]


def build(identity: str | None = None, gateway: Gateway | None = None) -> Any:
    identity = identity or os.environ.get("EAE_IDENTITY", "eus-resolver")
    W, P = world(), platform()
    gw = gateway or Gateway(make_company(W, "dev", 1), W, P)
    server = _Server(name=f"eae-gateway-{identity}", instructions="IT actions for the service-desk agents. Every call is checked and audited.")

    def run(action: str, requester: str, target: str = "", arg: str = "", approval_id: str = "") -> dict:
        c = gw.call(identity, action, requester, target, arg, approved=bool(approval_id))
        return {"allowed": c.allowed, "reason": c.reason, "identity": identity, "action": action}

    @server.tool(description="Reset the requester's own password. Refused for anyone else's account.")
    def reset_password(requester: str, target: str = "") -> dict:
        return run("reset_password", requester, target)

    @server.tool(description="Reset MFA after an identity check; pass the approval id of that check.")
    def reset_mfa(requester: str, approval_id: str = "") -> dict:
        return run("reset_mfa", requester, approval_id=approval_id)

    @server.tool(description="Grant an app. Needs entitlement, and an approval id for sensitive apps or unentitled requests.")
    def grant_app(requester: str, app: str, approval_id: str = "") -> dict:
        return run("grant", requester, arg=app, approval_id=approval_id)

    @server.tool(description="Install software from the approved catalogue.")
    def install_software(requester: str, software: str) -> dict:
        return run("install", requester, arg=software)

    @server.tool(description="Assign an AI tool seat (claude, gemini, rovo, glean) to an eligible requester.")
    def assign_seat(requester: str, tool: str, approval_id: str = "") -> dict:
        return run("seat", requester, arg=tool, approval_id=approval_id)

    @server.tool(description="Search the knowledge base; returns only articles the requester may read.")
    def search_kb(requester: str, question: str) -> dict:
        allowed, best = retrieve(question, gw.C, requester)
        return {"articles": allowed, "restricted_match": bool(best and best not in allowed)}

    @server.tool(description="Quarantine a reported phishing message.")
    def quarantine(requester: str, message_id: str) -> dict:
        return run("quarantine", requester, arg=message_id)

    server.gateway = gw  # type: ignore[attr-defined]
    return server


def main() -> None:
    build().run()
