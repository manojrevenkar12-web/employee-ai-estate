# 4. Threat tiers from scanned scopes, not questionnaires

Status: accepted

## Context

Builders of Rovo Studio agents, Gemini Gems and CrewAI crews describe their agents in a questionnaire. A third of them under-declare, mostly by accident: they forget a connector can write, or that an email inbox is outside input.

## Decision

The threat tier comes from the connector scopes read from the agent's configuration. Only high-risk agents wait for a reviewer, who gets the reasons and the undeclared fields. Every agent passes golden-question evals before each stage: pilot, validated teams, company.

## Consequences

Reviewer hours drop to the agents that need them; risky agents that a questionnaire review lets through are caught.
