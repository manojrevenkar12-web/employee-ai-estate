# 2. One identity per agent, with fixed scopes and a budget

Status: accepted

## Context

Agents that share a service account share every permission, and an audit log that says "the AI did it" helps nobody. Token spend from a looping agent is a real cost.

## Decision

Each agent (triage, resolver, answerer) has its own service account in Google Cloud and its own scope list in `configs/platform.yml`. Only the resolver has write scopes; a hook blocks giving them to the others. The gateway records every call with the identity, the requester and the reason, and refuses calls once an identity's daily token budget is spent.

## Consequences

A compromised or confused triage agent cannot change anything. Each audit line names who asked, which agent acted, and why the gateway allowed it.
