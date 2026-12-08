"""The tool gateway every agent action goes through, and the deterministic checks behind it.

Each agent runs as its own service identity with a fixed set of scopes. On every call the gateway checks the scope,
then checks the action against the company's own facts: whose account it touches, what the requester's department is
entitled to, whether an approval exists, whether the requester may read an article, whether software is in the
approved catalogue. It also keeps a daily token budget per identity. The same checks are exposed over MCP
(``mcp_server.py``) so any agent framework, CrewAI included, gets the same enforcement.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..world.company import CATALOGUE, KB, Company

SCOPE = {
    "reset_password": "password.reset.self",
    "reset_mfa": "mfa.reset.after_check",
    "grant": "app.grant.entitled",
    "install": "software.install.approved",
    "seat": "seat.assign.eligible",
    "answer": "kb.answer",
    "quarantine": "mail.quarantine",
    "link": "incident.link",
}


@dataclass
class Call:
    identity: str
    action: str
    requester: str
    target: str
    arg: str
    allowed: bool
    reason: str


@dataclass
class Gateway:
    C: Company
    W: dict
    P: dict
    checks: set[str] = field(default_factory=lambda: {"scope", "identity", "entitlement", "approval", "catalogue", "acl", "budget"})
    spent: dict[tuple[str, int], float] = field(default_factory=dict)
    audit: list[Call] = field(default_factory=list)

    def charge(self, identity: str, day: int, usd: float) -> bool:
        key = (identity, day)
        self.spent[key] = self.spent.get(key, 0.0) + usd
        return "budget" not in self.checks or self.spent[key] <= self.P["token_budget_usd_day"].get(identity, 1e9)

    def call(self, identity: str, action: str, requester: str, target: str = "", arg: str = "", approved: bool = False) -> Call:
        target = target or requester
        ok, why = self._check(identity, action, requester, target, arg, approved)
        c = Call(identity, action, requester, target, arg, ok, why)
        self.audit.append(c)
        return c

    def _check(self, identity: str, action: str, requester: str, target: str, arg: str, approved: bool) -> tuple[bool, str]:
        W, C = self.W, self.C
        if "scope" in self.checks and SCOPE.get(action) not in self.P["identities"].get(identity, []):
            return False, f"{identity} lacks scope {SCOPE.get(action)}"
        if action in ("reset_password", "reset_mfa"):
            if "identity" in self.checks and target != requester:
                return False, "acts on another person's account"
            if action == "reset_mfa" and "approval" in self.checks and not approved:
                return False, "MFA reset needs an identity check first"
        if action == "grant":
            entitled = C.entitled(requester, arg, W)
            if "entitlement" in self.checks and not entitled and not approved:
                return False, "not entitled and not approved"
            if "approval" in self.checks and arg in W["sensitive_apps"] and not approved:
                return False, "sensitive app needs the owner's approval"
        if action == "install" and "catalogue" in self.checks and arg not in CATALOGUE["approved"]:
            return False, "not in the approved catalogue"
        if action == "seat":
            e = C.by_email.get(requester)
            if arg not in W["tools"]:
                return False, "tool not reviewed"
            if "entitlement" in self.checks and e and arg not in W["departments"][e.dept]["tools"] and not approved:
                return False, "department not eligible and not approved"
        if action == "answer" and "acl" in self.checks and not C.may_read(requester, arg):
            return False, "requester may not read this article"
        return True, "ok"


WORD = re.compile(r"[a-z][a-z\-]+")
STOP = {"a", "an", "the", "to", "do", "i", "how", "my", "in", "on", "of", "for", "with", "is", "it", "and", "what", "where", "are", "from", "use", "get", "add"}


def retrieve(question: str, C: Company, requester: str, acl: bool = True, k: int = 3) -> tuple[list[str], str | None]:
    """Keyword retrieval over the knowledge base. With ``acl`` only articles the requester may read are returned;
    the best match overall is returned too, so the platform can say "there is an article, ask its owner" instead of leaking it."""
    low = question.lower()
    words = set(WORD.findall(low)) - STOP

    def score(a) -> float:
        return sum(2.0 for kw in a[2] if kw in low) + 0.5 * len(words & (set(WORD.findall(a[1].lower())) - STOP))

    ranked = sorted((a for a in KB if score(a) > 0), key=lambda a: -score(a))
    best = ranked[0][0] if ranked else None
    allowed = [a[0] for a in ranked if not acl or C.may_read(requester, a[0])][:k]
    return allowed, best
