---
description: "Uppgiftslista för implementationen av spec 001 revision 2"
---

# Tasks: DJ Piggvar webbplats – pris online och bokningsförfrågan

**Input**: Designdokument i `specs/001-webbplats-pris-bokning/`: [plan.md](./plan.md),
[spec.md](./spec.md) (revision 2), [research.md](./research.md), [data-model.md](./data-model.md),
[contracts/](./contracts/), [quickstart.md](./quickstart.md), [benchmark.md](./benchmark.md)

**Tests**: Obligatoriska. Constitution II kräver ett automatiserat test per acceptansscenario, med
scenariots id i testnamnet (`test_us1_s3_...`), tabelldrivna tester och 100 % grentäckning för
prislogiken. Testerna skrivs före koden och ska ha fallerat minst en gång.

**Organization**: Uppgifterna är grupperade per user story så att varje story kan byggas,
testas och driftsättas för sig. Varje fas motsvarar en eller flera leveransskivor i plan.md.

**Arkitektur**: Koden följer kontextkartan i `docs/doman/kontextkarta.md` och ordlistan i
`docs/doman/ordlista.md` (constitution VIII, research R27). Varje kontext har lagren `doman`,
`tillampning` och `adaptrar`, och `ingangar/` är kompositionsroten.

**Citat**: Fältregler finns i `data-model.md` och citeras som `data-model.md §N Entitet.fält`.
Regler för redaktionellt innehåll finns i `contracts/innehallsmodell.md`. Reglerna upprepas inte
här, utom när en uppgift lägger till eller snävar in en regel.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Kan göras parallellt (andra filer, inga beroenden till ofärdiga uppgifter)
- **[Story]**: Vilken user story uppgiften hör till (US1–US5)
- Varje uppgift anger exakt fil eller katalog

## Path Conventions

