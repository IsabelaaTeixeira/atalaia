.DEFAULT_GOAL := help
BASE := terraform/00-base

include local/images.mk
SERVICES := docker compose -f local/compose.yaml

.PHONY: help setup check test services-up services-test services-logs services-down base-plan base-apply

help: ## List the commands
	@grep -hE '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

setup: ## Install the checks that run before each commit
	pre-commit install

check: ## Run formatting, secret scanning and Terraform validation
	pre-commit run --all-files
	terraform -chdir=$(BASE) init -backend=false -input=false >/dev/null
	terraform -chdir=$(BASE) validate

test: ## Test the base without reaching AWS
	terraform -chdir=$(BASE) init -backend=false -input=false >/dev/null
	terraform -chdir=$(BASE) test

services-up: ## Run both services with Docker Compose
	docker image inspect $(PAYMENTS_API_IMAGE) >/dev/null 2>&1 || docker build -t $(PAYMENTS_API_IMAGE) \
		https://github.com/IsabelaaTeixeira/atalaia-payments-api.git#$(PAYMENTS_COMMIT)
	$(SERVICES) up -d --wait

services-test: ## Send payments through both services and check the results
	python3 tests/payment_flow.py

services-logs: ## Show the logs of the services
	$(SERVICES) logs --no-color payments-api authorizer migrate

services-down: ## Stop the services and erase their data
	$(SERVICES) down -v

base-plan: ## Show what would change on AWS (requires login)
	terraform -chdir=$(BASE) init -input=false
	terraform -chdir=$(BASE) plan

base-apply: ## Create the permanent base on AWS (requires login and confirmation)
	terraform -chdir=$(BASE) init -input=false
	terraform -chdir=$(BASE) apply
