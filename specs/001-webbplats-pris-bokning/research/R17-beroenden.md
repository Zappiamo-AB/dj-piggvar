# R17. Beroenden (constitution III)

Del av [research för 001-webbplats-pris-bokning](../research.md).

| Beroende | Var | Motivering |
|----------|-----|------------|
| Jinja2 | bygge, Lambda | Delade mallar för sidor, svar utan JavaScript och mejl (R2) |
| Pydantic v2 | Lambda | Validering vid API-gränsen med fel per fält (R11) |
| tzdata | Lambda | Tidszonen Europe/Stockholm för datumgränserna (US1-10). `zoneinfo` använder paketet när systemet saknar tidszonsdata, vilket inte är garanterat i Lambdas körmiljö. Bara data, underhålls av Pythons kärnutvecklare |
| boto3 | Lambda (finns i körmiljön) | DynamoDB och SES |
| aws-cdk-lib, constructs | infrastruktur | IaC (R4) |
| pytest, pytest-cov, hypothesis, moto, pytest-playwright | utveckling | Tester (R15) |
| ruff, mypy | utveckling | Constitution III |
| boto3-stubs (`dynamodb`, `sesv2`) | utveckling | Typerna för boto3, så att `mypy --strict` prövar anropen till DynamoDB och SES. `sesv2` för mejlutskicket med SES v2 (ägarens beslut 2026-12-15, #109). `ses` togs bort i T245, eftersom ingen kod som mypy granskar använder SES v1 (bara integrationstesterna mot moto). Bara typfiler, inget i Lambdan |
| typescript, @biomejs/biome | utveckling (Node) | Kalkylatorns skript, lint och format |
| @lhci/cli | utveckling (Node), låst sedan R57 punkt 4 | Lighthouse-grinden, körs med `npx --no-install lhci` |
| axe-core | utveckling (Node) | Kontrollerna av WCAG 2.1 AA i Playwright (T133). Lighthouse använder samma regler men bara på ett urval av sidor och utan att testet kan klicka. Bara en fil som läses in i sidan i testerna, inga egna beroenden |
| uv | verktyg | Snabb och låst Python-miljö, paketerar Lambdan |
| import-linter | utveckling | Arkitekturkontrollen i constitution VIII: lager och kontextgränser (R27) |
| Pillow | utveckling | Jämför skärmbilder före och efter i den visuella granskningen (R30) |
| pytest-timeout | utveckling | En tidsgräns per test, så att ett test som hänger fäller sig självt med namn och stackspår i stället för att låsa hela körningen (R39 punkt 5, ägarens beslut 2026-12-17). Playwrights egna gränser gäller inte `page.evaluate` eller att starta och stänga webbläsaren |
| sanity (Sanity Studio, React) | `cms/` (Node, revision 2) | Redigeringsverktyget och innehållsmodellen som kod (R18). Körs inte på sajten |
| @sanity/cli | `cms/` (Node) | Driftsätta Studio och exportera dataset (R24). Låst i `cms/package-lock.json` (8.43.1 i PR B) |
| react, react-dom, styled-components | `cms/` (Node) | Peer-beroenden som `sanity` kräver för att Studio ska gå att köra. Körs inte på sajten (PR B: 19.3.1, 19.3.1, 6.7.0) |
| @sanity/validation | `cms/` (utveckling) | `validateDocument` för `npm --prefix cms run validera` (T155), eftersom `sanity documents validate` kräver inloggning även med `--file` (R31). Fanns redan som beroende till `sanity` i samma version (7.1.0) |
| @types/node | `cms/` (utveckling) | Typerna för `node:fs` och `process` i `cms/validera.ts` och konfigurationen under `tsc --strict`. Bara typfiler |

`sanity` är 7.1.0 i PR B och kräver Node ≥ 22.21. `cms/` har ett eget `package.json` och en egen
lockfil, så Studios beroenden blandas inte med rotens. Versionerna står i lockfilen.

**Overrides i `cms/package.json` (T381, 2026-12-27).** `sanity` 7.1.0 och `@sanity/cli` 8.43.1 var
de senaste versionerna, och de drar in paket med kända larm. Varje override gäller bara under sitt
förälderpaket och tas bort när `@sanity/cli` drar in rättade versioner:

| Förälder → paket | Version | Skäl |
|------------------|---------|------|
| `@oclif/core` → `minimatch` | 11.0.25 | `@oclif/core` 4.14.0 kräver minimatch ^10.2.5, som har GHSA-g3hv-75wg-m249 och GHSA-c859-jr93-m5j4 (medel). 11.0.10 valdes först (T381), men fick fem nya larm: GHSA-p9q2-3w37-w9wr, GHSA-69rp-mmxg-f33g och GHSA-x3pc-7mcg-p4r2 (medel), GHSA-49wm-jrhm-7jr8 och GHSA-2mvf-44v5-7m6v (låga). 11.0.25 är den första versionen som rättar alla (T440, 2027-01-01). Ny huvudversion med samma API, och Node-kravet täcks av ≥ 22.21. Tas bort när `@sanity/cli` drar in `@oclif/core` 5 |
| `@vercel/frameworks` → `js-yaml` | 3.15.3 | `@vercel/frameworks` 3.35.2, pinnad av `@sanity/cli`, pinnar js-yaml 3.13.1 med tre höga och två medelsvåra larm (GHSA-mh29-5h37-fv8m, GHSA-h67p-54hq-rp68, GHSA-52cp-r559-cp3m, GHSA-5p4m-2wfm-xmqj, GHSA-2883-xcg3-v3hh). 3.15.2 valdes först (T381), men omfattas av GHSA-2xrw-5p2q-h55j (hög). 3.15.3 rättar alla, i samma huvudversion (T441, 2027-01-01) |
| `@vercel/frameworks` → `smol-toml` | 1.9.0 | Samma förälder pinnar smol-toml 1.5.2 med GHSA-7w5x-hrqm-74c2 (hög), GHSA-v3rj-xjv7-4jmq och GHSA-r4xh-jqrq-34v2 (medel). 1.9.0 är den första rättade versionen |
| `@module-federation/dts-plugin` → `ws` | 8.23.4 | `@sanity/workbench-cli`, som `@sanity/cli` drar in, använder `@module-federation/vite` och `dts-plugin`, som pinnar ws 8.23.1 med GHSA-rx28-c24h-x234, GHSA-w7p6-25gg-jppr, GHSA-8862-65x6-997w och GHSA-25qv-j4h4-x525 (npm audit: hög). 8.23.4 ligger utanför larmens intervall, i samma huvudversion (T441, 2027-01-01) |

Hämtningen från Sanity görs med `urllib` i standardbiblioteket, och bildstorlekar tas fram
med Sanitys bild-API vid bygget. Inga nya Python-beroenden behövs för CMS:et.
