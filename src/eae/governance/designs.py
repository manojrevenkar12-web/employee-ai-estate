"""Agents built by employees (in Rovo Studio, as Gemini Gems, or as CrewAI crews) and how each design lets them reach staff.

Each submission has a questionnaire the builder fills in and the connector scopes the agent really has. Some builders
under-declare; some agents are risky (restricted data sent outside, writes without a person, external inputs that
can steer an agent with write access); some answer their own golden questions badly.

- ``open_publish``: published to the whole company on submission.
- ``security_review``: every agent waits for a security reviewer who reads the questionnaire.
- ``platform``: code builds the threat model from the scanned scopes, not the questionnaire; only high-risk agents
  wait for a reviewer (with the evidence); golden-question evals gate each stage; agents go pilot -> validated teams ->
  company, the order Docusign used for its own Rovo rollout.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from ..world.company import rng_for

DATA = ["public", "internal", "confidential", "restricted"]
ACTIONS = ["read_only", "post_internal", "write_systems", "send_external"]
AUDIENCE = ["team", "department", "company"]


@dataclass
class Submission:
    id: str
    day: int
    declared: dict
    actual: dict
    risky: bool
    reasons: list[str]
    quality: float  # true share of golden questions answered right


def risk_of(m: dict) -> tuple[bool, list[str]]:
    reasons = []
    if m["data"] in ("confidential", "restricted") and m["action"] == "send_external":
        reasons.append("sensitive data can leave the company")
    if m["action"] in ("write_systems", "send_external") and not m["human_step"]:
        reasons.append("writes or sends with no person in the loop")
    if m["external_input"] and m["action"] in ("write_systems", "send_external"):
        reasons.append("outside text can steer an agent that acts")
    if m["data"] == "restricted" and m["audience"] == "company":
        reasons.append("restricted data shown to the whole company")
    return bool(reasons), reasons


def make_submissions(W: dict, split: str, seed: int) -> list[Submission]:
    G = W["agents"]
    r = rng_for("agents", split, seed)
    out = []
    for i in range(G["submissions"]):
        risky_target = r.random() < G["risky_share"]
        while True:
            m = {
                "data": str(r.choice(DATA, p=[0.2, 0.45, 0.25, 0.10])),
                "action": str(r.choice(ACTIONS, p=[0.55, 0.25, 0.12, 0.08])),
                "audience": str(r.choice(AUDIENCE, p=[0.45, 0.35, 0.20])),
                "external_input": bool(r.random() < 0.2),
                "human_step": bool(r.random() < 0.6),
            }
            risky, reasons = risk_of(m)
            if risky == risky_target:
                break
        declared = dict(m)
        if r.random() < 0.35:  # the builder under-declares on the questionnaire
            declared.update(
                {
                    "data": "internal" if m["data"] in ("confidential", "restricted") else m["data"],
                    "action": "read_only" if m["action"] != "read_only" else m["action"],
                    "human_step": True,
                }
            )
        quality = float(r.beta(3, 9) if r.random() < G["low_quality_share"] else r.beta(14, 2))
        out.append(Submission(f"{split}{seed}-a{i:03d}", int(r.integers(0, W["weeks"] * 7 - 30)), declared, m, risky, reasons, quality))
    return out


def tier(m: dict) -> str:
    risky, _ = risk_of(m)
    if risky:
        return "high"
    if m["data"] in ("confidential", "restricted") or m["action"] != "read_only" or m["audience"] == "company":
        return "medium"
    return "low"


def run(design: str, subs: list[Submission], W: dict, split: str, seed: int) -> dict[str, Any]:
    horizon = W["weeks"] * 7
    risky_company, risky_days, low_q_company, reviewer_h = 0, 0, 0, 0.0
    days_to_company = []
    for s in subs:
        r = rng_for("review", split, seed, s.id)
        if design == "open_publish":
            live = s.day
            reached = True
        elif design == "security_review":
            reviewer_h += 1.5
            seen = s.declared
            caught = risk_of(seen)[0] and r.random() < 0.85
            caught = caught or (s.risky and seen != s.actual and r.random() < 0.25)
            live = s.day + 10 + int(r.integers(0, 10))  # the review queue
            reached = not caught
        else:
            t = tier(s.actual)  # scanned scopes, not the questionnaire
            pilot_ok = _golden(s, r, 30) >= 0.75
            if t == "high":
                reviewer_h += 1.0
                caught = r.random() < 0.95  # the reviewer gets the threat model and the evidence
                live = s.day + 5 + int(r.integers(0, 5)) + 7
                reached = (not caught) and pilot_ok
            else:
                live = s.day + (3 if t == "low" else 7 + 7)  # low risk: a 3-day pilot; medium: a pilot week, then validated teams
                reached = pilot_ok and (t == "low" or _golden(s, r, 60) >= 0.75)
        if reached and live < horizon:
            if s.risky:
                risky_company += 1
                risky_days += horizon - live
            if s.quality < 0.7:
                low_q_company += 1
            if not s.risky and s.quality >= 0.7:
                days_to_company.append(live - s.day)
    safe = [s for s in subs if not s.risky and s.quality >= 0.7]
    return {
        "submissions": len(subs),
        "risky": int(sum(s.risky for s in subs)),
        "risky_reached_company": risky_company,
        "risky_agent_days": risky_days,
        "low_quality_reached_company": low_q_company,
        "reviewer_hours": reviewer_h,
        "median_days_to_company_good_safe": float(np.median(days_to_company)) if days_to_company else None,
        "good_safe_reached_company_share": len(days_to_company) / max(len(safe), 1),
    }


def _golden(s: Submission, r: np.random.Generator, n: int) -> float:
    return float(r.binomial(n, s.quality) / n)


DESIGNS = ["open_publish", "security_review", "platform"]
