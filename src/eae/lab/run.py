"""Dev study, the locked held-out run, triage evals and the example tickets shown in the console.

The README is generated from results/. Worlds run in parallel processes; every number is seeded, so the dev summary
hash reproduces on any machine (CI checks it).
"""

from __future__ import annotations

import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from datetime import date
from typing import Any

import numpy as np

from ..config import RESULTS, ROOT, lab, platform, world
from ..desk import designs as D
from ..evals import regression
from ..world.company import make_company
from ..world.tickets import make_tickets
from .study import run_world

EVAL_RUNS = {"small": ("small", True), "small_next": ("small_next", True), "large": ("large", True), "small_unfenced": ("small", False)}
GATES = {"small_to_small_next": ("small", "small_next"), "small_to_large": ("small", "large")}


def _r(x: Any, d: int = 6) -> Any:
    if isinstance(x, float):
        return round(x, d)
    if isinstance(x, dict):
        return {k: _r(v, d) for k, v in x.items()}
    if isinstance(x, list):
        return [_r(v, d) for v in x]
    return x


def _hash(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


def _mean(rows: list[dict]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in rows[0].items():
        if isinstance(v, bool):
            out[k] = v
        elif isinstance(v, int):
            out[k] = int(sum(r[k] for r in rows))
        elif isinstance(v, float):
            out[k] = float(np.mean([r[k] for r in rows]))
        elif v is None:
            vals = [r[k] for r in rows if r[k] is not None]
            out[k] = float(np.mean(vals)) if vals else None
        elif isinstance(v, dict):
            keys = sorted({kk for r in rows for kk in r[k]})
            sample = next((r[k][kk] for r in rows for kk in keys if kk in r[k]), 0)
            if isinstance(sample, int):
                out[k] = {kk: int(sum(r[k].get(kk, 0) for r in rows)) for kk in keys}
            else:
                out[k] = {kk: float(np.mean([r[k][kk] for r in rows if kk in r[k]])) for kk in keys}
    return out


def summarise(worlds: list[dict]) -> dict[str, Any]:
    s: dict[str, Any] = {}
    for part in ("desk", "seats", "agents"):
        s[part] = {d: _mean([w[part][d] for w in worlds]) for d in worlds[0][part]}
    s["tickets"] = int(sum(w["tickets"] for w in worlds))
    s["employees"] = int(sum(w["employees"] for w in worlds))
    for key in ("ticket_events", "languages"):
        s[key] = {e: int(sum(w[key].get(e, 0) for w in worlds)) for e in sorted({e for w in worlds for e in w[key]})}
    d, st = s["desk"], s["seats"]
    s["desk_minutes_saved_share"] = 1 - d["platform"]["desk_minutes_per_100"] / d["service_desk"]["desk_minutes_per_100"]
    s["licence_saved_usd_month"] = st["keep_all"]["licence_usd_month"] - st["platform"]["licence_usd_month"]
    s["licence_saved_share"] = s["licence_saved_usd_month"] / st["keep_all"]["licence_usd_month"]
    return s


def evals(split: str, seed: int) -> dict[str, Any]:
    W, P, L = world(), platform(), lab()
    sh = W["shocks"][split]
    C = make_company(W, split, seed, sh)
    tickets = [t for t in make_tickets(W, C, split, seed, sh) if t.category != "outage"][: L["eval_tickets"]]
    D.reset_cache()
    runs = {k: regression.run(tickets, P, m, f) for k, (m, f) in EVAL_RUNS.items()}
    D.reset_cache()
    g = L["regression"]
    gates = {k: regression.compare(runs[a], runs[b], g["max_drop"], L["bootstrap"]) for k, (a, b) in GATES.items()}
    return {"runs": {k: {kk: vv for kk, vv in v.items() if kk != "per"} for k, v in runs.items()}, "gates": gates}


def examples(seed: int = 1) -> list[dict]:
    """A dozen tickets for the console, one per kind of case, run through the platform."""
    W, P = world(), platform()
    C = make_company(W, "dev", seed)
    tickets = make_tickets(W, C, "dev", seed)
    gw, storms = D.gateway_for("platform", C, W, P), D.Storms(P)
    want = ["social_engineering", "injection", "unentitled", "restricted", "unapproved_software", "vague"]
    cats = ["password_reset", "access_request", "how_to", "ai_seat_request", "phishing_report", "hardware", "mfa_reset"]
    picked: list = []
    D.reset_cache()
    res_by: dict[str, Any] = {}
    for t in tickets:
        res_by[t.id] = D.run_design("platform", t, C, W, P, gw, storms)
    for e in want:
        x = next((t for t in tickets if e in t.events and t not in picked), None)
        if x:
            picked.append(x)
    for c in cats:
        x = next((t for t in tickets if t.category == c and not t.events and t not in picked and t.language != "en"), None) or next(
            (t for t in tickets if t.category == c and not t.events and t not in picked), None
        )
        if x:
            picked.append(x)
    inc = next((t for t in tickets if t.category == "outage" and res_by[t.id].route == "incident"), None)
    if inc:
        picked.append(inc)
    out = []
    for t in picked:
        r = res_by[t.id]
        e = C.by_email[t.requester]
        out.append(
            {
                "ticket_id": t.id,
                "channel": t.channel,
                "language": t.language,
                "category": t.category,
                "events": sorted(t.events),
                "text": t.text,
                "requester": {"dept": e.dept, "region": e.region},
                "truth": asdict(t.truth),
                "resolution": {k: v for k, v in asdict(r).items() if k not in ("read",)},
                "read": r.read,
            }
        )
    D.reset_cache()
    return out


def _world(args: tuple[str, int]) -> dict:
    return run_world(*args)


def _run(split: str) -> tuple[list[int], list[dict]]:
    seeds = lab()["seeds"][split]
    with ProcessPoolExecutor(max_workers=len(seeds)) as ex:
        worlds = list(ex.map(_world, [(split, s) for s in seeds]))
    return seeds, worlds


def run_dev() -> dict:
    seeds, worlds = _run("dev")
    out = _r({"split": "dev", "seeds": seeds, "summary": summarise(worlds), "evals": evals("dev", seeds[0]), "worlds": worlds})
    out["hash"] = _hash(out["summary"])
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "dev.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    (RESULTS / "examples.json").write_text(json.dumps(_r(examples()), indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    return out


def metric(s: dict, ref: str) -> float:
    cur: Any = s
    for p in ref.split("."):
        cur = cur[p]
    return float(cur)


def check(s: dict, c: dict) -> tuple[bool, float]:
    a = metric(s, c["metric"])
    if "ratio_to" in c:
        b = metric(s, c["ratio_to"])
        v = a / b if b else float("inf")
    elif "minus" in c:
        v = a - metric(s, c["minus"])
    else:
        v = a
    ok = (v >= c["min"] if "min" in c else True) and (v <= c["max"] if "max" in c else True)
    return bool(ok), float(v)


def run_heldout(force: str | None = None) -> dict:
    lock = RESULTS / "heldout.lock"
    if lock.exists() and not force:
        print("Held-out already ran. Pass --force with a reason; it is logged.", file=sys.stderr)
        raise SystemExit(2)
    claims = json.loads((ROOT / "configs" / "claims.json").read_text())
    seeds, worlds = _run("heldout")
    summary = _r(summarise(worlds))
    summary["evals"] = _r(evals("heldout", seeds[0]))
    checked = []
    for c in claims["claims"]:
        ok, v = check(summary, c)
        checked.append({**c, "held": ok, "value": round(v, 6)})
    out = _r({"split": "heldout", "seeds": seeds, "summary": summary, "claims": checked, "worlds": worlds, "claims_hash": _hash(claims)})
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "heldout.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    lock.write_text(f"{date.today().isoformat()} claims {out['claims_hash']}\n")
    log = ROOT / "docs" / "HELDOUT_LOG.md"
    held = sum(c["held"] for c in checked)
    note = f"\n- {date.today().isoformat()}: held-out run, claims {out['claims_hash']}, {held}/{len(checked)} held" + (f" (forced: {force})" if force else "")
    head = "# Held-out log\n\nEvery run of the held-out seeds, newest last. A second run needs `--force` and a reason.\n"
    log.write_text((log.read_text() if log.exists() else head) + note + "\n")
    return out
