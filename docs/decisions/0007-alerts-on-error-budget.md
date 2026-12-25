# 0007. Alerts on the error budget

- **Status:** accepted
- **Date:** 2026-12-25

## Context

An alert for each cause, such as high CPU or a restarted pod, wakes people for things that customers do not notice, and stays silent about failures that nobody predicted. Alerts should follow what customers feel.

## Decision

Three objectives over 30 days:

| Objective | Target | Allowed in 30 days |
|---|---|---|
| Public requests that do not fail on our side | 99.9% | 43 minutes of total failure |
| Public requests answered within 250 ms | 99% | 1 in 100 |
| Payments picked up within 10 s | 99% | 1 in 100 |

An alert fires according to how fast the budget is being spent, always in two windows. The long one proves that it matters, and the short one makes the alert stop soon after the problem ends.

| Windows | Speed | Budget spent by then | Action |
|---|---|---|---|
| 1 h and 5 min | 14.4x | 2% | Call someone |
| 6 h and 30 min | 6x | 5% | Call someone |
| 1 day and 2 h | 3x | 10% | Ticket |
| 3 days and 6 h | 1x | 10% | Ticket |

These numbers come from the [Google SRE workbook](https://sre.google/workbook/alerting-on-slos/).

Objectives only see requests that happened. Two more alerts cover silence: `PaymentsStuck`, when a payment waits too long for a decision, and `PaymentsUnknown`, when the service stops reporting.

Alertmanager groups alerts by service and hides the ones that another already explains. One failure sends one notification.

## Consequences

- With little traffic, a single error can call someone. Acceptable in a laboratory. A real low-traffic service would need a minimum number of requests.
- `rate()` ignores the first value of a new counter, so the first errors of an outage would be lost. Two settings solve it together, and both are still experimental: Prometheus uses the start time of each series (`st-storage`, `use-start-timestamps`), and the Go SDK reports it (`OTEL_GO_X_PER_SERIES_START_TIMESTAMPS`). Without the second, the start time is that of the process, and the problem only seems solved while the process is new.
- The alert rules have tests with invented failures, and `make monitoring-test` breaks the database for real.
- Logs were left out of this decision. See [0010](0010-logs-from-standard-output.md).
