# 5. No ticket text in logs or spans

Status: accepted

## Context

Tickets carry personal data and, sometimes, instructions planted for an AI. Logs and traces are kept longer and read by more people than tickets.

## Decision

Logs carry the ticket id, route and flags. Span attributes carry categories, decisions and counts, never text or another person's email. A hook blocks new log calls that write a ticket's text.

## Consequences

Debugging a ticket means opening it in the service, with its access control and audit.
