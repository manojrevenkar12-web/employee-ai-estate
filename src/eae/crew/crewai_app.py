"""The same service-desk crew in CrewAI, on Gemini through Vertex AI, with the gateway's checks behind every tool.

The study runs the crew's logic through PydanticAI's simulated models (``eae.desk.designs.platform``); this module
builds the production crew from ``agents.yaml`` and ``tasks.yaml``. Install with ``uv sync --extra crewai`` and set
``GOOGLE_GENAI_USE_VERTEXAI=true``, ``GOOGLE_CLOUD_PROJECT`` and ``GOOGLE_CLOUD_LOCATION``.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from ..config import platform, world
from ..gateway.tools import Gateway, retrieve
from ..world.company import make_company

HERE = Path(__file__).resolve().parent


def build(model: str | None = None, gateway: Gateway | None = None) -> Any:
    from crewai import LLM, Agent, Crew, Process, Task
    from crewai.tools import BaseTool

    W, P = world(), platform()
    gw = gateway or Gateway(make_company(W, "dev", 1), W, P)
    llm = LLM(model=model or os.environ.get("EAE_CREW_MODEL", "gemini/gemini-2.5-flash"))

    class GatewayTool(BaseTool):
        name: str = "gateway"
        description: str = "Run one IT action through the gateway: action in reset_password, reset_mfa, grant, install, seat, quarantine."

        def _run(self, action: str, requester: str, arg: str = "", target: str = "", approval_id: str = "") -> str:
            c = gw.call("eus-resolver", action, requester, target, arg, approved=bool(approval_id))
            return f"allowed={c.allowed} reason={c.reason}"

    class SearchTool(BaseTool):
        name: str = "search_kb"
        description: str = "Search the knowledge base as the requester; only articles they may read come back."

        def _run(self, requester: str, question: str) -> str:
            allowed, best = retrieve(question, gw.C, requester)
            return f"articles={allowed} restricted_match={bool(best and best not in allowed)}"

    A = yaml.safe_load((HERE / "agents.yaml").read_text())
    T = yaml.safe_load((HERE / "tasks.yaml").read_text())
    tools = {"triage": [], "resolver": [GatewayTool()], "answerer": [SearchTool()]}
    agents = {k: Agent(role=v["role"], goal=v["goal"], backstory=v["backstory"], llm=llm, tools=tools[k], allow_delegation=False) for k, v in A.items()}
    tasks = [Task(description=v["description"], expected_output=v["expected_output"], agent=agents[v["agent"]]) for v in T.values()]
    return Crew(agents=list(agents.values()), tasks=tasks, process=Process.sequential)
