# 1. The model reads, the gateway decides

Status: accepted

## Context

A service-desk agent with every tool attached does what the ticket says. In the dev study the one-agent design took about 260 wrong actions per 1,000 tickets: it granted apps to people not entitled to them, reset MFA without an identity check, quoted restricted articles and closed hardware tickets it could not fix. It read most tickets correctly; it could not know the company's rules.

## Decision

The triage agent returns typed fields (category, whose account, app, tool, software). Code decides what may happen, and every action is checked again by the gateway against the directory, entitlements, approvals, the catalogue and article permissions before it runs.

## Consequences

New actions are a scope, a check and a test, not a prompt change. The model can be swapped (Gemini on Vertex AI, or any PydanticAI model) without touching the rules.
