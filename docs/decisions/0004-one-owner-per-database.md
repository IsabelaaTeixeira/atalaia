# 0004. Only payments-api writes to the payments database

- **Status:** accepted
- **Date:** 2026-12-25

## Context

authorizer decides whether a payment is approved, and the result must reach the payment. It could update the table directly or ask payments-api to do it.

## Decision

authorizer calls `PUT /internal/v1/payments/{id}/decision`. That route is served on port 8081, separate from the public port 8080, together with the health probes.

## Alternatives

- **Write to the same database:** fewer network calls, but both services would depend on the same tables, and the rule "a decision is final" would have to exist twice.
- **Reply through a second queue:** tolerates payments-api being down, but adds another queue to follow. The first queue already covers this case, because the message stays there until the decision is saved.

## Consequences

- Only one service needs the database password.
- Port 8081 has no authentication yet. Nothing outside the cluster may reach it, and phase 5 limits which services inside the cluster can.
