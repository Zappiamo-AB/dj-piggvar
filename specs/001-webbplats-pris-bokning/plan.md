# Implementation Plan: DJ Piggvar webbplats – pris online och bokningsförfrågan

**Branch**: `001-webbplats-pris-bokning` | **Date**: 2026-12-12 | **Spec**: [spec.md](./spec.md) (revision 2)

**Input**: Feature specification from `specs/001-webbplats-pris-bokning/spec.md`

> **Status**: Planen bygger på spec revision 2 (godkänd 2026-12-12) och är kontrollerad mot
> constitution 2.6.0 (2026-12-13).

## Summary

En statisk, snabb sajt på djpiggvar.se där besökaren får ett specificerat prisförslag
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
- **Arkitektur**: domändriven design med sju avgränsade kontexter (Prissättning som kärna,
  Förfrågningar, Utskick, Innehåll, Webbplats, Företaget, Trafikvakt), lagren `doman`, `tillampning` och
  `adaptrar` per kontext, ett aggregat (`Bokningsforfragan`) och en domänhändelse
  (`ForfraganMottagen`). Principerna från The Pragmatic Programmer styr arbetssättet, och
  skiva 0 är ett spårljus genom hela kedjan (R27, R28, `docs/doman/`).
- **Drift**: AWS i eu-north-1 med CDK i Python. Sanity på gratisplanen. Beräknad kostnad cirka
  6 kr per månad (R16).

## Technical Context

**Language/Version**: Python 3.13 (bygge, Lambda, CDK, tester). TypeScript 5 i strikt läge för
kalkylatorn, formuläret och mixspelaren, samt för innehållsmodellen i Sanity Studio.

**Primary Dependencies**: Jinja2, Pydantic v2, tzdata, boto3, aws-cdk-lib, Sanity Studio (bara i
`cms/`). Utveckling: pytest, pytest-cov, pytest-timeout, Hypothesis, moto, pytest-playwright, ruff, mypy,
typescript, Biome, Lighthouse CI, uv. Motivering per beroende i
[research R17](./research/R17-beroenden.md).

**Storage**: DynamoDB (förfrågningar, begränsning, dubbletter) med TTL och Streams. Sanity
Content Lake (redaktionellt innehåll och bilder, EU). Prisregler i TOML och postnummer i JSON,
båda i repot. S3 för sajten, bildcache och säkerhetskopior av innehållet.

**Testing**: pytest (enhet, egenskaper, integration med moto, innehållsmappning), pytest-playwright
(end-to-end med och utan JavaScript i Chromium och Firefox, mobillayouten i Chromium och WebKit
(R39), nätverkstest för tredje part), tester av den byggda sajten,
Lighthouse CI och CDK assertions. Kodtester bygger från en ögonblicksbild av innehållet, och
publiceringsflödet testar det riktiga innehållet (R15). Tester mot Sanity körs mot ett eget
testprojekt och testmiljön (R31).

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
sidor (varav två områdessidor, research R54 punkt 10) plus en per DJ, 2 API-endpoints, 2 Lambda-funktioner, 11 dokumenttyper i CMS:et och cirka
19 000 postnummer.

Inga "NEEDS CLARIFICATION" återstår. Två uppgifter om Sanity ska kontrolleras mot leverantören
innan projektet skapas: gratisplanens villkor och var datan lagras (R18). De ingår i
engångsstegen i quickstart.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Kontrollerad mot constitution **2.6.0** (2.1.0 vid planeringen, omkontrollerad 2026-12-12; 2.6.0 ändrar bara arbetsflödet).

