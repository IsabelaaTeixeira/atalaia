.DEFAULT_GOAL := help
BASE := terraform/00-base

.PHONY: help setup check test base-plan base-apply

help: ## List the commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

setup: ## Install the checks that run before each commit
	pre-commit install

check: ## Run formatting, secret scanning and Terraform validation
	pre-commit run --all-files
	terraform -chdir=$(BASE) init -backend=false -input=false >/dev/null
	terraform -chdir=$(BASE) validate

test: ## Test the base without reaching AWS
	terraform -chdir=$(BASE) init -backend=false -input=false >/dev/null
	terraform -chdir=$(BASE) test

base-plan: ## Show what would change on AWS (requires login)
	terraform -chdir=$(BASE) init -input=false
	terraform -chdir=$(BASE) plan

base-apply: ## Create the permanent base on AWS (requires login and confirmation)
	terraform -chdir=$(BASE) init -input=false
	terraform -chdir=$(BASE) apply

.PHONY: chart-test
KUBECONFORM := docker run --rm -i ghcr.io/yannh/kubeconform:v0.8.0 -strict -summary -kubernetes-version 1.36.0 \
	-schema-location default \
	-schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json'

chart-test: ## Test the Helm chart and validate its examples
	uv run -q --no-project --with pyyaml==6.0.3 python charts/service/tests/test_chart.py
	helm lint --strict charts/service --values charts/service/examples/api.yaml
	@for example in charts/service/examples/*.yaml; do \
		echo "$$example"; helm template example charts/service --values $$example | $(KUBECONFORM) || exit 1; \
	done
