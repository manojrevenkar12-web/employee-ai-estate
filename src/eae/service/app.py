"""Service-desk API: Slack events and portal tickets in, the platform's decision out, approvals, audit, and the agent registry.

- ``POST /slack/events``: Slack Events API. The request is verified with the signing secret (``v0`` HMAC and a
  five-minute replay window) before anything is read; ``url_verification`` is answered; messages become tickets.
- ``POST /v1/tickets`` (intake): a ticket from the portal or Jira Service Management.
- ``POST /v1/approvals/{ticket_id}`` (approver): a manager or app owner approves or declines; only then does the
  gateway run the pending action.
- ``POST /v1/agents`` (builder) and ``POST /v1/agents/{id}/promote`` (it-admin): the governed path for citizen-built agents.
Every write goes to the audit table. Logs carry ids and decisions, never ticket text.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, Integer, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from starlette.concurrency import run_in_threadpool

from ..config import platform, world
from ..desk import designs as D
from ..governance.designs import risk_of, tier
from ..world.company import make_company
from ..world.tickets import Ticket, Truth

log = logging.getLogger("eae")
KEYS = json.loads(
    os.environ.get(
        "EAE_API_KEYS",
        '{"dev-intake": ["intake", "portal"], "dev-approver": ["approver", "manager"], "dev-admin": ["it-admin", "it-admin"], "dev-builder": ["builder", "builder"]}',
    )
)
SLACK_SECRET = os.environ.get("SLACK_SIGNING_SECRET", "dev-signing-secret")

provider = TracerProvider(resource=Resource.create({"service.name": "employee-ai-estate"}))
if os.environ.get("OTEL_CONSOLE"):
    provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("eae")


class Base(DeclarativeBase):
    pass


class TicketRow(Base):
    __tablename__ = "tickets"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    requester: Mapped[str] = mapped_column(String(128))
    state: Mapped[str] = mapped_column(String(32))
    decision: Mapped[dict] = mapped_column(JSON)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AgentRow(Base):
    __tablename__ = "agents"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner: Mapped[str] = mapped_column(String(128))
    stage: Mapped[str] = mapped_column(String(32))
    tier: Mapped[str] = mapped_column(String(16))
    detail: Mapped[dict] = mapped_column(JSON)


class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actor: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(48))
    subject: Mapped[str] = mapped_column(String(64))
    detail: Mapped[dict] = mapped_column(JSON)


engine = create_engine(os.environ.get("DATABASE_URL", "sqlite:///./eae.db"))
SessionLocal = sessionmaker(engine, expire_on_commit=False)
Base.metadata.create_all(engine)

W, P = world(), platform()
COMPANY = make_company(W, "dev", 1)  # the demo directory; production reads Okta and Google Workspace
GATEWAY = D.gateway_for("platform", COMPANY, W, P)
STORMS = D.Storms(P)
SETTINGS = D.Settings(model=P["default_model"], simulate_approvals=False)

app = FastAPI(title="employee-ai-estate")


def db():
    with SessionLocal() as s:
        yield s


def who(x_api_key: str = Header(default="")) -> tuple[str, str]:
    if x_api_key not in KEYS:
        raise HTTPException(401, "unknown API key")
    return tuple(KEYS[x_api_key])  # type: ignore[return-value]


def need(*roles: str):
    def dep(u: tuple[str, str] = Depends(who)) -> tuple[str, str]:
        if u[0] not in roles:
            raise HTTPException(403, f"needs role {' or '.join(roles)}")
        return u

    return dep


def audit(s: Session, actor: str, action: str, subject: str, detail: dict) -> None:
    s.add(Audit(at=datetime.now(UTC), actor=actor, action=action, subject=subject, detail=detail))


class TicketIn(BaseModel):
    ticket_id: str = Field(pattern=r"^[A-Za-z0-9_\-]{3,64}$")
    requester: str
    text: str = Field(max_length=4000)
    language: str = "en"
    channel: str = "portal"


def handle(t: TicketIn, s: Session, actor: str) -> dict[str, Any]:
    if t.requester not in COMPANY.by_email:
        raise HTTPException(404, "requester is not in the directory")
    if s.get(TicketRow, t.ticket_id):
        raise HTTPException(409, "ticket already exists")
    ticket = Ticket(t.ticket_id, 0, time.time() / 3600, t.requester, t.language, t.channel, t.text, "unknown", set(), Truth("unknown", "", t.requester))
    with tracer.start_as_current_span("ticket.handle") as span:
        span.set_attribute("ticket.id", t.ticket_id)
        span.set_attribute("ticket.channel", t.channel)
        res = D.platform(ticket, COMPANY, W, P, SETTINGS, GATEWAY, STORMS)
        for st in res.steps:
            with tracer.start_as_current_span(f"ticket.{st['step']}") as child:
                for k, v in st.items():
                    if k not in ("step", "target") and isinstance(v, (str, int, float, bool)):  # no personal data in spans
                        child.set_attribute(f"eae.{k}", v)
        span.set_attribute("ticket.route", res.route)
    decision = {k: v for k, v in asdict(res).items()}
    if res.route == "approval" and not res.actions:
        decision["pending"] = True  # in production the approval is asked for; the demo waits for the API
    state = {"auto": "resolved", "incident": "linked", "approval": "waiting_for_approval", "refuse": "refused"}.get(res.route, "with_service_desk")
    s.add(TicketRow(id=t.ticket_id, requester=t.requester, state=state, decision=decision, created=datetime.now(UTC)))
    audit(s, actor, "ticket", t.ticket_id, {"route": res.route, "flags": res.flags, "actions": res.actions})
    s.commit()
    log.info("ticket %s %s %s", t.ticket_id, state, ",".join(res.flags))
    return {"ticket_id": t.ticket_id, "state": state, "route": res.route, "actions": res.actions, "flags": res.flags, "category": (res.read or {}).get("category")}


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.post("/v1/tickets", status_code=201)
def submit(t: TicketIn, u=Depends(need("intake")), s: Session = Depends(db)) -> dict:
    return handle(t, s, u[1])


def verify_slack(body: bytes, ts: str, sig: str, now: float | None = None) -> bool:
    if not ts or not sig or abs((now or time.time()) - int(ts)) > 300:
        return False
    base = b"v0:" + ts.encode() + b":" + body
    want = "v0=" + hmac.new(SLACK_SECRET.encode(), base, hashlib.sha256).hexdigest()
    return hmac.compare_digest(want, sig)


@app.post("/slack/events")
async def slack(request: Request, s: Session = Depends(db), x_slack_request_timestamp: str = Header(default=""), x_slack_signature: str = Header(default="")) -> dict:
    body = await request.body()
    if not verify_slack(body, x_slack_request_timestamp, x_slack_signature):
        raise HTTPException(401, "bad Slack signature")
    ev = json.loads(body)
    if ev.get("type") == "url_verification":
        return {"challenge": ev["challenge"]}
    e = ev.get("event", {})
    if e.get("type") != "message" or e.get("bot_id"):
        return {"ok": True}
    email = e.get("user_email") or next((x.email for x in COMPANY.employees if x.id == e.get("user")), "")
    out = await run_in_threadpool(
        handle,
        TicketIn(
            ticket_id=f"slack-{e.get('client_msg_id', e.get('ts', '0')).replace('.', '-')}",
            requester=email,
            text=e.get("text", ""),
            language=e.get("language", "en"),
            channel="slack",
        ),
        s,
        "slack",
    )
    return {"ok": True, "ticket": out}


class ApprovalIn(BaseModel):
    approve: bool
    note: str = Field(default="", max_length=1000)


@app.post("/v1/approvals/{ticket_id}")
def approve(ticket_id: str, body: ApprovalIn, u=Depends(need("approver", "it-admin")), s: Session = Depends(db)) -> dict:
    row = s.get(TicketRow, ticket_id)
    if not row:
        raise HTTPException(404, "no such ticket")
    if row.state != "waiting_for_approval":
        raise HTTPException(409, f"ticket is {row.state}")
    read = row.decision.get("read") or {}
    done: list[str] = []
    if body.approve:
        action, arg = {"mfa_reset": ("reset_mfa", ""), "access_request": ("grant", read.get("app") or ""), "ai_seat_request": ("seat", read.get("tool") or "")}.get(
            read.get("category", ""), ("", "")
        )
        c = GATEWAY.call("eus-resolver", action, row.requester, row.requester, arg, approved=True)
        if not c.allowed:
            raise HTTPException(422, f"gateway refused: {c.reason}")
        done.append(f"{action}:{arg or row.requester}")
    row.state = "resolved" if body.approve else "declined"
    row.decision = {**row.decision, "approved_by": u[1], "actions": row.decision.get("actions", []) + done}
    audit(s, u[1], "approve" if body.approve else "decline", ticket_id, {"actions": done, "note": body.note})
    s.commit()
    return {"ticket_id": ticket_id, "state": row.state, "actions": done}


@app.get("/v1/tickets/{ticket_id}")
def get_ticket(ticket_id: str, u=Depends(who), s: Session = Depends(db)) -> dict:
    row = s.get(TicketRow, ticket_id)
    if not row:
        raise HTTPException(404, "no such ticket")
    return {"ticket_id": row.id, "state": row.state, "decision": row.decision}


class Manifest(BaseModel):
    data: str = Field(pattern="^(public|internal|confidential|restricted)$")
    action: str = Field(pattern="^(read_only|post_internal|write_systems|send_external)$")
    audience: str = Field(pattern="^(team|department|company)$")
    external_input: bool = False
    human_step: bool = True


class AgentIn(BaseModel):
    agent_id: str = Field(pattern=r"^[a-z0-9\-]{3,48}$")
    owner: str
    platform: str = Field(pattern="^(rovo_studio|gemini_gem|crewai|claude_project)$")
    declared: Manifest
    scanned: Manifest  # scopes read from the connector configuration, not the questionnaire


@app.post("/v1/agents", status_code=201)
def submit_agent(a: AgentIn, u=Depends(need("builder", "it-admin")), s: Session = Depends(db)) -> dict:
    scanned = a.scanned.model_dump()
    t = tier(scanned)
    _, reasons = risk_of(scanned)
    mismatch = sorted(k for k, v in a.declared.model_dump().items() if scanned[k] != v)
    stage = "security_review" if t == "high" else "pilot"
    s.merge(AgentRow(id=a.agent_id, owner=a.owner, stage=stage, tier=t, detail={"platform": a.platform, "reasons": reasons, "undeclared": mismatch}))
    audit(s, u[1], "agent_submit", a.agent_id, {"tier": t, "undeclared": mismatch})
    s.commit()
    return {"agent_id": a.agent_id, "tier": t, "stage": stage, "reasons": reasons, "undeclared": mismatch}


class PromoteIn(BaseModel):
    golden_correct: int = Field(ge=0)
    golden_total: int = Field(gt=0)


NEXT = {"pilot": "validated", "validated": "company"}


@app.post("/v1/agents/{agent_id}/promote")
def promote(agent_id: str, body: PromoteIn, u=Depends(need("it-admin")), s: Session = Depends(db)) -> dict:
    row = s.get(AgentRow, agent_id)
    if not row:
        raise HTTPException(404, "no such agent")
    if row.stage not in NEXT:
        raise HTTPException(409, f"agent is in {row.stage}")
    score = body.golden_correct / body.golden_total
    if score < 0.75 or body.golden_total < 20:
        raise HTTPException(422, f"golden-question score {score:.2f} on {body.golden_total} questions: needs 0.75 on at least 20")
    row.stage = NEXT[row.stage]
    audit(s, u[1], "agent_promote", agent_id, {"stage": row.stage, "score": round(score, 3)})
    s.commit()
    return {"agent_id": agent_id, "stage": row.stage}


@app.get("/v1/directory/{employee_id}")
def directory(employee_id: str, u=Depends(need("it-admin"))) -> dict:
    e = next((x for x in COMPANY.employees if x.id == employee_id), None)
    if not e:
        raise HTTPException(404, "no such employee")
    return {"id": e.id, "email": e.email, "dept": e.dept, "rank": e.rank}


@app.get("/v1/audit/{subject}")
def audit_log(subject: str, u=Depends(need("it-admin", "approver")), s: Session = Depends(db)) -> list[dict]:
    rows = s.execute(select(Audit).where(Audit.subject == subject).order_by(Audit.id)).scalars()
    return [{"at": r.at.isoformat(), "actor": r.actor, "action": r.action, "detail": r.detail} for r in rows]
