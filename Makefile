# DJ Piggvar – vanliga kommandon (quickstart.md). Kör `make help` för en lista.
.PHONY: help install check lint typecheck arkitektur arkitekturmatt arkitekturbaslinje arkitekturgrind spar test sajttest build dev e2e lighthouse synth validera

INNEHALL ?= ogonblicksbild

# Biome och tsc hämtas aldrig från registret (T228), till skillnad från lhci och aws-cdk:
# utan node_modules stannar målet med ett tydligt fel, i stället för att npm hämtar ett
# paket med samma namn från registret.
KRAV_NODE_MODULES = @test -d node_modules || { echo 'node_modules saknas: kör npm ci' >&2; exit 1; }

help:  ## Visa kommandona
	@grep -E '^[a-z]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-16s %s\n", $$1, $$2}'

install:  ## Installera Python- och Node-beroenden och Chromium, Firefox och WebKit för Playwright
	uv sync
	npm ci
	uv run playwright install chromium firefox webkit

lint:  ## ruff och Biome
	uv run ruff check .
	uv run ruff format --check .
	$(KRAV_NODE_MODULES)
	npx --no-install biome check frontend/src

typecheck:  ## mypy --strict och tsc
	uv run mypy
	$(KRAV_NODE_MODULES)
	npx --no-install tsc -p frontend/tsconfig.json --noEmit

arkitektur:  ## Arkitekturkontrollen (constitution VIII)
	uv run lint-imports

# Scenariot till `make spar` står som ett mål efter `spar`, till exempel `make spar us2_s1`.
# Det tas ur målen och får ett tomt recept, så att make inte försöker bygga det (T275).
ifeq (spar,$(firstword $(MAKECMDGOALS)))
  SCENARIO := $(wordlist 2,$(words $(MAKECMDGOALS)),$(MAKECMDGOALS))
  $(eval $(SCENARIO):;@:)
endif

# Rapporten skrivs till stdout (research R42 punkt 9).
arkitekturmatt:  ## Arkitekturmåtten som JSON: beroenden, cykler, dubbletter och historik
	$(KRAV_NODE_MODULES)
	@uv run python scripts/arkitekturmatt.py

# Skriptet läser trösklarna i baslinjen innan det skriver den, så de behålls (T281).
arkitekturbaslinje:  ## Skriv måtten till baslinjen, med trösklarna kvar (motivera i PR:en)
	$(KRAV_NODE_MODULES)
	uv run python scripts/arkitekturmatt.py --skriv-baslinjen

arkitekturgrind:  ## Jämför arkitekturmåtten med config/arkitektur-baslinje.json (research R42)
	$(KRAV_NODE_MODULES)
	uv run python scripts/arkitekturgrind.py

spar:  ## Anropen mellan kontexterna när ett scenarios tester körs: make spar us2_s1
	@uv run python scripts/spar.py $(SCENARIO)

validera:  ## Validera konfigurationen (prisregler, företagsuppgifter, text-id)
	uv run python -m djpiggvar.ingangar.validera

test:  ## Enhets-, integrations- och arkitekturtester med grentäckning
	uv run pytest tests/unit tests/integration tests/arkitektur tests/infra tests/innehall --cov --cov-report=term-missing
	uv run coverage report --include='src/djpiggvar/prissattning/doman/*' --fail-under=100  # T165

build:  ## Bygg dist/ (INNEHALL=ogonblicksbild|sanity)
	uv run python -m djpiggvar.ingangar.bygg --innehall $(INNEHALL)

sajttest: build  ## Tester av den byggda sajten
	uv run pytest tests/sajt

check: lint typecheck arkitektur arkitekturgrind validera test sajttest  ## Allt som CI kör, utom e2e och Lighthouse

dev: build  ## Lokal server på http://localhost:8000 med API och utkorg för mejl
	uv run python -m djpiggvar.ingangar.dev_server

e2e: build  ## End-to-end-tester i Chromium och Firefox (mobilen i Chromium och WebKit) mot den lokala servern
	uv run pytest tests/e2e

lighthouse: build  ## Lighthouse CI på dist/
	npx --yes @lhci/cli@0.14.0 autorun

synth:  ## cdk synth för alla stackar
	cd infra && npx --yes aws-cdk@2 synth --app "uv run python app.py" --quiet
