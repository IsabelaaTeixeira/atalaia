# Payments unknown

**Alert:** `PaymentsUnknown`. `payments-api` has not reported its pending payments for more than 5 minutes. Every other alert depends on these reports, so their silence proves nothing now.

## Investigate

1. Does the service answer? Call `/readyz` on its internal port, 8081.
   - **No answer:** it is down. See its state and its latest logs.
   - **Error:** it cannot reach the database. Search the logs for `pending age not measured`.
   - **Answers normally:** the service is fine and the telemetry is broken. Go to step 2.
2. Are other services reporting? If none is, the collector or Prometheus is the problem.

## Stop the damage

- Service or database down: follow [Error budget burn](error-budget-burn.md).
- Telemetry broken: customers are not affected, but nobody would notice a failure. Treat it as urgent, and call `/v1/payments` by hand from time to time until it is fixed.
