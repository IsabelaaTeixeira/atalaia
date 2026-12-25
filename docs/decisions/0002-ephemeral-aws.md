# 0002. Ephemeral AWS environment

- **Status:** accepted
- **Date:** 2026-12-24

## Context

The development computer has 7 GB of RAM and cannot hold the full platform. Keeping an EKS cluster running all month is expensive for a portfolio project.

## Decision

Split the infrastructure in two parts:

- **Permanent (`terraform/00-base`):** Terraform state, GitHub access and budget. Cost close to zero.
- **Ephemeral (network and cluster):** created and destroyed by command, with automatic destruction at night.

Daily development uses a lightweight local cluster, one piece at a time.

## Alternatives

- **EKS always on:** simpler, but much more expensive.
- **Virtual machine with k3s:** cheaper, but does not demonstrate EKS, Karpenter or IAM.

## Consequences

- Everything must be code, because nothing survives a manual rebuild.
- Data that must last stays outside the cluster, in S3.
- Destruction must first remove the resources created by the cluster itself, so no orphans keep costing money.
