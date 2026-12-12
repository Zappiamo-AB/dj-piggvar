# Implementation Plan: DJ Piggvar webbplats – pris online och bokningsförfrågan

**Branch**: `001-webbplats-pris-bokning` | **Date**: 2026-12-12 | **Spec**: [spec.md](./spec.md) (revision 2)

**Input**: Feature specification from `specs/001-webbplats-pris-bokning/spec.md`

> **Status**: Planen bygger på spec revision 2 och constitution 2.0.0. Båda godkändes av ägaren
> 2026-12-12. Planen är underlag för `/speckit-tasks`.

## Summary

En statisk, snabb sajt på djpiggvar.zappiamo.se där besökaren får ett specificerat prisförslag
direkt och kan skicka en bokningsförfrågan med mejlbekräftelse. Innehållet, även en sida per
DJ, redigeras i ett headless CMS utan att koden ändras. Sajten är byggd för att hittas av både
sökmotorer och AI-assistenter.

Tekniskt angreppssätt (detaljer och alternativ i [research.md](./research.md)):

- **Sidor**: genereras som statisk HTML av ett Python-bygge med Jinja2-mallar. Innehållet hämtas
  från **Sanity** vid bygget, systemtexterna från språkfiler och stilarna från designsystemets
  tokens. Sidorna ligger i S3 bakom CloudFront, så sajten fungerar även när CMS:et ligger nere
  (R2, R18).
- **Publicering**: en webhook från Sanity startar ett arbetsflöde i GitHub Actions som bygger,
  testar och driftsätter. Om en kontroll fallerar ligger föregående version kvar och
  redaktionen får ett mejl (R19).
- **Prislogik**: en ren Python-funktion som läser `config/prisregler.toml` och bara körs på
  servern. Priser redigeras aldrig i CMS:et (R1, R9, FR-032).
- **Förfrågan**: Lambda bakom API Gateway HTTP API sparar i DynamoDB. DynamoDB Streams startar
  mejlutskick via SES, med omförsök och larm. SES valdes framför Gmail-API:t i Google Workspace
  (R6).
- **Tredje part**: bilder hämtas från CMS:et vid bygget och levereras från sajten. Musikspelare
  laddas först när besökaren klickar på Spela. Inget anrop till andra värdar görs vid
  sidvisning (R20, R22, FR-040).
- **Företagsuppgifter**: Zappiamo AB:s uppgifter ligger i `config/foretag.toml` och visas
  i sidfoten, på Kontakt, på Integritet, i mejlen och i JSON-LD. Företagskunder anger
  organisationsnummer och fakturaadress i förfrågan (R25).
- **Lokal synlighet** (efter jämförelsen i [benchmark.md](./benchmark.md)): fyra
  områdessidor med priser från prisreglerna, vanliga frågor med obligatoriska ämnen,
  bokningsvillkor, utlovad svarstid, datering, Search Console, Bing Webmaster Tools och IndexNow.
  Målet är att slå Eventzones läns- och Linköpingssidor och nämnas av AI-assistenter (R26).
- **Hittbarhet**: JSON-LD per sida (`Person` och `ProfilePage` på DJ-sidorna), `sitemap.xml`,
  `robots.txt` och `llms.txt` genereras vid varje bygge (R12).
- **Drift**: AWS i eu-north-1 med CDK i Python. Sanity på gratisplanen. Beräknad kostnad cirka
  6 kr per månad (R16).

## Technical Context

**Language/Version**: Python 3.13 (bygge, Lambda, CDK, tester). TypeScript 5 i strikt läge för
kalkylatorn, formuläret och mixspelaren, samt för innehållsmodellen i Sanity Studio.

