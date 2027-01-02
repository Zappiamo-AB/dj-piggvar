# DJ Piggvar – vanliga kommandon (quickstart.md). Kör `make help` för en lista.
.PHONY: help install check check-dok lint typecheck arkitektur arkitekturmatt arkitekturbaslinje arkitekturgrind spar test test-sanity sajttest tackning tackningsgrind tackningsbaslinje kravmatris kravmatrisgrind kravmatrisbaslinje build dev e2e lighthouse synth validera

INNEHALL ?= ogonblicksbild

# Täckningsdata per testnivå, `.tackning/<niva>.coverage`, som `make tackning`,
# `make tackningsgrind` och `make kravmatris` läser (research R43 punkt 1, 4 och 8). Varje nivå
# körs för sig, så att rapporten kan visa nivåerna var för sig. `--cov-context=test` sparar
# vilket test som körde varje rad. Underprocesserna mäts med `patch = ["subprocess"]` i
# pyproject.toml, och deras data slås ihop med nivåns när pytest är klar.
TACKNINGSDATA = $(CURDIR)/.tackning
MED_TACKNING = --cov --cov-context=test --cov-report=
MAKE_TEST_NIVAER = unit integration arkitektur infra innehall

# Biome, tsc, Sanitys kommando, CDK-klienten och Lighthouse CI hämtas aldrig från registret (T228,
# T313, T376, research R57 punkt 4): utan node_modules stannar målet med ett tydligt fel, i stället
# för att npm hämtar ett paket med samma namn från registret.
KRAV_NODE_MODULES = @test -d node_modules || { echo 'node_modules saknas: kör npm ci' >&2; exit 1; }
# Sanity Studio i cms/ har egna npm-paket med egen lockfil (research R17). tsc behöver dem för
# att pröva typerna i cms/, `sanity schema validate` kontrollerar schemat där (T376), och
# tests/innehall kör kommandot validera där.
KRAV_CMS_NODE_MODULES = @test -d cms/node_modules || { echo 'cms/node_modules saknas: kör npm ci --prefix cms' >&2; exit 1; }

# Lighthouse mäter i Playwrights Chromium, samma webbläsare som i CI (T097).
PLAYWRIGHTS_CHROMIUM = uv run python -c 'from playwright.sync_api import sync_playwright; p = sync_playwright().start(); print(p.chromium.executable_path); p.stop()'

help:  ## Visa kommandona
	@grep -E '^[a-z0-9-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-18s %s\n", $$1, $$2}'

install:  ## Installera Python- och Node-beroenden (också Studio i cms/) och Chromium, Firefox och WebKit för Playwright
	uv sync
	npm ci
	npm ci --prefix cms
	uv run playwright install chromium firefox webkit

lint:  ## ruff och Biome
	uv run ruff check .
	uv run ruff format --check .
	$(KRAV_NODE_MODULES)
	npx --no-install biome check frontend/src cms

typecheck:  ## mypy --strict, tsc och kontrollen av Studios schema
	uv run mypy
	$(KRAV_NODE_MODULES)
	npx --no-install tsc -p frontend/tsconfig.json --noEmit
	$(KRAV_CMS_NODE_MODULES)
	npx --no-install tsc -p cms/tsconfig.json --noEmit
	cd cms && npx --no-install sanity schema validate

arkitektur:  ## Arkitekturkontrollen (constitution VIII)
	uv run lint-imports

# Specen och scenariot till `make spar` står som mål efter `spar`, till exempel `make spar us2_s1`
# eller `make spar 002 us4_s1` (T291).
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

spar:  ## Anropen mellan kontexterna i ett scenarios tester: make spar [<spec>] us2_s1
	@uv run python scripts/spar.py $(SCENARIO)

validera:  ## Validera konfigurationen (prisregler, företagsuppgifter, text-id)
	uv run python -m djpiggvar.ingangar.validera

# Enhets- och arkitekturtesterna körs på alla kärnor med pytest-xdist (`-n auto`, T324,
# research R47 punkt 1). De andra nivåerna blir inte snabbare parallellt och körs i följd.
test:  ## Enhets-, integrations- och arkitekturtester med grentäckning
	@mkdir -p $(TACKNINGSDATA)
	@status=0; \
	COVERAGE_FILE=$(TACKNINGSDATA)/unit.coverage uv run pytest tests/unit -n auto $(MED_TACKNING) || status=1; \
	COVERAGE_FILE=$(TACKNINGSDATA)/integration.coverage uv run pytest tests/integration $(MED_TACKNING) || status=1; \
	COVERAGE_FILE=$(TACKNINGSDATA)/arkitektur.coverage uv run pytest tests/arkitektur -n auto $(MED_TACKNING) || status=1; \
	COVERAGE_FILE=$(TACKNINGSDATA)/infra.coverage uv run pytest tests/infra $(MED_TACKNING) || status=1; \
	COVERAGE_FILE=$(TACKNINGSDATA)/innehall.coverage uv run pytest tests/innehall $(MED_TACKNING) || status=1; \
	exit $$status
	uv run coverage combine --keep --data-file=.coverage $(foreach niva,$(MAKE_TEST_NIVAER),$(TACKNINGSDATA)/$(niva).coverage)
	uv run coverage report --data-file=.coverage
	uv run coverage report --data-file=.coverage --include='src/djpiggvar/prissattning/doman/*' --fail-under=100  # T165

