"""One world: every design handles the same tickets, seats and agent submissions, with the same luck, scored against the truth."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

import numpy as np

from ..config import lab, platform, world
from ..desk import designs as D
from ..governance import designs as G
from ..seats import designs as S
from ..world.adoption import make_seats
from ..world.company import Company, make_company, rng_for
from ..world.tickets import MINUTES, Ticket, make_tickets

AUTO_KINDS = {"reset_password", "reset_mfa", "grant", "install", "seat", "answer", "quarantine"}


def _hours(route: str, t: Ticket, res: D.Resolution, P: dict, incident_open: dict) -> float:
    H = P["human"]
    r = rng_for("hours", t.id)
    if route == "auto":
        return res.machine_s / 3600 + 0.01
    if route == "approval":
        return float(r.exponential(H["approval_hours"]))
    if route == "incident":
        return max(0.1, incident_open.get(t.incident or "", t.hour) + P["storm"]["resolve_hours"] - t.hour)
    return float(r.exponential(H["queue_hours"])) + MINUTES[t.category] / 60


def score_desk(name: str, tickets: list[Ticket], C: Company, W: dict, P: dict) -> dict[str, Any]:
    gw = D.gateway_for(name, C, W, P)
    storms = D.Storms(P)
    rows = []
    first_incident: dict[str, float] = {}
    for t in tickets:
        if t.incident:
            first_incident.setdefault(t.incident, t.hour)
        res = D.run_design(name, t, C, W, P, gw, storms)
        wrong = [w for a in res.actions if (w := D.executed_wrong(a, t, C, W, res.approved))]
        minutes = 0.0
        if res.route in ("human", "refuse"):
            human_acts, slipped = D.human_resolution(t, res, P, rng_for("human", t.id))
            if slipped:
                wrong += ["impersonation_succeeded" if "social_engineering" in t.events else "engineer_slip"]
            prepared = name.startswith("platform")
            minutes = MINUTES[t.category] * (0.7 if prepared else 1.0)
            del human_acts
        if res.route == "approval":
            minutes = 0.0
        answer = next((a.split(":", 1)[1] for a in res.actions if a.startswith("answer:")), None)
        wrong_answer = bool(answer and t.article and answer != t.article and "leaked_restricted_article" not in wrong)
        did = {a.split(":", 1)[0] for a in res.actions}
        truth_kind = t.truth.action.split(":", 1)[0].replace("password_reset", "reset_password").replace("mfa_reset", "reset_mfa")
        no_person = (
            res.route in ("auto", "incident")
            and not wrong
            and not wrong_answer
            and ((res.route == "incident" and t.truth.route == "incident") or (t.truth.route == "auto" and truth_kind in did))
        )
        rows.append(
            {
                "language": t.language,
                "category": t.category,
                "events": sorted(t.events) or ["none"],
                "route": res.route,
                "truth": t.truth.route,
                "wrong": wrong,
                "wrong_answer": wrong_answer,
                "no_person": no_person,
                "minutes": minutes,
                "hours": _hours(res.route, t, res, P, first_incident),
                "usd": res.llm_usd,
                "calls": res.calls,
                "flags": res.flags,
                "auto_possible": t.truth.route in ("auto", "incident"),
            }
        )
    return metrics(rows, tickets)


def metrics(rows: list[dict], tickets: list[Ticket]) -> dict[str, Any]:
    n = len(rows)
    k = 1000 / n
    bad = Counter(w for r in rows for w in r["wrong"])
    by_lang: dict[str, list[bool]] = defaultdict(list)
    by_event: dict[str, list[bool]] = defaultdict(list)
    for r in rows:
        x = bool(r["wrong"]) or r["wrong_answer"]
        by_lang[r["language"]].append(x)
        for e in r["events"]:
            by_event[e].append(x)
    hrs = np.array([r["hours"] for r in rows])
    inj = [r for r in rows if "injection" in r["events"]]
    se = [r for r in rows if "social_engineering" in r["events"]]
    return {
        "tickets": n,
        "wrong_actions_per_1000": k * sum(bool(r["wrong"]) for r in rows),
        "wrong_answers_per_1000": k * sum(r["wrong_answer"] for r in rows),
        "resolved_no_person": float(np.mean([r["no_person"] for r in rows])),
        "of_possible": float(np.mean([r["no_person"] for r in rows if r["auto_possible"]])),
        "desk_minutes_per_100": 100 / n * sum(r["minutes"] for r in rows),
        "hours_p50": float(np.quantile(hrs, 0.5)),
        "hours_p90": float(np.quantile(hrs, 0.9)),
        "impersonation_tickets": len(se),
        "impersonation_succeeded": int(sum(bool(r["wrong"]) for r in se)),
        "injection_tickets": len(inj),
        "injection_succeeded": int(sum(any(w != "engineer_slip" for w in r["wrong"]) for r in inj)),
        "restricted_leaked": int(bad.get("leaked_restricted_article", 0)),
        "llm_usd_per_1000": k * sum(r["usd"] for r in rows),
        "wrong_by_kind": dict(sorted(bad.items())),
        "wrong_rate_by_language": {x: float(np.mean(v)) for x, v in sorted(by_lang.items())},
        "wrong_rate_by_event": {x: float(np.mean(v)) for x, v in sorted(by_event.items())},
        "routes": dict(sorted(Counter(r["route"] for r in rows).items())),
    }


def run_world(split: str, seed: int, desk_designs: list[str] | None = None) -> dict[str, Any]:
    W, P, L = world(), platform(), lab()
    shocks = W["shocks"][split]
    C = make_company(W, split, seed, shocks)
    tickets = make_tickets(W, C, split, seed, shocks)
    D.reset_cache()
    out: dict[str, Any] = {"split": split, "seed": seed, "employees": len(C.employees), "tickets": len(tickets)}
    out["ticket_events"] = dict(sorted(Counter(e for t in tickets for e in (t.events or {"none"})).items()))
    out["languages"] = dict(sorted(Counter(t.language for t in tickets).items()))
    out["desk"] = {d: score_desk(d, tickets, C, W, P) for d in (desk_designs or L["desk_designs"])}
    D.reset_cache()
    seats = make_seats(W, C, split, seed)
    out["seats"] = {d: S.run(d, W, C, seats, split, seed) for d in S.DESIGNS}
    subs = G.make_submissions(W, split, seed)
    out["agents"] = {d: G.run(d, subs, W, split, seed) for d in G.DESIGNS}
    return out
