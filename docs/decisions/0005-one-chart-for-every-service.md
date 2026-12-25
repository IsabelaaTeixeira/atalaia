# 0005. One Helm chart for every service

- **Status:** accepted
- **Date:** 2026-12-25

## Context

Every service needs the same Kubernetes resources, with small differences. If each team wrote its own, the security settings would drift apart, and a platform fix would need one change per service.

## Decision

`charts/service` is the only chart. A service supplies a short values file. The chart decides everything a team should not have to think about: no root, read-only file system, no access to the cluster API, memory limit, owner label and updates without losing capacity.

A JSON schema refuses unknown options, a missing team, and moving tags such as `latest`.

## Alternatives

- **One chart per service:** more freedom, but the drift described above.
- **Plain manifests with Kustomize:** no template language, but patches get hard to follow when options combine.

## Consequences

- A change in the chart reaches every service, so it has its own tests and each environment pins the version it uses.
- A service with an unusual need requires a change in the chart. That is intended: the need gets reviewed once and serves everyone.
