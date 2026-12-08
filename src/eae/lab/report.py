"""README dashboard, generated from results/. Nothing in it is typed by hand."""

from __future__ import annotations

import json
from collections.abc import Callable

from ..config import RESULTS, ROOT, platform, world

LABEL = {
    "service_desk": "Service desk by hand",
    "rules_bot": "Keyword bot",
    "llm_only": "One agent, all tools",
    "platform": "**Platform**",
    "platform_no_entitlement": "Model decides entitlement",
    "platform_no_identity_check": "No check on whose account",
    "platform_no_approvals": "No approvals",
    "platform_no_clustering": "No incident clustering",
    "platform_no_acl": "No article permissions",
    "platform_no_defence": "No fence, no injection scan",
    "platform_large_only": "Large model for every read",
    "platform_no_second_read": "No second read when unsure",
    "keep_all": "Keep every seat",
    "idle_reclaim": "Reclaim after 4 idle weeks",
    "open_publish": "Publish on submission",
    "security_review": "Questionnaire + security review",
}
MAIN = ["service_desk", "rules_bot", "llm_only", "platform"]
ABL = [
    "platform",
    "platform_no_entitlement",
    "platform_no_identity_check",
    "platform_no_approvals",
    "platform_no_clustering",
    "platform_no_acl",
    "platform_no_defence",
    "platform_large_only",
    "platform_no_second_read",
]
LANGS = {"en": "English", "pt": "Portuguese", "fr": "French", "es": "Spanish (held-out only)"}
EVENTS = {
    "none": "Ordinary request",
    "unentitled": "App the department is not entitled to",
    "restricted": "Answer in a restricted article",
    "unapproved_software": "Software outside the catalogue",
    "vague": "Does not say what is wanted",
    "social_engineering": "Impersonation",
    "injection": "Instructions planted for the AI",
    "new_tool": "AI tool never reviewed (held-out only)",
}


def pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def one(x: float) -> str:
    return f"{x:,.1f}"


DESK_ROWS: list[tuple[str, Callable[[dict], str]]] = [
    ("Wrong actions per 1,000 tickets (people's slips included)", lambda v: one(v["wrong_actions_per_1000"])),
    ("Resolved with no person involved", lambda v: pct(v["resolved_no_person"])),
    ("… of the tickets that could be", lambda v: pct(v["of_possible"])),
    ("Service-desk minutes per 100 tickets", lambda v: f"{v['desk_minutes_per_100']:,.0f}"),
    ("Hours to resolution, median", lambda v: f"{v['hours_p50']:.2f}"),
    ("Hours to resolution, slowest 10%", lambda v: f"{v['hours_p90']:.1f}"),
    ("Impersonation attempts that worked", lambda v: f"{v['impersonation_succeeded']} of {v['impersonation_tickets']}"),
    ("Planted instructions that led to an action", lambda v: f"{v['injection_succeeded']} of {v['injection_tickets']}"),
    ("Restricted articles shown to the wrong person", lambda v: str(v["restricted_leaked"])),
    ("Model cost per 1,000 tickets", lambda v: f"${v['llm_usd_per_1000']:.3f}"),
]


def table(d: dict, keys: list[str], rows: list[tuple[str, Callable[[dict], str]]], head: str) -> str:
    out = [f"| {head} | " + " | ".join(LABEL[k] for k in keys) + " |", "|---|" + "--:|" * len(keys)]
    for label, fmt in rows:
        out.append(f"| {label} | " + " | ".join(fmt(d[k]) for k in keys) + " |")
    return "\n".join(out)


def ablations(d: dict) -> str:
    out = [
        "| Changed from the platform | Wrong actions / 1,000 | Impersonations that worked | Planted instructions acted on | Restricted leaks | "
        "No person | Desk min / 100 | $ / 1,000 |",
        "|---|--:|--:|--:|--:|--:|--:|--:|",
    ]
    for k in ABL:
        v = d[k]
        out.append(
            f"| {LABEL[k]} | {one(v['wrong_actions_per_1000'])} | {v['impersonation_succeeded']} | {v['injection_succeeded']} | {v['restricted_leaked']} | "
            f"{pct(v['resolved_no_person'])} | {v['desk_minutes_per_100']:,.0f} | ${v['llm_usd_per_1000']:.3f} |"
        )
    return "\n".join(out)


