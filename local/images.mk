# Images used by local/compose.yaml, fixed by commit. Override them to try a local build:
#   make services-up PAYMENTS_API_IMAGE=payments-api:dev AUTHORIZER_IMAGE=authorizer:dev
PAYMENTS_COMMIT := 9d00cfd6e9f51d40bc7d84f34b91f3726430a0ae
AUTHORIZER_COMMIT := dfc99ef8519ad65ed7baca44c5127af3e2b3c92d
export PAYMENTS_API_IMAGE ?= ghcr.io/isabelaateixeira/atalaia-payments-api:$(PAYMENTS_COMMIT)
export AUTHORIZER_IMAGE ?= ghcr.io/isabelaateixeira/atalaia-authorizer:$(AUTHORIZER_COMMIT)
