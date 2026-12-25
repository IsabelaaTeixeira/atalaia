# Atalaia

**English** | [Português](README.pt-BR.md)

Internal developer platform with AI-assisted SRE, on AWS and Kubernetes. *Atalaia* is Portuguese for watchtower.

> Work in progress. Current phase: 4, observability, running locally. Nothing runs on AWS yet.

## How the AI helps

> Planned for phase 9. The alerts, traces and runbooks that it will read already exist.

An AI agent investigates problems from two sources. A person approves everything it proposes.

- **An alert fires.** The agent reads metrics, logs and traces, writes the probable cause with links to the evidence, and proposes a fix as a pull request.
- **A customer opens a ticket.** Many problems trigger no alert. The agent separates technical failures from questions, compares the complaint with the telemetry, and fills in the incident report by itself.

The ticket flow has two separate human checks:

```mermaid
flowchart LR
  ticket[Customer ticket] --> triage[AI sorts and groups]
  triage --> report[AI fills in the report]
  report --> first{"Developer: is this<br>the real problem?"}
  first -->|no| report
  first -->|yes| fix[AI opens a pull request with a test]
  fix --> second{"Developer: is this<br>the right fix?"}
  second -->|yes| release[Normal release path]
```

With a single check, a well-written fix for the wrong problem could pass. The agent can read, but has no permission to change the cluster, read secrets, or approve its own pull requests.

## Getting started

Requirements: `terraform` 1.11 or newer, `pre-commit` and `make`.

```bash
make setup   # installs the commit checks
make check   # formatting, secrets and validation
make test    # tests the infrastructure without reaching AWS
```

To see a payment go through both example services, with Docker running:

```bash
make services-up     # about 250 MB of memory
make services-test   # approval, refusal, retry, tracing and a queue outage
make services-down
```

To see metrics, traces, logs, alerts and the dashboard, which need about 700 MB of memory in total:

```bash
make monitoring-up     # dashboard at http://localhost:3000
make monitoring-test   # breaks the database and follows the failure from the alert to the trace and the logs
make monitoring-down
```

To run the platform on a local Kubernetes, with Argo CD installing everything from [atalaia-gitops](https://github.com/IsabelaaTeixeira/atalaia-gitops):

```bash
make local        # needs 2.5 GB of free memory, plus k3d, kubectl and helm
make local-test   # a payment, sync with Git, policies and network rules
make local-stop   # frees the memory; make local-start resumes
```

Run `make` to see every command.

## Layout

| Path | Contents |
|---|---|
| `terraform/00-base` | Permanent base: remote state, GitHub access through OIDC and budget |
| `terraform/10-network` | Temporary network: three zones, private nodes, one NAT gateway |
| `terraform/20-cluster` | Temporary EKS cluster with Karpenter. Written and tested offline, not applied yet |
| `local` | Local environments: Docker Compose with both example services, and a Kubernetes cluster |
| `observability` | Objectives, alerts and their tests, and the dashboard. See the [runbooks](docs/runbooks) |
| `tests` | End-to-end tests |
| `charts/service` | Helm chart used by every service. See its [examples](charts/service/examples) |
| `docs/decisions` | Architecture decision records |

The desired state of the clusters lives in a separate repository, `atalaia-gitops`.

## Creating the base on AWS

This step belongs to phase 3. Nothing before it needs an AWS account. It requires your own account and a login with temporary credentials.

1. Copy `terraform/00-base/terraform.tfvars.example` to `terraform.tfvars` and fill it in. Git ignores the file.
2. Run `make base-plan`, read the result, then run `make base-apply`.
3. Copy `backend.tf.example` to `backend.tf`, using the bucket name shown, and run `terraform init -migrate-state` in the same folder.
4. On GitHub, create the variables `AWS_PLAN_ROLE` and `MONTHLY_LIMIT_USD` and the secret `ALERT_EMAIL`.
