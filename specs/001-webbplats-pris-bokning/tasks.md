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
- [X] T186 [US1] Få kall start för `/api/prisforslag` inom SC-001: mätningen i T057 gav 1,62 s i klienten (uppstart 684 ms och första anropet 471 ms i Lambdan, 512 MB), alltså cirka 1,9 s med kalkylatorns 250 ms. Utred var tiden går i Lambdan, välj åtgärd med motivering i plan.md eller research R1 (till exempel mer minne, senare import av beroenden eller förvärmning) och mät igen enligt `docs/drift.md` §5. Mät minst tre kalla starter från klienten och fler varma anrop, så att jämförelsen blir säker och det syns om avvikaren på 1,86 s varmt återkommer (den bryter i så fall också mot SC-001: 1,86 s + 250 ms ≈ 2,1 s). Uppdatera research R1, som räknar med 0,5–0,8 s vid kall start (agentgranskningen av PR #46) *(Tillagd 2026-12-12.)* *(Ändrad 2026-12-16, ägarens beslut: API-Lambdan har 1769 MB och paketet förkompilerade `.pyc`, vilket ger cirka 1,1 s vid kall start med de 250 ms. Ägaren godtar avvikelsen från SC-001 tills vidare, research R1, *Kall start*. Mätningen i produktion och uppföljningen av avvikelsen är T249.)*

### Feedback från demon av bokningen (spec revision 8, research R40)

- [X] T263 [US1] Rökmaskin som tillval utan pris (FR-004, US1-13): `rokmaskin` i `config/prisregler.toml` utan pris och med `utloser_frakt`, raden och märkningen "exklusive rökmaskin" i kalkylatorn och i båda mejlen (märkningen gäller varje tillval utan pris, inte bara silent disco), texterna i `content/sv/ui.toml`. Flaggan `exklusive_silent_disco` ersätts av listan `exklusive_tillval` i API:t och i datamodellen (`contracts/api.openapi.yaml`, data-model §2), och märkningen Kräver kompletterande offert i DJ-mejlet nämner varje tillval utan pris (`contracts/mejl.md`). Görs av `testskrivare` och `implementerare` i huvudagentens session, eftersom prisreglerna är skyddade för en autonom session (R40). Prislogiken behåller 100 % grentäckning *(Tillagd 2026-12-18.)*
- [X] T264 [US1] Svarstiden "oftast inom 1–3 dagar" vid formuläret och i bekräftelsemejlet (FR-049, `contracts/sajt.md`, `contracts/mejl.md`), i `content/sv/ui.toml` *(Tillagd 2026-12-18.)*
- [X] T265 [US1] Ingen förvald eventtyp på Pris och boka (US1-11): en tom rad i listan, felmeddelande vid fältet utan prisförslag, med och utan JavaScript. Eventsidorna och länken i bekräftelsemejlet fyller fortfarande i eventtypen (US3, FR-057, US2-11). Acceptanstest med `bevis(page, "us1_s11")` *(Tillagd 2026-12-18.)*
- [X] T266 [US1] Text och foto för tillvalen i kalkylatorn från `tillval_text` (US1-12, FR-050, `contracts/innehallsmodell.md`), från ögonblicksbilden, med en `tillval_text` för varje tillval i prisreglerna, också rökmaskinen. Porten `InnehallsKalla.tillvalstexter()` finns, och hämtningen från Sanity görs med dokumenttypen i T107 och adaptern i T110 (ägarens beslut 2026-12-18). Tillval utan foto visar bara texten. Stilen följer designsystemet, och en ändring i `design-system/` publiceras enligt CLAUDE.md. Acceptanstest med `bevis(page, "us1_s12")` *(Tillagd 2026-12-18.)*
- [X] T267 [US2] Webbläsarens bakåt- och framåtknapp i formulärets steg på Pris och boka (US2-13): varje steg läggs i webbläsarens historik med JavaScript, och de ifyllda värdena finns kvar. Acceptanstest med `bevis(page, "us2_s13")` *(Tillagd 2026-12-18.)*

### Klubb utan tillval (ägarens beslut 2026-12-21)

- [X] T326 [US1] Klubb utan tillval (FR-060, ändrade FR-002, FR-003, FR-006 och FR-007, US1-14–US1-18, US2-16, research R52, spec revision 12). Prisreglerna i `config/prisregler.toml` får grundpaketet och resezonerna för klubb, så att priserna inte står i koden (FR-011), och formen beskrivs i `data-model.md` §1 och `contracts/prisregler.schema.json`. Prislogiken räknar klubb utan tillval och med klubbens timmar och resa, och behåller 100 % grentäckning. Kalkylatorn döljer tillvalen och tar bort valda tillval när eventtypen är klubb, och visar 4 timmar som ingår. Utan JavaScript räknas prisförslaget och förfrågan utan tillval. Servern tar inte med tillval för klubb i förfrågan, och mejlen följer. Klubbens eventtypsida (`tests/data/innehall/eventtyp.json`, `klubb`) nämner inte längre DJ-bänken. Prismodellen under kalkylatorn beskriver klubbens villkor från prisreglerna (FR-022, ägarens beslut 2026-12-22 i PR #164). Görs av `testskrivare` och `implementerare` i huvudagentens session, eftersom prisreglerna är skyddade för en autonom session. Acceptanstester med `bevis(page, "us1_s14")`–`bevis(page, "us1_s18")` och `us2_s16` *(Tillagd 2026-12-21, ändrad samma dag efter ägarens beslut om pris och resa.)*
- [X] T331 [US2] Valideringen av texterna (`src/djpiggvar/ingangar/validera.py:58`, `text_id_for_sidan`) kräver också `mejl.zon_<id>` för varje zon, både de allmänna och eventtypreglernas, så att en ny zon utan text i mejlet stoppar bygget i stället för utskicket (`src/djpiggvar/utskick/adaptrar/jinja_mejl.py:195`). Test först *(Tillagd 2026-12-22, agentgranskningen av #164.)*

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
- [X] T063 [P] [US2] Skriv mejltester i `tests/integration/test_mejl.py` mot `contracts/mejl.md` med SES via moto: innehåll och Reply-To i båda mejlen (`test_us2_s1`), samma belopp som den sparade posten (`test_us2_s2`), att bekräftelsen säger att det är en förfrågan (`test_us2_s3`), märkningen "Kräver kompletterande offert" (`test_us2_s4`), avsnittet om fakturering (`test_us2_s8`), svarstiden 48 timmar och länken till bokningsvillkoren i bekräftelsen (FR-048, FR-049), sidfoten med företagsuppgifter, att ett omförsök inte skickar ett mejl två gånger och `test_us2_s6_mejlfel_larmar`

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
- [X] T071 [US2] Skapa formuläret `templates/delar/forfragan.html.j2` och lägg in det på Pris och boka enligt designsystemets BookingForm: tre steg, gruppen Fakturering för företag (visas alltid utan JavaScript), honeypot i `.dp-hp`, godkännande som aldrig är förkryssat med länk till Integritet, länk till Bokningsvillkor och den utlovade svarstiden från `content/sv/ui.toml` (FR-013, FR-048, FR-049). Ett formulär med kalkylatorn, där steg 1 är kalkylatorns fält, länkarna till Integritet och Bokningsvillkor fast sidorna kommer i US3, och sessionen skriver de systemtexter som saknas (research R38 punkt 1–3). Mallen skriver ut serverns regler som HTML-attribut och feltexterna vid fälten, och formuläret har `novalidate` (research R38 punkt 5)
- [X] T072 [US2] Implementera `frontend/src/forfragan.ts`: skicka som JSON, fel per fält, nytt pris vid 409 `pris_andrat`, dialogen vid 409 `mojlig_dubblett` enligt `contracts/sajt.md` (ja skickar igen med `skicka_igen` = referensen, nej visar att den första förfrågan gäller, FR-056, ändrat 2026-12-13) med dialogens rubrik och knapptexter i `content/sv/ui.toml`, kvitto, och knappen inaktiveras efter första klicket. Validering när besökaren lämnar ett fält och vid Fortsätt utifrån attributen och feltexterna som mallen skriver ut, utan egna regler, och serverns fel vid fältet efter skicka, där formuläret går till steget med det första felet (research R38 punkt 5)
- [X] T250 [US2] Servern skiljer på fel format och fel kontrollsiffra i organisationsnumret (research R38 punkt 4, US2-8): `fel.forfragan.organisationsnummer` när formatet inte är `NNNNNN-NNNN`, där den befintliga texten ändras så att den bara handlar om formatet (meningen om att kontrollera siffrorna tas bort), och en ny text när kontrollsiffran inte stämmer, "Kontrollera organisationsnumret" som i designsystemets BookingForm, i `content/sv/ui.toml` och `src/djpiggvar/forfragningar/adaptrar/http_indata.py`. Tester `test_us2_s8_…` för båda felen
- [X] T219 [US2] Skapa sidan för möjlig dubblett utan JavaScript, `templates/sidor/mojlig_dubblett.html.j2` (`noindex`), med frågan, beskedet att den första förfrågan gäller om besökaren inte svarar ja, dess referensnummer i mono och tid, knappen "Ja, skicka den här också" i ett formulär med alla fält dolda och `skicka_igen` = referensen, och länken "Nej, behåll den första" till Pris och boka. Texterna i `content/sv/ui.toml` (FR-056, US2-9, `contracts/sajt.md`) *(Tillagd 2026-12-13.)*
- [X] T073 [P] [US2] Skapa mejlmallarna `templates/mejl/till_dj.txt.j2`, `till_dj.html.j2`, `till_besokare.txt.j2` och `till_besokare.html.j2` och mejltexterna i `content/sv/ui.toml` enligt `contracts/mejl.md`
- [X] T074 [US2] Implementera `src/djpiggvar/utskick/adaptrar/jinja_mejl.py` (multipart med text och HTML, ämnesrad och märkning)
- [X] T241 [US2] Kommunens namn i mejlen (ägarens beslut 2026-12-15, förgranskningen av #108): `scripts/bygg_postnummer.py` lägger till `kommuner` (kommunkod → namn) från GeoNames i `data/postnummer.json` enligt `data-model.md §2`, och mejlet till DJ Piggvar visar namnet i ämnesraden och under Event enligt `contracts/mejl.md` i stället för kommunkoden. Tester för skriptet i `tests/unit/` och i `tests/integration/test_mejl.py` (`test_us2_s1_…`)
- [X] T245 [US2] Typerna för SES v2 (ägarens beslut 2026-12-15, #109, research R17): lägg till `sesv2` i `boto3-stubs` i `pyproject.toml` och typa klienten i `src/djpiggvar/utskick/adaptrar/ses.py` med `SESV2Client` i stället för `Any`, med samma mönster som i `dynamodb_forfragningar.py`. Görs i en vanlig session efter att #108–#111 är mergade, eftersom en autonom session inte får ändra `pyproject.toml`
- [X] T075 [US2] Implementera mejlutskicket: statusövergångarna från `vantar` till `skickat` eller `misslyckat` i `src/djpiggvar/utskick/doman/mejlutskick.py` enligt tillståndsdiagrammet för `data-model.md §5` Bokningsforfragan.mejl_dj, .mejl_besokare och .forsok, användningsfallet `src/djpiggvar/utskick/tillampning/skicka_bekraftelser.py` med porten `MejlSandare` i `src/djpiggvar/utskick/tillampning/portar.py`, och SES-adaptern `src/djpiggvar/utskick/adaptrar/ses.py`. En statusändring görs villkorat via `ForfraganRepository`
- [X] T076 [US2] Implementera adaptern `src/djpiggvar/utskick/adaptrar/dynamodb_strom.py`, som översätter en `INSERT` från DynamoDB Streams till `ForfraganMottagen` (research R27), och Lambda-hanteraren `src/djpiggvar/ingangar/lambda_utskick.py` (sätter `misslyckat` vid sista försöket), så att T063 går igenom
- [X] T244 [US2] Bygget skriver `/bokningsvillkor.json` med `galler_fran` från CMS-dokumentet `bokningsvillkor` enligt `contracts/sajt.md` (ägarens beslut 2026-12-15), och mejl-Lambdan i `src/djpiggvar/ingangar/lambda_utskick.py` läser datumet därifrån med webbplatsens adress från konfigurationen, i stället för miljövariabeln `DJPIGGVAR_VILLKOR_FRAN`. Fel vid läsningen ger ett nytt försök (research R6 punkt 5). Tester för bygget och för hanteraren
- [X] T077 [US2] Utöka `infra/stackar/api_stack.py` med Streams (`NEW_IMAGE`, filter för `INSERT` där `pk` börjar med `FORFRAGAN#`), mejl-Lambdan, event source mapping (10 omförsök, högst 6 timmar, bisect, SQS-kö för misslyckade), CloudWatch-larm när kön inte är tom → SNS och mejl-Lambdans behörigheter (rätt att skicka från SES-identiteten i T188) enligt `data-model.md §6`. Utöka `tests/infra/test_api_stack.py`
- [X] T189 [US2] Begränsa testmiljöns mejl-Lambda till tillåtna mottagare (research R29, ändrat 2026-12-13): IAM-villkoret `ses:Recipients` med `ForAllValues:StringLike` på `ses:SendEmail` och en `Null`-kontroll, så att ett anrop utan mottagare inte släpps igenom, med SES-simulatorn (`*@simulator.amazonses.com`) och listan `test_tillatna_mottagare` i `infra/cdk.json`. Produktionen får ingen begränsning. CDK assertions i `tests/infra/test_teststeg.py` för båda stegen. Röktesterna i test (T150) skickar till simulatorns adresser. Görs i samma PR som T077, så att teststegets mejl-Lambda aldrig finns utan spärren
- [X] T078 [US2] Koppla in `/api/forfragan` och händelsen `ForfraganMottagen` (anropar `skicka_bekraftelser` direkt efter skrivningen) i `src/djpiggvar/ingangar/dev_server.py`, med mejlen som `.eml` i `dist-dev/utkorg/`
- [X] T242 [US2] Loggan och länken för ändringar i bekräftelsen till besökaren (FR-016, US2-10, ägarens beslut 2026-12-15) enligt `contracts/mejl.md` §2 punkt 0 och 4: den nedskalade loggan `templates/mejl/logga.png` (240 px bred, högst 20 kB, skapad ur `design-system/assets/DJ Piggvar/DJ_Piggvar_Logotyp_Mork.png`) inbäddad med Content-ID enligt strukturen i början av `contracts/mejl.md`, i `templates/mejl/till_besokare.html.j2` och `src/djpiggvar/utskick/adaptrar/jinja_mejl.py`, och den absoluta länken "Ändra och skicka en ny förfrågan" från `bas_url` till Pris och boka med frågesträngen i `contracts/sajt.md` i båda delarna. Texterna i `content/sv/ui.toml`. Tester `test_us2_s10_…` i `tests/integration/test_mejl.py`, bland dem att bilden läses från mallkatalogen (som `scripts/paketera_lambda.sh` tar med i Lambdan) och inte från `design-system/`, och att den är högst 20 kB. Görs efter T078
- [X] T243 [US2] Pris och boka fyller i kalkylatorn från frågesträngen i `contracts/sajt.md` (`eventtyp`, `datum`, `starttid`, `timmar`, `postnummer`, `tillval`) när JavaScript är på, och ignorerar ogiltiga värden (FR-057, US2-11). Utökar förvalet från `?eventtyp=` i `frontend/src/kalkylator.ts`. E2e-tester `test_us2_s11_…` i `tests/e2e/`, som `test_us3_s4_…` i `tests/e2e/test_us1_kalkylator.py`, eftersom kalkylatorns skript inte har egna enhetstester: ett som öppnar länken ur en bekräftelse som T242 renderar och anropar `bevis(page, "us2_s11")`, och ett med ogiltiga värden. Görs efter T242
- [X] T252 [US2] Markera de obligatoriska fälten i formuläret på Pris och boka (ändrad FR-012, US2-12, ägarens beslut 2026-12-17 i issue #125): en * efter etiketten på varje obligatoriskt fält i kalkylatorn och i förfrågan, företagsfälten och godkännandet, och texten "Fält med * måste fyllas i" överst i formuläret, i `templates/delar/kalkylator.html.j2` och `content/sv/ui.toml`. Stjärnan har `aria-hidden="true"`, och fältet säger själv att det är obligatoriskt (`required`). Företagsfälten (`foretagsnamn`, `organisationsnummer`, `fakturaadress`) har alltid *, och `frontend/src/forfragan.ts` sätter `required` på dem när Företag är valt och tar bort det vid Privat (ägarens beslut 2026-12-17, FR-012); utan JavaScript står "Fylls i om du bokar som företag" som i dag. Ta bort "(valfritt)" och nyckeln `forfragan.valfritt`. Utseendet på stjärnan och förklaringen läggs i designsystemet (`design-system/components/Field/README.md`, `BookingForm/README.md` och `preview.html`, `components/bundle.css`) med tokens, så att huvudagenten kan publicera det till artefakten. Sajttester `test_us2_s12_…` i `tests/sajt/test_forfragan_formular.py` (utan JavaScript) och ett e2e-test `test_us2_s12_…` i `tests/e2e/test_us2_forfragan.py` som anropar `bevis(page, "us2_s12")`
- [X] T185 [US2] Döp om knappen i formuläret på Pris och boka till "Skicka bokningsförfrågan" (FR-055, `kalkylator.skicka` i `content/sv/ui.toml`) när T071 är klar, så att den skickar förfrågan. Med JavaScript påslaget räknas priset ut direkt, så ingen knapp "Räkna ut pris" visas. Utan JavaScript finns "Räkna ut pris" kvar med `formaction="/api/prisforslag"` (research R38 punkt 1, `contracts/sajt.md` uppdaterad 2026-12-16). Uppdatera e2e-testerna som klickar på "Räkna ut pris" med JavaScript påslaget
- [X] T079 [P] [US2] Skriv e2e-testerna i `tests/e2e/test_us2_forfragan.py`: hela flödet med och utan JavaScript, som privatperson (`test_us2_s1_…`) och som företag (`test_us2_s8_…`), fel vid fältet (`test_us2_s5_…`), att ett dubbelklick bara ger en förfrågan och frågan vid en omsändning inom 10 minuter med och utan JavaScript, där ja ger en ny referens och nej inget nytt (`test_us2_s9_…`, FR-056). Varje acceptanstest anropar `bevis(page, "us2_sN")` i slutet (constitution II, research R30)
- [X] T256 [US2] Mejl-Lambdans rätt att skicka (rättelse efter T081 2026-12-17: båda mejlen för en förfrågan i produktion misslyckades, medan samma mejl gick igenom med en administratörs rättigheter): `ses:SendEmail` på `identity/*` i regionen med villkoret `ses:FromAddress` = företagets adress i `config/foretag.toml`, enligt AWS exempel för transaktionsmejl med SES v2, i stället för bara `identity/zappiamo.se`. Testmiljöns villkor på `ses:Recipients` (T189) ligger kvar. CDK assertions i `tests/infra/` *(Tillagd 2026-12-17.)*
- [X] T257 [US2] Sändningsfel syns i CloudWatch (rättelse efter T081 2026-12-17): loggarna från `djpiggvar.gemensamt.adaptrar.loggning` når CloudWatch på nivån INFO i Lambda, och `mejl_sandningsfel` har AWS felkod (till exempel `AccessDenied`) i stället för bara feltypen `ClientError`, utan e-postadresser eller andra personuppgifter (contracts/mejl.md, Leverans) *(Tillagd 2026-12-17.)*
- [X] T261 [US2] Mejl-Lambdan får `ses:SendRawEmail` (rättelse efter T081 2026-12-18): SES v2 `SendEmail` med rått innehåll prövas mot `ses:SendRawEmail`, enligt SES eget felmeddelande från en tillfällig roll med Lambdans rätt. Rätten blir `ses:SendEmail` och `ses:SendRawEmail` på identiteten `zappiamo.se` med villkoret `ses:FromAddress` (ersätter resursen `identity/*` från T256, som inte behövdes). Testmiljöns villkor på `ses:Recipients` (T189) ligger kvar. CDK assertions i `tests/infra/` *(Tillagd 2026-12-18.)*
- [X] T251 [US2] Röktest som skickar en bokningsförfrågan i testmiljön till `success@simulator.amazonses.com` och kontrollerar att mejlen blir skickade, så att mejlkedjan (strömmen, mejl-Lambdan och SES-behörigheten från T077 och T189) prövas i test innan produktionen driftsätts (research R29). Röktesterna (T150) anropar i dag bara sidorna och `/api/prisforslag`. Kräver att CI:s roll får läsa förfrågans status eller ett annat sätt att se att utskicket lyckades, vilket bestäms i planen *(Tillagd 2026-12-17, agentgranskningen av #124.)* *(Ändrad 2026-12-18, ägarens beslut, alternativ B: inga nya behörigheter och ingen läsning av kön eller tabellen. Röktestet skickar en förfrågan med e-post `success@simulator.amazonses.com` till `/api/forfragan` i testmiljön och kontrollerar bara API:ts svar (201 med referensnummer). Att mejlen faktiskt skickas täcks av larmet `KonInteTom` (en misslyckad förfrågan hamnar i kön och larmar) och av T081 i produktion. Testmiljöns mejl-Lambda får bara skicka till simulatorn och `test_tillatna_mottagare` (T189). Spamskyddet tillåter 3 förfrågningar per e-post och dygn och frågar om dubbletter inom 10 minuter (FR-056), så adressen får en etikett per körning, `success+<körning>@simulator.amazonses.com`, som simulatorn tar emot.)*
- [X] T268 [US2] Testmiljöns DJ-mejl går till SES-simulatorn (rättelse efter T251 2026-12-18: röktestet vid varje driftsättning gav ett mejl från "Röktest" i DJ Piggvars grupp, eftersom testmiljön skickar DJ-mejlet till företagets adress). Mejl-Lambdan läser mottagaren av DJ-mejlet från miljövariabeln `DJPIGGVAR_DJ_MOTTAGARE` när den finns, annars företagets adress i `config/foretag.toml`. Avsändaren och Reply-To i bekräftelsemejlet är fortfarande företagets adress. Teststeget sätter variabeln till `success@simulator.amazonses.com`, produktionen sätter den inte. `test_tillatna_mottagare` i `infra/cdk.json` blir tom, så att testmiljön bara kan skicka till simulatorn (ägarens beslut 2026-12-18, research R29).
- [X] T269 [US2] Märkningen "Kräver kompletterande offert" skrivs så att kunden kan läsa den, i DJ-mejlets ruta och i ämnet, eftersom DJ:ns svar citerar DJ-mejlet och ämnet följer med i "Re: …". Den säger vilka tillval som prissätts i svaret. Börjar med ett tillägg i spec.md (FR-015) och `contracts/mejl.md`, sedan tester *(Tillagd 2026-12-19, ägarens feedback efter testbokningen)* *(Ändrad 2026-12-19, ägarens beslut: texterna står i US2-4, FR-015 och `contracts/mejl.md` §1, research R41.)*
- [X] T270 [US2] DJ-mejlet skrivs som ett original att citera: rubriken säger att det är förfrågan som den skickades, med kundens uppgifter och prisförslaget, och inget i texten är bara för DJ:n. Då syns gränsen mellan förfrågan och dialogen i tråden. Börjar med ett tillägg i spec.md och `contracts/mejl.md`. En PDF som bilaga valdes bort: bilagor följer inte med när DJ:n svarar, och kunden har förfrågan i sitt bekräftelsemejl *(Tillagd 2026-12-19, ägarens feedback efter testbokningen)* *(Ändrad 2026-12-19, ägarens beslut: rubriken och orden står i US2-14, FR-015 och `contracts/mejl.md` §1, research R41.)*
- [X] T081 [US2] Gör den manuella kontrollen i produktion enligt quickstart.md §9 och §10: båda mejlen inom 5 minuter (SC-004), svar går till besökaren (larmet i T271). Anteckna resultatet i `docs/drift.md` *(2026-12-19: svaret på DJ-mejlet för DP-2MSGKF kom fram till besökaren efter ändringen i Google-gruppen. Larmet återstår, det väntar på supportärendet om SNS-spärren.)* *(Ändrad 2026-12-19, ägarens beslut: kontrollen av larmet flyttas till T271, så att T081 och US2 blir klara.)*
- [X] T337 [US2] Prisraderna i textdelen av båda mejlen står på var sin rad (issue #170): i dag tar `trim_blocks=True` i `src/djpiggvar/gemensamt/adaptrar/mallar.py:41` bort radbrytningen efter `{% endif %}` i `templates/mejl/prisrader.txt.j2`, så att raderna blir till exempel "…3 timmar: 4 000 kr2 extra timmar: 2 000 krTotalt: …". HTML-delen påverkas inte. Testet skrivs först

**Checkpoint**: US1 och US2 fungerar oberoende av varandra.

---

## Phase 5: User Story 3 - Hitta och förstå DJ Piggvar (Priority: P3)

**Goal**: Alla fasta sidor, områdessidor, vanliga frågor, bokningsvillkor, strukturerad data,
`sitemap.xml`, `robots.txt` och `llms.txt`, byggda från ögonblicksbilden av innehållet (skivorna 7
och 7b). US4 byter sedan källa till Sanity utan att mallarna ändras.

**Independent Test**: Bygg sajten och kör sajttesterna, valideringen av strukturerad data och
Lighthouse. Kontrollera att `llms.txt` och sitemap listar alla sidor (quickstart.md §5).

### Tests for User Story 3 ⚠️

- [ ] T082 [P] [US3] Skriv sajttester i `tests/sajt/test_us3_sidor.py`: alla adresser i `contracts/sajt.md` finns, `test_us3_s1` (allt innehåll läsbart utan JavaScript), `test_us3_s4` (varje eventtypsida länkar till `/pris-och-boka/?eventtyp=<id>`), `test_us3_s5` (sidfoten), `test_us3_s6` (prisexemplet på varje områdessida är lika med `berakna_prisforslag`), `test_us3_s7` (alla ämnen i FR-047 besvaras), datering (FR-052) och att Kontakt och Integritet innehåller uppgifterna i FR-042 och FR-043 *(Eventtypsidorna görs i T302–T305, skiva A, ägarens beslut 2026-12-20 i issue #18.)* *(Skiva C görs i T343 och T344, research R54.)*
- [ ] T083 [P] [US3] Skriv valideringen av strukturerad data i `tests/sajt/test_strukturerad_data.py` enligt research R12 (`test_us3_s2`): varje JSON-LD-block går att tolka, alla typer och egenskaper finns i `tests/data/schemaorg-current-https.jsonld` (versionslåst), och de egenskaper Google kräver finns per typ *(Skiva C görs i T343 och T344, research R54.)*
- [ ] T084 [P] [US3] Skriv tester för `llms.txt`, sitemap och robots i `tests/sajt/test_llms_sitemap.py` (`test_us3_s3`): varje sida i sitemap finns i `llms.txt`, beloppen i `llms.txt` stämmer med prisreglerna, `<lastmod>` finns och robots spärrar `/api/` *(Skiva C görs i T343 och T344, research R54.)*
- [ ] T085 [P] [US3] Skriv tester för byggkontrollerna i `tests/innehall/test_kontroll.py`: eventtyper som saknas i CMS-innehållet, ämnen som saknas i vanliga frågor, områdessidor under 250 ord, okända prisplatshållare, tillval utan beskrivning och bilder utan alternativtext stoppar bygget med svenska fältnamn. Bygget måste stoppa det även om Studio inte gjorde det, eftersom skrivningar via API:t inte valideras (research R31) *(Eventtypsidorna görs i T302–T305, skiva A, ägarens beslut 2026-12-20 i issue #18.)* *(Skiva C görs i T343 och T344, research R54.)*
- [X] T302 [P] [US3] Skiva A, del av T082 och T085: i `tests/sajt/test_us3_sidor.py` finns de sex eventtypsidorna i `contracts/sajt.md`, `test_us3_s4` (varje eventtypsida har egen text och länkar till `/pris-och-boka/?eventtyp=<id>`, och startsidan länkar till alla sex) och `test_us3_s1` för eventtypsidorna och startsidan (innehållet läsbart utan JavaScript). I `tests/innehall/test_kontroll.py`: en eventtyp i `config/prisregler.toml` som saknas i CMS-innehållet stoppar bygget med svenska fältnamn (data-model.md §7), och `kort_text` över 160 tecken likaså (`contracts/innehallsmodell.md`, *eventtyp*)

### Implementation for User Story 3

- [ ] T086 [US3] Utöka ögonblicksbilden i `tests/data/innehall/` med fiktivt innehåll för `sida` (sex sidor), `eventtyp` (sex), `fraga` (alla ämnen i FR-047), `omrade` (fyra, minst 250 ord var), `tillval_text`, `bokningsvillkor` och `fakta`. Inga riktiga personuppgifter *(Eventtypsidorna görs i T302–T305, skiva A, ägarens beslut 2026-12-20 i issue #18.)* *(Skiva C görs i T343 och T344, research R54.)*
- [ ] T087 [US3] Lägg till dataclasses för `eventtyp`, `fraga`, `omrade`, `tillval_text`, `bokningsvillkor` och `fakta` i `src/djpiggvar/innehall/doman/modeller.py` enligt `contracts/innehallsmodell.md` *(Eventtypsidorna görs i T302–T305, skiva A, ägarens beslut 2026-12-20 i issue #18.)* *(Skiva C görs i T343 och T344, research R54.)*
- [ ] T088 [US3] Implementera byggkontrollerna i `src/djpiggvar/webbplats/tillampning/kontroll.py` (kontroller över flera källor i data-model.md §7, kraven i FR-046, FR-047 och FR-050) så att T085 går igenom *(Eventtypsidorna görs i T302–T305, skiva A, ägarens beslut 2026-12-20 i issue #18.)* *(Skiva C görs i T343 och T344, research R54.)*
- [ ] T089 [P] [US3] Implementera prisplatshållarna i `src/djpiggvar/webbplats/tillampning/platshallare.py` (`{pris:grundpaket}`, `{pris:extra_timme}`, `{pris:tillval.<id>}`, belopp inklusive moms från prisreglerna, research R26). Tester i `tests/unit/webbplats/test_platshallare.py`
- [ ] T090 [P] [US3] Skapa delarna `templates/delar/prisavsnitt.html.j2` (prismodell och serviceområde från prisreglerna, FR-022 och FR-032), `templates/delar/utrustning.html.j2` (designsystemets Equipment, FR-050), `templates/delar/fakta.html.j2` (designsystemets Facts, FR-051) och `templates/delar/vanliga_fragor.html.j2` (designsystemets FAQ)
- [ ] T091 [P] [US3] Skapa sidorna `templates/sidor/start.html.j2` (Hero, prisavsnitt, fakta, områden, eventtyper) och `templates/sidor/eventtyp.html.j2` (egen text och länk till kalkylatorn med eventtypen förvald) *(Eventtypsidorna görs i T302–T305, skiva A, ägarens beslut 2026-12-20 i issue #18.)*
- [X] T303 [US3] Skiva A, del av T086 och T087: `eventtyp` i ögonblicksbilden (`tests/data/innehall/eventtyp.json`, sex dokument med id:na i `config/prisregler.toml`) och dataclassen `Eventtyp` i `src/djpiggvar/innehall/doman/modeller.py` (fälten som `Sida` plus `kort_text`, `contracts/innehallsmodell.md`). Texterna är utkast till riktiga texter, inte fiktiva, och ägaren granskar dem i PR:en, eftersom en merge driftsätter (ägarens beslut 2026-12-20 i issue #18). Inga belopp i texten (FR-032), inga riktiga personuppgifter
- [X] T304 [US3] Skiva A, del av T088: kontrollen att varje eventtyp i prisreglerna finns i CMS-innehållet, och längden på `kort_text`, i `src/djpiggvar/webbplats/tillampning/kontroll.py`, så att kontrolltesterna i T302 går igenom
- [X] T305 [US3] Skiva A, del av T091: `templates/sidor/eventtyp.html.j2` (egen text och länk till kalkylatorn med eventtypen förvald) för de sex adresserna i `contracts/sajt.md`, byggda i `src/djpiggvar/webbplats/tillampning/bygg.py`, och eventtyperna med `kort_text` och länk på `templates/sidor/start.html.j2`. Prisavsnitt, fakta och områden på startsidan hör till de andra skivorna (ägarens beslut 2026-12-20 i issue #18)
- [X] T338 [P] [US3] Skiva B, del av T082, T083 och T085: i `tests/sajt/test_us3_sidor.py` finns `/vanliga-fragor/` och `/om-oss/` (`contracts/sajt.md`), `test_us3_s7` (varje ämne i FR-047 besvaras på Vanliga frågor) och `test_us3_s1` för de två sidorna. Sidornas JSON-LD är `FAQPage` med en `Question` per fråga och `AboutPage` (research R12). I `tests/innehall/test_kontroll.py`: ett ämne i FR-047 utan publicerad fråga stoppar bygget, och likaså en okänd prisplatshållare i ett svar. Tester för platshållarna i `tests/unit/webbplats/test_platshallare.py`, också `{pris:timmar}`, ett tillval utan pris och ett tillval som inte finns (spec revision 13). De nya ämnena i FR-047 prövas som de andra. 404-sidan har samma sidomarginal som hero utan bild under 720 px (SC-012). E2e-test med `bevis(page, "us3_s7")`
- [X] T335 [US3] Skiva B, del av T086, T087 och T088: `fraga` i ögonblicksbilden (`tests/data/innehall/fraga.json`) med alla ämnen i FR-047, också de nya ämnena `onskelatar`, `ljus_och_ljud` och `publiken` (spec revision 13, `contracts/innehallsmodell.md`). Sidorna `om-oss` och `vanliga-fragor` (titel och ingress) i `tests/data/innehall/sida.json`. Dataclassen `Fraga` i `src/djpiggvar/innehall/doman/modeller.py` (`contracts/innehallsmodell.md`) och kontrollen av ämnena i `src/djpiggvar/webbplats/tillampning/kontroll.py`. Texterna bygger på ägarens svar i intervjun, är utkast till riktiga texter och granskas av ägaren i PR:en. Svar med belopp använder platshållare (FR-032), inga riktiga personuppgifter utöver ägarens egna
- [X] T336 [US3] Skiva B, del av T089 och T095: prisplatshållarna i `src/djpiggvar/webbplats/tillampning/platshallare.py` för frågornas svar, med `{pris:timmar}` och tillval utan pris som `pris.pa_forfragan_i_text`, "pris på förfrågan" med liten bokstav (spec revision 13, research R26, ägarens beslut 2026-12-22), och JSON-LD `FAQPage` och `AboutPage` i `src/djpiggvar/webbplats/tillampning/strukturerad_data.py`. De andra typerna i T095 hör till de andra skivorna
- [X] T339 [US3] Svarstiden och F-skatten i redaktionellt innehåll kommer från konfigurationen, inte från fri text: platshållare för svarstiden (`svarstid` i `content/sv/ui.toml`) och för F-skatten (`f_skatt` i `config/foretag.toml`) i `src/djpiggvar/webbplats/tillampning/platshallare.py`, med tillägg i `contracts/innehallsmodell.md` och research R26, och svaren i `tests/data/innehall/fraga.json` och Om oss i `sida.json` använder dem. Test först *(Tillagd 2026-12-22, förgranskningen av #173, ägarens beslut.)*
- [X] T340 [US3] Prisplatshållarna i all redaktionell text: `fyll_i_priser` och kontrollen av fel form körs också på frågan (`fraga`) och på sidornas text, inte bara på svaren (`src/djpiggvar/webbplats/tillampning/vanliga_fragor.py:40`), och kontrollen av fel form fångar varje `{pris` som står kvar efter ifyllningen, också `{pris :grundpaket}` och `{pris.grundpaket}` (`src/djpiggvar/webbplats/tillampning/platshallare.py:25`). Kontraktet (`contracts/innehallsmodell.md`) och research R26 säger var platshållare får stå. Test först *(Tillagd 2026-12-22, agentgranskningen av #173.)*
- [ ] T342 [US3] Kontrollen av fel form fångar också en okänd sort med fel form, till exempel `{Pirs:x}` och `{pirs :x}`, som i dag längdkontrolleras men publiceras som rå text (`FEL_FORM` i `src/djpiggvar/webbplats/tillampning/platshallare.py` känner bara `pris`, `kontakt` och `foretag`). Test först *(Tillagd 2026-12-22, agentgranskningen av #175.)*
- [ ] T345 [P] [US3] Skivan med Utrustning och startsidans prisavsnitt, del av T082 och T085 (research R55): i `tests/sajt/test_us3_sidor.py` finns `/utrustning/` (`contracts/sajt.md`), `test_us3_s13` (spec revision 16), att startsidans prisavsnitt beskriver serviceområdet och prismodellen med klubbens villkor och beloppen från prisreglerna (FR-022), att huvudmenyn länkar till Utrustning och `test_us3_s1` för Utrustning. JSON-LD för Utrustning är `Service` med `offers` (research R12). I `tests/innehall/test_kontroll.py`: grundpaketet eller ett tillval utan beskrivning och en kund i `fakta` utan tillstånd stoppar bygget med svenska fältnamn, och fakta utan innehåll visas inte (FR-051). E2e-test med `bevis(page, "us3_s13")`
- [ ] T346 [US3] Del av T086 och T087: `grundpaket` i `tests/data/innehall/tillval_text.json` och sidan `utrustning` i `sida.json` (`contracts/innehallsmodell.md`), och dataklassen `Fakta` i `src/djpiggvar/innehall/doman/modeller.py`, men inget `fakta`-innehåll förrän det finns verkliga uppgifter (FR-051, research R55). Texterna är utkast till riktiga texter som ägaren granskar i PR:en, utan belopp (FR-032) och utan riktiga personuppgifter
- [ ] T347 [US3] Del av T088: kontrollerna av beskrivningen för grundpaketet och varje tillval och av tillståndet för kunderna i `fakta` i `src/djpiggvar/webbplats/tillampning/kontroll.py`, så att kontrolltesterna i T345 går igenom
- [ ] T348 [US3] Del av T090 och T091: delarna `templates/delar/prisavsnitt.html.j2`, `templates/delar/utrustning.html.j2` och `templates/delar/fakta.html.j2`, sidan `templates/sidor/utrustning.html.j2` med JSON-LD i `src/djpiggvar/webbplats/tillampning/strukturerad_data.py`, prisavsnittet och fakta på `templates/sidor/start.html.j2` och länken Utrustning i huvudmenyn (`navigation.utrustning` i `content/sv/ui.toml`). `templates/delar/vanliga_fragor.html.j2` hör till en annan skiva *(Ägarens beslut 2026-12-23 och 2026-12-24, research R55.)*
- [X] T343 [P] [US3] Skiva C, del av T082, T083, T084 och T085 (research R54): i `tests/sajt/test_us3_sidor.py` finns `/kontakt/`, `/integritet/`, `/bokningsvillkor/` och områdessidorna (`contracts/sajt.md`, fyra, sedan research R54 punkt 10 två), `test_us3_s1` för dem, `test_us3_s5` (sidfoten och Kontakt med uppgifterna i FR-042), Integritet med uppgifterna i FR-043, Bokningsvillkor med ämnena i FR-048 och datumet villkoren gäller från, att svaren om betalning och avbokning i Vanliga frågor länkar till Bokningsvillkor (FR-048), `test_us3_s6` (resekostnad och prisexempel lika med `berakna_prisforslag`, startsidan länkar till alla områdessidor) och dateringen (FR-052, research R54 punkt 5 och 7). `tests/sajt/test_strukturerad_data.py` (T083, `test_us3_s2`) med schema.org-vokabulären låst i `tests/data/` (research R54 punkt 6). `tests/sajt/test_llms_sitemap.py` (T084, `test_us3_s3`). I `tests/innehall/test_kontroll.py`: en områdessida under 250 ord och bokningsvillkor utan text stoppar bygget. Ett test som visar att CSS och JavaScript laddas upp med `Cache-Control: no-cache` (T260, research R54 punkt 4). E2e-test med `bevis(page, "us3_s5")` och `bevis(page, "us3_s6")`
- [X] T344 [US3] Skiva C, del av T086, T087 och T088 (research R54): `omrade` i ögonblicksbilden (`tests/data/innehall/omrade.json`, fyra dokument, sedan research R54 punkt 10 två), sidorna `kontakt`, `integritet` och `pris-och-boka` i `sida.json` och `text` i `bokningsvillkor.json` (`contracts/innehallsmodell.md`), dataclassen `Omrade` och fältet `text` på `Bokningsvillkor` i `src/djpiggvar/innehall/doman/modeller.py`, och kontrollerna av områdessidornas längd och bokningsvillkorens text i `src/djpiggvar/webbplats/tillampning/kontroll.py`. Svaren om betalning och avbokning i `fraga.json` länkar till Bokningsvillkor. Texterna är utkast till riktiga texter som ägaren granskar i PR:en, bokningsvillkoren enligt research R54 punkt 2. Inga belopp i texten (FR-032), inga riktiga personuppgifter utöver företagsuppgifterna. `fetch-depth: 0` i `.github/workflows/deploy.yml` (research R54 punkt 5)
- [ ] T350 [US3] Begränsad rik text (`src/djpiggvar/webbplats/tillampning/rik_text.py:40`, `:68`) stoppar bygget när en tagg inte stängs eller stängs i fel ordning, och när en länk börjar med `//` (en annan värd, inte sajten). Test först *(Tillagd 2026-12-23, agentgranskningen av #182.)*
- [ ] T351 [US3] Sidfotens länkar till områdessidorna tar texten från områdenas rubriker eller från `content/sv/ui.toml`, inte från fri text i `templates/delar/sidfot.html.j2:13` (CLAUDE.md regel 5). Test först *(Tillagd 2026-12-24, agentgranskningen av #189, förslag 2.)*
- [X] T092 [P] [US3] Skapa `templates/sidor/omrade.html.j2` för områdessidorna i `contracts/sajt.md` (sedan 2026-12-23 `/dj-linkoping-och-ostergotland/` och `/dj-goteborg/`, research R54 punkt 10) med egen text, resekostnad, prisexempel (grundpaket och 4 timmar, plus resa) och lokala frågor (FR-046) *(Tillägg 2026-12-22, förgranskningen av #175: områdessidornas textfält, också `kort_text` och `lokalt`, fylls i med `Ifyllning` i `src/djpiggvar/webbplats/tillampning/platshallare.py`, som sidor och eventtyper, enligt `contracts/innehallsmodell.md`.)*
- [X] T093 [P] [US3] Skapa `templates/sidor/vanliga-fragor.html.j2`, `templates/sidor/om-oss.html.j2` (utan DJ-lista tills US4) och `templates/sidor/404.html.j2`. 404-sidan har en `.dp-hero` utan `.sajt-hero` (`templates/sidor/404.html.j2:3`) och därför dubbla sidomarginaler under 720 px. Ge den samma marginal som hero utan bild i `static/css/sajt.css` (SC-012) *(Tillagd 2026-12-21, agentgranskningen av #152.)*
- [X] T094 [P] [US3] Skapa `templates/sidor/kontakt.html.j2` (avsnittet Företagsuppgifter från `config/foretag.toml`, FR-042), `templates/sidor/integritet.html.j2` (personuppgiftsansvarig, personuppgiftsbiträden, lagringstider och rättigheter med länk till IMY, FR-043) och `templates/sidor/bokningsvillkor.html.j2` (FR-048, med datumet villkoren gäller från) *(Tillägg 2026-12-22: bokningsvillkoren följer ägarens beslut för Vanliga frågor i T335: faktura efter eventet med 30 dagars betalning för privatpersoner och företag, och avbokning utan kostnad till 14 dagar före eventet. Vad som gäller därefter beslutar ägaren när villkoren skrivs.)* *(Tillägg 2026-12-22, ägarens beslut i #175: svaren om betalning och avbokning i Vanliga frågor länkar till Bokningsvillkor. FR-048 får samma tillägg i PR:en för T094.)* *(Tillägg 2026-12-23, research R54: avbokning senare än 14 dagar före eventet kostar 50 % av det överenskomna priset. Texterna på Integritet och Bokningsvillkor är utkast som ägaren granskar i PR:en.)*
- [X] T260 [US3] Görs i samma PR som T094 (sidorna Integritet och Bokningsvillkor): en besökare ska se ny CSS och nytt JavaScript direkt efter en driftsättning. I dag har filerna samma namn efter varje driftsättning (`/css/bundle.css`) och laddas upp utan `Cache-Control` (`scripts/synka_sajt.sh:15`). CloudFront invalideras, men webbläsaren använder sin gamla kopia så länge den själv bedömer att den är färsk. Ägaren såg därför webbläsarens blå länkar på Pris och boka efter att #127 hade driftsatts. Välj i planen mellan en hash i filnamnen (`bundle.<hash>.css`, lång `Cache-Control` med `immutable`, och HTML med `no-cache`) och `Cache-Control: no-cache` på CSS och JavaScript, och pröva valet med ett sajttest av adresserna i `dist/` eller ett test av `scripts/synka_sajt.sh`. Ändringen i skriptet och i `infra/` skriver huvudagenten efter ägarens ja *(Tillagd 2026-12-18, ägarens beslut efter driftsättningen av #127.)* *(Valt 2026-12-23, research R54 punkt 4: `Cache-Control: no-cache` på CSS och JavaScript, och på HTML efter förgranskningen av #182.)*
- [X] T095 [US3] Implementera JSON-LD per sida i `src/djpiggvar/webbplats/tillampning/strukturerad_data.py` enligt research R12 och R26: `EntertainmentBusiness` med `legalName`, `vatID`, `taxID` och adress från `config/foretag.toml`, `WebSite`, `Service` per eventtyp, `Service` med `areaServed` och `offers` på områdessidorna, `FAQPage`, `AboutPage`, `ContactPage`, `BreadcrumbList` och `dateModified`. Inga omdömen märks upp
- [X] T096 [US3] Generera `sitemap.xml`, `robots.txt` och `llms.txt` i `src/djpiggvar/webbplats/tillampning/bygg.py` enligt formatet i `contracts/sajt.md`, och "Senast uppdaterad" per sida enligt research R26 (det senaste av innehållets datum och prisreglernas senaste ändring)
- [ ] T097 [US3] Skapa `lighthouserc.json` (alla sidor, mobilprofil, ≥ 95 i Performance, Accessibility, Best Practices och SEO) och lägg till Lighthouse CI och de nya sajttesterna i `.github/workflows/ci.yml`
- [X] T098 [US3] Fyll i Zappiamo AB:s riktiga uppgifter i `config/foretag.toml` (organisationsnummer, momsnummer, F-skatt, postadress, fakturaadress, telefon, e-post för fakturafrågor). Ägaren lämnar uppgifterna. Blockerar driftsättning av US3. *Status 2026-12-12: allt ifyllt. Telefon visas inte i den här versionen (ägarens beslut 2026-12-12) och kan läggas till senare i `config/foretag.toml`*
- [ ] T141 [US3] Skapa den delade mejlkorgen `faktura@zappiamo.se` i Google Workspace (`faktura_epost` i `config/foretag.toml`) och vidarebefordra den till jonas.hangvar@zappiamo.se. Skicka ett testmejl och anteckna stegen i `docs/drift.md`. Blockerar driftsättning av US2 och US3
- [X] T142 [US3] Mobilmeny i `templates/delar/sidhuvud.html.j2` enligt designsystemets Header (menyknapp `dp-btn--ghost` som visar `.dp-nav` under 720 px, fungerar utan JavaScript med `<details>`). Ersätter den tillfälliga lösningen i `static/css/sajt.css` som döljer menyn på mobil *(Tillägg 2026-12-22, ägarens beslut: scenariot US3-12, revision 14, och menyknappens text "Meny" i `navigation.meny` i `content/sv/ui.toml`.)*
- [X] T143 [US3] Bakgrundsbild på startsidan: fältet `bild` på `Sida` (`contracts/innehallsmodell.md`), `templates/delar/hero.html.j2` med AVIF, WebP och JPEG i flera bredder via `src/djpiggvar/webbplats/tillampning/bilder.py`, tonad med token `overlay`. Bilden i `static/bilder/` utan metadata, med kort skärpedjup så att gästerna inte går att känna igen (`scripts/skarpedjup.py`, `static/bilder/start-hero.toml`, `scripts/bildvarianter.py`)
- [X] T253 [US3] Länkar med tillräcklig kontrast (FR-058, US3-9, ägarens beslut 2026-12-17 i issue #125: WCAG AA, 4,5:1, i båda temana). I dag har länkar utan egen komponent webbläsarens färger: länkarna till integritetsinformationen och bokningsvillkoren i `templates/delar/kalkylator.html.j2` (#0000EE mot `--surface` #1c1f24 i Klubb, 1,76:1) och "Hoppa till innehållet" i `templates/bas.html.j2`. Ge länkar i löptext designsystemets länkstil (`.dp-link` med `--green-text`, understruken) som en grundregel i `design-system/components/bundle.css`, så att också länkar i CMS-text och framtida sidor får den, och kontrollera varje länkfärg mot de bakgrunder den kan stå på i båda temana: löptext mot `--bg`, `--surface` och `--surface-raised`, menyn och sidfoten mot `--bg` (ägarens beslut 2026-12-17: `ink-muted` i Dag har 4,27:1 mot `--surface-raised`, men menyn och sidfoten står aldrig där). Beskriv regeln i `design-system/README.md`. Ändras en färg i `design-system/tokens.css` ska `tokens.json` och mejlens färger följa med. Tester: ett enhetstest som räknar kontrasten för länkfärgerna i `design-system/tokens.json` mot bakgrunderna i båda temana (`test_us3_s9_…`, går utan webbläsare), ett sajttest att ingen länk i `dist/` står utan stil, och ett e2e-test `test_us3_s9_…` som mäter länkarnas färg och bakgrund på varje byggd sida i båda temana, också i formulärets steg 3 med JavaScript (axe i `tests/e2e/test_tillganglighet.py` har missat länkarna eftersom steget är dolt när sidan laddas), och anropar `bevis(page, "us3_s9")`. Mejlens länkar (`templates/mejl/till_besokare.html.j2`) har `--green-text` i Dag, 4,96:1, och prövas i `tests/integration/test_mejl.py`
- [X] T258 [US3] Länken "Hoppa till innehållet" i `templates/bas.html.j2` syns när den har fokus (WCAG 2.4.7): `.dp-visually-hidden` i `design-system/components/bundle.css` saknar en regel för `:focus`, så en tangentbordsanvändare hamnar på ett osynligt element. Ge länken ett synligt läge vid fokus med tokens och designsystemets fokusring, och ett e2e-test som tabbar till länken och prövar att den syns (US3-10, FR-058) *(Tillagd 2026-12-17, förgranskningen av #127.)*
- [X] T259 [US3] Sajttestet `test_us3_s9_ingen_lank_star_utan_stil` i `tests/sajt/test_lankar.py` prövar också att varje länk utan klass i `dist/` har `.dp` eller `.dp-page` som förfader, så att grundregeln för länkar (FR-058) verkligen gäller den utan att testet behöver en webbläsare. I dag fångar e2e-testet `test_us3_s9_lankarna_pa_varje_sida` samma fel *(Tillagd 2026-12-17, agentgranskningen av #127.)*
- [X] T262 [US3] Fokusringen syns på stegrubrikerna och kvittot på Pris och boka (ändrad FR-058, US3-11, ägarens beslut 2026-12-18 i issue #125). Regeln `.dp [tabindex="-1"]:focus { outline: none; }` i `design-system/components/bundle.css` från T258 tar bort ringen från varje element med `tabindex="-1"`, också rubrikerna `#steg-1`–`#steg-3` och kvittot i `templates/delar/kalkylator.html.j2`, dit `frontend/src/forfragan.ts` flyttar fokus. Begränsa regeln till hopplänkens mål (`#innehall`) och uppdatera punkten i `design-system/README.md`. E2e-test `test_us3_s11_…` som går genom stegen med tangentbordet i Chromium och Firefox, prövar att rubriken och kvittot har fokus med fokusringen, och anropar `bevis(page, "us3_s11")` *(Tillagd 2026-12-18, agentgranskningen av #127.)*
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

**Purpose**: Röktest, mätning, tillgänglighet och lansering (skiva 10). T341 (rollerna mot exekveringspolicyn för CDK) flyttades
till inkorgen som issue #183 (ägarens beslut 2026-12-23).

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
- [X] T152 Constitution 2.3.0 (förslag): regler för AWS-regioner i princip VII, research R3 utan certifikatstack
- [X] T166 Mobillayout (FR-054, SC-012): `tests/e2e/test_mobil.py` öppnar varje sida i WebKit (iPhone) och Chromium (Android) i 320 och 390 px och båda temana och kräver 0 element utanför skärmen. Testet mäter också kalkylatorn efter en beräkning och innehåll som klipps av. Rättat i `design-system/components/bundle.css`: datum- och tidsfält i Safari på iPhone och rubriken i hjältesektionen. WebKit installeras i `make install` och CI. Kontrollen på en riktig iPhone efter driftsättning: issue #26
- [X] T182 Felmeddelandets punkt står i höjd med första raden när meddelandet bryts på flera rader (issue #42): `.dp-error` i `design-system/components/bundle.css` justerar mot överkanten och punkten centreras i första radens höjd. `tests/e2e/test_felmeddelande.py` mäter punkten i en skärmbild *(Tillagd 2026-12-13.)*
- [X] T249 Mät kall start för `/api/prisforslag` i produktion efter driftsättningen av T186 (1769 MB och förkompilerade `.pyc`) enligt `docs/drift.md` §5: minst tre kalla starter från klienten och fler varma anrop, med uppstart och första anropet ur REPORT-raderna. Skriv resultatet i §5 och research R1. Ägaren godtar cirka 1,1 s vid kall start tills vidare (avvikelse från SC-001, research R1, *Avvikelse från SC-001*). Avgör sedan med ägaren om avvikelsen ska stå kvar, om förvärmning när besökaren fokuserar kalkylatorn ska byggas eller om SC-001 ska få en anteckning i spec.md *(Tillagd 2026-12-16, förgranskningen av #116.)* *(Ändrad 2026-12-17, ägarens beslut: kall start blev cirka 1,3–1,45 s i produktion, mätt med `curl`. Prestandan godtas som den är, utan fler mätningar, och ägaren prövar den själv innan något nytt beslutas, research R1, *Avvikelse från SC-001*.)*
- [X] T254 End-to-end-testerna i Firefox (research R39, ägarens beslut 2026-12-17 under issue #125): varje e2e-test som använder Playwrights `page` körs i Chromium och Firefox, valt på ett ställe med `--browser chromium --browser firefox` i pytests inställningar i `pyproject.toml`, så att `make e2e`, CI (`.github/workflows/ci.yml`) och granskningsunderlaget (`.github/workflows/granskning.yml`) kör samma. Installera Firefox i `make install` (`Makefile`) och i `.github/actions/playwright/action.yml` (nyckeln för cachen och beskrivningen ändras med). `tests/e2e/test_mobil.py` körs som förut i Chromium och WebKit och inte en gång per `--browser` (SC-012). `bevis` i `tests/e2e/conftest.py` sparar bara i Chromium (R39 punkt 4), med ett test. Uppdatera `make e2e`-raden i `Makefile` och kommentaren i `test_tillganglighet.py` om de nämner webbläsarna. Ett test som bara går i Firefox markeras med orsak, och ett fel som bara syns i Firefox rättas i samma PR om det är litet, annars blir det en uppgift. Klar när `uv run pytest tests/e2e --collect-only -q` visar varje test med `[chromium]` och `[firefox]` (utom mobiltestet) och CI är grönt
- [X] T255 Tidsgräns för testerna (research R39 punkt 5, ägarens beslut 2026-12-17 under issue #125): lägg till pytest-timeout som utvecklingsberoende i `pyproject.toml` (motivering i research R17) och en tidsgräns per test i pytests inställningar, så att ett test som hänger fäller sig självt med namn och stackspår i `make e2e`, `make check` och CI. Gränsen ska rymma bygget i sessionsfixturerna och den långsammaste e2e-testet med marginal; skriv gränsen och skälet i en kommentar. Lägg `timeout-minutes` på varje jobb i `.github/workflows/` som kör tester. Ett test visar att ett test som hänger fäller sig självt inom gränsen. Gör också felsökningen av testet som hängde i Firefox under T254 (över två timmar 2026-12-17): ta reda på vilket test och varför, och rätta det enligt R39 (litet fel i samma PR, annars en uppgift)
- [X] T271 Kontrollera att larmet når djpiggvar@zappiamo.se i produktion (resten av T081, quickstart.md §10): när AWS supportärende om SNS-spärren av adressen är klart, bekräfta prenumerationen på larmämnet (`docs/drift.md` §4) och pröva att ett larm kommer fram. Anteckna resultatet i `docs/drift.md` §7 *(Tillagd 2026-12-19, ägarens beslut, flyttad från T081.)*
- [X] T310 Snävare behörigheter för driftsättningen (säkerhetsgenomgången 2026-12-21): CDK:s exekveringspolicy (`cdk bootstrap --cloudformation-execution-policies`) begränsas till de tjänster som stackarna använder, och undantaget för deploy keys i rulesetet `main` begränsas till det som *Bocka av* behöver. Rör AWS, så ägaren godkänner ändringen först *(Ändrad 2026-12-22, ägarens beslut i research R53: exekveringspolicyn i `infra/policyer/exekvering.json` och boundaryn `djpiggvar-cdk-grans` i `infra/policyer/grans.json`, skapade med `scripts/skapa_exekveringspolicy.sh`; boundaryn på alla roller i appen; tester i `tests/infra/` för boundaryn och tjänsterna; rulesetet delat; kontrollen av historiken på `main` i T333.)*
- [X] T333 Kontroll av historiken på `main` (research R53 punkt 6): en commit på `main` som inte är mergen av en PR får bara ändra `specs/*/tasks.md` och `docs/matt/historik.json`. Körs efter push till `main` och på schema, och blir röd med commitens sha och filerna annars
- [X] T311 Ett tak för antalet mejl som skickas per dygn, med larm när taket nås (säkerhetsgenomgången 2026-12-21). Taket och vad besökaren ser då beslutar ägaren, och det blir ett tillägg i specen. Hänger ihop med issue #121 *(Ändrad 2026-12-21, ägarens beslut i research R51: högst 30 bekräftelser per dygn för hela sajten, FR-059 och US2-15 i spec revision 11.)* Regeln `bekraftelser_dygn` i `src/djpiggvar/forfragningar/tillampning/spamskydd.py` räknas när förfrågan sparas (data-model §6), förfrågan över taket sparas med `mejl_besokare = over_taket` (data-model §5), kvittot och tack-sidan visar texten i `contracts/sajt.md` och `bekraftelse_skickas` i `contracts/api.openapi.yaml`, mejl-Lambdan skickar ingen bekräftelse och DJ-mejlet får raden i `contracts/mejl.md` §1, och API-Lambdan loggar `bekraftelsetak_natt`. Mätfiltret och larmet i `infra/stackar/` skriver huvudagenten efter ägarens ja, med testerna i `tests/infra/` först
- [X] T329 Larm till larmämnet när SES-kontots andel studsar (`Reputation.BounceRate`) når 0,05 eller andelen klagomål (`Reputation.ComplaintRate`) når 0,001 (research R51 punkt 5, ägarens beslut 2026-12-21), i `infra/stackar/`. Testerna i `tests/infra/` först. Anteckna larmen i `docs/drift.md` §4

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
- Manuella uppgifter (T015, T044, T057, T080, T081, T098, T100, T104, T118, T120, T136–T138, T141, T154, T161, T162) kräver ägaren eller ett konto och görs inte av en agent ensam
- Undvik: vaga uppgifter, konflikter i samma fil och beroenden mellan stories som bryter oberoendet

### Parallella sessioner

Nya id, avbockning efter merge och konflikter: se [002-arbetssatt/tasks.md](../002-arbetssatt/tasks.md#parallella-sessioner-research-r33). Uppgifternas id är unika i hela repot.
