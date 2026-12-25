# 0003. Send queue messages through a transactional outbox

- **Status:** accepted
- **Date:** 2026-12-25

## Context

payments-api must store a payment in PostgreSQL and announce it on SQS. No transaction covers both. If the service stops between the two steps, a payment could be stored and never authorized, or authorized without being stored.

## Decision

The payment and its message are written to PostgreSQL in the same transaction. A loop inside payments-api sends the stored messages to SQS and deletes each one after SQS confirms it.

## Alternatives

- **Send right after storing:** simpler, but loses messages when the service stops at the wrong moment or the queue is down.
- **Change data capture with Debezium:** no loop in the service, but adds Kafka Connect or a similar component to operate.

## Consequences

- Payments are accepted even while the queue is down. `tests/payment_flow.py` proves it.
- A message can be sent twice, so the decision endpoint accepts a repeated decision.
- Each message is sent on its own. If volume grows, sending in batches is the first improvement.