# Testerna mot testprojektet i Sanity (research R31, T157) ingår inte i `make test` eller
# `make check`, eftersom de går mot nätet. Utan SANITY_PROJEKT_ID och SANITY_TEST_TOKEN hoppar
# de över sig själva.
test-sanity:  ## Tester mot testprojektet i Sanity (kräver SANITY_PROJEKT_ID och SANITY_TEST_TOKEN)
	uv run pytest tests/sanity

build:  ## Bygg dist/ (INNEHALL=ogonblicksbild|sanity)
	uv run python -m djpiggvar.ingangar.bygg --innehall $(INNEHALL)

sajttest: build  ## Tester av den byggda sajten, med täckning (research R43 punkt 1)
	@mkdir -p $(TACKNINGSDATA)
	COVERAGE_FILE=$(TACKNINGSDATA)/sajt.coverage uv run pytest tests/sajt $(MED_TACKNING)

tackning:  ## Täckningen per testnivå och totalt, efter make test och make sajttest (R43)
	@uv run python scripts/tackning.py

tackningsgrind:  ## Jämför den totala täckningen med config/tackning-baslinje.json (R43)
	uv run python scripts/tackningsgrind.py

tackningsbaslinje:  ## Skriv den totala täckningen till baslinjen (motivera i PR:en)
	uv run python scripts/tackning.py --skriv-baslinjen

kravmatris:  ## Scenarier och FR-krav med tester, bevis, luckor och avvikelser (R43)
	@uv run python scripts/kravmatris.py

kravmatrisgrind:  ## Avvikelser och luckor utanför config/kravmatris-baslinje.json fäller (R43)
	uv run python scripts/kravmatrisgrind.py

kravmatrisbaslinje:  ## Skriv dagens luckor i kravmatrisen till baslinjen (motivera i PR:en)
	uv run python scripts/kravmatris.py --skriv-baslinjen

check: lint typecheck arkitektur arkitekturgrind kravmatrisgrind validera test sajttest tackningsgrind  ## Allt som CI kör, utom e2e och Lighthouse

# För ändringar som bara rör specs/, docs/ och CLAUDE.md, samma gräns som för förgranskningen
# (T325, research R47 punkt 2). Testet för unika uppgifts-id fångar ett id som redan är taget
# i en annan spec, och kontrollen av research-numren ett nummer som redan är taget (T328).
# Arkitekturgrinden läser tasks.md för att se om ett undantag har gått ut. CI kör bara det här målet
# när en push bara ändrar dokument sedan PR:ens senaste gröna commit (T466, research R66 punkt 3).
check-dok: lint kravmatrisgrind arkitekturgrind  ## Lint, kravmatrisgrind, arkitekturgrind, unika uppgifts-id och unika research-nummer, för ändringar som bara rör dokument
	uv run pytest tests/unit/test_uppgifter.py::test_uppgifts_id_ar_unika_i_alla_specar tests/unit/test_researchnummer.py::test_researchnummer_ar_unika_i_alla_specar

dev: build  ## Lokal server på http://localhost:8000 med API och utkorg för mejl
	uv run python -m djpiggvar.ingangar.dev_server

e2e: build  ## End-to-end-tester i Chromium och Firefox (mobilen i Chromium och WebKit) mot den lokala servern. E2E_URVAL="not webkit" väljer tester med pytest -k
	@mkdir -p $(TACKNINGSDATA)
	COVERAGE_FILE=$(TACKNINGSDATA)/e2e.coverage uv run pytest tests/e2e $(MED_TACKNING) $(if $(E2E_URVAL),-k "$(E2E_URVAL)")

lighthouse: build  ## Lighthouse CI på alla sidor i dist/ i mobilprofilen, minst 95 i varje kategori
	$(KRAV_NODE_MODULES)
	CHROME_PATH="$$($(PLAYWRIGHTS_CHROMIUM))" npx --no-install lhci autorun

synth:  ## cdk synth för alla stackar
	$(KRAV_NODE_MODULES)
	cd infra && npx --no-install cdk synth --app "uv run python app.py" --quiet