| Princip | Hur planen uppfyller den | Före research | Efter design |
|---------|--------------------------|---------------|--------------|
| **I. Specen styr** | Spec revision 2 godkändes 2026-12-12. Arbetet är uppdelat i skivor om 2–4 timmar (*Leveransskivor*). | ✅ | ✅ |
| **II. Verifierbar logik** | Prislogiken är ren och reglerna ligger som data i repot, inte i CMS:et (FR-032). Tabelldrivna tester och 100 % grentäckning. Test per scenario-id, och acceptanstester i webbläsaren sparar en skärmbild som bevis (R30). Servern räknar om priset. US4-6 testas inte, se Complexity Tracking (R31). | ✅ | ✅ |
| **III. Hög kodhälsa** | ruff, mypy --strict, tsc --strict och Biome, även för `cms/`. CodeScene: nya filer 10,0 utan kritiska regler, ändrade ≥ 9 (constitution 2.5.0). Beroenden motiverade i R17. | ✅ | ✅ |
| **IV. Statiskt först** | Innehållet från CMS:et byggs till statisk HTML (R2, R19). JavaScript bara i kalkylatorn, formuläret och mixspelaren, och alla tre fungerar utan JavaScript. Bilder levereras från sajten (R20), musikspelare laddas efter klick (R22). Ett nätverkstest i CI kontrollerar det (R15). Lighthouse ≥ 95 vid kodändring och vid publicering. | ✅ | ✅ |
| **V. Hittbar för sökmotorer och AI** | JSON-LD per sida, även `Person` och `ProfilePage` för DJ:arna. Sitemap och `llms.txt` genereras från CMS:et och prisreglerna vid varje bygge. Omdömen märks medvetet inte upp (R12). | ✅ | ✅ |
| **VI. Utbytbar design och språk** | Tokens oförändrat. Redaktionellt innehåll har fält per språk i CMS:et, och innehållsmodellen är kod i `cms/schemas/`. Systemtexter i `content/sv/ui.toml`. Priser aldrig i CMS:et (R14, contracts/innehallsmodell.md). | ✅ | ✅ |
| **VII. Enkelt, billigt och kodat** | Alla stackar i eu-north-1. Certifikatet och budgeten i us-east-1 skapas som dokumenterade engångssteg med skript (R3, R4). Det enda undantaget från AWS är Sanity, motiverat i R18 och tillåtet i 2.0.0. GitHub Actions, som redan ingår i arbetsflödet, startar publiceringen. Gmail-API:t valdes bort för att hålla mejlen i AWS (R6). Kostnad cirka 6 kr per månad. Instagram och automatiska omdömen byggs inte (YAGNI, specen). | ✅ | ✅ |
| **Säkerhet, integritet och drift** | Inga besöksuppgifter i Sanity (FR-033). Personliga konton i Sanity. De tre hemligheterna utanför AWS (GitHub-token i Sanity-webhooken med bara rätten att starta arbetsflöden, Sanitys läs-token i en GitHub-miljö och en skriv-token som bara gäller testprojektet i Sanity, R31) är dokumenterade och har minsta möjliga behörighet. Nattliga säkerhetskopior, eftersom alla redigerare är administratörer (R24). | ✅ | ✅ |
| **VIII. Domändriven och pragmatisk design** | Kontextkarta och ordlista i `docs/doman/`. Lager per kontext, och import-linter i CI kontrollerar beroenden. Värdeobjekt och aggregatet skyddar invarianterna (data-model §5a). Externa tjänster ligger bakom portar. Skiva 0 är ett spårljus från webbläsare till Lambda och prissättning (R27, R28). | ✅ | ✅ |
| **Arbetsflöde och kvalitetsgrindar** | Kod: PR och `ci.yml`, grenskydd på `main`, visuellt granskningsunderlag på PR:er som kan ändra sajten (R30) och agentgranskning med frisk kontext på varje PR (R32). Innehåll: `publicera.yml` kör samma bygge, sajttester och Lighthouse innan driftsättning, och föregående version ligger kvar vid fel (R19). | ✅ | ✅ |

**Resultat**: Alla grindar är uppfyllda. Inga avvikelser kräver motivering.

## Project Structure

### Documentation (this feature)

