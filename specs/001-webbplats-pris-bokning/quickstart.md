# Quickstart: validera DJ Piggvar-sajten

**Fas**: 1 (Design) | **Datum**: 2026-12-12 | **Plan**: [plan.md](./plan.md)

Den här guiden visar hur du kör och verifierar funktionen lokalt och i produktion. Den beskriver
*vad* som ska fungera och *hur du ser det*. Koden skrivs i implementationsfasen.

## Förutsättningar

| Verktyg | Version | Kontroll |
|---------|---------|----------|
| Python | 3.13 | `python3 --version` |
| uv | senaste | `uv --version` |
| Node.js | 22 LTS | `node --version` (bara för TypeScript, Biome och Lighthouse) |
| AWS CLI och CDK | v2 | `aws --version`, `npx --no-install cdk --version` efter `npm ci` (bara för driftsättning) |
| Sanity-konto | – | Medlem i projektet som administratör (revision 2) |

## 1. Installera och kör alla kontroller lokalt

```bash
uv sync                       # Python-miljö från uv.lock
npm ci                        # TypeScript och Biome
uv run playwright install chromium
make check                    # lint, typkontroll, enhetstester, sajttester
```

**Förväntat**: allt grönt. Täckningsrapporten visar 100 % grentäckning för `src/djpiggvar/prissattning/doman/`.

## 2. Prislogiken mot specen (US1, SC-002)

```bash
uv run pytest tests/unit/prissattning -v
```

