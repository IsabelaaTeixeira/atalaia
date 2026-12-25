# Atalaia

**English** | [Português](README.pt-BR.md)

Internal developer platform with AI-assisted SRE, on AWS and Kubernetes. *Atalaia* is Portuguese for watchtower.

> Work in progress. Current phase: 1, services and continuous integration.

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

Run `make` to see every command.

## Layout

| Path | Contents |
|---|---|
| `terraform/00-base` | Permanent base: remote state, GitHub access through OIDC and budget |
| `local` | Docker Compose environment with both example services |
| `tests` | End-to-end tests |
| `docs/decisions` | Architecture decision records |

The desired state of the clusters lives in a separate repository, `atalaia-gitops`.

## Creating the base on AWS

This step belongs to phase 3. Nothing before it needs an AWS account. It requires your own account and a login with temporary credentials.

1. Copy `terraform/00-base/terraform.tfvars.example` to `terraform.tfvars` and fill it in. Git ignores the file.
2. Run `make base-plan`, read the result, then run `make base-apply`.
3. Copy `backend.tf.example` to `backend.tf`, using the bucket name shown, and run `terraform init -migrate-state` in the same folder.
4. On GitHub, create the variables `AWS_PLAN_ROLE` and `MONTHLY_LIMIT_USD` and the secret `ALERT_EMAIL`.
