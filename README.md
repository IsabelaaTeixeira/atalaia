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

To run the platform on a local Kubernetes, with Argo CD installing everything from [atalaia-gitops](https://github.com/IsabelaaTeixeira/atalaia-gitops):

```bash
make local        # needs about 2 GB of free memory, plus k3d, kubectl and helm
make local-test   # a payment, sync with Git and refused privileges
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
