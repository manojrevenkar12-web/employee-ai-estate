---
name: add-a-catalogue-app
description: Add an app, an AI tool or a piece of software the service desk may grant or install. Use when tickets keep going to engineers as "app unknown", "tool not reviewed" or "security review" for the same thing.
---

# Add an app, AI tool or software to the catalogue

1. Get the decision in writing first: which departments are entitled, whether the app is sensitive (owner approval), the app owner. Never add an app because tickets ask for it.
2. Apps: add it to the department lists in `configs/world.yml` (`departments.<dept>.apps`), to `sensitive_apps` if it needs an owner's approval, and to `apps` in `configs/platform.yml` so triage can name it.
3. AI tools: add it under `tools` in `configs/world.yml` with its seat price, and to the eligible departments' `tools`.
4. Software: add it to `CATALOGUE["approved"]` in `src/eae/world/company.py`.
5. Add a gateway test in `tests/test_gateway.py` for one allowed and one refused case, then run `uv run pytest -q` and `uv run eae dev`.
