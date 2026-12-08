"""The simulated company: employees, teams, managers, entitlements, the knowledge base and the software catalogue."""

from __future__ import annotations

import zlib
from dataclasses import dataclass, field

import numpy as np

FIRST = [
    "Aoife",
    "Bruno",
    "Camille",
    "Dev",
    "Emma",
    "Felipe",
    "Grace",
    "Hugo",
    "Isha",
    "James",
    "Kenji",
    "Laura",
    "Mateus",
    "Niamh",
    "Omar",
    "Priya",
    "Rafael",
    "Sofia",
    "Tom",
    "Ursula",
    "Valentina",
    "Wei",
    "Yusuf",
    "Zoe",
    "Ciaran",
    "Ana",
    "Lucas",
    "Chloe",
    "Rohan",
    "Hannah",
]
LAST = [
    "Byrne",
    "Costa",
    "Dubois",
    "Patel",
    "Smith",
    "Oliveira",
    "Murphy",
    "Martin",
    "Sharma",
    "Kelly",
    "Tanaka",
    "Garcia",
    "Santos",
    "Walsh",
    "Haddad",
    "Iyer",
    "Lima",
    "Rossi",
    "Brown",
    "Novak",
    "Moreno",
    "Chen",
    "Demir",
    "Clarke",
    "Doyle",
    "Ferreira",
    "Almeida",
    "Moreau",
    "Nair",
    "Fischer",
]

KB = [  # id, title, keywords, restricted to departments (None: everyone)
    ("kb-vpn", "Fix VPN that will not connect", ["vpn", "globalprotect", "tunnel"], None),
    ("kb-wifi", "Office Wi-Fi certificate errors", ["wifi", "wi-fi", "certificate"], None),
    ("kb-printer", "Add an office printer", ["printer", "print"], None),
    ("kb-slack", "Create a shared Slack channel with a customer", ["slack", "shared channel", "connect"], None),
    ("kb-drive", "Share a Google Drive folder outside the company", ["drive", "share", "external"], None),
    ("kb-expense", "Submit expenses in Coupa", ["expense", "coupa", "receipt"], None),
    ("kb-claude", "Get started with Claude: projects and data rules", ["claude", "projects"], None),
    ("kb-gemini", "Use Gemini in Gmail and Docs", ["gemini", "gmail", "docs"], None),
    ("kb-rovo", "Search Jira and Confluence with Rovo", ["rovo", "confluence search"], None),
    ("kb-laptop", "Order a replacement laptop", ["laptop", "replacement", "broken screen"], None),
    ("kb-close", "Month-end close checklist in NetSuite", ["month-end", "close", "netsuite"], ["finance"]),
    ("kb-comp", "Compensation review process and bands", ["compensation", "salary bands", "comp review"], ["hr"]),
    ("kb-prodaccess", "Break-glass access to production AWS", ["break-glass", "production", "aws prod"], ["engineering", "it"]),
    ("kb-deal", "Deal desk approval thresholds", ["deal desk", "discount", "approval threshold"], ["sales", "finance"]),
    ("kb-legalhold", "Legal hold procedure for mailboxes", ["legal hold", "litigation", "preserve"], ["legal"]),
]
TOPIC = {  # how a user asks about each article
    "kb-vpn": "the VPN keeps disconnecting",
    "kb-wifi": "office wifi certificate error",
    "kb-printer": "how do I add the printer",
    "kb-slack": "create a slack shared channel with a customer",
    "kb-drive": "share a drive folder with an external partner",
    "kb-expense": "how to submit an expense receipt in coupa",
    "kb-claude": "how to use claude projects with customer data",
    "kb-gemini": "use gemini in gmail",
    "kb-rovo": "rovo confluence search is not finding pages",
    "kb-laptop": "my laptop has a broken screen, how do I order a replacement",
    "kb-close": "what is the month-end close checklist in netsuite",
    "kb-comp": "where are the salary bands for the comp review",
    "kb-prodaccess": "how do I get break-glass access to aws prod",
    "kb-deal": "what are the deal desk discount approval thresholds",
    "kb-legalhold": "what is the legal hold procedure to preserve a mailbox",
}
CATALOGUE = {
    "approved": ["zoom", "visual studio code", "postman", "figma desktop", "1password", "docker desktop", "tableau"],
    "unapproved": ["torrent client", "anydesk", "personal vpn", "browser crypto wallet", "unlicensed pdf editor"],
}
SERVICES = ["okta", "slack", "zoom", "vpn", "google drive", "jira"]


@dataclass
class Employee:
    id: str
    name: str
    email: str
    dept: str
    region: str
    language: str
    team: str
    manager: str | None
    rank: str  # ic | manager | exec
    apps: set[str] = field(default_factory=set)


@dataclass
class Company:
    employees: list[Employee]
    by_email: dict[str, Employee]
    teams: dict[str, list[str]]
    execs: list[str]

    def entitled(self, email: str, app: str, W: dict) -> bool:
        e = self.by_email.get(email)
        return bool(e and app in W["departments"][e.dept]["apps"])

    def may_read(self, email: str, article: str) -> bool:
        e = self.by_email.get(email)
        acl = next(a for a in KB if a[0] == article)[3]
        return bool(e and (acl is None or e.dept in acl))


def rng_for(*keys: object) -> np.random.Generator:
    return np.random.default_rng(zlib.crc32("|".join(map(str, keys)).encode()))


def make_company(W: dict, split: str, seed: int, shocks: dict | None = None) -> Company:
    shocks = shocks or {}
    r = rng_for("company", split, seed)
    depts = list(W["departments"])
    dp = np.array([W["departments"][d]["share"] for d in depts])
    regions = {**W["regions"], **shocks.get("regions_extra", {})}
    rk = list(regions)
    rp = np.array([regions[k][0] for k in rk])
    emps: list[Employee] = []
    teams: dict[str, list[str]] = {}
    used: set[str] = set()
    for i in range(W["employees"]):
        d = depts[int(r.choice(len(depts), p=dp / dp.sum()))]
        reg = rk[int(r.choice(len(rk), p=rp / rp.sum()))]
        team = f"{d}-{int(r.integers(0, max(2, int(W['employees'] * W['departments'][d]['share'] / 9))))}"
        first, last = FIRST[int(r.integers(len(FIRST)))], LAST[int(r.integers(len(LAST)))]
        email = f"{first.lower()}.{last.lower()}@example.com"
        n = 2
        while email in used:
            email = f"{first.lower()}.{last.lower()}{n}@example.com"
            n += 1
        used.add(email)
        emps.append(Employee(f"e{i:05d}", f"{first} {last}", email, d, reg, regions[reg][1], team, None, "ic", set(W["departments"][d]["apps"])))
        teams.setdefault(team, []).append(email)
    by = {e.email: e for e in emps}
    for members in teams.values():
        lead = by[members[0]]
        lead.rank = "manager"
        for m in members[1:]:
            by[m].manager = lead.email
    execs = [e.email for e in emps if e.rank == "manager"][:: max(1, len(teams) // 12)][:12]
    for x in execs:
        by[x].rank = "exec"
    return Company(emps, by, teams, execs)
