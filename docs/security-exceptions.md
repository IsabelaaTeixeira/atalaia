# Security exceptions

The pipeline blocks a merge in two cases:

- **Semgrep** finds insecure code.
- **Trivy** finds a HIGH or CRITICAL vulnerability **that already has a fix**, or an insecure infrastructure setting. Vulnerabilities without a fix do not block, because nobody could act on them. They block as soon as the fix is released.

## When a scan blocks your merge

1. **Fix it.** Updating the dependency or the base image is almost always enough.
2. **Remove it.** If the service does not use the component, take it out of the image.
3. **Accept it**, only if the first two are impossible now and the problem cannot be exploited in this service.

## How to accept a risk

Vulnerabilities and settings go in `.trivyignore.yaml`, at the root of the repository:

```yaml
vulnerabilities:
  - id: CVE-2026-00000
    statement: Why it cannot be exploited here, in words that another person can check.
    expired_at: 2027-03-25
```

Code goes in a comment on the same line, always with the name of the rule: `# nosemgrep: rule-name -- reason`.

Rules:

- The reason is required. "False positive" alone is not a reason.
- Every exception expires in at most 90 days. When it expires, the scan blocks again and someone must decide again.
- The exception goes through a pull request, like any other change. Git records who asked and when.
