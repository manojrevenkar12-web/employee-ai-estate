---
name: prepare-an-agent-review
description: Prepare a security reviewer's notes for an employee-built agent in security_review. Use when asked about a high-risk agent in the registry or a POST /v1/agents result with tier high.
---

# Prepare an agent review

1. Read the registry entry: tier, reasons, and `undeclared` (fields where the scanned connector scopes differ from the questionnaire).
2. For each reason, say what data the agent reaches, what it can do with it, who would see the output, and whether any outside text (email, web, tickets) reaches it.
3. Where the builder under-declared, quote both values side by side.
4. Propose the smallest change that lowers the tier: a person-in-the-loop step, a narrower connector scope, a smaller audience, or no external input. Say which reason each change removes.
5. Never approve or promote. Promotion is `POST /v1/agents/{id}/promote` by an IT admin, with a golden-question score of at least 0.75 on 20 questions or more.