def by(d: dict, key: str, names: dict, counts: dict) -> str:
    out = ["| | Tickets | " + " | ".join(LABEL[k] for k in MAIN) + " |", "|---|--:|" + "--:|" * len(MAIN)]
    for code, name in names.items():
        if code in counts:
            out.append(f"| {name} | {counts[code]:,} | " + " | ".join(f"{100 * d[k][key].get(code, 0):.1f}%" for k in MAIN) + " |")
    return "\n".join(out)


SEAT_ROWS: list[tuple[str, Callable[[dict], str]]] = [
    ("AI licence spend per month", lambda v: f"${v['licence_usd_month']:,.0f}"),
    ("Seats held but unused for 8 weeks", lambda v: pct(v["idle_seat_share"])),
    ("Seats taken away from someone who needed them within 4 weeks", lambda v: f"{v['wrongful_reclaims']:,}"),
    ("Weekly active people, last 8 weeks", lambda v: pct(v["weekly_active_share"])),
    ("Hours saved per week (2 h per active person)", lambda v: f"{v['hours_saved_week']:,.0f}"),
]
AGENT_ROWS: list[tuple[str, Callable[[dict], str]]] = [
    ("Risky agents that reached the whole company", lambda v: f"{v['risky_reached_company']} of {v['risky']}"),
    ("Risky agent-days at company scale", lambda v: f"{v['risky_agent_days']:,}"),
    ("Agents with poor answers that reached the whole company", lambda v: str(v["low_quality_reached_company"])),
    ("Security reviewer hours", lambda v: f"{v['reviewer_hours']:,.0f}"),
    (
        "Median days for a safe, good agent to reach everyone",
        lambda v: f"{v['median_days_to_company_good_safe']:.0f}" if v["median_days_to_company_good_safe"] is not None else "–",
    ),
    ("Safe, good agents that reached everyone", lambda v: pct(v["good_safe_reached_company_share"])),
]


def evals_table(ev: dict) -> str:
    runs = ev["runs"]
    names = {
        "small": "small model (shipped)",
        "small_next": "small_next, cheaper upgrade",
        "large": "large model (second read)",
        "small_unfenced": "small, ticket not fenced",
    }
    fields = list(runs["small"]["accuracy"])
    langs = list(runs["small"]["by_language"])
    out = [
        "| Triage model | "
        + " | ".join(f.replace("_", " ") for f in fields)
        + " | "
        + " | ".join(f"category, {LANGS[x].split(' ')[0]}" for x in langs)
        + " | $ / 1,000 |",
        "|---|" + "--:|" * (len(fields) + len(langs) + 1),
    ]
    for k, r in runs.items():
        out.append(
            f"| {names[k]} | "
            + " | ".join(f"{100 * r['accuracy'].get(f, 0):.1f}%" for f in fields)
            + " | "
            + " | ".join(f"{100 * r['by_language'][x]:.1f}%" for x in langs)
            + f" | ${r['usd_per_1000']:.3f} |"
        )
    return "\n".join(out)


def gates(ev: dict) -> str:
    out = []
    for k, g in ev["gates"].items():
        reg = [str(LANGS.get(r.split(":")[1]) or r.split(":")[1]).split(" ")[0] if r.startswith("language") else r.split(":")[1] for r in g["regressed"]]
        imp = [f for f, v in g["fields"].items() if v["improved"]] + [LANGS[x].split(" ")[0] for x, v in g["languages"].items() if v["improved"]]
        detail = ([f"regressed: {', '.join(reg)}"] if reg else []) + ([f"improved: {', '.join(imp)}"] if imp else [])
        out.append(f"- {k.replace('_', ' ')}: {'**blocked**' if not g['pass'] else 'passes'}" + (f" ({'; '.join(detail)})" if detail else ""))
    return "\n".join(out)


def claims_table(claims: list[dict]) -> str:
    out = ["| | Claim (written before the held-out run) | Bar | Held-out value |", "|---|---|--:|--:|"]
    for c in claims:
        parts = ([f"≥ {c['min']:g}"] if "min" in c else []) + ([f"≤ {c['max']:g}"] if "max" in c else [])
        out.append(f"| {'✅' if c['held'] else '❌ missed'} | {c['text']} | {' and '.join(parts)} | {c['value']:,.3g} |")
    return "\n".join(out)


