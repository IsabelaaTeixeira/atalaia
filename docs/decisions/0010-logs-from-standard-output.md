# 0010. Logs from standard output

- **Status:** accepted
- **Date:** 2026-12-25

## Context

Metrics show that something is wrong and traces show where. The full error message, and what a service does outside of any request, are only in the logs. They were readable one container at a time.

## Decision

- Services only write to standard output, one JSON object per line. They do not know where the logs go, and they do not need a library for it.
- The environment collects the lines. In Docker Compose, the `fluentd` log driver sends them to the OpenTelemetry Collector, which sends them to Loki. In the cluster, the collector will read the files of each node.
- Loki indexes only the service and the environment. The payment and the trace are metadata: searchable, but not part of the index.
- A trace links to its logs, and a log line links to its trace.

## Alternatives

- **Sending logs from the services with OpenTelemetry.** One path for everything and no parsing. But each service would need the library and its configuration, and the last lines before a crash, the most useful ones, could be lost in its memory.
- **Indexing the payment.** Every payment would create a new stream, and Loki becomes slow and expensive that way.

## Consequences

- If the collector stops, payments go on and the lines wait in memory. Without `fluentd-request-ack`, the first lines after a restart were lost without any warning. `make monitoring-test` covers this.
- Lines that wait in memory are lost if the Docker daemon also stops. `docker logs` still has them.
- Delivery with confirmation may repeat a line.
