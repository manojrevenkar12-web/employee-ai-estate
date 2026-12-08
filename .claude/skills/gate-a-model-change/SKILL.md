---
name: gate-a-model-change
description: Decide whether a triage model or prompt change can ship. Use before merging any change to configs/platform.yml models, default_model, escalation_model or confidence_floor, or to the triage instructions in src/eae/agents/llm.py.
---

# Gate a model or prompt change

1. Add the candidate as a new model profile in `configs/platform.yml`; never edit one that has shipped.
2. Run `uv run eae eval --model <current> --candidate-model <new>`.
3. Read every field and every language row. The change ships only if the command exits 0: no field and no language dropped by more than `regression.max_drop` with its 95% interval below zero.
4. If something regressed, report the field or language, the before and after numbers, and three ticket ids where it went wrong. Do not loosen `max_drop`, drop a language, or average languages together to make it pass.
5. If it passes, change `default_model`, run `uv run eae dev` and `uv run eae readme`, and paste the eval output into the pull request.
