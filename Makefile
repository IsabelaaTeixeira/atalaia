.DEFAULT_GOAL := help
BASE := terraform/00-base
LAYERS := $(wildcard terraform/*-*)

# One copy of each provider for every layer. The AWS provider alone takes almost 800 MB.
export TF_PLUGIN_CACHE_DIR := $(CURDIR)/.terraform/plugins

include local/images.mk
PROMETHEUS_IMAGE := prom/prometheus:v3.17.0
SERVICES := docker compose -f local/compose.yaml

.PHONY: help setup check test services-up services-test services-logs services-down base-plan base-apply

help: ## List the commands
	@grep -hE '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

setup: ## Install the checks that run before each commit
	pre-commit install

check: ## Run formatting, secret scanning and Terraform validation
	pre-commit run --all-files
	@mkdir -p $(TF_PLUGIN_CACHE_DIR)
	@for layer in $(LAYERS); do echo "== $$layer"; \
		terraform -chdir=$$layer init -backend=false -input=false >/dev/null && \
		terraform -chdir=$$layer validate || exit 1; done

test: ## Test every Terraform layer without reaching AWS
	@mkdir -p $(TF_PLUGIN_CACHE_DIR)
	@for layer in $(LAYERS); do echo "== $$layer"; \
		terraform -chdir=$$layer init -backend=false -input=false >/dev/null && \
		terraform -chdir=$$layer test || exit 1; done

.PHONY: scan
TRIVY := aquasec/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36

scan: ## Look for insecure settings in Terraform and in the Helm chart
	docker run --rm -v $(CURDIR):/src:ro -w /src $(TRIVY) config --quiet --severity HIGH,CRITICAL \
		--ignorefile .trivyignore.yaml --exit-code 1 --skip-dirs '**/.terraform' \
		--helm-values charts/service/examples/api.yaml .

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

.PHONY: rules-test monitoring-up monitoring-test monitoring-down
MONITORING := $(SERVICES) -f local/monitoring.yaml

monitoring-up: ## Run both services with metrics, traces, logs, alerts and dashboards
	docker image inspect $(PAYMENTS_API_IMAGE) >/dev/null 2>&1 || docker build -t $(PAYMENTS_API_IMAGE) \
		https://github.com/IsabelaaTeixeira/atalaia-payments-api.git#$(PAYMENTS_COMMIT)
	$(MONITORING) up -d --wait
	@echo "Dashboard: http://localhost:3000"

monitoring-test: ## Break the database and follow the failure from the alert to the trace and the logs
	python3 tests/monitoring.py

monitoring-down: ## Stop everything and erase the data
	$(MONITORING) down -v

PROMTOOL := docker run --rm -v $(CURDIR)/observability:/observability:ro -v $(CURDIR)/observability/rules:/rules:ro \
	--entrypoint promtool $(PROMETHEUS_IMAGE)

rules-test: ## Test the alerts against invented failures
	$(PROMTOOL) check rules /rules/slo.yaml /rules/payments.yaml
	$(PROMTOOL) test rules /observability/tests/slo_test.yaml /observability/tests/slow_leak_test.yaml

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

MEMINFO ?= /proc/meminfo

.PHONY: local local-test local-status local-ui local-api local-stop local-start local-down
CLUSTER := k3d-atalaia
KUBECTL := kubectl --context $(CLUSTER)
# Branch of atalaia-gitops that holds the root application.
GITOPS_REVISION ?= main
GITOPS_ROOT := https://raw.githubusercontent.com/IsabelaaTeixeira/atalaia-gitops/$(GITOPS_REVISION)/clusters/local/root.yaml

local: ## Create the local cluster and let Argo CD install the rest from Git
	k3d cluster list atalaia >/dev/null 2>&1 || { $(MAKE) --no-print-directory enough-memory && k3d cluster create --config local/cluster.yaml; }
	helm upgrade --install argocd argo-cd --repo https://argoproj.github.io/argo-helm --version 10.20.14 \
		--kube-context $(CLUSTER) --namespace argocd --create-namespace --values local/argocd-values.yaml --wait --timeout 5m
	$(KUBECTL) apply -f $(GITOPS_ROOT)
	@echo "Argo CD is installing the rest. Follow it with: make local-status"

.PHONY: enough-memory
enough-memory:
	@test -n "$(FORCE)" || ! test -r $(MEMINFO) || awk '/^MemAvailable/ && $$2 < 2621440 { \
		printf "Only %d MB of memory free, and the cluster uses up to 2560 MB. Close some programs, or run it anyway with: make local FORCE=1\n", $$2/1024; exit 1 }' $(MEMINFO)

local-test: ## Check the local cluster: payments, sync with Git, policies and network rules
	python3 tests/local_cluster.py

local-status: ## Show what Argo CD manages and whether it matches Git
	$(KUBECTL) get applications -n argocd
	$(KUBECTL) get pods -A

local-ui: ## Open Argo CD at http://localhost:8090 (user admin)
	@echo "Password: $$($(KUBECTL) get secret -n argocd argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d)"
	$(KUBECTL) port-forward -n argocd service/argocd-server 8090:80

local-api: ## Make payments-api reachable at http://localhost:8080
	$(KUBECTL) port-forward -n payments-dev service/payments-api 8080:8080

local-stop: ## Pause the local cluster and free its memory
	k3d cluster stop atalaia

local-start: ## Resume the local cluster
	k3d cluster start atalaia

local-down: ## Delete the local cluster and everything in it
	k3d cluster delete atalaia
