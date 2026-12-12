# DJ Piggvar – vägledning för agenten

Webbplatsen för DJ Piggvar (djpiggvar.zappiamo.se): prisförslag direkt, bokningsförfrågan med
mejlbekräftelse och statiska sidor som hittas av sökmotorer och AI-assistenter. Projektet är
också ett bevisprojekt för specdriven agentisk utveckling, så arbetssättet är en del av leveransen.

## Styrande dokument

- `.specify/memory/constitution.md` (2.1.0) står över allt annat. Läs den före större ändringar.
- Aktuell funktion: `specs/001-webbplats-pris-bokning/` (spec, plan, research, data-model,
  contracts, quickstart, tasks).
- Domänen: `docs/doman/kontextkarta.md` och `docs/doman/ordlista.md`.

## Regler i korthet

1. **Specen styr.** Ändrat beteende börjar i specen. Följ Spec Kit: spec → plan → tasks → implement.
2. **Testerna först.** Ett test per acceptansscenario, med scenariots id i namnet
   (`test_us1_s3_resa_inom_ostergotland`). Testet ska fallera innan koden skrivs. Prislogiken har
   100 % grentäckning.
3. **Priset räknas alltid om på servern.** Litar aldrig på belopp från webbläsaren.
4. **Statiskt först.** Allt innehåll fungerar utan JavaScript. Inga anrop till andra värdar innan
   besökaren klickar.
5. **Tokens och språkfiler.** Inga hårdkodade färger, typsnitt eller avstånd i mallar. Systemtexter
   i `content/sv/ui.toml`, redaktionellt innehåll i CMS:et, priser i `config/prisregler.toml`.
6. **Domändriven design.** Kod per avgränsad kontext i `src/djpiggvar/<kontext>/` med lagren
   `doman` (ren Python), `tillampning` (användningsfall och portar) och `adaptrar` (DynamoDB, SES,
   Sanity, HTTP, filer). `ingangar/` är kompositionsroten. Kontexter talar bara via sina
   publicerade moduler (`<kontext>/__init__.py`). `make arkitektur` kontrollerar det.
7. **Domänspråket är svenska** och följer ordlistan. Kodnamn utan å, ä och ö. Nya begrepp läggs in
   i ordlistan i samma PR.
8. **Inga krossade fönster.** Inga varningar från ruff, mypy, tsc, Biome eller import-linter.
   En tillfällig lösning blir en uppgift i `tasks.md`.
9. **Skriv för en granskare som inte är Python-expert:** tydliga namn, korta funktioner, inga
   smarta konstruktioner. Beroenden läggs bara till med motivering i planen.
10. **Inga hemligheter i repot.** CI når AWS via OIDC.

## Kommandon

| Kommando | Vad |
|----------|-----|
| `make install` | Installera allt (uv, npm, Chromium) |
| `make check` | Lint, typkontroll, arkitektur, tester och sajttester |
| `make test` | Enhets-, integrations- och arkitekturtester med täckning |
| `make build` | Bygg `dist/` från ögonblicksbilden (`INNEHALL=sanity` för Sanity) |
| `make dev` | Lokal server på http://localhost:8000 med API och mejlutkorg |
| `make e2e` | Playwright mot den lokala servern |
| `make synth` | `cdk synth` |

## Arbetsflöde

- Korta grenar och PR:er mot `main`. Conventional Commits. Varje PR länkar till task-id i
  `tasks.md`, och klara uppgifter bockas av där.
- `main` ska alltid gå att driftsätta. Merge till `main` driftsätter.
- Ändringar i `design-system/` publiceras också till designsystemets källa på claude.ai.