**Primary Dependencies**: Jinja2, Pydantic v2, boto3, aws-cdk-lib, Sanity Studio (bara i
`cms/`). Utveckling: pytest, pytest-cov, Hypothesis, moto, pytest-playwright, ruff, mypy,
typescript, Biome, Lighthouse CI, uv. Motivering per beroende i
[research.md R17](./research.md#r17-beroenden-constitution-iii).

**Storage**: DynamoDB (förfrågningar, begränsning, dubbletter) med TTL och Streams. Sanity
Content Lake (redaktionellt innehåll och bilder, EU). Prisregler i TOML och postnummer i JSON,
båda i repot. S3 för sajten, bildcache och säkerhetskopior av innehållet.

**Testing**: pytest (enhet, egenskaper, integration med moto, innehållsmappning), pytest-playwright
(end-to-end med och utan JavaScript, nätverkstest för tredje part), tester av den byggda sajten,
Lighthouse CI och CDK assertions. Kodtester bygger från en ögonblicksbild av innehållet, och
publiceringsflödet testar det riktiga innehållet (R15).

**Target Platform**: Moderna webbläsare på mobil och dator. AWS: S3, CloudFront (Functions och
KeyValueStore), API Gateway HTTP API, Lambda (Python 3.13, arm64), DynamoDB, SES, SQS, SNS,
CloudWatch och Budgets. Sanity (Content Lake och Studio på sanity.studio). GitHub Actions.

**Project Type**: Webbapplikation: en statisk sajt med ett litet serverlöst API och ett externt
headless CMS.

**Performance Goals**: Prisförslaget uppdateras inom 1 s (SC-001). Varje sida är färdigladdad på
under 2 s på en mobil med 4G och har ≥ 95 i Lighthouse (SC-005). En publicerad ändring syns inom
10 min, beräknat 4–6 min (FR-028). 99 % av mejlen kommer fram inom 5 min (SC-004).

**Constraints**: Fungerar utan JavaScript och utan CMS. WCAG 2.1 AA. Inga anrop till tredje
part innan besökaren väljer det. Personuppgifter i EU. Förfrågningar raderas 12 månader efter
eventet och lagras aldrig i CMS:et. Under 50 kr per månad inklusive CMS. Inga hemligheter i repot.

**Scale/Scope**: Cirka 1 000 besök, 50 förfrågningar och under 10 redigerare per månad. 17 fasta
sidor (varav fyra områdessidor) plus en per DJ, 2 API-endpoints, 2 Lambda-funktioner, 11 dokumenttyper i CMS:et och cirka
19 000 postnummer.

Inga "NEEDS CLARIFICATION" återstår. Två uppgifter om Sanity ska kontrolleras mot leverantören
innan projektet skapas: gratisplanens villkor och var datan lagras (R18). De ingår i
engångsstegen i quickstart.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Kontrollerad mot constitution **2.0.0** (godkänd 2026-12-12).

| Princip | Hur planen uppfyller den | Före research | Efter design |
|---------|--------------------------|---------------|--------------|
| **I. Specen styr** | Spec revision 2 godkändes 2026-12-12. Arbetet är uppdelat i skivor om 2–4 timmar (*Leveransskivor*). | ✅ | ✅ |
| **II. Verifierbar logik** | Prislogiken är ren och reglerna ligger som data i repot, inte i CMS:et (FR-032). Tabelldrivna tester och 100 % grentäckning. Test per scenario-id. Servern räknar om priset. | ✅ | ✅ |
| **III. Hög kodhälsa** | ruff, mypy --strict, tsc --strict och Biome, även för `cms/`. CodeScene ≥ 9. Beroenden motiverade i R17. | ✅ | ✅ |
| **IV. Statiskt först** | Innehållet från CMS:et byggs till statisk HTML (R2, R19). JavaScript bara i kalkylatorn, formuläret och mixspelaren, och alla tre fungerar utan JavaScript. Bilder levereras från sajten (R20), musikspelare laddas efter klick (R22). Ett nätverkstest i CI kontrollerar det (R15). Lighthouse ≥ 95 vid kodändring och vid publicering. | ✅ | ✅ |
| **V. Hittbar för sökmotorer och AI** | JSON-LD per sida, även `Person` och `ProfilePage` för DJ:arna. Sitemap och `llms.txt` genereras från CMS:et och prisreglerna vid varje bygge. Omdömen märks medvetet inte upp (R12). | ✅ | ✅ |
| **VI. Utbytbar design och språk** | Tokens oförändrat. Redaktionellt innehåll har fält per språk i CMS:et, och innehållsmodellen är kod i `cms/schemas/`. Systemtexter i `content/sv/ui.toml`. Priser aldrig i CMS:et (R14, contracts/innehallsmodell.md). | ✅ | ✅ |
| **VII. Enkelt, billigt och kodat** | Det enda undantaget från AWS är Sanity, motiverat i R18 och tillåtet i 2.0.0. GitHub Actions, som redan ingår i arbetsflödet, startar publiceringen. Gmail-API:t valdes bort för att hålla mejlen i AWS (R6). Kostnad cirka 6 kr per månad. Instagram och automatiska omdömen byggs inte (YAGNI, specen). | ✅ | ✅ |
| **Säkerhet, integritet och drift** | Inga besöksuppgifter i Sanity (FR-033). Personliga konton i Sanity. De två hemligheterna utanför AWS (GitHub-token i Sanity-webhooken med bara rätten att starta arbetsflöden, och Sanitys läs-token i en GitHub-miljö) är dokumenterade och har minsta möjliga behörighet. Nattliga säkerhetskopior, eftersom alla redigerare är administratörer (R24). | ✅ | ✅ |
| **Arbetsflöde och kvalitetsgrindar** | Kod: PR och `ci.yml` som tidigare. Innehåll: `publicera.yml` kör samma bygge, sajttester och Lighthouse innan driftsättning, och föregående version ligger kvar vid fel (R19). | ✅ | ✅ |

**Resultat**: Alla grindar är uppfyllda. Inga avvikelser kräver motivering.

## Project Structure

### Documentation (this feature)

```text
specs/001-webbplats-pris-bokning/
├── spec.md              # Revision 2 (utkast)
├── plan.md              # Den här filen
├── research.md          # Fas 0: R1–R26
├── benchmark.md         # Jämförelse med konkurrenterna och Eventzone
├── data-model.md        # Fas 1: priser, förfrågningar, DynamoDB, redaktionellt innehåll
├── quickstart.md        # Fas 1: köra och verifiera, även CMS och publicering
├── contracts/
│   ├── api.openapi.yaml       # /api/prisforslag och /api/forfragan
│   ├── prisregler.schema.json # Struktur för config/prisregler.toml (FR-011)
│   ├── innehallsmodell.md     # Dokumenttyper och valideringsregler i Sanity (revision 2)
│   ├── sajt.md                # URL:er, metadata, JSON-LD, DJ-sidor, musik, sitemap, llms.txt
│   └── mejl.md                # Innehåll i de två mejlen
├── checklists/
│   └── requirements.md
└── tasks.md             # Fas 2 (/speckit-tasks, skapas inte här)
```

### Source Code (repository root)

```text
config/
├── prisregler.toml             # Priser, tillval, moms, zoner (FR-011, aldrig i CMS:et)
├── foretag.toml                # Zappiamo AB: org.nr, moms, F-skatt, adresser, biträden (R25)
└── postnummer_tillagg.toml     # Manuella kopplingar postnummer → kommun (R8)

data/
└── postnummer.json             # Genererad från GeoNames, incheckad

content/
└── sv/
    └── ui.toml                 # Systemtexter: gränssnitt, fel, prisrader, mejl (FR-024)

cms/                            # Sanity Studio (TypeScript), driftsätts på sanity.studio
├── schemas/                    # Innehållsmodellen som kod (contracts/innehallsmodell.md)
├── sanity.config.ts
└── package.json

templates/                      # Jinja2, delas av bygget och Lambdan
├── bas.html.j2
├── sidor/                      # Start, pris, eventtyp, om oss, DJ, frågor, kontakt, integritet
├── delar/                      # Kalkylator, formulär, prisrader, prisavsnitt, mixkort, omdöme, JSON-LD
└── mejl/

design-system/                  # Kommer från claude.ai. Bygget läser härifrån
static/
├── fonts/                      # WOFF2, egen hosting (R13)
└── fonts.css

frontend/
├── src/
│   ├── kalkylator.ts
│   ├── forfragan.ts
│   └── mixspelare.ts           # Fasad: laddar tjänstens spelare vid klick (R22)
└── tsconfig.json

src/djpiggvar/
├── pricing/                    # Ren prislogik, inga beroenden (constitution II)
├── forfragan/                  # Validering, referens, spamskydd, lagring
├── mejl/                       # Rendering och SES
├── api/                        # Lambda-hanterare: API och mejl
├── innehall/                   # Revision 2: hämtning från Sanity eller ögonblicksbild
│   ├── kalla.py                # GROQ via urllib, eller filer i tests/data/innehall/
│   ├── modeller.py             # Frysta dataclasses per dokumenttyp
│   ├── kontroll.py             # Byggkontroller med svenska fältnamn (FR-029)
│   └── bilder.py               # Bildvarianter och S3-cache (R20)
├── sajt/
│   ├── bygg.py                 # dist/: sidor, sitemap, robots, llms.txt
│   ├── strukturerad_data.py
│   └── omdirigeringar.py       # Borttagna DJ-sidor → KeyValueStore (R21)
├── config/
│   └── validera.py
└── dev_server.py

infra/                          # AWS CDK (Python)
├── app.py
└── stackar/
    ├── cert_stack.py           # ACM i us-east-1
    ├── site_stack.py           # S3, CloudFront, Function, KeyValueStore, headers, bildcache
    ├── api_stack.py            # HTTP API, Lambda, DynamoDB, SES, SQS, larm
    └── drift_stack.py          # Budget, SNS, OIDC-roller, bucket för säkerhetskopior

scripts/
└── bygg_postnummer.py

tests/
├── unit/                       # pricing/, forfragan/
├── innehall/                   # Mappning och byggkontroller mot ögonblicksbilden
├── integration/                # API och mejl med moto
├── e2e/                        # Playwright, med och utan JavaScript, tredjepartsanrop
├── sajt/                       # Tester av dist/
├── infra/                      # CDK assertions
├── smoke/
└── data/
    ├── innehall/               # Ögonblicksbild av innehållet (fiktiva DJ:ar, inga riktiga personuppgifter)
    └── schemaorg-current-https.jsonld

.github/workflows/
├── ci.yml                      # Alla grindar på varje PR
├── deploy.yml                  # Kod: vid merge till main
├── publicera.yml               # Innehåll: webhook från Sanity och varje natt (R19)
└── sakerhetskopia.yml          # Export av Sanity till S3 varje natt (R24)

docs/
└── drift.md                    # Engångssteg, tokens, återställning

pyproject.toml, uv.lock, package.json, biome.json, lighthouserc.json, Makefile, CLAUDE.md
```

**Structure Decision**: Ett Python-projekt (`src/djpiggvar`) för logik, bygge och API, eftersom
mallar, systemtexter och prisregler delas mellan bygget och Lambdan. Innehållsmodellen för CMS:et
är en egen liten TypeScript-app i `cms/`, eftersom Sanity Studio kräver det. Bygget hämtar
innehållet genom ett gränssnitt (`innehall/kalla.py`) med två implementationer, Sanity och
ögonblicksbild, så att kodtesterna aldrig beror på vad redigerarna har publicerat. `pricing/`
importerar inget från de andra paketen (importregel i ruff).

## Leveransskivor

Förslag till ordning för `/speckit-tasks`. Varje skiva är ett arbetspass på 2–4 timmar och
slutar med något som fungerar och är driftsatt eller driftsättningsbart (constitution I).

| Skiva | Innehåll | Klar när |
|-------|----------|----------|
| 0. Gångbart skelett | Repo, uv, ruff, mypy, pytest, Makefile, ci.yml, CDK med Cert- och SiteStack, en startsida med tokens, CLAUDE.md. Engångssteg för DNS och certifikat | https://djpiggvar.zappiamo.se visar en startsida och CI är grön |
| 1. Prislogik | `config/prisregler.toml`, validering, `pricing/` med tabelltester, postnummerskriptet | 100 % grentäckning, alla prisexempel i specen går igenom |
| 2. Kalkylator | ApiStack med `/api/prisforslag`, sidan Pris och boka, TypeScript, svar utan JavaScript, e2e för US1. Mät kall start | Kalkylatorn fungerar i produktion med och utan JavaScript |
| 3. Förfrågan | `/api/forfragan`, DynamoDB, validering inklusive organisationsnummer, spamskydd, dubbletter, 409, tack-sida | En förfrågan sparas med TTL. US2-5, US2-7 och US2-8 (validering) går igenom |
| 4. Mejl | Streams, mejl-Lambda, SES, mallar, omförsök, larm. Engångssteg för SES | Båda mejlen kommer fram. US2-1–US2-4 och US2-6 går igenom |
| 5. CMS-grund | Sanity-projekt, `cms/` med `sida`, `eventtyp`, `fraga`, `installningar`, `innehall/` med två källor, ögonblicksbild, Studio driftsatt | Bygget hämtar sidtexter från Sanity. Kodtester körs mot ögonblicksbilden |
| 6. Publicering | `publicera.yml`, webhook, concurrency, felmejl, `sakerhetskopia.yml` | US4-1, US4-2, US4-5 och US4-8 går igenom i produktion |
| 7. Innehåll och hittbarhet | Alla fasta sidor, `foretag.toml`, sidfot, Kontakt, Integritet, Bokningsvillkor, vanliga frågor med ämnen och prisplatshållare, beskrivningar av tillval, JSON-LD, sitemap, robots, `llms.txt`, datering, sajttester, Lighthouse, typsnitt | US3-1–US3-5 och US3-7 går igenom. Lighthouse ≥ 95 |
| 7b. Lokal synlighet | Områdessidor, omdömen och frågor per område, fakta och kundlogotyper, IndexNow, Search Console, Bing Webmaster Tools, `docs/ai-fragor.md` | US3-6 och US3-8 går igenom. Första mätningen av SC-008 och SC-011 är loggad |
| 8. DJ-sidor och bilder | Dokumenttypen `dj`, bilder via Sanity till S3, `/dj/<slug>/`, Om oss, omdirigeringar | US4-3, US4-4 och US4-7 går igenom |
| 9. Musik och omdömen | Mixkort och `mixspelare.ts`, CSP, dokumenttypen `omdome`, nätverkstest för tredje part | US5-1–US5-4 och SC-010 går igenom |
| 10. Drift och lansering | Budget, larm, röktest, `docs/drift.md`, instruktion för redigerare (SC-009), manuell kontroll av strukturerad data | SC-004, SC-007 och SC-009 är verifierade. Sajten är lanserad |

US1 (P1) är användbar efter skiva 2. Skivorna 5–9 kan börja efter skiva 2 om CMS:et prioriteras
före bokningsflödet. Skiva 7 kräver då skiva 5.

## Öppna punkter att bekräfta vid granskning

1. **Alla redigerare blir administratörer i Sanity** på gratisplanen. De kan bjuda in och ta
   bort andra och radera innehåll. Nattliga säkerhetskopior begränsar skadan. Alternativet
   Growth (15 USD per plats och månad) ryms inte i budgeten (R18).
2. **Sanity-villkoren** (20 gratisplatser, lagring i EU) kommer från tredjepartskällor och
   Sanitys svarssidor. De kontrolleras innan projektet skapas.
3. **Två hemligheter utanför AWS**: en GitHub-token i Sanity-webhooken och en läs-token från
   Sanity i GitHub. Båda har minsta möjliga behörighet och förnyas årligen (R19, R24).
4. **Designsystemet** har komponenterna för revision 2 sedan 2026-12-12: `DJProfile`, `MixCard`, `Review`, `FAQ`, `Equipment`, `Facts`, `Footer` och fakturering i `BookingForm`. De finns både i `design-system/` och i källan på claude.ai.
5. **Resaraden** och **postnummer utan känd kommun**: oförändrat från revision 1
   (data-model 4, R8).
6. **Mejl**: SES rekommenderas framför Gmail-API:t (R6). SES krockar inte med Google Workspace.
7. **Företagsuppgifter** (R25): Zappiamo AB:s organisationsnummer, momsnummer, F-skatt,
   postadress, fakturaadress, telefon och e-post för fakturafrågor behövs i
   `config/foretag.toml` före skiva 7. De ligger i repot, inte i CMS:et, så att ändringar
   granskas och Lambdan inte blir beroende av CMS:et. Integritetstexten bör granskas av någon
   med kunskap om GDPR före lansering.
8. **Innan lansering beslutar ägaren**: svarstid (FR-049), bokningsvillkor (FR-048, med juridisk
   granskning), svaren i vanliga frågor (FR-047), beskrivningar av utrustningen (FR-050) och
   verkliga siffror (FR-051). Ägaren skapar också en Google-företagsprofil, som är
   viktigast för kartträffar på "DJ Linköping" (benchmark.md).
9. **Affärsbeslut utanför specen**: ljud till vigsel och mingel, karaoke och musikquiz (benchmark.md).

## Complexity Tracking

Inga avvikelser från constitution 2.0.0. Tabellen behövs inte.