```text
specs/001-webbplats-pris-bokning/
├── spec.md              # Revision 2 (utkast)
├── plan.md              # Den här filen
├── research.md          # Index över besluten (research R37 i spec 002)
├── research/            # Ett beslut per fil: R1–R29 och R31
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

content/sv/ui.toml              # Systemtexter: gränssnitt, fel, prisrader, mejl (FR-024)

docs/
├── doman/
│   ├── kontextkarta.md         # Avgränsade kontexter och relationer (constitution VIII)
│   └── ordlista.md             # Domänspråket
├── drift.md                    # Engångssteg, tokens, återställning
└── redigerare.md

cms/                            # Sanity Studio (TypeScript), innehållsmodellen som kod
templates/                      # Jinja2: sidor, delar och mejl (delas av bygget och Lambdan)
design-system/                  # Från claude.ai, synkat med källan
static/                         # Typsnitt (R13)
frontend/src/                   # kalkylator.ts, forfragan.ts, mixspelare.ts

src/djpiggvar/
├── gemensamt/                  # Delad kärna och delad teknik
│   ├── doman/                  # Belopp, Organisationsnummer
│   ├── tillampning/            # Port: Begransning, Klocka
│   └── adaptrar/               # sprak.py, mallar.py (Jinja2), loggning.py, dynamodb_begransning.py
├── prissattning/               # KÄRNA
│   ├── __init__.py             # Publicerat språk: berakna_prisforslag, Prisforslag, Prisregler
│   ├── doman/                  # modeller.py, regler.py, kommuner.py, berakna.py
│   ├── tillampning/            # tjanst.py (användningsfall), portar.py (PrisregelKalla, KommunKalla)
│   └── adaptrar/               # toml_prisregler.py, json_kommuner.py, http_indata.py (Pydantic)
├── forfragningar/
│   ├── __init__.py             # Publicerat språk: ta_emot_forfragan, ForfraganMottagen
│   ├── doman/                  # bokningsforfragan.py (aggregat), varden.py, referens.py, handelser.py, dubblett.py
│   ├── tillampning/            # ta_emot.py (användningsfall), spamskydd.py, portar.py (ForfraganRepository)
│   └── adaptrar/               # dynamodb_forfragningar.py, http_indata.py (Pydantic)
├── utskick/
│   ├── __init__.py
│   ├── doman/                  # mejlutskick.py (status och övergångar)
│   ├── tillampning/            # skicka_bekraftelser.py, portar.py (MejlSandare)
│   └── adaptrar/               # ses.py, jinja_mejl.py, dynamodb_strom.py
├── innehall/
│   ├── __init__.py
│   ├── doman/                  # modeller.py (Sida, Eventtyp, Fraga, Omrade, DjProfil, Mix, Omdome …)
│   ├── tillampning/            # portar.py (InnehallsKalla), kontroll.py
│   └── adaptrar/               # sanity.py (skyddslager), ogonblicksbild.py, bilder.py
├── webbplats/
│   ├── __init__.py
│   └── tillampning/            # bygg.py, sidor.py, strukturerad_data.py, platshallare.py,
│                               # llms.py, omdirigeringar.py, inbaddning.py
├── foretaget/
│   ├── __init__.py             # Publicerat språk: Foretagsuppgifter, las_foretagsuppgifter
│   ├── doman/                  # foretagsuppgifter.py
│   └── adaptrar/               # toml_foretag.py
├── trafikvakt/                 # Larm och nödstopp vid en attack (US7, research R63)
│   ├── __init__.py
│   ├── doman/                  # gränserna och bedömningen av trafiken
│   ├── tillampning/            # kontrollen (användningsfall) och portar
│   └── adaptrar/               # CloudFront, CloudWatch, SNS och config/trafikvakt.toml
└── ingangar/                   # Kompositionsrot, ingen affärslogik
    ├── lambda_api.py           # /api/prisforslag och /api/forfragan
    ├── lambda_utskick.py       # DynamoDB Streams → skicka_bekraftelser
    ├── lambda_trafikvakt.py    # EventBridge var femte minut → trafikvakten
    ├── bygg.py                 # python -m djpiggvar.ingangar.bygg
    ├── validera.py             # python -m djpiggvar.ingangar.validera
    └── dev_server.py

infra/                          # AWS CDK (Python): site, api, drift, alla i eu-north-1
scripts/                        # bygg_postnummer.py, paketera_lambda.sh, indexnow.py, publiceringsfel.py

tests/
├── arkitektur/                 # import-linter-kontrakten körs här och i CI
├── unit/<kontext>/             # Domän och användningsfall, utan I/O
├── innehall/                   # Skyddslagret och byggkontroller
├── integration/                # Adaptrar och Lambda-hanterare med moto
├── e2e/                        # Playwright, med och utan JavaScript, tredjepartsanrop
├── sanity/                     # Mot testprojektet i Sanity och testmiljön (R31)
├── sajt/                       # Tester av dist/
├── infra/, smoke/, data/

.github/workflows/              # ci.yml, deploy.yml, publicera.yml, sakerhetskopia.yml, sanity.yml
pyproject.toml (med import-linter-kontrakt), uv.lock, package.json, biome.json, lighthouserc.json, Makefile, CLAUDE.md
```