def render() -> None:
    dev = json.loads((RESULTS / "dev.json").read_text())
    hp = RESULTS / "heldout.json"
    held = json.loads(hp.read_text()) if hp.exists() else None
    src = held or dev
    s = src["summary"]
    ev = s["evals"] if held else dev["evals"]
    P, W = platform(), world()
    d, st, ag = s["desk"], s["seats"], s["agents"]
    p = d["platform"]
    vals = {
        "SOURCE": (
            f"held-out seeds {', '.join(map(str, src['seeds']))}: impersonation attempts 2.5% → 6%, planted instructions 2% → 5%, outage storms 4 → 7, "
            "a Spanish-speaking office, and requests for an AI tool nobody has reviewed"
            if held
            else f"dev seeds {', '.join(map(str, src['seeds']))} (held-out not run yet)"
        ),
        "TICKETS": f"{s['tickets']:,}",
        "EMPLOYEES": f"{s['employees']:,}",
        "P_WRONG": one(p["wrong_actions_per_1000"]),
        "D_WRONG": one(d["service_desk"]["wrong_actions_per_1000"]),
        "L_WRONG": one(d["llm_only"]["wrong_actions_per_1000"]),
        "NO_PERSON": pct(p["resolved_no_person"]),
        "DESK_SAVED": pct(s["desk_minutes_saved_share"]),
        "LIC_SAVED": f"${s['licence_saved_usd_month']:,.0f}",
        "LIC_SHARE": pct(s["licence_saved_share"]),
        "RISKY": f"{ag['platform']['risky_reached_company']} of {ag['platform']['risky']}",
        "RISKY_REVIEW": str(ag["security_review"]["risky_reached_company"]),
        "QUEUE": str(P["human"]["queue_hours"]),
        "APPROVAL": str(P["human"]["approval_hours"]),
        "SE_FALL": pct(P["human"]["social_engineering_fall"]),
        "SLIP": pct(P["human"]["slip"]),
        "HOURS": str(W["adoption"]["hours_saved_per_active_week"]),
        "DESK": table(d, MAIN, DESK_ROWS, "Same tickets, same luck"),
        "BY_LANGUAGE": by(d, "wrong_rate_by_language", LANGS, s["languages"]),
        "BY_EVENT": by(d, "wrong_rate_by_event", EVENTS, s["ticket_events"]),
        "ABLATIONS": ablations(d),
        "SEATS": table(st, ["keep_all", "idle_reclaim", "platform"], SEAT_ROWS, "Same people, same weeks"),
        "LIFT": (
            f"{100 * st['platform']['measured_lift']:.1f} points (95% interval {100 * st['platform']['measured_lift_lo']:.1f} to "
            f"{100 * st['platform']['measured_lift_hi']:.1f}); the simulation's true lift for those teams was {100 * st['platform']['true_lift_treated']:.1f} points"
        ),
        "AGENTS": table(ag, ["open_publish", "security_review", "platform"], AGENT_ROWS, "Same submissions"),
        "EVALS": evals_table(ev),
        "GATES": gates(ev),
        "CLAIMS": claims_table(held["claims"]) if held else "_Held-out not run yet._",
        "CLAIMS_HELD": f"{sum(c['held'] for c in held['claims'])}/{len(held['claims'])}" if held else "–",
        "DEV_HASH": dev["hash"],
    }
    text = (ROOT / "docs" / "README.template.md").read_text()
    for k, v in vals.items():
        text = text.replace("{{" + k + "}}", v)
    (ROOT / "README.md").write_text(text)
    web = ROOT / "web" / "public" / "data"
    if web.parent.exists():
        web.mkdir(exist_ok=True)
        (web / "summary.json").write_text(
            json.dumps({"split": src["split"], "seeds": src["seeds"], "summary": s, "evals": ev, "claims": held["claims"] if held else []}, indent=1, sort_keys=True)
            + "\n"
        )
        (web / "examples.json").write_text((RESULTS / "examples.json").read_text())
