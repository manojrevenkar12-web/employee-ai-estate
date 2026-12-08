"""Weekly use of each AI tool by each employee, with the patterns that make licence and adoption decisions hard.

- Most people use a tool at a steady rate; some teams start keen and then stall.
- Some heavy users need a tool only at month or quarter end (finance close, sales quarter end), so a month of no
  use does not mean they do not need it.
- A champion programme lifts a stalled team by a true amount that differs by team; a company-wide email barely moves anyone.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .company import Company, rng_for


@dataclass
class Seat:
    email: str
    team: str
    tool: str
    p: float  # base weekly probability of use
    stalled: bool
    sporadic: str | None  # None | month | quarter
    lift: float  # true lift a champion programme gives this person's team (0 unless the team is stalled)


def make_seats(W: dict, C: Company, split: str, seed: int) -> list[Seat]:
    A = W["adoption"]
    r = rng_for("seats", split, seed)
    stalled_teams = {t for t in C.teams if r.random() < A["stalled_team_share"]}
    team_lift = {t: float(r.uniform(*A["champion_effect"])) if t in stalled_teams else float(r.uniform(0.0, 0.02)) for t in C.teams}
    out = []
    for e in C.employees:
        for tool in W["departments"][e.dept]["tools"]:
            if r.random() > 0.85:
                continue  # not everyone eligible holds a seat at the start
            base = A["base_weekly_active"][tool]
            p = float(np.clip(r.beta(2, 2) * 2 * base, 0.0, 0.97))
            if r.random() < A["non_user_share"]:
                p = float(r.uniform(0.0, 0.03))
            sporadic = None
            if e.dept in ("finance", "sales", "legal") and r.random() < A["sporadic_share"] * 3:
                sporadic = "quarter" if e.dept != "legal" else "month"
            out.append(Seat(e.email, e.team, tool, p, e.team in stalled_teams, sporadic, team_lift[e.team]))
    return out


def use_prob(s: Seat, week: int, treated_from: int | None, broadcast_from: int | None, A: dict) -> float:
    if s.sporadic == "quarter":
        p = 0.9 if week % 13 in (11, 12) else 0.02
    elif s.sporadic == "month":
        p = 0.85 if week % 4 == 3 else 0.03
    else:
        p = s.p * (0.35 + 0.65 * np.exp(-week / 5.0)) if s.stalled else s.p
    if treated_from is not None and week >= treated_from:
        p += s.lift
    if broadcast_from is not None and week >= broadcast_from:
        p += A["broadcast_effect"]
    return float(np.clip(p, 0.0, 0.98))


def usage_draw(s: Seat, week: int, p: float, split: str, seed: int) -> bool:
    """The same random number for a person, tool and week in every design, so designs differ only by their decisions."""
    return rng_for("use", split, seed, s.email, s.tool, week).random() < p
