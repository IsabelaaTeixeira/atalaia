# 0006. EKS without paid leftovers

- **Status:** accepted, not applied yet
- **Date:** 2026-12-25

## Context

The cluster is created and destroyed often, and the budget is limited to AWS credits. Several defaults of the Terraform module suit a permanent cluster, but cost money or leave something behind in this one.

## Decision

| Setting | Choice | Reason |
|---|---|---|
| Upgrade policy | `STANDARD` | The EKS default moves old versions to extended support, which costs US$ 0.60 per hour instead of 0.10 |
| Customer KMS key | None | EKS already encrypts its data. A deleted key stays pending for at least 7 days, one more after each cycle |
| Control plane logs | Off | CloudWatch charges by volume |
| NAT gateway | One | One per zone is an option for production |
| S3 traffic | Gateway endpoint | Free, and avoids the NAT gateway for logs, traces and image layers kept in S3 |
| Cluster API | Limited to `admin_cidrs` | Ranges wider than /24 are refused |
| Fixed nodes | Two `t3.large` | Only for what must run before Karpenter, which creates every other node |

The layers find each other by tags, not by reading each other's state.

## Consequences

- If the zone of the NAT gateway fails, the other zones lose access to the internet. Accepted in a laboratory.
- Without control plane logs there is no audit trail of who called the cluster API.
- Someone with a changing home address must update `admin_cidrs`.
- The offline tests check our choices, not whether AWS accepts them. Only the first `apply` proves that.
