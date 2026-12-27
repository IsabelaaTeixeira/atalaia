# 0008. Scan and sign images in the shared pipeline

- **Status:** accepted
- **Date:** 2026-12-25

## Context

The cluster must run only images that came from our pipeline and have no known serious vulnerability. Each team configuring this by itself would leave gaps.

## Decision

- Everything lives in the shared pipeline. A service gets it by updating one line.
- The pipeline builds once, scans that image and publishes the same one.
- Only HIGH and CRITICAL vulnerabilities with a fix available block the merge. `docs/security-exceptions.md` describes exceptions, which expire.
- Images are signed with Cosign without a fixed key. GitHub proves the identity of the workflow, and Sigstore issues a certificate valid for minutes. The cluster demands three things from the signature: the shared pipeline, one of our service repositories and its `main` branch. The pipeline alone would not be enough, because it is public and anyone can call it from another repository.
- Trivy also produces the SBOM. The plan mentioned Syft, but a second tool would add nothing here.
- Scanners run as containers fixed by digest, not as actions, so they never receive the token of the job.

## Consequences

- Services must grant `id-token: write` to the pipeline.
- Signatures go to a public log (Rekor), with the name of the repository and of the workflow. Acceptable, because the repositories are public.
- The cluster needs the registry and Sigstore to start a new pod. If they are away, running pods go on, but new ones wait.
- Services must point to a commit of the pipeline that is in `main`. GitHub refuses one that only existed in a deleted branch.
- The rules of Semgrep come from its registry and may change without notice. A merge may be blocked by a new rule.