**Structure Decision**: Ett Python-projekt (`src/djpiggvar`) delat i avgränsade kontexter
enligt `docs/doman/kontextkarta.md`, var och en med lagren `doman`, `tillampning` och
`adaptrar` (constitution VIII, research R27). `ingangar/` är kompositionsroten. Mallar,
systemtexter och prisregler delas mellan bygget och Lambdan (DRY, R28). Innehållsmodellen för
CMS:et är en egen TypeScript-app i `cms/`, och infrastrukturen en egen CDK-app i `infra/`.
import-linter kontrollerar lager och kontextgränser i CI.

## Leveransskivor

Förslag till ordning för `/speckit-tasks`. Varje skiva är ett arbetspass på 2–4 timmar och
slutar med något som fungerar och är driftsatt eller driftsättningsbart (constitution I).

| Skiva | Innehåll | Klar när |
|-------|----------|----------|
| 0. Spårljus | Repo, uv, ruff, mypy, import-linter, pytest, Makefile, ci.yml, CLAUDE.md. Hela kedjan tunt: startsida → CloudFront → HTTP API → Lambda → Prissättning (bara grundpaketet) → svaret visas på sidan. Engångssteg för DNS och certifikat | https://djpiggvar.se visar startsidan, en knapp hämtar "5 000 kr" från API:t i produktion, och CI är grön |
| 1. Prislogik | `config/prisregler.toml`, validering, `prissattning/` med tabelltester, postnummerskriptet | 100 % grentäckning, alla prisexempel i specen går igenom |
| 2. Kalkylator | ApiStack med `/api/prisforslag`, sidan Pris och boka, TypeScript, svar utan JavaScript, e2e för US1. Mät kall start | Kalkylatorn fungerar i produktion med och utan JavaScript |
| 3. Förfrågan | `/api/forfragan`, DynamoDB, validering inklusive organisationsnummer, spamskydd, dubbletter, 409, tack-sida | En förfrågan sparas med TTL. US2-5, US2-7 och US2-8 (validering) går igenom |
| 4. Mejl | Streams, mejl-Lambda, SES, mallar, omförsök, larm. Engångssteg för SES | Båda mejlen kommer fram. US2-1–US2-4 och US2-6 går igenom |
| 5. CMS-grund | Sanity-projekt, `cms/` med `sida`, `eventtyp`, `fraga`, `installningar`, `innehall/` med två källor, ögonblicksbild, Studio driftsatt | Bygget hämtar sidtexter från Sanity. Kodtester körs mot ögonblicksbilden |
| 6. Publicering | `publicera.yml`, webhook, concurrency, felmejl, `sakerhetskopia.yml`, testprojektet i Sanity och `sanity.yml` (R31) | US4-1, US4-2, US4-5 och US4-8 går igenom automatiskt |
| 7. Innehåll och hittbarhet | Alla fasta sidor, `foretag.toml`, sidfot, Kontakt, Integritet, Bokningsvillkor, vanliga frågor med ämnen och prisplatshållare, beskrivningar av tillval, JSON-LD, sitemap, robots, `llms.txt`, datering, sajttester, Lighthouse, typsnitt | US3-1–US3-5 och US3-7 går igenom. Lighthouse ≥ 95 |
| 7b. Lokal synlighet | Områdessidor, omdömen och frågor per område, fakta och kundlogotyper, IndexNow, Search Console, Bing Webmaster Tools, `docs/ai-fragor.md` | US3-6 och US3-8 går igenom. Första mätningen av SC-008 och SC-011 är loggad |
| 8. DJ-sidor och bilder | Dokumenttypen `dj`, bilder via Sanity till S3, `/dj/<slug>/`, Om oss, omdirigeringar | US4-3, US4-4 och US4-7 går igenom |
| 9. Musik och omdömen | Mixkort och `mixspelare.ts`, CSP, dokumenttypen `omdome`, nätverkstest för tredje part | US5-1–US5-4 och SC-010 går igenom |
| 10. Drift och lansering | Budget, larm, röktest, `docs/drift.md`, instruktion för redigerare (SC-009), manuell kontroll av strukturerad data | SC-004, SC-007 och SC-009 är verifierade. Sajten är lanserad |
| 11. Domänen djpiggvar.se | Zonen i Route 53, mejlmottagning, certifikat, 301, ny avsändare, i fem PR:er (R62) | US6-1–US6-6 går igenom |

