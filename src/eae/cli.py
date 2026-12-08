"""eae dev | heldout [--force REASON] | readme | eval [--candidate-model small_next] | mcp | crew"""

from __future__ import annotations

import argparse
import json
import os
import sys

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="eae")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dev", help="run every design on the dev seeds")
    h = sub.add_parser("heldout", help="run the held-out seeds once, against configs/claims.json")
    h.add_argument("--force", default=None)
    sub.add_parser("readme", help="regenerate README.md and the console data from results/")
    e = sub.add_parser("eval", help="regression gate for a triage model change, on the dev tickets")
    e.add_argument("--model", default="small")
    e.add_argument("--candidate-model", default="small_next")
    sub.add_parser("mcp", help="serve the tool gateway over MCP (stdio)")
    sub.add_parser("crew", help="build the CrewAI crew on Vertex AI from src/eae/crew/*.yaml and print it (needs the crewai extra)")
    a = ap.parse_args(argv)
    if a.cmd == "dev":
        from .lab.run import run_dev

        print(f"dev hash {run_dev()['hash']}")
    elif a.cmd == "heldout":
        from .lab.run import run_heldout

        out = run_heldout(a.force)
        print(f"{sum(c['held'] for c in out['claims'])}/{len(out['claims'])} claims held")
    elif a.cmd == "readme":
        from .lab.report import render

        render()
    elif a.cmd == "eval":
        from .config import lab, platform, world
        from .evals import regression
        from .world.company import make_company
        from .world.tickets import make_tickets

        W, P, L = world(), platform(), lab()
        s0 = L["seeds"]["dev"][0]
        C = make_company(W, "dev", s0)
        tickets = [t for t in make_tickets(W, C, "dev", s0) if t.category != "outage"][: L["eval_tickets"]]
        base = regression.run(tickets, P, a.model)
        cand = regression.run(tickets, P, a.candidate_model)
        res = regression.compare(base, cand, L["regression"]["max_drop"], L["bootstrap"])
        for group in ("fields", "languages"):
            for k, v in res[group].items():
                mark = "REGRESSED" if v["regressed"] else ("improved" if v["improved"] else "")
                print(f"{group[:-1]:8s} {k:18s} {v['baseline']:.3f} -> {v['candidate']:.3f}  [{v['lo']:+.3f}, {v['hi']:+.3f}] {mark}")
        print(json.dumps({"pass": res["pass"], "regressed": res["regressed"], "usd_per_1000": [round(base["usd_per_1000"], 4), round(cand["usd_per_1000"], 4)]}))
        return 0 if res["pass"] else 1
    elif a.cmd == "mcp":
        from .gateway.mcp_server import main as mcp_main

        mcp_main()
    elif a.cmd == "crew":
        from .crew.crewai_app import build

        crew = build()
        print(f"crew with {len(crew.agents)} agents and {len(crew.tasks)} tasks, process {crew.process}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