**Förväntat**: ett test per acceptansscenario, namngivet efter id (till exempel
`test_us1_s2_fem_timmar_toppar_baslada`), plus den fullständiga tabellen över regelkombinationer
i `tests/unit/prissattning/test_pristabell.py`. Förväntade belopp finns i
[data-model.md](./data-model.md#4-prisförslag-utdata-från-beräkningen).

Ta bort `organisationsnummer` ur `config/foretag.toml` och kör `make build`. **Förväntat**:
bygget stoppas med ett tydligt fel (FR-044). Återställ filen.

Prova att ändra konfigurationen (FR-011): sätt grundpriset till 4 004 kr i `config/prisregler.toml`
och kör `uv run python -m djpiggvar.ingangar.validera`. **Förväntat**: valideringen underkänner
filen eftersom 4 004 × 1,25 inte är ett helt kronbelopp (research R9). Återställ filen.

## 3. Bygg och kör sajten lokalt

```bash
make build                    # → dist/ från innehållet i tests/data/innehall/ (ögonblicksbild)
make build INNEHALL=sanity    # → dist/ från det publicerade innehållet i Sanity
make dev                      # http://localhost:8000, API i samma process, mejl till dist-dev/utkorg/
```

`INNEHALL=sanity` efter `make` gäller bara det kommandot. Med `export` gäller valet för både
`make dev` och `make build` i hela terminalen, tills den stängs eller `unset INNEHALL` körs:

```bash
export INNEHALL=sanity SANITY_PROJEKT_ID=7r3tatui   # testprojektet
make dev
```

Bygget säger vilken källa det använde, i raden `Byggde … sidor`, och den lokala servern skriver ut
källan när den startar (T380). För Sanity står också projekt-id:t. **Förväntat**: utan `export`
står ögonblicksbilden, med `export` står Sanity och `7r3tatui`.

Den lokala servern serverar `dist/` och skickar `/api/*` till samma hanterare som Lambdan.
DynamoDB och SES ersätts av versioner i minnet. Direkt efter att en förfrågan har sparats skickas
bekräftelserna (`skicka_bekraftelser`, som mejl-Lambdan gör via DynamoDB Streams i drift), och
mejlen sparas som `.eml`-filer i `dist-dev/utkorg/` (annan katalog med `--utkorg`). Datumet
bokningsvillkoren gäller från läses ur `dist/bokningsvillkor.json`, så servern behöver inget
nätverk. Saknas filen får besökaren ändå sitt kvitto, men inga mejl skickas. Förfrågningarna
försvinner när servern stoppas.

**Manuell kontroll** på http://localhost:8000/pris-och-boka/:

| Steg | Förväntat |
|------|-----------|
| 3 timmar, inga tillval, postnummer `582 22` | Totalsumma 4 000 kr, varav moms 800 kr (US1-1) |
| Ändra till 5 timmar, välj toppar och baslåda | Uppdateras inom 1 s utan omladdning: 7 875 kr (US1-2, SC-001) |
| Avmarkera toppar | Baslådan avmarkeras och blir otillgänglig med texten "Kräver toppar" (US1-8) |
| Postnummer `111 20` | Raden "Resekostnad lämnas i vårt svar", totalen märkt "exklusive resa" (US1-6) |
| Postnummer `99999` | Felmeddelande vid fältet, inget pris (US1-9) |
| Fyll i kontaktuppgifter, godkänn och skicka | Bekräftelse med referensnummer `DP-XXXXXX`. Två `.eml`-filer i utkorgen (US2-1) |
| Dubbelklicka på Skicka | Fortfarande bara en förfrågan och två mejl (kantfall) |
| Välj företag och ange organisationsnummer `556677-8890` | Fel vid fältet: ogiltig kontrollsiffra (US2-8) |
| Ange ett giltigt organisationsnummer och en fakturaadress | Mejlet till DJ Piggvar har ett avsnitt om fakturering (US2-8) |
| Öppna `/dj-linkoping-och-ostergotland/` | Resan ingår i Linköping, resekostnaden till övriga Östergötland är 1 250 kr, och prisexemplet stämmer med kalkylatorn för 602 22 (US3-6) |
| Öppna Vanliga frågor | Alla ämnen i FR-047 är besvarade, och priserna stämmer med prisreglerna (US3-7) |
| Läs sidfoten och Kontakt | Zappiamo AB med organisationsnummer, momsnummer, F-skatt och adresser (US3-5, FR-042) |

Stäng av JavaScript i webbläsaren och gör om flödet. **Förväntat**: "Räkna ut pris" ger en sida
med prisförslaget, och förfrågan kan skickas (constitution IV).

## 4. End-to-end och spårbarhet

```bash
uv run pytest tests/e2e -v                     # Playwright mot make dev, med och utan JavaScript
uv run pytest --collect-only -q | grep -E "us[123]_s[0-9]+"   # ett test per scenario
```

**Förväntat**: alla scenarier i specen (US1-1 till US1-10, US2-1 till US2-7, US3-1 till US3-4)
finns som test och går igenom. US2-6 (mejlfel) och US2-7 (spam) körs som integrationstester med
moto, där SES-fel simuleras.

## 5. Sajtens kvalitet (US3, SC-005, SC-006)

```bash
uv run pytest tests/sajt -v                    # sitemap, llms.txt, titlar, JSON-LD, inga hårdkodade stilar
npx @lhci/cli autorun                          # Lighthouse på alla sidor i dist/, mobilprofil
```

**Förväntat**: ≥ 95 i Performance, Accessibility, Best Practices och SEO på varje sida, och 0 fel
i den strukturerade datan. Kontraktet finns i [contracts/sajt.md](./contracts/sajt.md).

Byt tema som test av FR-023: ersätt `design-system/tokens.css` med en kopia där `--green` har ett
annat värde och kör `make build`. **Förväntat**: färgen ändras på alla sidor utan att någon mall
eller komponent ändras. Återställ filen.

## 6. Redigering och publicering (US4, US5)

Lokalt Studio och kontroll av innehållsmodellen:

```bash
cd cms && npm ci && npx sanity dev     # Studio på http://localhost:3333
uv run pytest tests/innehall -v        # Hämtning, mappning och byggfel med svenska fältnamn
```

**Kontroll i Studio** (mot testprojektet `djpiggvar-test`, inte produktionen). Reglerna testas också
automatiskt med `uv run pytest tests/innehall/test_studioregler.py` (research R31):

| Steg | Förväntat |
|------|-----------|
| Ladda upp ett foto på en DJ utan alternativtext och försök publicera | Går inte. Fältet markeras (US4-3) |
| Lägg in en mix med en länk till youtube.com | Går inte att publicera (FR-037) |
| Skapa ett omdöme utan källa | Går inte att publicera (US5-4) |
| Skriv "5 000 kr" i en sidtext | Varning om att priser inte skrivs i fri text (FR-032) |
| Ändra samma DJ i två webbläsare samtidigt | Båda ser varandras ändringar, inget försvinner |

**Tester mot Sanity** (research R31). Kräver en token till testprojektet och dess projekt-id (`SANITY_PROJEKT_ID`, i CI från GitHub-miljön `sanity-test`):

```bash
SANITY_PROJEKT_ID=7r3tatui SANITY_TEST_TOKEN=... make test-sanity  # US4-2 och US4-4 mot testprojektet
gh workflow run sanity.yml                   # Även US4-1, US4-5 och US4-7 mot testmiljön
```

**Publiceringsflödet i produktion** (research R19). Scenarierna testas automatiskt mot testmiljön.
Tabellen visar vad som kan kontrolleras för hand i produktion:

| Steg | Förväntat |
|------|-----------|
| Ändra en DJ-presentation och publicera | `publicera.yml` startar inom en minut. Ändringen syns på `/dj/<slug>/` inom 10 minuter (US4-1, FR-028) |
| Spara en ändring utan att publicera | Ingen körning startar och sajten är oförändrad (US4-2) |
| Publicera tre ändringar inom en minut | Högst två körningar, och sajten visar alla tre ändringarna |
| Lägg till en ny DJ | Ny sida, med i Om oss, `sitemap.xml` och `llms.txt` (US4-4) |
| Avpublicera DJ:n | `/dj/<slug>/` ger 301 till `/om-oss/` efter nästa bygge (US4-7) |
| Gör ett innehållsfel som Studio inte stoppar (via API i testprojektet) | Ingen driftsättning. Ett mejl till `PUBLICERING_MOTTAGARE` med sida och fält (US4-5) |
| Ta bort en redigerare i Sanitys medlemslista | Personen kan inte logga in i Studio (US4-6, bara manuellt) |

**Sökmotorer (FR-053, US3-8):** efter en publicering visar loggen i `publicera.yml` att IndexNow
svarade 200 eller 202 för de ändrade adresserna. Search Console och Bing Webmaster Tools visar
sitemapen utan fel.

**AI-synlighet (SC-011):** ställ frågorna i `docs/ai-fragor.md` till de fyra assistenterna och
logga resultatet i `docs/ai-matning.md`. Det görs varje månad efter lansering.

**Tredjepartsanrop (FR-040, SC-010):**

```bash
uv run pytest tests/e2e/test_tredje_part.py -v
```

**Förväntat**: inga anrop till andra värdar på någon sida förrän besökaren har klickat. Efter
ett klick på Spela anropas bara den valda musiktjänsten (US5-2, US5-3).

**Sajten utan CMS** (US4-8, automatiskt i `tests/e2e/test_us4_s8_utan_cms.py`): blockera `*.sanity.io` lokalt och kör `make dev`. **Förväntat**: den
senast byggda sajten, kalkylatorn och förfrågan fungerar. `make build INNEHALL=sanity` fallerar
med ett tydligt fel, och inget driftsätts.

## 7. Infrastruktur

```bash
make synth                    # cdk synth för alla tre stackar
uv run pytest tests/infra -v  # CDK assertions: TTL, Streams-filter, IAM, larm, budget
```

## 8. Första driftsättningen (engångssteg, constitution VII)

Stegen görs en gång och dokumenteras i `docs/drift.md` när de är gjorda.

1. Bootstrap CDK i eu-north-1. GitHub OIDC-rollen skapas av DriftStack.
2. Skapa certifikatet i us-east-1 med `scripts/skapa_certifikat.sh` och budgeten med
   `scripts/skapa_budget.sh` (projektets regler nekar CloudFormation i us-east-1). Lägg in ACM:s
   CNAME för validering hos GoDaddy för namn under zappiamo.se, och i `infra/cdk.json`
   (`certifikatvalidering`) för namn under djpiggvar.se. Vänta tills certifikatet är utfärdat och
   skriv in dess ARN i `infra/cdk.json`.
3. Driftsätt `SiteStack`, `ApiStack` och `DriftStack`. SES-identiteten `zappiamo.se`, för den
   gamla avsändaren, skapas av `DriftStack` (T188, research R4 och R62). Lägg in hos GoDaddy:
   - CNAME `djpiggvar` → CloudFront-domänen.
   - Tre DKIM-CNAME från SES-identiteten i `DriftStack` för `zappiamo.se`.
   - MX och SPF (TXT) för `bounce.zappiamo.se` enligt SES.
   Zonen för djpiggvar.se och SES-identiteten som mejlen skickas via skapas av `DomanStack`
   (research R62). Stegen hos Loopia, i Google Workspace och hos GoDaddy står i `docs/drift.md`
   §11.
4. Kontrollera att zappiamo.se har en DMARC-post. Lägg inte till en ny utan att fråga ägaren av
   domänens mejl.
5. Be AWS lyfta SES ur sandlådan (Support → SES production access). Tills dess går mejl bara till
   verifierade adresser.
6. Bekräfta prenumerationen på SNS-larmet och budgetlarmet i mejlen som kommer.
7. Sanity (revision 2): skapa projektet `djpiggvar` med datasetet `production` på gratisplanen och
   kontrollera var datan lagras och att personuppgiftsbiträdesavtalet gäller (research R18).
   Skapa testprojektet `djpiggvar-test` och lägg dess skriv-token i GitHub-miljön `sanity-test`
   (research R31).
   Driftsätt Studio med `npx sanity deploy`. Bjud in redigerarna.
8. Skapa en finkornig GitHub-token (bara det här repot, `Actions: write`, ett års giltighet) och
   lägg in den i Sanity-webhooken mot `publicera.yml` (research R19). Lägg in en påminnelse om
   att förnya den.
9. Skapa en läs-token i Sanity för säkerhetskopian och lägg den som hemlighet i GitHub-miljön
   `sakerhetskopia` (research R24). Stegen står i `docs/drift.md` §10, *Säkerhetskopian*. Sätt
   GitHub-variabeln `PUBLICERING_MOTTAGARE`.

## 9. Röktest i produktion

Körs för hand efter en driftsättning som rör sajtens adress eller CloudFront:

```bash
uv run pytest tests/smoke --base-url https://djpiggvar.se
```

Efter varje merge körs röktesterna först mot testmiljön (research R29, T150), med
`--testmiljo`, som också kontrollerar `X-Robots-Tag: noindex` och `robots.txt`. Produktionen
driftsätts bara om de går igenom.

**Förväntat**: alla sidor svarar 200 över HTTPS, `/llms.txt` och `/sitemap.xml` finns, och
`POST /api/prisforslag` för US1-1 ger 4 000 kr. `www.djpiggvar.se` och `djpiggvar.zappiamo.se`
leder med 301 till samma sida på `https://djpiggvar.se`, men svarar på `/api/prisforslag` (US6-2,
US6-3). Testet skickar ingen förfrågan.

Ett fullständigt test av förfrågan i produktion görs manuellt vid lansering: skicka en förfrågan
med egen e-postadress och kontrollera att båda mejlen kommer fram inom 5 minuter (SC-004), att
svar på mejlet till DJ Piggvar går till avsändaren, och att posten har `radera_efter` satt.

## 10. Larm och felhantering

Simulera ett mejlfel genom att tillfälligt ta bort SES-rättigheten från mejl-Lambdan i en
testmiljö, eller kör integrationstestet `test_us2_s6_mejlfel_larmar`. **Förväntat**: förfrågan
finns sparad med status `misslyckat` efter sista försöket, posten ligger i kön för misslyckade,
och larmet går till ägarens e-post.

Återställ innehåll från en säkerhetskopia till testprojektet enligt `docs/drift.md`.
**Förväntat**: alla dokument och bilder finns kvar, och ett bygge mot testprojektet går igenom.
