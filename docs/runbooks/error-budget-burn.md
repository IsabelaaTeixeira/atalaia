# Error budget burn

**Alerts:** `ErrorBudgetBurn` (call someone now), `ErrorBudgetSlowBurn` (look at it during the week).

An objective allows a few errors. This alert means that they are happening much faster than allowed. The `slo` label says which objective: `payments-api-availability`, `payments-api-latency` or `payment-queue-time`.

## What customers see

| Objective | Effect |
|---|---|
| Availability | Payments are refused with an error. The client may retry safely with the same `Idempotency-Key` |
| Latency | Payments work, but slowly |
| Queue time | Payments are accepted, but stay pending |

## Investigate

1. Open the dashboard in the alert. In **Speed of budget use**, see when it started.
2. Did a deployment happen just before? In `atalaia-gitops`, read the latest commits of `services/<service>`. If so, go straight to **Stop the damage**.
3. In **Recent errors**, open a trace. The first red step from the bottom up is the cause. Examples:
   - `connect` or `pool.acquire`: the database does not answer.
   - `send`: the queue does not answer. Payments are still accepted and wait in the outbox.
4. From the trace, open the logs of the same request. The `error` field has the full message. **Recent warnings and errors in the logs** shows what the services wrote outside of any request.
5. For latency, select a dot at the top of **Response time**. It opens the trace of that slow request.

## Stop the damage

- **Started with a deployment:** revert the commit in `atalaia-gitops` through a pull request. Investigate afterwards.
- **Database unavailable:** check it before touching the service. Restarting `payments-api` does not help, since it reconnects on its own.
- **Queue time only:** the authorizer is not keeping up. Raise its replicas in `atalaia-gitops`.

## Confirm that it ended

The alert stops up to 5 minutes after the errors end, or up to 30 minutes after a long failure. If `ErrorBudgetSlowBurn` appears next, that is expected: the budget spent does not come back. It only records it.

## False alarms

With very little traffic, a single error is a large share. Compare with **Requests per second** before acting.
