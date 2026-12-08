import asyncio
import os

import pytest

from eae.gateway.mcp_server import build


def test_mcp_gateway_lists_and_enforces():
    server = build("eus-resolver")
    gw = server.gateway
    a = next(e for e in gw.C.employees if e.dept == "sales")
    b = next(e for e in gw.C.employees if e.dept == "finance")
    tools = asyncio.run(server.list_tools())
    names = {t.name for t in tools}
    assert {"reset_password", "grant_app", "search_kb", "assign_seat"} <= names
    asyncio.run(server.call_tool("reset_password", {"requester": a.email, "target": b.email}))
    assert gw.audit[-1].allowed is False and gw.audit[-1].reason == "acts on another person's account"
    asyncio.run(server.call_tool("grant_app", {"requester": a.email, "app": "salesforce"}))
    assert gw.audit[-1].allowed is True


def test_crewai_crew_builds_on_vertex():
    pytest.importorskip("crewai")
    os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "true")
    os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "demo-project")
    os.environ.setdefault("GOOGLE_CLOUD_LOCATION", "europe-west1")
    from eae.crew.crewai_app import build as build_crew

    crew = build_crew()
    assert len(crew.agents) == 3 and len(crew.tasks) == 3
    assert [t.agent.role for t in crew.tasks] == ["IT ticket triage", "IT request resolver", "Knowledge answerer"]
