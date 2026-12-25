# 0009. Network closed by default

- **Status:** accepted
- **Date:** 2026-12-25

## Context

In Kubernetes, any pod can talk to any other by default. A compromised service could reach the database of another team or send data out to the internet.

## Decision

- Every team namespace starts with a rule that blocks everything, in and out.
- The service chart opens what the service declares in `network.allowFrom` and `network.connectTo`. Name resolution is always allowed.
- Rules for what is not a service, such as the database and the queue, live next to them in `atalaia-gitops`.
- The migration has its own rule, created before it. Argo CD runs migrations before applying everything else.

## Consequences

- A forgotten connection appears as `connection refused` or a timeout. The first place to look is `network` in the values of the service.
- A new pod may be refused for an instant, until the rules know its address. Anything that runs once and connects at startup must retry. `payments-api migrate` waits up to 30 seconds.
- The database pods may reach port 6443 anywhere, because CloudNativePG needs the cluster API and its address changes from cluster to cluster.
- On AWS, services will need to reach SQS over the internet or a private endpoint. That rule does not exist yet.
