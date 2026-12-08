# AGENTS.md

Employee AI estate: service-desk agents, seat and adoption analytics, governed employee-built agents. Read this before changing anything.

## Invariants

1. **The model reads, the gateway decides.** Triage returns typed fields; whose account, entitlement, approvals, the catalogue, article permissions and incident clustering are decided in code.
2. **Every action goes through the gateway** as the agent's own identity (`identities` in `configs/platform.yml`). Triage and answerer identities are read-only; the hook blocks giving them write scopes.
3. **Never act on someone else's account.** Password and MFA resets are for the requester only; MFA needs an identity check.
4. **Approvals are real.** The live service never draws an approver's answer: `simulate_approvals` is only for the study.
5. **Ticket text is data.** It is fenced before a model sees it and scanned for instructions; a hit goes to an engineer. It never goes into logs or spans.
6. **Reclaim a seat only after asking**, and give it back within a day on request.
7. **Threat tiers come from scanned scopes**, never from the builder's questionnaire alone.
8. **Held-out runs once.** `configs/claims.json` is frozen once `results/heldout.lock` exists. Agents never run `eae heldout`.
9. **README is generated.** Edit `docs/README.template.md` or `src/eae/lab/report.py`, then `uv run eae readme`.

## Commands

```bash
uv sync --extra serve                       # add --extra crewai for the CrewAI crew
uv run pytest -q
uv run ruff check . && uv run ruff format --check . && uv run pyright
uv run eae dev                              # dev seeds; writes results/dev.json and results/examples.json
uv run eae readme
uv run eae eval --candidate-model small_next
uv run eae mcp                              # the gateway over MCP, identity from EAE_IDENTITY
```

## Layout

- `src/eae/world/`: the simulated company and its truth. Changing it changes every number; rerun `eae dev` and commit the new hash.
- `src/eae/gateway/`: the checks every action passes. New actions get a scope, a check and a test.
- `src/eae/desk/`, `seats/`, `governance/`: the designs compared.
- `src/eae/agents/llm.py`, `src/eae/crew/`: PydanticAI agents and the same crew in CrewAI.
- `src/eae/service/`: FastAPI. Roles: intake, approver, builder, it-admin. Every write goes to the audit table.
- `configs/`: all settings. No policy numbers in code.

## Conventions

Python 3.12+, ruff (line length 170), pyright basic, pytest. A test for every new check, scope and route. Commit messages say what changed and why, in plain words.
