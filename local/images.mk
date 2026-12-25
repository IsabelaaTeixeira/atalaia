# Images used by local/compose.yaml, fixed by commit. Override them to try a local build:
#   make services-up PAYMENTS_API_IMAGE=payments-api:dev AUTHORIZER_IMAGE=authorizer:dev
export AUTHORIZER_IMAGE ?= ghcr.io/isabelaateixeira/atalaia-authorizer:efe2dc06b4e1042395b1f239db7692f7ac1a3662

# payments-api has no published image yet, so `make services-up` builds this commit.
PAYMENTS_COMMIT := 668b6a25fb40dd54abf3cdf832e2fec0b931e74e
export PAYMENTS_API_IMAGE ?= payments-api:$(PAYMENTS_COMMIT)