US1 (P1) är användbar efter skiva 2. Skivorna 5–9 kan börja efter skiva 2 om CMS:et prioriteras
före bokningsflödet. Skiva 7 kräver då skiva 5.

## Öppna punkter att bekräfta vid granskning

1. **Alla redigerare blir administratörer i Sanity** på gratisplanen. De kan bjuda in och ta
   bort andra och radera innehåll. Nattliga säkerhetskopior begränsar skadan. Alternativet
   Growth (15 USD per plats och månad) ryms inte i budgeten (R18).
2. **Sanity-villkoren** (20 gratisplatser, lagring i EU) kommer från tredjepartskällor och
   Sanitys svarssidor. De kontrolleras innan projektet skapas.
3. **Tre hemligheter utanför AWS**: en GitHub-token i Sanity-webhooken, en läs-token från
   Sanity i GitHub och en skriv-token för testprojektet i Sanity (R31). Alla har minsta
   möjliga behörighet och förnyas årligen (R19, R24).
4. **Designsystemet** har komponenterna för revision 2 sedan 2026-12-12: `DJProfile`, `MixCard`, `Review`, `FAQ`, `Equipment`, `Facts`, `Footer` och fakturering i `BookingForm`. De finns både i `design-system/` och i källan på claude.ai.
5. **Resaraden** och **postnummer utan känd kommun**: oförändrat från revision 1
   (data-model 4, R8).
6. **Mejl**: SES rekommenderas framför Gmail-API:t (R6). SES krockar inte med Google Workspace.
7. **Företagsuppgifter** (R25): Zappiamo AB:s organisationsnummer, momsnummer, F-skatt,
   postadress, fakturaadress och e-post för fakturafrågor behövs i
   `config/foretag.toml` före skiva 7. De ligger i repot, inte i CMS:et, så att ändringar
   granskas och Lambdan inte blir beroende av CMS:et. Integritetstexten bör granskas av någon
   med kunskap om GDPR före lansering.
8. **Innan lansering beslutar ägaren**: bokningsvillkor (FR-048, med juridisk
   granskning), svaren i vanliga frågor (FR-047), beskrivningar av utrustningen (FR-050) och
   verkliga siffror (FR-051). Svarstiden är beslutad: oftast inom 1–3 dagar (FR-049, 2026-12-18, ersätter 48 timmar). Ägaren skapar också en Google-företagsprofil, som är
   viktigast för kartträffar på "DJ Linköping" (benchmark.md).
9. **Affärsbeslut utanför specen**: ljud till vigsel och mingel, karaoke och musikquiz (benchmark.md).

## Complexity Tracking

| Avvikelse | Varför den behövs | Enklare alternativ som valdes bort |
|-----------|-------------------|-------------------------------------|
| US4-6 (en borttagen redigerare kan inte logga in) har inget automatiserat test, trots constitution II | Scenariot prövar Sanitys inloggning och medlemshantering, inte projektets kod. API:t för medlemmar kräver en personlig inloggning och kan inte nås med en robot-token (R31) | Ett automatiskt test med en personlig token i CI: en hemlighet med full åtkomst till ägarens Sanity-konto. Scenariot skulle ha kontrollerats manuellt vid lansering (T120), men ägaren beslutade 2027-01-01 att lita på Sanitys egna tester av inloggningen |
