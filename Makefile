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
