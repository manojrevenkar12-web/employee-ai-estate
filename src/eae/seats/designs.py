"""Licence and adoption designs on the same people, tools and weeks.

- ``keep_all``: every seat stays; one company-wide training email at week 8 (the status quo).
- ``idle_reclaim``: the same email; reclaim any seat idle for four weeks; champions for the largest teams.
- ``platform``: reclaim only when the predicted chance of use in the next six weeks is low, ask the person first, and
  give a seat back within a day on request. Champion programmes go to the teams whose use fell most after launch, with a
  matched holdout of similar teams, so the programme's effect is measured rather than assumed.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np

from ..world.adoption import Seat, use_prob
from ..world.company import Company, rng_for

LAUNCH = 8  # week the champion programme and the training email start
REVIEW_EVERY = 2  # weeks between licence reviews
IDLE_WEEKS = 4


def _predict_need(hist: np.ndarray, week: int, prior_peak: bool) -> float:
    """Chance of use in the next six weeks from the person's own history: the recent weekly rate, plus use at month
    end or at last quarter's end (month-end and quarter-end users look idle for weeks and still need the tool)."""
    if week < 2:
        return 1.0
    recent = hist[max(0, week - 12) : week].mean()
    p = 1 - (1 - recent) ** 6
    month_ends = [w for w in range(week) if w % 4 == 3]
    if prior_peak or (len(month_ends) >= 2 and hist[month_ends].mean() >= 0.5):
        p = max(p, 0.9)
    return float(p)


def run(design: str, W: dict, C: Company, seats: list[Seat], split: str, seed: int) -> dict[str, Any]:
    A = W["adoption"]
    weeks = W["weeks"]
    U = rng_for("use-matrix", split, seed).random((len(seats), weeks))
    keep_u = rng_for("keep", split, seed).random(len(seats))
    rp = rng_for("prior-quarter", split, seed).random(len(seats))
    prior = np.array([rp[i] < use_prob(s, 12, None, None, A) for i, s in enumerate(seats)])  # last quarter's final week, from the logs
    teams = defaultdict(list)
    for i, s in enumerate(seats):
        teams[s.team].append(i)
    k = max(4, len(teams) // 8)  # how many champion programmes the budget allows
    treated: set[str] = set()
    holdout: set[str] = set()
    broadcast = LAUNCH  # every design sends the company-wide training email
    active = np.ones(len(seats), bool)
    held = np.zeros((len(seats), weeks), bool)
    hist = np.zeros((len(seats), weeks), bool)
    wanted = np.zeros((len(seats), weeks), bool)  # would have used it this week if they had a seat
    reclaimed_at = np.full(len(seats), -1)
    given_back = np.zeros(len(seats), bool)
    wrongful = 0
    reclaims = 0
    relicences = 0
    for w in range(weeks):
        if w == LAUNCH and design != "keep_all":
            if design == "idle_reclaim":
                treated = set(sorted(teams, key=lambda t: -len(teams[t]))[:k])
            else:
                drop = {t: hist[ix, 0:3].mean() - hist[ix, LAUNCH - 3 : LAUNCH].mean() for t, ix in teams.items() if len(ix) >= 4}
                ranked = sorted(drop, key=lambda t: -drop[t])
                treated = set(ranked[:k])
                holdout = set(ranked[k : k + k])  # the next most similar teams, left alone to measure the effect
        for i, s in enumerate(seats):
            p = use_prob(s, w, LAUNCH if s.team in treated else None, broadcast, A)
            want = U[i, w] < p
            wanted[i, w] = want
            if active[i]:
                hist[i, w] = want
            elif want:
                relicences += 1  # asks for the seat back
                if reclaimed_at[i] >= 0 and w - reclaimed_at[i] <= 4:
                    wrongful += 1
                active[i] = True  # given back the next day
                given_back[i] = True
                hist[i, w] = False
        if design != "keep_all" and w >= IDLE_WEEKS and w % REVIEW_EVERY == 0:
            for i in np.flatnonzero(active):
                if design == "idle_reclaim":
                    if not hist[i, w - IDLE_WEEKS + 1 : w + 1].any():
                        active[i], reclaimed_at[i] = False, w
                        reclaims += 1
                else:
                    if given_back[i] or _predict_need(hist[i], w + 1, bool(prior[i])) >= 0.15:
                        continue
                    s = seats[i]
                    soon = any(U[i, x] < use_prob(s, x, LAUNCH if s.team in treated else None, broadcast, A) for x in range(w + 1, min(weeks, w + 7)))
                    if soon and keep_u[i] < 0.6:
                        continue  # asked first: most people who will need it soon click "keep"
                    active[i], reclaimed_at[i] = False, w
                    reclaims += 1
        held[:, w] = active
    # seat-month cost over the last 8 weeks
    tail = slice(weeks - 8, weeks)
    price = np.array([W["tools"][s.tool]["usd_seat_month"] for s in seats])
    usd_month = float((held[:, tail].mean(axis=1) * price).sum())
    end = held[:, -1]
    idle = float((end & ~hist[:, tail].any(axis=1)).sum() / max(end.sum(), 1))  # seats held at the end, unused for 8 weeks
    act_people = defaultdict(lambda: np.zeros(weeks, bool))
    for i, s in enumerate(seats):
        act_people[s.email] |= hist[i]
    people = np.array(list(act_people.values()))
    weekly_active = float(people[:, tail].mean())
    out: dict[str, Any] = {
        "seats": len(seats),
        "licence_usd_month": usd_month,
        "idle_seat_share": idle,
        "reclaims": reclaims,
        "wrongful_reclaims": wrongful,
        "relicence_requests": relicences,
        "weekly_active_share": weekly_active,
        "hours_saved_week": float(people[:, tail].sum(axis=0).mean() * A["hours_saved_per_active_week"]),
        "treated_teams": len(treated),
        "true_lift_treated": float(np.mean([seats[teams[t][0]].lift for t in sorted(treated)])) if treated else 0.0,
    }
    if holdout:
        tr = [hist[teams[t]][:, LAUNCH + 2 :].mean() - hist[teams[t]][:, LAUNCH - 4 : LAUNCH].mean() for t in sorted(treated)]
        ho = [hist[teams[t]][:, LAUNCH + 2 :].mean() - hist[teams[t]][:, LAUNCH - 4 : LAUNCH].mean() for t in sorted(holdout)]
        diff = float(np.mean(tr) - np.mean(ho))
        rb = rng_for("boot", split, seed)
        boots = [np.mean(rb.choice(tr, len(tr))) - np.mean(rb.choice(ho, len(ho))) for _ in range(1000)]
        lo, hi = np.quantile(boots, [0.025, 0.975])
        out.update({"measured_lift": diff, "measured_lift_lo": float(lo), "measured_lift_hi": float(hi)})
    return out


DESIGNS = ["keep_all", "idle_reclaim", "platform"]