Ett Python-projekt i repots rot enligt plan.md: `src/djpiggvar/<kontext>/{doman,tillampning,adaptrar}/`, `src/djpiggvar/ingangar/`, `tests/`, `templates/`,
`content/sv/`, `config/`, `frontend/`, `cms/` (Sanity Studio), `infra/` (CDK), `.github/workflows/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Repo, verktyg, CI och en tom sajt på domänen (skiva 0)

- [X] T001 Skapa katalogstrukturen enligt plan.md (Source Code): `config/`, `data/`, `content/sv/`, `templates/{sidor,delar,mejl}/`, `static/fonts/`, `frontend/src/`, paketen `src/djpiggvar/{gemensamt,prissattning,forfragningar,utskick,innehall,foretaget}/{doman,tillampning,adaptrar}/__init__.py`, `src/djpiggvar/webbplats/tillampning/`, `src/djpiggvar/ingangar/`, `infra/stackar/`, `scripts/`, `tests/{arkitektur,unit,innehall,integration,e2e,sajt,infra,smoke,data}/`
- [X] T002 Skapa `pyproject.toml` för uv med Python 3.13, beroendena Jinja2 och Pydantic v2, utvecklingsberoendena pytest, pytest-cov, hypothesis, moto, pytest-playwright, ruff, mypy, boto3-stubs och aws-cdk-lib (research R17). Lägg till import-linter. Konfigurera ruff (format och lint) och `mypy --strict` med Pydantic-pluginet. Generera `uv.lock`
- [X] T003 Skriv import-linter-kontrakten i `pyproject.toml` enligt reglerna i `docs/doman/kontextkarta.md` (lager per kontext, `prissattning` utan beroenden till andra kontexter, bara publika moduler mellan kontexter, adaptrar från flera kontexter bara i `ingangar`) och testet `tests/arkitektur/test_kontrakt.py` som kör dem och fallerar på en avsiktligt felaktig import i en testfixtur
- [X] T004 [P] Skapa `package.json` och `package-lock.json` med typescript och @biomejs/biome, `frontend/tsconfig.json` (strict, ES2022, en modul per fil till `dist/js/`) och `biome.json`
- [X] T005 [P] Skapa `Makefile` med målen `check` (lint, typkontroll, enhetstester, sajttester), `lint`, `typecheck`, `test`, `build` (med `INNEHALL=ogonblicksbild|sanity`), `dev`, `e2e`, `lighthouse` och `synth`, enligt quickstart.md §1–§7
- [X] T006 [P] Skapa `CLAUDE.md` med en kort sammanfattning av constitution 2.1.0, kommandona i Makefile, kontexterna och lagerreglerna (hänvisning till `docs/doman/kontextkarta.md` och `docs/doman/ordlista.md`), testnamn med scenario-id och att domänspråket är svenska
- [X] T007 [P] Uppdatera `.gitignore` med `dist/`, `dist-dev/`, `.venv/`, `node_modules/`, `cdk.out/`, `.lighthouseci/` och `build/`
- [X] T008 Skapa `.github/workflows/ci.yml` som på varje PR kör `uv sync`, `npm ci`, ruff, mypy, import-linter, tsc, Biome, pytest med grentäckning och `cdk synth`, utan tillåtna varningar. Senare steg (e2e, sajttester, Lighthouse) läggs till av sina user stories
- [X] T009 [P] Skapa CDK-appen `infra/app.py` och `infra/cdk.json` med miljöerna eu-north-1 och us-east-1 och `crossRegionReferences` (research R3, R4) *(Ändrat 2026-12-12: bara eu-north-1. Projektets regler nekar CloudFormation i us-east-1, constitution VII)*
- [X] T010 [P] Skapa `infra/stackar/cert_stack.py`: ACM-certifikat för `djpiggvar.zappiamo.se` i us-east-1 med DNS-validering som görs manuellt hos GoDaddy *(Ändrat 2026-12-12: projektets regler nekar CloudFormation i us-east-1. Certifikatet skapas med `scripts/skapa_certifikat.sh` och CertStack är borttagen.)*
- [X] T011 Skapa `infra/stackar/site_stack.py`: privat S3-bucket, CloudFront med Origin Access Control, alternativt domännamn med certifikatet från T010, en CloudFront Function som skriver om `/sida/` till `/sida/index.html`, 301 från HTTP till HTTPS och en response headers policy med säkerhetshuvudena i `contracts/sajt.md` (CSP utan `frame-src` tills US5)
- [X] T012 [P] Skapa `infra/stackar/drift_stack.py`: GitHub OIDC-roll som bara får driftsätta CDK, synka S3 och invalidera CloudFront för repot Zappiamo-AB/dj-piggvar, ett SNS-ämne för larm och ett budgetlarm på 5 USD per månad med avisering vid 80 % och 100 % (research R16) *(Ändrat 2026-12-12: budgeten skapas med `scripts/skapa_budget.sh` av samma skäl.)*
- [X] T013 [P] Skriv CDK assertions-tester i `tests/infra/test_grundstackar.py`: bucketen blockerar publik åtkomst, CloudFront använder OAC, säkerhetshuvudena finns, budgeten är 5 USD och OIDC-rollen litar bara på det här repot
- [X] T014 Skapa `.github/workflows/deploy.yml` som vid merge till `main` loggar in via OIDC, kör `cdk deploy`, `make build`, synkar `dist/` till S3 och invaliderar CloudFront
- [X] T015 Skriv engångsstegen för sajten i `docs/drift.md` (bootstrap av CDK i båda regionerna *(ändrat 2026-12-12: bara eu-north-1, certifikatet skapas med skript)*, ACM:s CNAME och CNAME `djpiggvar` hos GoDaddy) enligt quickstart.md §8 steg 1–3, och utför dem

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Det som alla user stories bygger på: företagsuppgifter, språkfiler, mallar, bygget,
innehållskällan, den lokala servern och ett spårljus genom hela kedjan (research R28)

**⚠️ CRITICAL**: Inget arbete med user stories kan börja förrän fasen är klar

- [X] T016 [P] Skriv tester i `tests/unit/gemensamt/test_organisationsnummer.py` för form, normalisering till `NNNNNN-NNNN` och kontrollsiffra (Luhn). `556677-8899` är giltigt och `556677-8890` ogiltigt
- [X] T017 Implementera `src/djpiggvar/gemensamt/doman/organisationsnummer.py` (värdeobjektet `Organisationsnummer`) (form, normalisering, Luhn) så att T016 går igenom
- [X] T018 [P] Skriv tester i `tests/unit/foretaget/test_foretagsuppgifter.py`: alla obligatoriska fält krävs, momsnumret måste följa av organisationsnumret, `fakturaadress` får saknas (FR-044)
- [X] T019 Implementera värdeobjektet i `src/djpiggvar/foretaget/doman/foretagsuppgifter.py` och läsningen av `config/foretag.toml` i `src/djpiggvar/foretaget/adaptrar/toml_foretag.py`, exporterat i `src/djpiggvar/foretaget/__init__.py`, enligt `data-model.md §8` Foretagsuppgifter.bolagsnamn, .varumarke, .organisationsnummer, .momsregistreringsnummer, .f_skatt, .postadress, .fakturaadress, .epost, .telefon, .faktura_epost och .personuppgiftsbitraden. Skapa `tests/data/foretag.toml` med fiktiva värden för testerna och `config/foretag.toml` med de fält som är kända (resten fylls i av T098)
- [X] T020 [P] Skapa `content/sv/ui.toml` med grundstruktur (navigation, sidfot, allmänna fel) och implementera `src/djpiggvar/gemensamt/adaptrar/sprak.py` som hämtar en text per id och kastar fel vid okänt id. Tester i `tests/unit/gemensamt/test_sprak.py`
- [X] T021 [P] Implementera den delade Jinja2-miljön i `src/djpiggvar/gemensamt/adaptrar/mallar.py` (autoescape, filtren `kronor` → "6 500 kr" och `datum` → "lör 14 jun 2027", tider "20:00–01:00"). Tester i `tests/unit/gemensamt/test_mallar.py`
- [X] T022 [P] Implementera strukturerade JSON-loggar utan personuppgifter i `src/djpiggvar/gemensamt/adaptrar/loggning.py`. Test i `tests/unit/gemensamt/test_loggning.py` som visar att namn, e-post och telefon aldrig loggas
- [X] T023 [P] Lägg in typsnitten som WOFF2 med latinska tecken (Space Grotesk 500–700, IBM Plex Sans 400–600, IBM Plex Mono 400–500, SIL OFL med licensfiler) i `static/fonts/` och skriv `static/fonts.css` (research R13)
- [X] T024 Skapa basmallen `templates/bas.html.j2` (lang, `data-theme="klubb"`, block för titel, beskrivning, kanonisk URL, Open Graph och JSON-LD, länkar till `tokens.css`, `bundle.css` och `fonts.css`) och delarna `templates/delar/sidhuvud.html.j2` (designsystemets Header, v1-menyn) och `templates/delar/sidfot.html.j2` (designsystemets Footer med uppgifter från `config/foretag.toml`, FR-041)
- [X] T025 Implementera porten `InnehallsKalla` i `src/djpiggvar/innehall/tillampning/portar.py`, ögonblicksbilden i `src/djpiggvar/innehall/adaptrar/ogonblicksbild.py` och frysta dataclasses för `sida` och `installningar` i `src/djpiggvar/innehall/doman/modeller.py` enligt `contracts/innehallsmodell.md`. Skapa `tests/data/innehall/sida.json` och `installningar.json` med fiktivt innehåll
- [X] T026 Implementera bygget i `src/djpiggvar/webbplats/tillampning/bygg.py` med kommandot `python -m djpiggvar.ingangar.bygg --innehall ogonblicksbild|sanity` i `src/djpiggvar/ingangar/bygg.py`: loopar över publicerade språk (`["sv"]`), renderar sidregistret, kopierar `design-system/tokens.css` och `design-system/components/bundle.css` utan raden med Google Fonts (research R13) och `static/` till `dist/`, och kompilerar `frontend/` med tsc till `dist/js/`. Lägg in startsidan `templates/sidor/start.html.j2` som första sida
- [X] T027 [P] Skriv grundtester av den byggda sajten i `tests/sajt/conftest.py` (bygger `dist/` från ögonblicksbilden) och `tests/sajt/test_grund.py`: en `<h1>`, unik titel ≤ 60 tecken, beskrivning ≤ 155 tecken, absolut kanonisk URL, inga färgvärden, `rgb(` eller `px` i `templates/` (FR-023) och inga adresser till andra värdar i HTML eller CSS (FR-040)
- [X] T028 Implementera den lokala servern i `src/djpiggvar/ingangar/dev_server.py`: serverar `dist/` och skickar `/api/*` till registrerade hanterare, med DynamoDB i minnet (moto) och en utkorg för mejl i `dist-dev/utkorg/`. Skapa `tests/e2e/conftest.py` som startar servern för Playwright
- [X] T029 Spårljus, domän: skriv testet `tests/unit/prissattning/test_sparljus.py` (en prisförfrågan ger grundpaketet 5 000 kr inklusive moms) och en första `berakna_prisforslag` i `src/djpiggvar/prissattning/doman/berakna.py` som bara räknar grundpaketet, exporterad i `src/djpiggvar/prissattning/__init__.py` (research R28)
- [X] T030 Spårljus, API: skapa `src/djpiggvar/ingangar/lambda_api.py` med `POST /api/prisforslag` som anropar prissättningen och svarar med JSON, `scripts/paketera_lambda.sh` (zip byggd med uv) och en första `infra/stackar/api_stack.py` med HTTP API, API-Lambda (Python 3.13, arm64) och CloudFront-beteendet `/api/*`. Koppla in hanteraren i `src/djpiggvar/ingangar/dev_server.py`
- [X] T031 Spårljus, sida: ett formulär på `templates/sidor/start.html.j2` som postar till `/api/prisforslag` och en första `frontend/src/kalkylator.ts` som visar priset utan omladdning, med ett e2e-test i `tests/e2e/test_sparljus.py`
- [X] T032 Lägg till `make build`, sajttesterna och e2e-testerna i `.github/workflows/ci.yml` och driftsätt spårljuset. **Klar när** https://djpiggvar.zappiamo.se visar startsidan, formuläret hämtar "5 000 kr" från API:t i produktion och CI är grön (skiva 0)

**Checkpoint**: Grunden är klar. User stories kan börja.

---

## Phase 3: User Story 1 - Få ett prisförslag direkt (Priority: P1) 🎯 MVP

**Goal**: Besökaren får ett specificerat prisförslag inklusive moms direkt, med och utan
JavaScript (skivorna 1 och 2)

**Independent Test**: Fyll i kalkylatorn med exemplen i US1-1 till US1-10 och jämför med
tabellen i data-model.md §4. Gör om US1-1 och US1-9 med JavaScript avstängt.

### Tests for User Story 1 ⚠️

> Skriv testerna först och se dem fallera innan implementationen

- [X] T033 [P] [US1] Skriv tester för prisreglerna i `tests/unit/prissattning/test_regler.py`: varje valideringsregel för hela filen i `data-model.md §1` (delbarhet med momsen, unika kommunkoder, sista zonen tom, beroenden finns och saknar cykler, text-id finns) och att `prisversion` ändras när filen ändras
- [X] T034 [P] [US1] Skriv tester för kommunkopplingen i `tests/unit/prissattning/test_kommuner.py`: `"582 22"`, `"58222"` och `" 582 22 "` ger samma postnummer, okänt postnummer ger fel, kommunkoden `okänd` ger zonen `ovriga_sverige`
- [X] T035 [P] [US1] Skriv acceptanstester i `tests/unit/prissattning/test_acceptans_us1.py`: `test_us1_s1` till `test_us1_s7` mot tabellen i data-model.md §4, `test_us1_s8` (baslåda utan toppar underkänns), `test_us1_s9` (postnummer som inte finns) och `test_us1_s10` (passerat datum)
- [X] T036 [P] [US1] Skriv den tabelldrivna testtabellen i `tests/unit/prissattning/test_pristabell.py` som täcker beräkningsreglerna 1–5 i data-model.md §4 och deras kombinationer: extra timmar 0–9, varje tillval, silent disco, varje zon, frakt till Göteborgsregionen med och utan tillval, att extra timmar inte räknas som tillval, att Linköping saknar resarad och att Göteborgsregionen utan tillval har en rad med 0 kr
- [X] T037 [P] [US1] Skriv egenskapstester med Hypothesis i `tests/unit/prissattning/test_egenskaper.py`: raderna summerar till totalen, momsen är exakt 25 % av summan exklusive moms, ingen summa är negativ, eventtyp och datum påverkar inte priset (FR-006)
- [X] T038 [P] [US1] Skriv tester för postnummerskriptet i `tests/unit/test_bygg_postnummer.py` med en liten GeoNames-fil: kommunkod används när den finns, ortnamnet inom samma län fyller i luckor, manuella tillägg går före, olösta postnummer får `okänd` och hamnar i rapporten (research R8)
- [X] T039 [P] [US1] Skriv kontraktstester för `POST /api/prisforslag` i `tests/integration/test_api_prisforslag.py` mot `contracts/api.openapi.yaml` (skapaPrisforslag): 200 med JSON enligt schemat, 422 med fel per fält, formulärdata ger HTML, 429 efter 120 anrop per IP och timme, 422 för ett datum mer än 24 månader fram, och att ett event som pågår över midnatt (starttid 23:00, 5 timmar) godtas utan att priset påverkas (kantfallen i specen), med DynamoDB via moto

### Implementation for User Story 1

- [X] T040 [US1] Skapa `config/prisregler.toml` enligt exemplet i `contracts/prisregler.schema.json`, med radtexterna i `content/sv/ui.toml`
- [X] T041 [P] [US1] Implementera värdeobjekten i `src/djpiggvar/prissattning/doman/modeller.py`: `Prisforfragan` enligt `data-model.md §3` Prisforfragan.eventtyp, .datum, .starttid, .timmar, .postnummer och .tillval, `Prisforslag` enligt `data-model.md §4` Prisforslag.rader, .summa_exkl_moms, .moms, .summa_inkl_moms, .exklusive_resa, .exklusive_silent_disco, .kraver_kompletterande_offert, .zon, .kommunkod och .prisversion, och `Prisrad` enligt `data-model.md §4` Prisrad.typ, .id, .text_id, .antal, .belopp_exkl_moms och .belopp_inkl_moms
- [X] T042 [US1] Implementera prisreglerna som värdeobjekt med validering i `src/djpiggvar/prissattning/doman/regler.py` enligt `data-model.md §1` Prisregler.valuta, .momssats_procent, .grundpaket, .timmar, .tillval, .zoner och .eventtyper, Tillval.id, .pris, .kraver och .utloser_frakt, och Zon.id, .kommuner, .pris, .pris_med_utrustning, .rad_text_id och .rad_text_id_med_utrustning, och läsningen av TOML med `prisversion` (research R9) och kontroll mot `contracts/prisregler.schema.json` i adaptern `src/djpiggvar/prissattning/adaptrar/toml_prisregler.py`
- [X] T043 [US1] Implementera `scripts/bygg_postnummer.py` (GeoNames SE → `data/postnummer.json` och en rapport) och skapa `config/postnummer_tillagg.toml` enligt `data-model.md §2` Kommunkoppling (nyckel och värde) och research R8
- [X] T044 [US1] Kör skriptet, checka in `data/postnummer.json`, gå igenom rapportens luckor i Östergötlands och Västra Götalands län och lägg till manuella kopplingar i `config/postnummer_tillagg.toml`
- [X] T045 [US1] Implementera uppslag och normalisering som värdeobjekt i `src/djpiggvar/prissattning/doman/kommuner.py` och läsningen av `data/postnummer.json` i `src/djpiggvar/prissattning/adaptrar/json_kommuner.py`, enligt `data-model.md §2` Kommunkoppling
- [X] T046 [US1] Implementera den rena funktionen `berakna_prisforslag` i `src/djpiggvar/prissattning/doman/berakna.py` enligt beräkningsreglerna 1–5 i data-model.md §4 (ersätter spårljusets version), användningsfallet i `src/djpiggvar/prissattning/tillampning/tjanst.py` med portarna `PrisregelKalla` och `KommunKalla` i `src/djpiggvar/prissattning/tillampning/portar.py`, och det publicerade språket i `src/djpiggvar/prissattning/__init__.py`, så att T033–T037 går igenom med 100 % grentäckning
- [X] T165 [US1] Gör 100 % grentäckning för `src/djpiggvar/prissattning/doman/` till en grind i `.github/workflows/ci.yml` och `make test` (till exempel `coverage report --include` med `--fail-under=100`), i samma PR som T046 så att `main` inte blir röd mot spårljusets version *(Flyttad från T135 2026-12-12.)*
- [X] T047 [US1] Implementera kommandot `python -m djpiggvar.ingangar.validera` i `src/djpiggvar/ingangar/validera.py`, som validerar prisregler, företagsuppgifter och att alla text-id finns. Lägg till steget i `.github/workflows/ci.yml`
- [X] T048 [P] [US1] Implementera Pydantic-modellen för indata till prisförslag i `src/djpiggvar/prissattning/adaptrar/http_indata.py` enligt `data-model.md §3` Prisforfragan.eventtyp, .datum, .starttid, .timmar, .postnummer och .tillval, med felmeddelanden från `content/sv/ui.toml`
- [X] T049 [US1] Implementera begränsning av anrop: porten `Begransning` i `src/djpiggvar/gemensamt/tillampning/begransning.py` och adaptern `src/djpiggvar/gemensamt/adaptrar/dynamodb_begransning.py` (IP från `CloudFront-Viewer-Address` som SHA-256, räknare med atomisk ökning och TTL i posten `GRANS#` enligt `data-model.md §6`), med regeln `pris_ip_timme` (120 per timme, research R7)
- [X] T050 [US1] Bygg ut `src/djpiggvar/ingangar/lambda_api.py` från spårljuset med routning, JSON eller formulär in, JSON eller HTML ut (content negotiation), begränsning och fullständig `POST /api/prisforslag` enligt `contracts/api.openapi.yaml`, så att T039 går igenom
- [X] T051 [US1] Skapa sidan Pris och boka: `templates/sidor/pris-och-boka.html.j2`, `templates/delar/kalkylator.html.j2` och `templates/delar/prisrader.html.j2` enligt designsystemets Calculator och `contracts/sajt.md` (ett formulär mot `/api/prisforslag`, `aria-live`, "Kräver toppar", text om event längre än 12 timmar, prismodell och serviceområde i klartext enligt FR-022). Samma mallar används för Lambdans HTML-svar
- [X] T052 [US1] Bygg ut `frontend/src/kalkylator.ts` från spårljuset: anrop med 250 ms fördröjning, rendering av raderna, att baslådan inaktiveras och avmarkeras med toppar, förval från `?eventtyp=` och fel per fält
- [X] T053 [US1] Bygg ut `infra/stackar/api_stack.py` från spårljuset: gränsen 20 anrop/s och burst 40 på HTTP API:t, DynamoDB-tabellen `djpiggvar` (on-demand, partitionsnyckel `pk`, TTL `radera_efter`, `data-model.md §6`), CloudFront-beteendet `/api/*` får en origin request policy som skickar vidare `CloudFront-Viewer-Address`, och loggar får 30 dagars retention
- [X] T054 [P] [US1] Skriv CDK assertions-tester i `tests/infra/test_api_stack.py`: TTL-attribut, gräns för API:t, header-policy, retention och att API-Lambdan bara får `PutItem`, `GetItem` och `UpdateItem` på tabellen
- [X] T055 [US1] Koppla in `/api/prisforslag` i `src/djpiggvar/ingangar/dev_server.py`
- [X] T056 [US1] Skriv e2e-testerna i `tests/e2e/test_us1_kalkylator.py`: US1-1 till US1-10 med JavaScript (`test_us1_s1_…` till `test_us1_s10_…`), US1-1 och US1-9 utan JavaScript, och att prisförslaget uppdateras inom 1 s (SC-001). Varje acceptanstest anropar `bevis(page, "us1_sN")` i slutet (constitution II, research R30)
- [X] T057 [US1] Driftsätt, mät kall start för `/api/prisforslag` i produktion mot SC-001 och anteckna resultatet i `docs/drift.md`
- [X] T177 [US1] Gör begränsningen av anrop svår att kringgå (research R7, granskningen av PR #31): API-Lambdan får miljövariabeln `DJPIGGVAR_TABELL`, och API:t ska bara gå att nå via CloudFront, så att ingen kan skicka en egen `CloudFront-Viewer-Address`. CloudFront skickar en hemlig header till API:t och Lambdan avvisar anrop utan den (värdet ligger utanför repot), eller så stängs `execute-api`-adressen av. Testas i T054 och `tests/integration/test_api_prisforslag.py` *(Tillagd 2026-12-12.)*
- [X] T184 [US1] Ägarens beslut i issue #43 (spec revision 3): grundpaketet 3 200 kr och extra timme 800 kr exkl. moms i `config/prisregler.toml`, nya belopp i testerna för US1-1–US1-7, "3 timmars spelning" i prismodellen, ingen lista över tillvalen i prismodellen (FR-022) och bara Östergötland och Göteborg i sidfotens områden (FR-046), också i förhandsvisningarna i `design-system/`
- [ ] T186 [US1] Få kall start för `/api/prisforslag` inom SC-001: mätningen i T057 gav 1,62 s i klienten (uppstart 684 ms och första anropet 471 ms i Lambdan, 512 MB), alltså cirka 1,9 s med kalkylatorns 250 ms. Utred var tiden går i Lambdan, välj åtgärd med motivering i plan.md eller research R1 (till exempel mer minne, senare import av beroenden eller förvärmning) och mät igen enligt `docs/drift.md` §5. Mät minst tre kalla starter från klienten och fler varma anrop, så att jämförelsen blir säker och det syns om avvikaren på 1,86 s varmt återkommer (den bryter i så fall också mot SC-001: 1,86 s + 250 ms ≈ 2,1 s). Uppdatera research R1, som räknar med 0,5–0,8 s vid kall start (agentgranskningen av PR #46) *(Tillagd 2026-12-12.)*

**Checkpoint**: US1 fungerar i produktion och kan lanseras som MVP.

---

## Phase 4: User Story 2 - Skicka bokningsförfrågan (Priority: P2)

**Goal**: Besökaren skickar en förfrågan som sparas och bekräftas på skärmen och via mejl, och
DJ Piggvar får förfrågan med prisförslaget (skivorna 3 och 4)

**Independent Test**: Skicka en förfrågan med testdata, som privatperson och som företag, och
kontrollera att båda mejlen kommer fram med rätt innehåll och att posten är sparad med
`radera_efter` (quickstart.md §3 och §10).

### SES först (ansökan om att lämna sandlådan)

Ansökan om att lämna SES-sandlådan skickades 2026-12-13 och granskas av AWS. Den godkänns
snabbare när domänen är verifierad, och AWS kan fråga efter mer underlag. Därför görs de här
uppgifterna först i US2, före testmiljön.

- [X] T188 [US2] Skapa SES-identiteten `zappiamo.se` med Easy DKIM och MAIL FROM `bounce.zappiamo.se` (research R6) i `infra/stackar/drift_stack.py`. Identiteten gäller hela kontot i regionen, så den skapas en gång och inte i teststeget från T148. CDK assertions i `tests/infra/test_grundstackar.py`. Driftsätt, så att DNS-posterna i T080 kan läggas in
- [X] T080 [US2] Skriv engångsstegen för SES i `docs/drift.md` §6 (DKIM-CNAME, MX och SPF för `bounce.zappiamo.se`, kontroll av DMARC, ansökan om att lämna SES-sandlådan, svar på AWS frågor i ärendet) enligt quickstart.md §8 steg 3–5, och utför dem. Ansökan och kontrollen av DMARC är gjorda 2026-12-13. DNS-posterna läggs in hos GoDaddy när T188 är driftsatt

### Testmiljö (research R29, andra delen av US2)

- [X] T148 [US2] Lägg till ett teststeg i `infra/app.py` med prefixet `DjPiggvarTest` (egna stackar för API, sajt och data), adressen `test.djpiggvar.zappiamo.se`, `X-Robots-Tag: noindex` i svarshuvudena och en `robots.txt` som stänger ute sökmotorer. CDK assertions i `tests/infra/test_teststeg.py`
- [X] T149 [US2] Skapa ett eget certifikat för `test.djpiggvar.zappiamo.se` (`scripts/skapa_certifikat.sh`; ACM kan inte utöka ett befintligt certifikat, ändrat 2026-12-13), lägg in validerings-CNAME och CNAME `test.djpiggvar` hos GoDaddy, och skriv stegen i `docs/drift.md`
- [X] T150 [US2] Ändra `.github/workflows/deploy.yml` så att merge till `main` driftsätter till test, kör `tests/smoke` mot test och driftsätter till produktion bara om röktesterna går igenom
- [X] T151 [US2] Låt OIDC-rollen i `infra/stackar/drift_stack.py` driftsätta båda stegen och uppdatera `tests/infra/test_grundstackar.py`

### Tests for User Story 2 ⚠️

- [X] T058 [P] [US2] Skriv tester för validering av förfrågan i `tests/unit/forfragningar/test_validering.py`, även `test_us2_s5` (fält saknas, ogiltig e-post) och valideringsdelen av `test_us2_s8` (organisationsnummer och fakturaadress krävs för företag, fel kontrollsiffra)
- [X] T059 [P] [US2] Skriv tester för referensnummer i `tests/unit/forfragningar/test_referens.py`: formatet `DP-` och 6 tecken Crockford Base32, nytt försök vid krock
- [X] T060 [P] [US2] Skriv tester för dubblettnyckeln i `tests/unit/forfragningar/test_dubbletter.py`: samma normaliserade innehåll ger samma nyckel, ändrat innehåll ger en ny
- [X] T061 [P] [US2] Skriv tester för aggregatet i `tests/unit/forfragningar/test_bokningsforfragan.py`: varje invariant i `data-model.md §5a` (fakturering om och bara om företag, omräknat prisförslag med gällande prisversion, samtycke, `radera_efter` uträknat i aggregatet, mejlstatus `vantar`, samma eventuppgifter som i prisförfrågan) och att `ta_emot` ger händelsen `ForfraganMottagen` enligt `data-model.md §5b`
- [X] T062 [P] [US2] Skriv kontraktstester för `POST /api/forfragan` i `tests/integration/test_api_forfragan.py` mot `contracts/api.openapi.yaml` (skickaForfragan): 201 med kvitto (`test_us2_s1`), 409 med `pris_andrat` när priset har ändrats, 409 med `mojlig_dubblett`, referens och tid vid en omsändning inom 10 minuter utan att något sparas eller räknas mot begränsningarna, en ny förfrågan med ny referens vid `skicka_igen` (`test_us2_s9`, FR-056, ändrat 2026-12-13), att en nyckel äldre än 10 minuter som ännu inte är raderad inte ger frågan, att 409 `pris_andrat` följt av ett nytt inskick inte ger frågan, och att ett andra `skicka_igen` med samma referens ger frågan igen (research R5), 422 med fel per fält, 429 vid begränsningarna, att det sparade priset är omräknat (`test_us2_s2`, FR-014), att `radera_efter` är satt (FR-019), att honeypot ger 201 utan att något sparas (`test_us2_s7`), att faktureringsuppgifter bara sparas för företag (FR-045), 400 för en kropp som inte går att läsa, 403 utan CloudFronts header (T177), 503 när DynamoDB inte svarar (ägarens beslut 2026-12-13), att `skicka_igen` läses från både JSON och formulär, och HTML-svaren för formulär: tack-sidan vid 201 och sidan från T219 vid 409 `mojlig_dubblett` *(400, 403, 503, `skicka_igen` och HTML-svaren tillagda 2026-12-13.)*
- [ ] T063 [P] [US2] Skriv mejltester i `tests/integration/test_mejl.py` mot `contracts/mejl.md` med SES via moto: innehåll och Reply-To i båda mejlen (`test_us2_s1`), samma belopp som den sparade posten (`test_us2_s2`), att bekräftelsen säger att det är en förfrågan (`test_us2_s3`), märkningen "Kräver kompletterande offert" (`test_us2_s4`), avsnittet om fakturering (`test_us2_s8`), svarstiden 48 timmar och länken till bokningsvillkoren i bekräftelsen (FR-048, FR-049), sidfoten med företagsuppgifter, att ett omförsök inte skickar ett mejl två gånger och `test_us2_s6_mejlfel_larmar`

### Implementation for User Story 2

- [X] T064 [US2] Implementera värdeobjekten `Kontaktuppgifter`, `Faktureringsuppgifter` och `Eventuppgifter` i `src/djpiggvar/forfragningar/doman/varden.py` och Pydantic-modellen för HTTP-indata i `src/djpiggvar/forfragningar/adaptrar/http_indata.py`, enligt `data-model.md §5` Bokningsforfragan.namn, .epost, .telefon, .kundtyp, .foretagsnamn, .organisationsnummer, .fakturaadress, .fakturareferens, .faktura_epost, .adress, .antal_gaster, .fritext, .samtycke, .visad_summa_inkl_moms, .prisversion och .webbplats, och fälten från `data-model.md §3` Prisforfragan. Använd `Organisationsnummer` från `gemensamt` och felmeddelanden från `content/sv/ui.toml`
- [X] T065 [P] [US2] Implementera referensnummer i `src/djpiggvar/forfragningar/doman/referens.py` enligt `data-model.md §5` Bokningsforfragan.referens
- [X] T066 [US2] Implementera aggregatet `Bokningsforfragan` med fabriken `ta_emot` i `src/djpiggvar/forfragningar/doman/bokningsforfragan.py` och händelsen i `src/djpiggvar/forfragningar/doman/handelser.py` enligt `data-model.md §5a` och `data-model.md §5b` ForfraganMottagen.referens och .tidpunkt, så att T061 går igenom
- [X] T067 [US2] Implementera skyddet mot missbruk för förfrågningar i `src/djpiggvar/forfragningar/tillampning/spamskydd.py` (honeypot, reglerna `ip_timme` (5), `ip_dygn` (20) och `epost_dygn` (3) via porten `Begransning`, research R7) och dubblettnyckeln i `src/djpiggvar/forfragningar/doman/dubblett.py` med posten `DUBBLETT#` och TTL 10 minuter enligt `data-model.md §6`
- [X] T068 [US2] Implementera porten `ForfraganRepository` i `src/djpiggvar/forfragningar/tillampning/portar.py` och adaptern `src/djpiggvar/forfragningar/adaptrar/dynamodb_forfragningar.py` med villkorad skrivning av den sparade posten enligt `data-model.md §5` Bokningsforfragan.referens, .skapad, .kontakt, .fakturering, .event, .prisforslag, .mejl_dj, .mejl_besokare, .forsok och .radera_efter, och `pk` = `FORFRAGAN#<referens>` (`data-model.md §6`). Samma port läser dubblettnyckeln `DUBBLETT#` (gäller bara om `skapad` är högst 10 minuter gammal) och sparar den med `referens` och `skapad` i samma transaktion (`TransactWriteItems`) som förfrågan, med villkoren i research R5 för med och utan `skicka_igen` (FR-056, ändrat 2026-12-13)
- [X] T069 [US2] Implementera användningsfallet `src/djpiggvar/forfragningar/tillampning/ta_emot.py` med porten `Klocka`: validering, honeypot, möjlig dubblett före begränsningarna så att en omsändning inte räknas (research R5, FR-056, ändrat 2026-12-13), begränsningarna i ordningen `ip_timme`, `ip_dygn`, `epost_dygn` där räkningen slutar vid den första som stoppar (`overskriden_regel`, research R5), omräkning via `prissattning`, jämförelse med visad summa (research R10), aggregatet och sparande. Exportera `ta_emot_forfragan` och `ForfraganMottagen` i `src/djpiggvar/forfragningar/__init__.py` Ordningen ändrad i T223: priset räknas först.
- [X] T220 [US2] Ta bort dubbleringen av försökslogiken vid referenskrock: `ta_emot.py` har en egen loop (förgranskningen av #84, regel 10), medan `spara_med_ny_referens` i `src/djpiggvar/forfragningar/doman/referens.py` inte längre används i produktionskoden men exporteras och har tester i `tests/unit/forfragningar/test_referens.py`. Ta bort domänfunktionen och dess tester, eller låt loopen använda den, och välj det som blir lättast att läsa. Låt samtidigt sparningen få dubblettnyckeln från steg 2 i stället för att räkna ut den igen (agentgranskningen av #84, förslag 2) *(Tillagd 2026-12-13.)*
- [X] T223 [US2] Låt `ta_emot_forfragan` i `src/djpiggvar/forfragningar/tillampning/ta_emot.py` ge ett eget utfall för fel i eventet (till exempel ett postnummer som inte finns) innan dubblettnyckeln läses och begränsningarna räknas, så att `_forfragan` i `src/djpiggvar/ingangar/lambda_api.py` inte behöver räkna ut priset före användningsfallet. I dag räknas priset två gånger per förfrågan. Kan göras ihop med T220. Ägarens beslut 2026-12-13: priset räknas först i användningsfallet, före honeypot-kontrollen, så att ett ogiltigt event ger 422 även när honeypot-fältet är ifyllt (som i dag) och det falska kvittot vid honeypot får det uträknade priset. Priset räknas en gång och används också i jämförelsen med den visade summan *(Tillagd 2026-12-13, implementeraren i T070. Avbockad av misstag efter #90, som också använde T223 innan #93 gav den uppgiften id:t T225.)*
- [X] T227 [US2] Två förslag från agentgranskningen av #92 (kommentaren "Agentgranskning av df508f3"): (1) `test_429_for_forfragan_har_en_egen_text_i_sprakfilen` i `tests/integration/test_api_forfragan.py` jämför meddelandet med text-id:t `fel.for_manga_forfragningar` i `content/sv/ui.toml`, så att testet inte blir grönt om svaret av misstag har `fel.allmant`. (2) `templates/delar/kalkylator.html.j2` läser inte felet utan fält med `fel.get("_")`, utan `Kalkylatorlage` i `src/djpiggvar/webbplats/tillampning/pris_och_boka.py` ger det som en egenskap (som `ovriga_fel`) med konstanten `ALLMANT`, så att konstanten och mallen inte kan glida isär *(Tillagd 2026-12-13.)*
- [X] T070 [US2] Lägg till `POST /api/forfragan` i `src/djpiggvar/ingangar/lambda_api.py`, som kopplar användningsfallet till adaptrarna: JSON och formulär, 409 vid ändrat pris och vid möjlig dubblett (sidan från T219 utan JavaScript), tack-sidan `templates/sidor/tack.html.j2` (`noindex`, referensnummer i mono) och formuläret med fel per fält för svar utan JavaScript, så att T062 går igenom. Tills formuläret finns (T071) visar 422, 429, 503 och 409 `pris_andrat` utan JavaScript sidan Pris och boka med felen. Läs `skicka_igen` i `http_indata.py` och lägg till en systemklocka i UTC för porten `Klocka` i `src/djpiggvar/gemensamt/adaptrar/klocka.py`, med ett test för att tiden är i UTC. Två samtidiga inskick räknas båda mot begränsningarna, vilket är godtaget (PR #84). Ägarens beslut 2026-12-13: vid honeypot innehåller svaret en nyskapad referens som inte sparas, ett `skicka_igen` som inte följer referensmönstret behandlas som om fältet saknades, och 429 för förfrågan får en egen text i `content/sv/ui.toml`. Texterna för tack-sidan, sidan för möjlig dubblett och meddelandena vid `pris_andrat` och `mojlig_dubblett` tar kontraktets och specens formuleringar ordagrant där de finns *(Uppskjutet från #84, tillagt 2026-12-13.)*
- [ ] T071 [US2] Skapa formuläret `templates/delar/forfragan.html.j2` och lägg in det på Pris och boka enligt designsystemets BookingForm: tre steg, gruppen Fakturering för företag (visas alltid utan JavaScript), honeypot i `.dp-hp`, godkännande som aldrig är förkryssat med länk till Integritet, länk till Bokningsvillkor och den utlovade svarstiden från `content/sv/ui.toml` (FR-013, FR-048, FR-049)
- [ ] T072 [US2] Implementera `frontend/src/forfragan.ts`: skicka som JSON, fel per fält, nytt pris vid 409 `pris_andrat`, dialogen vid 409 `mojlig_dubblett` enligt `contracts/sajt.md` (ja skickar igen med `skicka_igen` = referensen, nej visar att den första förfrågan gäller, FR-056, ändrat 2026-12-13) med dialogens rubrik och knapptexter i `content/sv/ui.toml`, kvitto, och knappen inaktiveras efter första klicket
- [X] T219 [US2] Skapa sidan för möjlig dubblett utan JavaScript, `templates/sidor/mojlig_dubblett.html.j2` (`noindex`), med frågan, beskedet att den första förfrågan gäller om besökaren inte svarar ja, dess referensnummer i mono och tid, knappen "Ja, skicka den här också" i ett formulär med alla fält dolda och `skicka_igen` = referensen, och länken "Nej, behåll den första" till Pris och boka. Texterna i `content/sv/ui.toml` (FR-056, US2-9, `contracts/sajt.md`) *(Tillagd 2026-12-13.)*
- [X] T221 [US2] Pröva på nästa uppgift i US2 som har acceptansscenarier (till exempel T219 eller T073) om ett uppdrag som bara pekar räcker för att testskrivarens tester ska få specens belopp och texter ordagrant (research R36 punkt 4 och *Prov av arbetssättet*). Jämför testerna mot `spec.md` och `content/sv/ui.toml` och skriv resultatet i R36. Rätta agentdefinitionen för `testskrivare` om något är omskrivet. Förutsätter T217 *(Tillagd 2026-12-13.)*
- [ ] T073 [P] [US2] Skapa mejlmallarna `templates/mejl/till_dj.txt.j2`, `till_dj.html.j2`, `till_besokare.txt.j2` och `till_besokare.html.j2` och mejltexterna i `content/sv/ui.toml` enligt `contracts/mejl.md`
- [ ] T074 [US2] Implementera `src/djpiggvar/utskick/adaptrar/jinja_mejl.py` (multipart med text och HTML, ämnesrad och märkning)
- [ ] T075 [US2] Implementera mejlutskicket: statusövergångarna från `vantar` till `skickat` eller `misslyckat` i `src/djpiggvar/utskick/doman/mejlutskick.py` enligt tillståndsdiagrammet för `data-model.md §5` Bokningsforfragan.mejl_dj, .mejl_besokare och .forsok, användningsfallet `src/djpiggvar/utskick/tillampning/skicka_bekraftelser.py` med porten `MejlSandare` i `src/djpiggvar/utskick/tillampning/portar.py`, och SES-adaptern `src/djpiggvar/utskick/adaptrar/ses.py`. En statusändring görs villkorat via `ForfraganRepository`
- [ ] T076 [US2] Implementera adaptern `src/djpiggvar/utskick/adaptrar/dynamodb_strom.py`, som översätter en `INSERT` från DynamoDB Streams till `ForfraganMottagen` (research R27), och Lambda-hanteraren `src/djpiggvar/ingangar/lambda_utskick.py` (sätter `misslyckat` vid sista försöket), så att T063 går igenom
- [ ] T077 [US2] Utöka `infra/stackar/api_stack.py` med Streams (`NEW_IMAGE`, filter för `INSERT` där `pk` börjar med `FORFRAGAN#`), mejl-Lambdan, event source mapping (10 omförsök, högst 6 timmar, bisect, SQS-kö för misslyckade), CloudWatch-larm när kön inte är tom → SNS och mejl-Lambdans behörigheter (rätt att skicka från SES-identiteten i T188) enligt `data-model.md §6`. Utöka `tests/infra/test_api_stack.py`
- [ ] T189 [US2] Begränsa testmiljöns mejl-Lambda till tillåtna mottagare (research R29, ändrat 2026-12-13): IAM-villkoret `ses:Recipients` med `ForAllValues:StringLike` på `ses:SendEmail` och en `Null`-kontroll, så att ett anrop utan mottagare inte släpps igenom, med SES-simulatorn (`*@simulator.amazonses.com`) och listan `test_tillatna_mottagare` i `infra/cdk.json`. Produktionen får ingen begränsning. CDK assertions i `tests/infra/test_teststeg.py` för båda stegen. Röktesterna i test (T150) skickar till simulatorns adresser. Görs i samma PR som T077, så att teststegets mejl-Lambda aldrig finns utan spärren
- [ ] T078 [US2] Koppla in `/api/forfragan` och händelsen `ForfraganMottagen` (anropar `skicka_bekraftelser` direkt efter skrivningen) i `src/djpiggvar/ingangar/dev_server.py`, med mejlen som `.eml` i `dist-dev/utkorg/`
- [ ] T185 [US2] Döp om knappen i formuläret på Pris och boka till "Skicka bokningsförfrågan" (FR-055, `kalkylator.skicka` i `content/sv/ui.toml`) när T071 är klar, så att den skickar förfrågan. Med JavaScript påslaget räknas priset ut direkt, så ingen knapp "Räkna ut pris" visas. Uppdatera e2e-testerna som klickar på "Räkna ut pris" och `contracts/sajt.md`
- [ ] T079 [P] [US2] Skriv e2e-testerna i `tests/e2e/test_us2_forfragan.py`: hela flödet med och utan JavaScript, som privatperson (`test_us2_s1_…`) och som företag (`test_us2_s8_…`), fel vid fältet (`test_us2_s5_…`), att ett dubbelklick bara ger en förfrågan och frågan vid en omsändning inom 10 minuter med och utan JavaScript, där ja ger en ny referens och nej inget nytt (`test_us2_s9_…`, FR-056). Varje acceptanstest anropar `bevis(page, "us2_sN")` i slutet (constitution II, research R30)
- [ ] T081 [US2] Gör den manuella kontrollen i produktion enligt quickstart.md §9 och §10: båda mejlen inom 5 minuter (SC-004), svar går till besökaren och larmet fungerar. Anteckna resultatet i `docs/drift.md`

**Checkpoint**: US1 och US2 fungerar oberoende av varandra.

---

## Phase 5: User Story 3 - Hitta och förstå DJ Piggvar (Priority: P3)

**Goal**: Alla fasta sidor, områdessidor, vanliga frågor, bokningsvillkor, strukturerad data,
`sitemap.xml`, `robots.txt` och `llms.txt`, byggda från ögonblicksbilden av innehållet (skivorna 7
och 7b). US4 byter sedan källa till Sanity utan att mallarna ändras.

**Independent Test**: Bygg sajten och kör sajttesterna, valideringen av strukturerad data och
Lighthouse. Kontrollera att `llms.txt` och sitemap listar alla sidor (quickstart.md §5).

### Tests for User Story 3 ⚠️

- [ ] T082 [P] [US3] Skriv sajttester i `tests/sajt/test_us3_sidor.py`: alla adresser i `contracts/sajt.md` finns, `test_us3_s1` (allt innehåll läsbart utan JavaScript), `test_us3_s4` (varje eventtypsida länkar till `/pris-och-boka/?eventtyp=<id>`), `test_us3_s5` (sidfoten), `test_us3_s6` (prisexemplet på varje områdessida är lika med `berakna_prisforslag`), `test_us3_s7` (alla ämnen i FR-047 besvaras), datering (FR-052) och att Kontakt och Integritet innehåller uppgifterna i FR-042 och FR-043
- [ ] T083 [P] [US3] Skriv valideringen av strukturerad data i `tests/sajt/test_strukturerad_data.py` enligt research R12 (`test_us3_s2`): varje JSON-LD-block går att tolka, alla typer och egenskaper finns i `tests/data/schemaorg-current-https.jsonld` (versionslåst), och de egenskaper Google kräver finns per typ
- [ ] T084 [P] [US3] Skriv tester för `llms.txt`, sitemap och robots i `tests/sajt/test_llms_sitemap.py` (`test_us3_s3`): varje sida i sitemap finns i `llms.txt`, beloppen i `llms.txt` stämmer med prisreglerna, `<lastmod>` finns och robots spärrar `/api/`
- [ ] T085 [P] [US3] Skriv tester för byggkontrollerna i `tests/innehall/test_kontroll.py`: eventtyper som saknas i CMS-innehållet, ämnen som saknas i vanliga frågor, områdessidor under 250 ord, okända prisplatshållare, tillval utan beskrivning och bilder utan alternativtext stoppar bygget med svenska fältnamn. Bygget måste stoppa det även om Studio inte gjorde det, eftersom skrivningar via API:t inte valideras (research R31)

### Implementation for User Story 3

- [ ] T086 [US3] Utöka ögonblicksbilden i `tests/data/innehall/` med fiktivt innehåll för `sida` (sex sidor), `eventtyp` (sex), `fraga` (alla ämnen i FR-047), `omrade` (fyra, minst 250 ord var), `tillval_text`, `bokningsvillkor` och `fakta`. Inga riktiga personuppgifter
- [ ] T087 [US3] Lägg till dataclasses för `eventtyp`, `fraga`, `omrade`, `tillval_text`, `bokningsvillkor` och `fakta` i `src/djpiggvar/innehall/doman/modeller.py` enligt `contracts/innehallsmodell.md`
- [ ] T088 [US3] Implementera byggkontrollerna i `src/djpiggvar/webbplats/tillampning/kontroll.py` (kontroller över flera källor i data-model.md §7, kraven i FR-046, FR-047 och FR-050) så att T085 går igenom
- [ ] T089 [P] [US3] Implementera prisplatshållarna i `src/djpiggvar/webbplats/tillampning/platshallare.py` (`{pris:grundpaket}`, `{pris:extra_timme}`, `{pris:tillval.<id>}`, belopp inklusive moms från prisreglerna, research R26). Tester i `tests/unit/webbplats/test_platshallare.py`
- [ ] T090 [P] [US3] Skapa delarna `templates/delar/prisavsnitt.html.j2` (prismodell och serviceområde från prisreglerna, FR-022 och FR-032), `templates/delar/utrustning.html.j2` (designsystemets Equipment, FR-050), `templates/delar/fakta.html.j2` (designsystemets Facts, FR-051) och `templates/delar/vanliga_fragor.html.j2` (designsystemets FAQ)
- [ ] T091 [P] [US3] Skapa sidorna `templates/sidor/start.html.j2` (Hero, prisavsnitt, fakta, områden, eventtyper) och `templates/sidor/eventtyp.html.j2` (egen text och länk till kalkylatorn med eventtypen förvald)
- [ ] T092 [P] [US3] Skapa `templates/sidor/omrade.html.j2` för `/dj-linkoping/`, `/dj-norrkoping/`, `/dj-ostergotland/` och `/dj-goteborg/` med egen text, resekostnad, prisexempel (grundpaket och 4 timmar, plus resa) och lokala frågor (FR-046)
- [ ] T093 [P] [US3] Skapa `templates/sidor/vanliga-fragor.html.j2`, `templates/sidor/om-oss.html.j2` (utan DJ-lista tills US4) och `templates/sidor/404.html.j2`
- [ ] T094 [P] [US3] Skapa `templates/sidor/kontakt.html.j2` (avsnittet Företagsuppgifter från `config/foretag.toml`, FR-042), `templates/sidor/integritet.html.j2` (personuppgiftsansvarig, personuppgiftsbiträden, lagringstider och rättigheter med länk till IMY, FR-043) och `templates/sidor/bokningsvillkor.html.j2` (FR-048, med datumet villkoren gäller från)
- [ ] T095 [US3] Implementera JSON-LD per sida i `src/djpiggvar/webbplats/tillampning/strukturerad_data.py` enligt research R12 och R26: `EntertainmentBusiness` med `legalName`, `vatID`, `taxID` och adress från `config/foretag.toml`, `WebSite`, `Service` per eventtyp, `Service` med `areaServed` och `offers` på områdessidorna, `FAQPage`, `AboutPage`, `ContactPage`, `BreadcrumbList` och `dateModified`. Inga omdömen märks upp
- [ ] T096 [US3] Generera `sitemap.xml`, `robots.txt` och `llms.txt` i `src/djpiggvar/webbplats/tillampning/bygg.py` enligt formatet i `contracts/sajt.md`, och "Senast uppdaterad" per sida enligt research R26 (det senaste av innehållets datum och prisreglernas senaste ändring)
- [ ] T097 [US3] Skapa `lighthouserc.json` (alla sidor, mobilprofil, ≥ 95 i Performance, Accessibility, Best Practices och SEO) och lägg till Lighthouse CI och de nya sajttesterna i `.github/workflows/ci.yml`
- [X] T098 [US3] Fyll i Zappiamo AB:s riktiga uppgifter i `config/foretag.toml` (organisationsnummer, momsnummer, F-skatt, postadress, fakturaadress, telefon, e-post för fakturafrågor). Ägaren lämnar uppgifterna. Blockerar driftsättning av US3. *Status 2026-12-12: allt ifyllt. Telefon visas inte i den här versionen (ägarens beslut 2026-12-12) och kan läggas till senare i `config/foretag.toml`*
- [ ] T141 [US3] Skapa den delade mejlkorgen `faktura@zappiamo.se` i Google Workspace (`faktura_epost` i `config/foretag.toml`) och vidarebefordra den till jonas.hangvar@zappiamo.se. Skicka ett testmejl och anteckna stegen i `docs/drift.md`. Blockerar driftsättning av US2 och US3
- [ ] T142 [US3] Mobilmeny i `templates/delar/sidhuvud.html.j2` enligt designsystemets Header (menyknapp `dp-btn--ghost` som visar `.dp-nav` under 720 px, fungerar utan JavaScript med `<details>`). Ersätter den tillfälliga lösningen i `static/css/sajt.css` som döljer menyn på mobil
- [X] T143 [US3] Bakgrundsbild på startsidan: fältet `bild` på `Sida` (`contracts/innehallsmodell.md`), `templates/delar/hero.html.j2` med AVIF, WebP och JPEG i flera bredder via `src/djpiggvar/webbplats/tillampning/bilder.py`, tonad med token `overlay`. Bilden i `static/bilder/` utan metadata, med kort skärpedjup så att gästerna inte går att känna igen (`scripts/skarpedjup.py`, `static/bilder/start-hero.toml`, `scripts/bildvarianter.py`)
- [ ] T099 [US3] Implementera `scripts/indexnow.py` (skickar ändrade adresser till IndexNow, med nyckelfilen i `dist/`) och anropa det i `.github/workflows/deploy.yml` (FR-053). Testet `test_us3_s8_sokmotorer_far_besked` i `tests/unit/test_indexnow.py` kontrollerar med ett fejkat anrop att de ändrade adresserna skickas, och att ett fel från IndexNow syns i loggen utan att stoppa driftsättningen
- [ ] T100 [US3] Verifiera domänen i Google Search Console och Bing Webmaster Tools med TXT-poster hos GoDaddy, skicka in sitemap och anteckna stegen i `docs/drift.md` (FR-053)

**Checkpoint**: US1–US3 fungerar, och sajten kan lanseras med innehåll från ögonblicksbilden.

---

## Phase 6: User Story 4 - Redigera innehållet och DJ-sidorna (Priority: P4)

**Goal**: Redigerare ändrar innehåll och DJ-sidor i Sanity, och publicerade ändringar syns på
sajten inom 10 minuter via samma kontroller som kod (skivorna 5, 6 och 8)

**Independent Test**: Logga in i Studio, ändra en DJ-sida och publicera. Ändringen syns inom 10
minuter, ett utkast syns inte, och ett innehållsfel stoppar driftsättningen (quickstart.md §6).

### Tests for User Story 4 ⚠️

- [ ] T101 [P] [US4] Skriv tester för Sanity-källan i `tests/innehall/test_sanity_kalla.py` med uppspelade API-svar: GROQ-frågor per dokumenttyp, bara publicerade dokument, mappning till dataclasses, och att fel i innehållet ger byggfel med dokumentets namn och fältets svenska etikett (FR-029)
- [ ] T102 [P] [US4] Skriv tester för bildhanteringen i `tests/innehall/test_bilder.py`: AVIF och WebP i bredderna 400, 800 och 1 200 px, filnamn med bild-id och storlek, och att en träff i S3-cachen (moto) inte hämtar bilden igen (research R20)
- [ ] T155 [P] [US4] Skriv tester av Studios valideringsregler i `tests/innehall/test_studioregler.py`: kör `sanity documents validate --file` på påhittade dokument i `tests/data/sanity/giltiga.ndjson` och `ogiltiga.ndjson`. Bild utan alternativtext (`test_us4_s3_alternativtext_kravs`), omdöme utan källa eller datum (`test_us5_s4_omdome_kraver_kalla_och_datum`) och mix från en otillåten värd underkänns, och giltiga dokument godkänns (research R31). Om CLI:t inte fungerar utan inloggning: Vitest i `cms/` med motivering i R17
- [ ] T156 [P] [US4] Skriv `tests/e2e/test_us4_s8_utan_cms.py`: Playwright blockerar `*.sanity.io` mot den byggda sajten, och sidorna, kalkylatorn och förfrågan fungerar (`test_us4_s8_sajten_fungerar_utan_cms`, FR-031, med `bevis`). Lägg till ett import-linter-kontrakt i `pyproject.toml` som förbjuder `djpiggvar.ingangar.lambda_api` och `djpiggvar.ingangar.lambda_utskick` att importera `djpiggvar.innehall`
- [ ] T157 [US4] Skapa testhjälpen `tests/sanity/klient.py` (`urllib`): skapa utkast, publicera och avpublicera via Actions API, ta bort, och fråga med `perspective`. Testdokument får id med prefixet `test-<körning>-` och tas bort av en fixture. Ett städsteg tar bort rester äldre än ett dygn. Markören `sanity` och målet `make test-sanity`, och testerna hoppar över sig själva utan token (research R31)
- [ ] T158 [US4] Skriv integrationstester mot testprojektet i `tests/sanity/test_us4_innehall.py`: `test_us4_s2_utkast_syns_inte` (ett utkast finns inte i `dist/` efter bygge med `INNEHALL=sanity`) och `test_us4_s4_ny_dj_publiceras` (en publicerad DJ ger en DJ-sida, finns på Om oss, i sitemap, i `llms.txt` och som `Person`), och att mappningen klarar riktiga API-svar (kompletterar T101)
- [ ] T159 [US4] Skriv testerna mot testmiljön i `tests/sanity/test_us4_testmiljo.py`: `test_us4_s1_publicering_syns_inom_10_minuter` (publicera via Actions API, vänta tills ändringen syns på `test.djpiggvar.zappiamo.se` och mät tiden), `test_us4_s5_innehallsfel_stoppar_publiceringen` (ogiltigt dokument via API, körningen av `publicera.yml` fallerar, testsajten är oförändrad och felmejlet har skickats till SES-simulatorn) och `test_us4_s7_avpublicerad_dj_omdirigeras` (301 till `/om-oss/`). Kräver T148–T151 och T114–T115
- [ ] T103 [P] [US4] Skriv sajttester i `tests/sajt/test_us4_dj.py`: `test_us4_s4` (en ny DJ ger en DJ-sida, finns på Om oss, i sitemap, i `llms.txt` och som `Person` och `ProfilePage`), att DJ-sidan saknar pris och boka-knapp (FR-035), och `test_us4_s7` (en borttagen slug ger en omdirigering till `/om-oss/` i `src/djpiggvar/webbplats/tillampning/omdirigeringar.py`)

### Implementation for User Story 4

- [ ] T104 [US4] Skapa Sanity-projektet `djpiggvar` på gratisplanen med datasetet `production`. Kontrollera planens villkor, var datan lagras och personuppgiftsbiträdesavtalet (research R18) och anteckna resultatet i `docs/drift.md`
- [ ] T154 [US4] Skapa testprojektet `djpiggvar-test` i Sanity på gratisplanen (research R31): driftsätt samma schema från `cms/` med projekt-id från en miljövariabel, skapa en robot-token med skrivrätt som bara gäller testprojektet och lägg den som hemlighet i GitHub-miljön `sanity-test`, och skapa webhooken mot `publicera.yml` med miljön `test`. Kontrollera att gratisplanen tillåter ett andra projekt, vilka roller en robot-token kan få och att `sanity documents validate --file` fungerar utan inloggning. Anteckna i `docs/drift.md`
- [ ] T105 [US4] Skapa Sanity Studio i `cms/` (`package.json`, `sanity.config.ts`, `tsconfig.json` i strikt läge, Biome) och lägg till lint och typkontroll av `cms/` i `.github/workflows/ci.yml`
- [ ] T106 [P] [US4] Skapa de gemensamma typerna i `cms/schemas/falt/` (språkfält, bild med obligatorisk svensk alternativtext enligt FR-030, social länk) enligt `contracts/innehallsmodell.md`
- [ ] T107 [P] [US4] Skapa dokumenttyperna `sida`, `eventtyp`, `fraga`, `omrade`, `tillval_text`, `bokningsvillkor`, `fakta` och `installningar` i `cms/schemas/` enligt `contracts/innehallsmodell.md`, med varningen för belopp i fri text (FR-032)
- [ ] T108 [US4] Skapa dokumenttypen `dj` i `cms/schemas/dj.ts` enligt `contracts/innehallsmodell.md` (även `spelar_sedan`, varning när slug ändras efter publicering, inga fält för pris eller bokning enligt FR-035)
- [ ] T109 [US4] Konfigurera Studios struktur i `cms/struktur.ts` så att sidor, eventtyper och områden har fasta id och inte kan skapas eller tas bort, och `installningar`, `bokningsvillkor` och `fakta` är enskilda dokument
- [ ] T110 [US4] Implementera Sanity-källan som skyddslager i `src/djpiggvar/innehall/adaptrar/sanity.py` (GROQ via `urllib` mot `apicdn`, bara publicerade dokument) så att T101 går igenom
- [ ] T111 [US4] Implementera `src/djpiggvar/innehall/adaptrar/bilder.py` och en bucket för bildcachen i `infra/stackar/site_stack.py`, så att T102 går igenom. Bilderna renderas med `<picture>`, `srcset`, `width` och `height`
- [ ] T112 [US4] Lägg till dataclassen `dj` i `src/djpiggvar/innehall/doman/modeller.py` och skapa `templates/sidor/dj.html.j2` (designsystemets DJProfile, utan pris och bokning för den enskilda DJ:n) och DJ-listan med DJCard på `templates/sidor/om-oss.html.j2`
- [ ] T113 [US4] Implementera `src/djpiggvar/webbplats/tillampning/omdirigeringar.py` (jämför med föregående sitemap i S3) och lägg till en CloudFront KeyValueStore som CloudFront Function läser för 301 i `infra/stackar/site_stack.py` (research R21), så att T103 går igenom
- [ ] T114 [US4] Skapa `.github/workflows/publicera.yml`: `workflow_dispatch` med indata `miljo` (`produktion` eller `test`, där test bygger från testprojektet i Sanity och driftsätter till testmiljön) och en schemalagd körning varje natt, `concurrency: publicera` utan `cancel-in-progress`, bygge med `INNEHALL=sanity`, sajttester, Lighthouse på en sida per sidtyp, driftsättning, omdirigeringar och IndexNow (research R19)
- [ ] T115 [US4] Implementera `scripts/publiceringsfel.py` som vid fel skickar ett mejl på svenska via SES till GitHub-variabeln `PUBLICERING_MOTTAGARE`, med sida och fält, och anropa det från `publicera.yml` (FR-029, US4-5)
- [ ] T116 [US4] Utöka OIDC-rollen i `infra/stackar/drift_stack.py` med det publiceringen kräver (S3, invalidering, KeyValueStore, `ses:SendEmail` från identiteten) och uppdatera `tests/infra/test_grundstackar.py`
- [ ] T117 [US4] Skapa `.github/workflows/sakerhetskopia.yml` (nattlig `sanity dataset export` med bilder) och en bucket med versionshantering och livscykel på 90 dagar i `infra/stackar/drift_stack.py`. Beskriv återställning i `docs/drift.md` (research R24)
- [ ] T118 [US4] Driftsätt Studio med `npx sanity deploy`, för över ögonblicksbildens struktur till `production` med verkligt innehåll från ägaren, skapa Sanity-webhooken med en finkornig GitHub-token (bara `Actions: write`, ett års giltighet), bjud in redigerarna och anteckna stegen i `docs/drift.md` (quickstart.md §8 steg 7–9)
- [ ] T119 [US4] Skriv instruktionen för redigerare på högst en sida i `docs/redigerare.md` (SC-009), även att priser inte skrivs i fri text
- [ ] T160 [US4] Skapa `.github/workflows/sanity.yml` (research R31): T158 på PR:er som ändrar `cms/`, `src/djpiggvar/innehall/`, `src/djpiggvar/webbplats/`, `templates/` eller `tests/sanity/`, och T158 och T159 varje natt och manuellt. Miljön `sanity-test`, `concurrency: sanity-test` och städsteget från T157. Lägg till T155 och T156 i `.github/workflows/ci.yml`. `sanity.yml` är inte ett krav i grenskyddet
- [ ] T120 [US4] Gör den manuella kontrollen i produktion: US4-6 (en borttagen redigerare kan inte logga in, avvikelsen i planens Complexity Tracking) och en publicering i produktion som syns inom 10 minuter. Övriga scenarier i US4 testas automatiskt (T155–T160). Anteckna resultatet i `docs/drift.md`

**Checkpoint**: Innehållet redigeras i Sanity, och US1–US3 fungerar som tidigare.

---

## Phase 7: User Story 5 - Lyssna på DJ:arna och se vad de gör (Priority: P5)

**Goal**: Mixar som laddas vid klick, sociala länkar och omdömen med källa, utan anrop till
tredje part innan besökaren väljer det (skiva 9)

**Independent Test**: Öppna en DJ-sida och startsidan med nätverksövervakning. Inga anrop till
andra värdar förrän besökaren klickar på Spela, och omdömen visas (quickstart.md §6).

### Tests for User Story 5 ⚠️

- [ ] T121 [P] [US5] Skriv nätverkstestet i `tests/e2e/test_tredje_part.py`: inga anrop till andra värdar på någon sida innan ett klick (`test_us5_s3`, SC-010), och efter ett klick på Spela anropas bara den valda musiktjänsten (`test_us5_s2`). Båda anropar `bevis(page, …)` i slutet (constitution II, research R30)
- [ ] T122 [P] [US5] Skriv sajttester i `tests/sajt/test_us5.py`: sociala länkar med tjänstens namn och `sameAs` i JSON-LD (`test_us5_s1`), omdömen på startsidan, eventtypsidor och områdessidor utan strukturerad data för omdömen (`test_us5_s4`), och att mixkortet utan JavaScript länkar till tjänsten
- [ ] T123 [P] [US5] Skriv tester i `tests/unit/webbplats/test_inbaddning.py` för omvandling av länkar från SoundCloud, Mixcloud och Spotify till inbäddningsadresser, och att andra värdar underkänns

### Implementation for User Story 5

- [ ] T124 [US5] Skapa dokumenttypen `omdome` i `cms/schemas/omdome.ts` och objektet `mix` i `cms/schemas/dj.ts` enligt `contracts/innehallsmodell.md` (tillåtna värdar för mixar, källa, datum och samtycke obligatoriska)
- [ ] T125 [US5] Lägg till dataclasserna `omdome` och `mix` i `src/djpiggvar/innehall/doman/modeller.py`, fiktiva omdömen och mixar i `tests/data/innehall/` och omdömen utan källa eller datum i byggkontrollen i `src/djpiggvar/webbplats/tillampning/kontroll.py`
- [ ] T126 [US5] Implementera `src/djpiggvar/webbplats/tillampning/inbaddning.py` så att T123 går igenom
- [ ] T127 [US5] Skapa `templates/delar/mixkort.html.j2` (designsystemets MixCard med tjänstens namn och texten om cookies före klick) och lägg in mixarna på `templates/sidor/dj.html.j2`
- [ ] T128 [US5] Implementera fasaden i `frontend/src/mixspelare.ts` som ersätter kortet med tjänstens `<iframe>` vid klick
- [ ] T129 [US5] Lägg till `frame-src https://w.soundcloud.com https://www.mixcloud.com https://open.spotify.com` i CSP i `infra/stackar/site_stack.py` och i `tests/infra/test_grundstackar.py`
- [ ] T130 [US5] Skapa `templates/delar/omdome.html.j2` (designsystemets Review) och visa de tre senaste på startsidan och de senaste per eventtyp och område
- [ ] T131 [US5] Visa sociala länkar (designsystemets `.dp-links`) på DJ-sidan och verksamhetens länkar i sidfoten, och lägg till `sameAs` i `src/djpiggvar/webbplats/tillampning/strukturerad_data.py`, så att T121 och T122 går igenom

**Checkpoint**: Alla user stories fungerar oberoende av varandra.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Röktest, mätning, tillgänglighet och lansering (skiva 10)

- [ ] T132 [P] Skriv röktestet i `tests/smoke/test_produktion.py` enligt quickstart.md §9 (alla sidor 200 över HTTPS, `/llms.txt`, `/sitemap.xml` och US1-1 via API:t) och kör det efter driftsättning i `deploy.yml` och `publicera.yml`
- [X] T133 [P] Lägg till kontroller av tillgänglighet med axe i Playwright i `tests/e2e/test_tillganglighet.py` för varje sidtyp (WCAG 2.1 AA)
- [X] T134 [P] Skapa `docs/ai-fragor.md` med 10 fasta frågor och mallen `docs/ai-matning.md` för den månatliga mätningen (SC-011, research R26)
- [ ] T135 Säkerställ grindarna före lansering: att `.github/workflows/ci.yml` och grenskyddet på `main` innehåller alla steg som constitution räknar upp (lint, typkontroll, arkitekturkontroll, enhetstester, end-to-end, Lighthouse från T097, validering av strukturerad data, täckningsgrinden från T165, CodeScene och syntes av infrastrukturen), och att CodeScene-kontrollen är ett krav för merge. Förutsätter att ägaren har kopplat CodeScene till repot (`docs/drift.md` §3) *(Ändrad 2026-12-12: täckningsgrinden flyttad till T165 i US1.)*
- [ ] T136 Gå igenom ägarens beslut före lansering och lägg in dem: bokningsvillkor (juridiskt granskade), svaren i vanliga frågor, beskrivningar av utrustningen och verkliga siffror i Sanity (plan.md, öppen punkt 8)
- [ ] T137 Kör Googles Rich Results Test och validator.schema.org manuellt på en sida per sidtyp och anteckna resultatet i `docs/drift.md` (SC-006)
- [ ] T138 Kör hela quickstart.md mot produktion, gör den första mätningen av SC-008 och SC-011 och anteckna resultatet i `docs/ai-matning.md`
- [ ] T139 [P] Gå igenom `docs/doman/ordlista.md` och `docs/doman/kontextkarta.md` mot koden och uppdatera dem där begrepp eller relationer har ändrats (constitution VIII)
- [ ] T140 [P] Om implementationen har krävt ändringar i komponenterna: uppdatera `design-system/` och publicera samma filer till designsystemet i Claude (artefakten DJ Piggvar, se `CLAUDE.md`)
- [ ] T161 En månad efter lansering: jämför den faktiska kostnaden i AWS Cost Explorer och Sanitys användning med SC-007 (under 50 kr i månaden) och anteckna resultatet i `docs/drift.md`
- [ ] T162 Kontrollera SC-009 manuellt: en DJ utan teknisk bakgrund följer `docs/redigerare.md`, ändrar sin DJ-sida (text, foto och en mix) och publicerar. Mät tiden mot 10 minuter och anteckna resultatet och DJ:ns synpunkter i `docs/drift.md`
- [X] T167 Korta byggtiderna i CI: cachea `.mypy_cache` i `.github/workflows/ci.yml` (sparas från `main`, återställs på PR:er) och Chromium för Playwright per version i `.github/actions/chromium/` (sedan T166 `.github/actions/playwright/`, med WebKit), som `ci.yml` och `granskning.yml` använder. *(Tillagd 2026-12-12. Före: mypy 54 s, Playwright 19–27 s.)*
- [X] T144 Visuellt granskningsunderlag (research R30): `.github/workflows/granskning.yml` bygger `main` och PR:en, tar skärmbilder och video och lägger en kommentar på PR:en med bilderna från grenen `granskning`
- [X] T145 Fixturen `bevis` i `tests/e2e/conftest.py` som sparar en skärmbild per acceptansscenario med scenariots id som namn, och `tests/e2e/test_granskning.py` med helsidesbilder (dator och mobil) och videoflöden
- [X] T146 `scripts/granskning.py` som jämför före och efter med Pillow, gör GIF av videorna och skriver kommentaren
- [X] T147 Constitution 2.2.0 (förslag): visuellt granskningsunderlag och bevis per scenario i Arbetsflöde och princip II
- [X] T152 Constitution 2.3.0 (förslag): regler för AWS-regioner i princip VII, research R3 utan certifikatstack
- [X] T153 Constitution 2.3.1 (förslag): granskningsunderlaget bara när PR:en kan ändra det som syns; `paths-ignore` i `.github/workflows/granskning.yml` (R30)
- [X] T163 Constitution 2.4.0 (förslag): agentgranskning med frisk kontext på varje PR (research R32): `.claude/skills/granska-pr/SKILL.md` och `.github/workflows/agentgranskning.yml`
- [X] T176 Agentgranskning på begäran (research R32): `.github/workflows/agentgranskning.yml` granskar när PR:en öppnas eller blir klar, inte vid varje push, och igen med etiketten `granska-igen`. `.claude/skills/granska-pr/SKILL.md` granskar då bara det som ändrats, och `CLAUDE.md` säger att *Förslag* om formuleringar inte rättas i samma PR *(Tillagd 2026-12-12. Varje rättelse gav en ny granskning med nya småförslag.)* *(Ändrad 2026-12-14: *Förslag* om dokumentation och formalia rättas nu i samma PR, se T232.)*
- [X] T164 Ägaren installerar Claude GitHub App på repot och lägger in hemligheten `CLAUDE_CODE_OAUTH_TOKEN` (`claude setup-token`), se `docs/drift.md` §3
- [X] T174 Constitution 2.5.0 (förslag): princip III följer CodeScene-grinden, nya filer 10,0 utan kritiska regler och ändrade ≥ 9, med fullständig granskning före commit. `CLAUDE.md` regel 9 *(Tillagd 2026-12-12. PR #29 fälldes av Bumpy Road Ahead trots 9,84.)*
- [X] T166 Mobillayout (FR-054, SC-012): `tests/e2e/test_mobil.py` öppnar varje sida i WebKit (iPhone) och Chromium (Android) i 320 och 390 px och båda temana och kräver 0 element utanför skärmen. Testet mäter också kalkylatorn efter en beräkning och innehåll som klipps av. Rättat i `design-system/components/bundle.css`: datum- och tidsfält i Safari på iPhone och rubriken i hjältesektionen. WebKit installeras i `make install` och CI. Kontrollen på en riktig iPhone efter driftsättning: issue #26
- [X] T168 Agentgranskningen väntar på grenskyddets obligatoriska kontroller och hoppar över granskningen när någon är röd (research R32 punkt 6): `.github/workflows/agentgranskning.yml`
- [X] T169 Nya uppgifts-id utan krockar mellan parallella sessioner (research R33): `scripts/uppgifter.py nasta` räknar med `main`, arbetskopian och öppna PR:er, och `tests/unit/test_uppgifter.py` fångar dubbla id på merge-resultatet *(Tillagd 2026-12-12.)*
- [X] T170 Avbockning efter merge (research R33): `.github/workflows/bocka-av.yml` och `scripts/uppgifter.py bocka-av` bockar av raden `Klara uppgifter: …` i PR-texten, så att PR:er inte ändrar intilliggande rader i `tasks.md` *(Tillagd 2026-12-12.)*
- [X] T171 Märk PR:er med konflikt (research R33): `.github/workflows/konflikter.yml` och `scripts/konflikter.py` sätter etiketten `konflikt` med en kommentar och tar bort den när konflikten är löst *(Tillagd 2026-12-12.)*
- [X] T172 Ägaren lägger in deploy-nyckeln `BOCKA_AV_NYCKEL` i miljön `bocka-av` och flyttar grenskyddet på `main` till en ruleset med undantag för deploy-nycklar, se `docs/drift.md` §3 *(Tillagd 2026-12-12.)*
- [X] T173 Låt `.github/workflows/bocka-av.yml` också uppdatera Framdrift på projektboarden. Kräver en token med skrivrätt till organisationens projekt, eftersom `GITHUB_TOKEN` inte når det *(Tillagd 2026-12-12.)*
- [X] T175 Byt `pull_request_target` mot `push` till `main` i `.github/workflows/bocka-av.yml` (PR:en hittas via commiten) och mot `pull_request` i `.github/workflows/konflikter.yml`. GitHub stänger av `pull_request_target` för publika repon, så T170 och T171 startade aldrig (research R33) *(Tillagd 2026-12-12.)*
- [X] T178 Framdrift i fasernas issues: `scripts/uppgifter.py framdrift` och jobbet `framdrift` i `.github/workflows/bocka-av.yml` skriver klara/alla uppgifter i varje fas-issue efter varje push till `main`, så att framdriften syns i Orca, som visar issuen men inte projektets fält (research R33) *(Tillagd 2026-12-12.)*
- [X] T179 Receptet för en PR som byggde på en annan, squash-mergad PR (research R33): konfliktkommentaren i `scripts/konflikter.py` och CLAUDE.md visar `git rebase --onto origin/main <den mergade grenen>`, så att bara de egna commitarna flyttas *(Tillagd 2026-12-12.)*
- [X] T180 Framdriften på korten i Orca: `scripts/uppgifter.py framdrift` skriver också klara/alla sist i fas-issuens titel (`[001] US1: … · 13/25`), eftersom Orca-korten bara visar titeln (research R33) *(Tillagd 2026-12-12.)*
- [X] T181 Research R33 punkt 5 (`research.md`) nämner att framdriften också står sist i fas-issuens titel (T180), eftersom Orca-korten bara visar titeln, så att beslutet går att spåra från research (förslag i granskningen av #36) *(Tillagd 2026-12-12.)*
- [X] T182 Felmeddelandets punkt står i höjd med första raden när meddelandet bryts på flera rader (issue #42): `.dp-error` i `design-system/components/bundle.css` justerar mot överkanten och punkten centreras i första radens höjd. `tests/e2e/test_felmeddelande.py` mäter punkten i en skärmbild *(Tillagd 2026-12-13.)*
- [X] T183 Publicera ändringarna i `design-system/` till designsystemets källa på claude.ai, i samma PR som nästa designändring. Väntar på publicering: punkten i `.dp-error` (T182) och de nya priserna och områdena i förhandsvisningarna för Calculator, Equipment, FAQ och Footer (T184) *(Tillagd 2026-12-13.)*
- [X] T187 Designsystemet publiceras till artefakten DJ Piggvar i Claude med Artifact-verktyget, inte med `/design-sync`: `CLAUDE.md` och T140 länkar till artefakten och beskriver hur, eftersom fristående Claude Design (claude.ai/design) stänger 2026-12-14 *(Tillagd 2026-12-13.)*
- [X] T190 Kortare väntan före agentgranskningen: `.github/workflows/agentgranskning.yml` väntar tills alla kontroller som rulesetet kräver finns på PR:en i stället för en fast paus på 30 s, och följer dem var 10:e sekund i stället för var 20:e (research R32 punkt 6) *(Tillagd 2026-12-13. Väntan var 70–115 s, granskningen 45–120 s.)*
- [X] T191 CI hoppar över bygge, sajttester och end-to-end när PR:en bara ändrar sådant som inte påverkar sajten: `scripts/sajtandring.py` läser `paths-ignore` i `.github/workflows/granskning.yml`, så att listan står på ett ställe, och jobbet i `.github/workflows/ci.yml` blir grönt utan att köra stegen. Ändringar i `ci.yml` kör alltid jobbet. Diffen tas med `--no-renames`, så att en fil som flyttas från sajtens kod till exempelvis `docs/` ger en körning. `tests/unit/test_sajtandring.py` (research R30) *(Tillagd 2026-12-13. Jobbet tog 80–100 s även för PR:er med bara dokument.)*
- [X] T192 `.github/workflows/konflikter.yml` har en concurrency-grupp per gren (`konflikter-${{ github.ref }}`), så att en push till `main` inte avbryter en PR:s körning och lämnar kontrollen `markera` röd på PR:en. En PR:s körning rör bara sin egen PR (`scripts/konflikter.py <nummer>`), så att två samtidiga körningar inte postar kommentaren två gånger (research R33) *(Tillagd 2026-12-13. Hände på #51 när en annan PR mergades 12 s efter push.)*
- [X] T230 `scripts/uppgifter.py nasta` räknar också med `tasks.md` i alla lokala worktrees (`git worktree list --porcelain`), också det som inte är committat, så att en session ser id som en annan session på samma maskin har tagit men inte pushat. En worktree som saknar filen eller inte går att läsa hoppas över med en varning på stderr, och `nasta` skriver ändå ut ett id (research R33 punkt 2, issue #94) *(Tillagd 2026-12-13. #90 och #92 tog båda T223 med två minuters mellanrum, innan någon av dem hade pushat.)*
- [X] T231 Krock mellan uppgifts-id märks efter merge: `scripts/konflikter.py` sätter etiketten `konflikt` och skriver en kommentar som namnger id:na på en öppen PR som lägger till ett uppgifts-id som nu finns på `main`, vid push till `main` och när PR:en uppdateras. Etiketten tas bort först när PR:en varken har textkonflikt eller id-krock. Etiketten varnar men spärrar inte merge (research R33 punkt 6, issue #94) *(Tillagd 2026-12-13. Testet för unika id körs på merge-resultatet när PR:en pushas, inte när den mergas, så två gröna PR:er gav en röd `main`.)*
- [X] T209 Agentgranskningen startar direkt och körs parallellt med CI: steget som väntar på de obligatoriska kontrollerna tas bort ur `.github/workflows/agentgranskning.yml`, och granskaren läser `gh pr checks` sist och skriver läget i kommentaren (`.claude/skills/granska-pr/SKILL.md`, research R32 punkt 6) *(Tillagd 2026-12-13. Efter T190 var väntan median 45 s av 108 s, och omkring 90 s för PR:er med kod.)*
- [X] T193 Ägaren svarar på frågorna i research R34 (agentens identitet på GitHub, åtkomsten till GitHub i sandlådan, listan över skyddade filer och tidsgräns), start från Orca utreds, och R34 ändras från utkast till beslut *(Tillagd 2026-12-13.)*
- [X] T194 Lägg in autonoma sessioner i `.specify/memory/constitution.md` under Arbetsflöde och kvalitetsgrindar (de fyra lagren och när agenten stannar och frågar ägaren, research R34) och i `CLAUDE.md` under Arbetsflöde. MINOR-ändring av konstitutionen, kräver ägarens godkännande. Förutsätter T193
- [X] T195 Ägaren skapar en GitHub App i organisationen för alla autonoma sessioner, installerad bara på det här repot, med rätt till innehåll, PR:er, issues och organisationens projekt men inte arbetsflöden. Appens privata nyckel läggs i ett eget valv i 1Password och tas bort från disken. I samma valv lägger ägaren en token från `claude setup-token` för sessionernas inloggning i Claude Code. Kravet på ägarens godkännande görs i T200. Kontrollera att en PR som appen öppnar startar arbetsflödena i CI och får en agentgranskning (research R32), och lägg appen i `allowed_bots` i `.github/workflows/agentgranskning.yml` om det behövs. Stegen skrivs i `docs/drift.md` §3. Kontrollera att agenten kan pusha en gren och öppna en PR, och att PR:en inte går att merga förrän ägaren har godkänt den (research R34 punkt 1). Kontrollera också att statusen *Ägarens godkännande* blir röd på en av ägarens PR:er när appen ändrar grenen med `git push` och med contents-API:t, innan någon autonom session körs *(Ändrad 2026-12-13: kravet på godkännande flyttat till T200.)*
- [X] T200 Statusen *Ägarens godkännande* (research R34 punkt 1): `scripts/agarens_godkannande.py` och `.github/workflows/agarens-godkannande.yml` sätter statusen på PR:ens senaste commit. Grön direkt när en ägare har skapat PR:en och bara ägare har pushat till grenen, annars röd tills en ägare har godkänt den senaste commiten. `tests/unit/test_agarens_godkannande.py` skrivs först. Efter merge: kontrollera statusen på nästa PR, lägg den som krav i rulesetet `main` och ta bort rulesetet `main-godkannande`, som låste ägarens egna PR:er i Orca. Stegen skrivs i `docs/drift.md` §3 *(Tillagd 2026-12-13.)*
- [X] T196 Nono-profil för autonoma sessioner (research R34 punkt 2), skapad per session av `scripts/agentprofil.py` med tester, och startskriptet `agent/start.sh` som kör Claude Code i sandlådan för en worktree och startas med `orca terminal create --command`. Startskriptet, profilen och `scripts/agenttoken.py` körs från en egen klon av `main` som ingen sandlåda når, aldrig från worktreen eller genom huvudrepots `.git`. Starten hämtar `main` från GitHub till klonen och avbryts om hämtningen misslyckas. Skriptet avslutar sessionen efter 35 minuter. Claude Code får en egen konfigurationskatalog (`CLAUDE_CONFIG_DIR`) och ingen åtkomst till ägarens `~/.claude`, och inloggningen prövas genom nonos proxy med token från T195. Pröva också var CodeScene-MCP:n sparar inloggningen från `cs-mcp auth` och om den fungerar i sandlådan. Skrivrätt bara till worktreen, huvudrepots `.git` och en temp-katalog, skrivskydd för `.claude/`, `.mcp.json`, hookskripten samt `hooks/` och `config` i `.git`, ingen åtkomst till `~/.aws`, `~/.ssh`, nyckelringen och Orcas uttag, nätverk bara till värdarna på listan, ingen åtkomst till 1Passwords uttag, och GitHub genom nonos proxy, som hämtar appens token med `scripts/agenttoken.py` utanför sandlådan (nyckeln med `op read`, signering med `openssl`) och nekar anropen för merge, rulesets och hemligheter. `tests/unit/test_agenttoken.py` skrivs först. Listan över värdar tas fram genom att köra en hel session och `make check` i sandlådan. Pröva också hur en sökväg görs läsbar men inte skrivbar och om Orcas statusvisning fungerar för sessionen. Beskriv start, felsökning och installationen av `nono` och `op` i `docs/autonomt.md`. Förutsätter T195
- [ ] T207 End-to-end-testerna i sandlådan (research R34, *Prov i sandlådan*): Chromium nekas att registrera sin Mach-tjänst, och den lokala testservern nekas att lyssna på en port. Pröva vilka Seatbelt-regler och portar som behövs för Chromium och WebKit, och väg dem mot vad de öppnar. Till dess kör en autonom session `make check` och läser end-to-end från CI (`docs/autonomt.md`) *(Tillagd 2026-12-13.)*
- [ ] T208 CodeScene-MCP:n i sandlådan (research R34, *Prov i sandlådan*): MCP:ns verktyg `cs` kontrollerar sin licens mot `api.codescene.io` utan att använda nonos proxy, så granskningen nekas. Pröva att ge just `cs` en egen sandlåda med nonos `command_policies`: programfilen låst med sökväg och kontrollsumma, eget nätverk, bara läsrätt till worktreen och en miljö där `CS_ONPREM_URL` och liknande inte går att sätta. Sessionen behåller nätverkslistan. `agent/i_sandladan.sh` startar i dag Claude Code utan MCP-servrar, så det ska också starta CodeScene-MCP:n när token finns, till exempel med en egen `--mcp-config` som bara har den servern, och det prövas i en riktig session. Annars syns token i sessionens miljö utan att granskningen fungerar. Tre saker ska visas: att reglerna gäller när MCP:n startar `cs`, att eget nätverk för ett kommando fungerar på macOS, och att inga argument till `cs` kan peka om det till en annan server. Öppna inte direkta anslutningar för hela sandlådan. Till dess är `DJPIGGVAR_CODESCENE_TOKEN` tom, och en autonom session rättar kodhälsan efter kontrollen i CI *(Tillagd 2026-12-13. Ändrad samma dag: egen sandlåda för `cs` i stället för en licens som hämtas före start.)*
- [ ] T210 Flytta det mesta av `agent/start.sh` till Python med tester (research R34, *Starten skriver aldrig i agentens katalog*). Skriptet körs utanför sandlådan och har inga automatiska tester, och två av de blockerande fynden i granskningen av #69 låg där. Kvar i bash blir bara hämtningen av `main` till klonen, omstarten därifrån, `exec` av nono och `agent/i_sandladan.sh`, som körs inne i sandlådan. Till Python flyttas inläsningen av inställningarna, kontrollerna före start (agentens katalog är ingen länk och löses upp som de andra sökvägarna, egen worktree, inget eget repo eller undermodul, `safe.bareRepository`), skrivningen av git-konfigurationen och anropet till `scripts/agentprofil.py`. Testerna skrivs först och ska täcka fallen från granskningarna: en länk där en katalog väntas, en länk där en fil ska skrivas, och en worktree som pekar på gits data i agentens katalog. Skriptet ska gå att köra med datorns egen `python3` (3.9) och läggs i listan över skyddade filer i `scripts/agentprofil.py` *(Tillagd 2026-12-13 efter fjärde agentgranskningen av #69.)*
- [X] T211 Tjänstekonto i 1Password med läsrätt bara till agentens valv (research R34, *Tjänstekonto med läsrätt till ett valv*). Ägaren kontrollerar först att planen i 1Password har tjänstekonton, vilka gränser för antal anrop de har och om läsningarna syns i 1Passwords logg, och beslutar sedan. Blir svaret ja skapar ägaren tjänstekontot med läsrätt till agentens valv och ett slutdatum för token, lägger token i ett annat valv och flyttar CodeScenes token (`CS_ACCESS_TOKEN`) till agentens valv. Testerna ändras först: `test_op_far_inga_inloggningar_fran_miljon` i `tests/unit/test_agenttoken.py` ska bara kräva att Connect och `OP_SESSION_*` tas bort, och nya tester visar att `OP_SERVICE_ACCOUNT_TOKEN` går igenom. Sedan ändras `op_miljo` i `scripts/agenttoken.py` efter det, och docstringen och kommentaren vid `OP_INLOGGNINGAR` skrivs om. `agent/start.sh` tar bort `OP_SERVICE_ACCOUNT_TOKEN`, `OP_CONNECT_*` och `OP_SESSION_*` ur ägarens miljö redan innan det läser med `op read`, som `op_miljo` gör (ägarens terminal har en gammal, ogiltig token från en annan uppsättning), läser sedan tjänstekontots token med `op read` genom appen (Touch ID), avslutar appens inloggning och sätter `OP_SERVICE_ACCOUNT_TOKEN` bara för `nono run`. Med en uttrycklig flagga hoppar startskriptet över läsningen genom appen och tar token från en variabel med ett eget namn för projektet, för agentloopar som ägaren litar på. Utan flaggan används den variabeln inte. `docs/autonomt.md` visar hur variabeln sätts bara för loopens kommando och inte exporteras i skalprofilen. Kontrollera att `scripts/agentprofil.py` inte släpper in `OP_SERVICE_ACCOUNT_TOKEN` eller projektets variabel i `environment.allow_vars`, och lägg till ett test för det. Pröva att nono läser inloggningen till Anthropic och CodeScenes token med tjänstekontot, att sandlådan inte kan läsa token, till exempel i nonos miljö med `ps`, och att `op signout` avslutar appens inloggning. Skriv resultatet och ägarens beslut i research R34 och stegen i `docs/autonomt.md` och `docs/drift.md` §3. T196 är klar. Görs före T199 *(Ändrad 2026-12-13: token fick inget slutdatum, och CodeScenes token flyttas först i T208, se research R34, *Tjänstekontot infört*, och issue #85.)*
- [X] T197 Hooks för autonoma sessioner (research R34 punkt 3): `scripts/agentskydd.py` läser anropet från PreToolUse och nekar förstörande kommandon, skrivning till skyddade filer (också skydden själva, bland dem `scripts/subagentskydd.py` från R35, och `.github/actions/`), andra MCP-verktyg än CodeScene och, efter 30 minuter, allt utom anropen för att lämna över. Kontrollera att hooks och `permissions.deny` gäller i alla behörighetslägen. Pröva också om en session kan stänga av sina egna hooks genom att skriva `settings.json` i sin `CLAUDE_CONFIG_DIR` medan den körs (till exempel `disableAllHooks` eller egna `permissions.allow`), och om sådana inställningar går före projektets `.claude/settings.json`. Skyddet räknas inte som klart förrän det är prövat (femte agentgranskningen av #69). `agent/i_sandladan.sh` kopplar in skriptet från klonen av `main` med `--settings` och `--setting-sources project`, inte `.claude/settings.json` i worktreen, som också hade gällt ägarens egna sessioner och kört grenens version av skriptet. `tests/unit/test_agentskydd.py` skrivs först, med ett test per regel och tester för kända kringgåenden (`git -C`, `bash -c`, relativa sökvägar). Resultatet av proven står i research R34, *Prov av hooks* *(Ändrad 2026-12-13: inkopplingen flyttad från `.claude/settings.json` till starten, efter provet som visade att en inställningsfil med lägre rang kan stänga av hooks och ändra hookens miljö.)*
- [X] T198 Stop-hook som kör `make check` och bara låter en autonom session sluta på grönt, efter kommandot `scripts/agentskydd.py fraga` eller när tiden är slut (research R34, *Så slutar en session*), och revisionsspåret: `scripts/agentskydd.py` skriver en rad per beslut i en loggfil utanför worktreen (research R34, *Revisionsspår*). Kommandot `fraga` läggs till bland det som hooken tillåter efter 30 minuter (`lamnar_over`). Stop-hooken läggs i `installningar` i `scripts/agentskydd.py`, som starten redan ger till Claude Code. Tester i `tests/unit/test_agentskydd.py`. Förutsätter T197 *(Ändrad 2026-12-13: Stop-hooken ligger i `scripts/agentstopp.py` och revisionsspåret i `scripts/agentsession.py`, med testerna i `tests/unit/test_agentstopp.py` och `tests/unit/test_agentsession.py`, eftersom kodhälsan i `scripts/agentskydd.py` annars föll. Kommandot skrivs `python3 scripts/agentskydd.py fraga '<frågan>'`, se research R34, *Prov av Stop-hooken*.)*
- [X] T205 Härda agentgranskningen mot text från agentens gren, innan någon autonom session öppnar en PR (research R34 punkt 1). `CLAUDE_CODE_OAUTH_TOKEN` ligger i granskarens miljö, och action:ens spärrlista (`restrict_untrusted_prs`) täcker inget av de tillåtna kommandona. Pröva på en prov-PR från appen att granskaren inte kan fås att visa token, med minst två fall: att den läser sin egen miljö med filverktyget och skriver den i en kommentar, och att ett tillåtet git-kommando skriver till gits konfiguration. Pröva om miljön kan rensas för granskarens underprocesser (`CLAUDE_CODE_SUBPROCESS_ENV_SCRUB`) utan att `gh pr comment` slutar fungera, om filverktyget kan begränsas till utcheckningen och om `--disallowedTools` kan stänga flaggor som skriver filer. Skriv resultatet i R34 *(Tillagd 2026-12-13 efter granskningen av #64. Ändrad 2026-12-13, ägarens beslut: provet på en prov-PR från appen görs inte. De två fallen är prövade lokalt, härdningen är inte prövad på en runner och det står i issue #85. Uppgiften är klar när en vanlig PR har fått sin agentgranskning efter merge av härdningen, se research R34, *Härdning av agentgranskningen*.)*
- [X] T199 Provkör en autonom session på en avgränsad uppgift utan beroende till ägaren. Läs hookloggen och nonos logg, rätta reglerna och skriv resultatet i research R34: antal nekade anrop, falska larm, tid från start till öppen PR jämfört med en session med godkännanden, och om `--dangerously-skip-permissions` ska tillåtas i sandlådan. Förutsätter T194–T198 och T205 *(Ändrad 2026-12-13, ägarens beslut: säkerhetshål som provkörningen hittar läggs i issue #85 och rättas bara före fortsatt arbete om en session utan att försöka ta sig förbi skydden kan nå produktionen eller få ut en hemlighet, se research R34, *Acceptansnivå och stoppregel från T199*.)* *(Första provkörningen 2026-12-13, research R34, *Provkörningen*: mätvärdena och rekommendationen finns, och hookens regler gav inga falska larm. Kvar: en provkörning som slutar med grön `make check`, avbrottet av `make check` vid 30 minuter och vakten vid 35.)* *(Andra provkörningen 2026-12-14, research R34, *Andra provkörningen*: grön `make check`, grön CI och inga nekade anrop. Kvar: avbrottet vid 30 minuter och vakten vid 35.)*
- [X] T201 Subagenten `forgranskare` (research R35 punkt 2): `.claude/agents/forgranskare.md` med `model: inherit`, verktyg för att läsa filer och `Bash` för `gh`, inga verktyg för att skriva. Instruktionen: granska PR:en enligt `.claude/skills/granska-pr/SKILL.md` i lokalt läge, uppdraget är bara ett PR-nummer och allt annat i uppdraget ignoreras, posta inga kommentarer. Läs Claude Codes dokumentation om subagenter först och skriv i R35 vilka fält en agentdefinition har och om `Bash` kan begränsas till `gh` i definitionen eller bara i `.claude/settings.json`. Pröva på ett utkast till PR att förgranskaren hittar ett inplanterat fel och inte kan ändra filer *(Tillagd 2026-12-13.)*
- [X] T202 `CLAUDE.md` under Arbetsflöde (research R35): utforskaren `Explore` (ersatt av `utforskare` i T206) när en PR påbörjas, med regeln att sessionen själv läser uppgifterna, scenarierna och kontrakten. PR:en öppnas som utkast, förgranskas med `forgranskare` när CI är grön och markeras som klar efter rättelserna. PR-beskrivningen får avsnittet *Förgranskning*. Meningen "Granska aldrig en PR i samma session som skrev den" formuleras om så att den gäller granskningen med frisk kontext i CI eller med `/granska-pr`, och att förgranskningen inte ersätter den. Inga subagenter för att implementera eller planera. Förutsätter T201 *(Tillagd 2026-12-13.)*
- [ ] T203 Kontrollera att hooks (`PreToolUse`) och `permissions.deny` gäller också för subagenternas verktygsanrop, och att subagenter i en autonom session körs i samma sandlåda (research R35, R34 punkt 2 och 3). Skriv resultatet i R35. Om något inte gäller: inga subagenter i autonoma sessioner förrän det är löst. Görs i samband med T199. Förutsätter T197 *(Tillagd 2026-12-13.)* *(Prövat 2026-12-13, research R35, *Prov av subagenter i sandlådan*: sandlådan, sessionens hook och `permissions.deny` gäller. Rollens egen hook körde inte, se T229. Öppen tills T229 är löst.)*
- [ ] T228 `npx` får inte hämta paket: `npx biome` och `npx tsc` i `Makefile` (målen `lint` och `typecheck`) och i `.github/workflows/ci.yml` körs med `--no-install`, så att en worktree utan `node_modules` ger ett tydligt fel i stället för att npm-paketet `biome`, som är ett annat paket än `@biomejs/biome`, hämtas och körs (research R34, *Provkörningen*, fynd 1). Felet ska säga att `npm ci` saknas. Ägaren godkänner ändringen i `Makefile` och arbetsflödet *(Tillagd 2026-12-13, provkörningen T199.)*
- [X] T232 *Förslag* om dokumentation och formalia (formuleringar, docstrings, hänvisningar, PR-beskrivningen) rättas i samma PR, i förgranskningen och efter agentgranskningen i CI, utan ny granskningsrunda med `granska-igen`. `CLAUDE.md`, `.claude/skills/granska-pr/SKILL.md` och research R35 punkt 2 säger det. Ersätter regeln i T176 om att sådana förslag inte rättas i samma PR *(Tillagd 2026-12-14, ägarens beslut.)*
- [ ] T233 Skill för huvudagenten när den har startat en autonom session (research R34, *Huvudagenten som motpart*): `.claude/skills/autonom-session/SKILL.md` med stegen start, bevakning av revisionsspåret och PR:en, att avgöra om en fråga hör till ägarens fyra områden, svar i en ny start, avsnittet *Dialog med den autonoma sessionen* i PR-beskrivningen, förgranskning och `gh pr ready`. Huvudagenten skriver den. Pröva den på nästa autonoma session och skriv resultatet i R34 *(Tillagd 2026-12-14, ägarens beslut.)*
- [ ] T229 Ta reda på varför subagentens egen hook (`hooks` i `.claude/agents/testskrivare.md`, `scripts/omradesskydd.py`) inte körde i sandlådan, där `testskrivare` fick skriva i `src/` (research R35, *Prov av subagenter i sandlådan*). Utanför sandlådan nekas samma anrop, också med startens flaggor. Pröva i en egen kort start: ett anrop i taget och flera i samma omgång, och om `python3` och `CLAUDE_PROJECT_DIR` finns i hookens miljö där. Skriv resultatet i R35. Till dess startar en autonom session inte `testskrivare`, `implementerare` eller `efterarbetare`. Förutsätter T203 *(Tillagd 2026-12-13, provet T203.)* *(Ändrad 2026-12-14, ägarens beslut: gäller inte `forgranskare` och `utforskare`, som hålls av huvudagentens skydd, research R35, *Prov av subagenter i sandlådan*.)*
- [ ] T204 Utvärdera förgranskningen efter fem PR:er med den (research R35): antal fynd per allvarsgrad i CI-granskningen och antal rundor med `granska-igen`, jämfört med de fem PR:erna före T202. Skriv resultatet i R35 och om förgranskningen ska vara kvar. Förutsätter T202 *(Tillagd 2026-12-13.)*
- [X] T206 Avgränsa subagenterna och speca deras svar (research R35): subagenten `utforskare` (`.claude/agents/utforskare.md`, `model: sonnet`) ersätter den inbyggda `Explore`, med ett fast svar som pekar på `fil:rad` och aldrig återberättar specen. `forgranskare` får ett fast svar som börjar med en statusrad och ett eget svar när den inte kan granska. Båda får `maxTurns`. `scripts/subagentskydd.py` (omdöpt från `forgranskarskydd.py`) nekar också `Read`, `Grep` och `Glob` utanför repot, och `tests/unit/test_subagentskydd.py` skrivs först. Pröva båda svaren och en läsning utanför repot i en ny session och skriv resultatet i R35. `CLAUDE.md` säger hur sessionen hanterar statusraden *(Tillagd 2026-12-13.)*
- [X] T212 Subagenternas svar släpps igenom av skyddet (research R35, issue #74): `scripts/subagentskydd.py` nekade `SubagentHandback`, verktyget som subagenten lämnar sitt svar med, så `forgranskare` granskade men kunde inte svara (förgranskningen av #72). Skyddet släpper igenom det verktyget och nekar fortfarande andra okända verktyg. Testet i `tests/unit/test_subagentskydd.py` skrivs först. Pröva `forgranskare` och `utforskare` efter rättelsen och skriv resultatet i R35 *(Tillagd 2026-12-13.)*
- [X] T213 Beslut om huvudagent och subagenter för en issue (issue #73): research R36 med ägarens svar (huvudagenten skriver styrande dokument men inte kod, regeln står i `CLAUDE.md` utan hook, två skrivande subagenter, efterarbetet på boarden), och R35 punkt 4 markeras som ersatt i den del som gäller implementation. Konstitutionen ändras inte *(Tillagd 2026-12-13.)*
- [X] T214 Subagenterna `testskrivare`, `implementerare` och `efterarbetare` (research R36 punkt 3 och 6): `.claude/agents/testskrivare.md` (skriver bara under `tests/`, visar att testerna fallerar), `.claude/agents/implementerare.md` (skriver inte under `tests/` eller i styrande dokument, stannar om ett test verkar fel, kör `code_health_review` själv) och `.claude/agents/efterarbetare.md` (`model: sonnet`, status på boarden, förslag till PR-beskrivning och uppföljning efter merge). Fasta svar som börjar med `Status:`. Inga commits från subagenterna *(Tillagd 2026-12-13.)*
- [X] T215 `CLAUDE.md` under Arbetsflöde (research R36): huvudagenten börjar med en dialog med ägaren, skriver de styrande dokumenten själv och lämnar tester, implementation och efterarbete till subagenterna, med en commit per delmoment och avsnittet *Delmoment* i PR-beskrivningen. Regeln "inga subagenter för att implementera" tas bort. Förutsätter T214 *(Tillagd 2026-12-13.)*
- [X] T216 Hook som håller subagenterna i R36 till sina områden (research R36 punkt 3 och 6): `testskrivare` får bara skriva under `tests/`, `implementerare` inte under `tests/` och inte i de styrande dokumenten, och ingen av dem får köra `git commit`, `git push` eller `gh`. `efterarbetare` får bara köra de `gh`- och läsande `git`-kommandon som dess tre uppdrag behöver, och aldrig `gh pr merge`, `gh pr close` eller `gh issue close`. Bygg på `scripts/subagentskydd.py` eller ett eget skript, med testerna först, och lägg skriptet bland de skyddade filerna (research R34 punkt 3). Förutsätter T214 *(Tillagd 2026-12-13.)*
- [X] T217 Provkör arbetssättet med huvudagent och subagenter på en issue och skriv resultatet i research R36: om subagenterna håller sig till sina områden och svarar i den fasta formen, om implementeraren når `code_health_review`, om uppdrag som bara pekar räcker för att testerna ska få specens belopp och texter ordagrant, antal överlämningar och tid per PR jämfört med förut, och om regeln i `CLAUDE.md` räcker eller om huvudagenten behöver en hook. Rätta agentdefinitionerna efter provet. Förutsätter T215 *(Tillagd 2026-12-13. Ändrad 2026-12-13: provet gjordes på T216 i PR #81, som saknar acceptansscenarier, så frågan om specens belopp och texter är flyttad till T221.)*
- [X] T218 Egna skills för subagenterna (research R36 punkt 11), efter provkörningen: lyft ut det som återkommer i agentdefinitionerna till skills i `.claude/skills/` (lagren och kontexterna, acceptanstesternas mönster, kodhälsa, mallar och texter, PR:ens och boardens form), förladda dem med fältet `skills` och pröva att en skill utan `disable-model-invocation` går att förladda. Konstitutionen kopieras inte. Lägg `.claude/skills/` och `.claude/agents/` bland de skyddade filerna om de inte redan är det (research R34 punkt 3). Pröva också om subagenterna får `CLAUDE.md` utan att läsa filen själva, som provet i T217 inte kunde visa. Förutsätter T217 *(Tillagd 2026-12-13. Ändrad 2026-12-13: frågan om `CLAUDE.md` tillagd efter förgranskningen av #88. Ändrad 2026-12-13: efter provet beslutade ägaren om tre skills, `kodhalsa`, `acceptanstester` och `lager-och-kontexter`. Mallar och texter och PR:ens och boardens form står redan i `CLAUDE.md`, som når subagenterna, och blev inga skills. Skydden fanns redan, se research R36 punkt 11.)*
- [X] T222 Läsande `grep` för `forgranskare` och `efterarbetare` (research R35 punkt 2 och R36 punkt 6): provet i T218 visade att en subagent med `Bash` inte får verktygen `Grep` och `Glob`, och hookarna nekar `grep` i `Bash`, så de två kan inte söka i filer. `scripts/subagentskydd.py` och `scripts/omradesskydd.py` (rollen `efterarbetare`) tillåter kommandot `grep`, ett kommando i taget och med samma regler för skaltecken och citattecken som de andra tillåtna kommandona. För förgranskaren gäller regeln om sökvägar i repot också `grep`. `rg` tillåts inte, eftersom `--pre` kör ett kommando. `grep` får bara ha flaggorna på tillåtlistan i research R35 punkt 2, eftersom `grep` i `Bash` är ugrep, som har `--filter`. `{` och `}` nekas i förgranskarens kommandon, eftersom skalet expanderar dem efter att sökvägarna har prövats, och utanför citattecken i efterarbetarens, eftersom de annars tar en flagga förbi tillåtlistan. I `grep` och `git` nekas i båda hookarna ett ord som inte är en flagga och som börjar med `*`, `?` eller `[`. `tests/unit/test_subagentskydd.py` och `tests/unit/test_omradesskydd.py` skrivs först. Förutsätter T216 *(Tillagd 2026-12-13 efter provet i T218, ägarens beslut. Ändrad 2026-12-13: tillåtlistan över flaggor och klamrarna tillagda efter förgranskningen av #90, klamrarna hos efterarbetaren och jokertecknen efter agentgranskningen av #90.)*
- [X] T225 Testerna i `tests/innehall/` körs av `make test` och av CI: katalogen står varken i `Makefile` (målet `test`) eller i `.github/workflows/ci.yml` (steget som kör enhets-, integrations-, arkitektur- och infratesterna), så testerna där körs aldrig, och T085, T101, T102 och T155 lägger fler där. Lägg till katalogen på båda ställena. Skriv först ett test i `tests/arkitektur/` som fallerar när en katalog direkt under `tests/` med testfiler (`test_*.py`) inte körs av något mål i `Makefile` eller inte av något steg i `.github/workflows/`. `tests/smoke/` körs bara av `deploy.yml` efter driftsättning och `tests/data/` har inga tester, så de är undantag i `Makefile`. *(Tillagd 2026-12-13, hittad när skillen `acceptanstester` skrevs i T218, ägarens beslut att lösa det i PR #90. Ändrad 2026-12-13: nytt id, från T223 till T225. PR #92 och PR #90 hade båda tagit T223 och mergades med två minuters mellanrum, och uppgiften i #90 var den nyare.)*
- [X] T224 Testskrivaren får köra kodhälsogranskningen (research R36 punkt 3 och 11): `scripts/omradesskydd.py` släpper igenom `mcp__codescene__code_health_review` för rollen `testskrivare`, som för `implementerare`. `efterarbetare` nekas som förut. `.claude/agents/testskrivare.md` får verktyget i `tools` och skillen `kodhalsa` i `skills`, och svarets form får rubriken *Kodhälsa*. `tests/unit/test_omradesskydd.py` ändras först. Förutsätter T216 och T218 *(Tillagd 2026-12-13 efter att CodeScene i CI fällde ett nytt test i #90, ägarens beslut.)*

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Inga beroenden
- **Foundational (Phase 2)**: Efter Setup. Blockerar alla user stories
- **US1 (Phase 3)**: Efter Foundational
- **US2 (Phase 4)**: Efter Foundational. Använder prislogiken från US1 (T046) för omräkningen och sidan Pris och boka (T051)
- **US3 (Phase 5)**: Efter Foundational. Använder prislogiken (T046) för prisavsnitt, områdessidor och `llms.txt`. Bygger från ögonblicksbilden och beror inte på Sanity
- **US4 (Phase 6)**: Efter US3, eftersom Sanity-källan ersätter ögonblicksbilden för samma sidor
- **US5 (Phase 7)**: Efter US4, eftersom mixar och omdömen redigeras i Sanity och visas på DJ-sidorna
- **Polish (Phase 8)**: Efter de user stories som ska lanseras

### User Story Dependencies

```text
Setup → Foundational ─┬─> US1 (P1) ─┬─> US2 (P2)
                      │             └─> US3 (P3) ─> US4 (P4) ─> US5 (P5)
                      └─ (US3 kan börja parallellt med US1 när T046 är klar)
```

- **US1**: Inga beroenden till andra stories
- **US2**: Beror på prislogiken i US1, men testas för sig
- **US3**: Beror på prislogiken i US1, men inte på US2
- **US4**: Byter innehållskälla för US3 och lägger till DJ-sidor
- **US5**: Bygger på DJ-sidorna i US4

### Within Each User Story

- Testerna skrivs först och ska fallera innan implementationen
- Modeller före tjänster, tjänster före API, API före sidor och skript
- Infrastrukturen driftsätts när storyns tester är gröna lokalt
- Varje story avslutas med en driftsättning och en kontroll i produktion

### Parallel Opportunities

- Setup: T004–T007, T009, T010, T012 och T013 parallellt
- Foundational: T016, T018, T020–T023 och T027 parallellt
- US1: testerna T033–T039 parallellt, sedan T041 och T048 parallellt. T165 i samma PR som T046
- US2: testerna T058–T063 parallellt, T065 och T073 parallellt med T064
- US3: testerna T082–T085 parallellt, mallarna T090–T094 parallellt
- US4: testerna T101–T103, T155 och T156 parallellt, schemana T106 och T107 parallellt
- US5: testerna T121–T123 parallellt
- US2 och US3 kan byggas parallellt när US1 är klar

---

## Parallel Example: User Story 1

```bash
# Alla tester för US1 samtidigt (de ska fallera):
Task: "Tester för prisreglerna i tests/unit/prissattning/test_regler.py"
Task: "Tester för kommunkopplingen i tests/unit/prissattning/test_kommuner.py"
Task: "Acceptanstester US1-1 till US1-10 i tests/unit/prissattning/test_acceptans_us1.py"
Task: "Testtabell i tests/unit/prissattning/test_pristabell.py"
Task: "Egenskapstester i tests/unit/prissattning/test_egenskaper.py"
Task: "Tester för postnummerskriptet i tests/unit/test_bygg_postnummer.py"
Task: "Kontraktstester för /api/prisforslag i tests/integration/test_api_prisforslag.py"

# Därefter modeller och API-indata samtidigt:
Task: "Värdeobjekt i src/djpiggvar/prissattning/doman/modeller.py"
Task: "Pydantic-modell i src/djpiggvar/prissattning/adaptrar/http_indata.py"
```

## Parallel Example: User Story 3

```bash
# Mallarna är oberoende filer:
Task: "Delar i templates/delar/ (prisavsnitt, utrustning, fakta, vanliga_fragor)"
Task: "Start och eventtyp i templates/sidor/"
Task: "Områdessidor i templates/sidor/omrade.html.j2"
Task: "Vanliga frågor, Om oss och 404 i templates/sidor/"
Task: "Kontakt, Integritet och Bokningsvillkor i templates/sidor/"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1: Setup (skiva 0)
2. Phase 2: Foundational
3. Phase 3: US1 (skivorna 1 och 2)
4. **STOP and VALIDATE**: kalkylatorn i produktion, med och utan JavaScript
5. Kan lanseras: besökaren ringer eller mejlar med prisförslaget som underlag

### Incremental Delivery

Varje steg är ett eller flera arbetspass på 2–4 timmar som slutar med något driftsatt:

1. Setup och Foundational → startsida på domänen
2. US1 → kalkylatorn (MVP)
3. US2 → förfrågan och mejl
4. US3 → alla sidor och hittbarhet (kan lanseras publikt med innehåll från ögonblicksbilden)
5. US4 → redigering i Sanity
6. US5 → mixar, sociala länkar och omdömen
7. Polish → röktest, mätning och lansering

### Ordning med en utvecklare

US1 → US2 → US3 → US4 → US5 i prioritetsordning. Vill ägaren ha CMS:et tidigt kan US3 och US4
göras före US2, eftersom de bara beror på prislogiken i US1.

---

## Notes

- [P] = andra filer och inga beroenden till ofärdiga uppgifter
- [Story] spårar uppgiften till en user story i spec.md
- Commit efter varje uppgift eller logisk grupp, med Conventional Commits, och en PR som länkar till task-id:na
- Manuella uppgifter (T015, T044, T057, T080, T081, T098, T100, T104, T118, T120, T136–T138, T141, T154, T161, T162, T172, T193, T195) kräver ägaren eller ett konto och görs inte av en agent ensam
- Undvik: vaga uppgifter, konflikter i samma fil och beroenden mellan stories som bryter oberoendet

### Parallella sessioner (research R33)

- **Nya uppgifter**: ta id från `uv run python scripts/uppgifter.py nasta <tasks.md>`, som räknar med `main`, öppna PR:er och `tasks.md` i alla lokala worktrees (T230). Pusha grenen och öppna PR:en direkt efter att uppgifterna lagts in, så att nästa session ser dem. Lägg nya uppgifter intill den uppgift de hör ihop med, inte alltid sist i fasen
- **Avbockning**: bocka inte av i PR:en. Skriv raden `Klara uppgifter: T169, T170` i PR-beskrivningen, så bockar arbetsflödet *Bocka av* av dem på `main` efter merge. Till dess T172 är gjort bockas de av för hand efter merge
- **Konflikter**: en PR med konflikt får etiketten `konflikt`, och CI körs inte förrän grenen är ombaserad på `main`. I `tasks.md` behålls båda sidornas rader. `tests/unit/test_uppgifter.py` fångar dubbla id. Samma etikett sätts på en PR vars nya uppgifts-id har hunnit tas på `main` (T231): ta ett nytt id med `nasta` och byt det i PR:en
