# Kontrakt: den publika sajten

Det här är sajtens gränssnitt mot besökare, sökmotorer och AI-assistenter (US3, FR-020–FR-025).
Testerna i `tests/sajt/` kontrollerar varje punkt mot den byggda katalogen `dist/`.

## URL:er (FR-020)

| Sida | URL | JSON-LD (utöver `EntertainmentBusiness` och `BreadcrumbList`, se research R12) |
|------|-----|------|
| Start | `/` | `WebSite` (ingen `BreadcrumbList`) |
| Pris och boka | `/pris-och-boka/` | `Service` med `offers` |
| Bröllop | `/brollop/` | `Service` |
| Företagsfest | `/foretagsfest/` | `Service` |
| Födelsedag | `/fodelsedag/` | `Service` |
| Student | `/studentfest/` | `Service` |
| Klubb | `/klubb/` | `Service` |
| Privatfest | `/privatfest/` | `Service` |
| Linköping och Östergötland (research R54 punkt 10) | `/dj-linkoping-och-ostergotland/` | `Service` med `areaServed` och `offers` |
| Göteborgsregionen | `/dj-goteborg/` | `Service` med `areaServed` och `offers` |
| Utrustning (revision 16) | `/utrustning/` | `Service` med `offers` |
| Bokningsvillkor (revision 2) | `/bokningsvillkor/` | – |
| Om oss och våra DJ:ar | `/om-oss/` | `AboutPage` med en lista av `Person` |
| En sida per DJ (revision 2) | `/dj/<slug>/` | `ProfilePage` med `Person` (research R12) |
| Vanliga frågor | `/vanliga-fragor/` | `FAQPage` |
| Kontakt | `/kontakt/` | `ContactPage` |
| Integritet | `/integritet/` | – |
| Tack (efter förfrågan utan JavaScript) | renderas av API:t | – (`noindex`) |
| Fråga om möjlig dubblett (utan JavaScript, revision 4) | renderas av API:t | – (`noindex`) |

Bygget skriver också filen `/bokningsvillkor.json` med `{"galler_fran": "ÅÅÅÅ-MM-DD"}` från
CMS-dokumentet `bokningsvillkor`. Mejl-Lambdan läser den från webbplatsen när den skickar
bekräftelsen, så att datumet i mejlet följer CMS:et utan ny driftsättning (FR-048, ägarens
beslut 2026-12-15).

- Alla URL:er slutar med `/`. CloudFront skriver om dem till `index.html`.
- `https://djpiggvar.se` är sajtens enda adress (FR-025). HTTP leder till HTTPS med 301.
- `www.djpiggvar.se` och `djpiggvar.zappiamo.se` leder med 301 till samma sökväg och frågesträng
  på `https://djpiggvar.se`, utom `/api/*`, `/css/`, `/js/`, `/fonts/` och `/bilder/`, som svarar
  på alla tre namnen (US6-2, US6-3, FR-061, research R62). En ny katalog med filer som sidorna
  hämtar läggs till i undantaget i `infra/stackar/site_stack.py`. Omdirigeringen får sparas i en timme. En DJ-sida som har försvunnit leds från ett
  gammalt namn först till sajtens adress och sedan till `/om-oss/`.
- Okänd URL ger en egen 404-sida med länkar till Start och Pris och boka.
- En DJ-sida som har avpublicerats eller tagits bort leder med 301 till `/om-oss/` (US4-7,
  research R21).
- Ett framtida engelskt språk får prefixet `/en/` och egna sluggar.

## Varje sida (FR-021, constitution IV och V)

- `<html lang="sv">`, `data-theme` från designsystemet, en `<h1>`.
- Unik `<title>` (högst 60 tecken) och `<meta name="description">` (högst 155 tecken).
- `<link rel="canonical">` med absolut URL.
- Open Graph: `og:title`, `og:description`, `og:url`, `og:image` (logotyp tills foton finns).
- Minst ett `<script type="application/ld+json">`-block som klarar valideringen i research R12.
- Allt innehåll, även priser, serviceområde och tjänster, finns som text i HTML:en. Sidan går
  att läsa och navigera med JavaScript avstängt (US3-1).
- Stilar bara från `tokens.css`, `bundle.css` och `fonts.css`. Mallarna innehåller inga
  färgvärden, typsnitt eller pixelavstånd (FR-023). Ett test söker efter `#hex`, `rgb(` och
  `px` i mallar och egna stilar.
- Inga anrop till andra värdar innan besökaren har klickat på något (FR-040, SC-010). Bilder
  från CMS:et levereras från sajten (research R20).
- Sidfoten har texten "DJ Piggvar drivs av Zappiamo AB" med organisationsnummer (FR-041),
  länkar till Integritet och Kontakt, Zappiamos logotyp med "En del av Zappiamo" och en
  källhänvisning till GeoNames (licensen CC BY 4.0).

## Pris och boka (`/pris-och-boka/`)

- Ett enda `<form method="post">` med kalkylatorns fält. När förfrågan finns (US2) är
  kalkylatorn steg 1 i förfrågans formulär (research R38): formuläret postar till
  `/api/forfragan` med knappen "Skicka bokningsförfrågan" (FR-055). Utan JavaScript visas alla
  steg på en sida, och knappen "Räkna ut pris" med `formaction="/api/prisforslag"` ger sidan med
  prisförslaget och kontaktfälten, med det besökaren har fyllt i kvar. Med JavaScript visas
  stegen ett i taget och ingen knapp "Räkna ut pris".
- Validering (research R38 punkt 5): mallen skriver ut serverns regler som HTML-attribut och
  feltexterna vid fälten, och formuläret har `novalidate`. Med JavaScript valideras ett fält när
  besökaren lämnar det och vid Fortsätt. Utan JavaScript validerar bara servern. Serverns fel
  visas vid fältet, och med JavaScript går formuläret till steget med det första felet.
- Med JavaScript: prisförslaget uppdateras efter varje ändring utan att sidan laddas om
  (FR-010). Sammanfattningen har `aria-live="polite"`.
- Frågesträngen `?eventtyp=<id>` förväljer eventtypen när JavaScript är på (US3-4). Utan
  JavaScript väljer besökaren den själv.
- Länken i bekräftelsemejlet (`contracts/mejl.md` §2 punkt 4, FR-057, US2-11) fyller i
  eventets uppgifter med samma frågesträng: `eventtyp`, `datum`, `starttid`, `timmar`,
  `postnummer` och `tillval` (upprepad en gång per tillval). Ett värde som inte är giltigt
  ignoreras, och de andra fylls i. Förvalet kontrollerar bara formatet: ett postnummer med
  fem siffror som inte finns fylls i, och servern visar felet vid fältet som när besökaren
  skriver fel själv (ägarens beslut i #119). Länken innehåller ingen referens och ingen
  nyckel, så den kan inte ändra en befintlig förfrågan, bara fylla i en ny. Inga personuppgifter. Utan JavaScript ignoreras
  frågesträngen, som `eventtyp` ovan. Länken är absolut och byggs från `bas_url`
  (`src/djpiggvar/ingangar/sokvagar.py`), som canonical. `bas_url` är i dag en konstant och
  densamma i alla miljöer, så en bekräftelse från testmiljön länkar också till produktionen.
  Testmiljöns mejl går bara till SES-simulatorn, eftersom `test_tillatna_mottagare` i `infra/cdk.json` är tom (T189, T268), så det skadar inget. Skickar besökaren en ny förfrågan via länken
  inom 10 minuter med samma e-post får hen frågan om möjlig dubblett (FR-056), eftersom
  länken fyller i just de fält som frågan jämför.
- Baslådan är `disabled` med texten "Kräver toppar" tills toppar är valt, och avmarkeras när
  toppar avmarkeras (US1-8). Servern underkänner också kombinationen.
- Under kalkylatorn står att längre event än 12 timmar kan beskrivas i fritextfältet.
- Prismodellen och serviceområdet beskrivs i klartext på sidan (FR-022). Tillvalen listas inte
  där, eftersom kalkylatorn visar dem med pris.
- Möjlig dubblett (revision 4, FR-056, US2-9): med JavaScript visas frågan i en dialog
  (`<dialog>` med `aria-labelledby` och fokus på första knappen) ovanpå formuläret, som behåller
  det besökaren har fyllt i. "Ja, skicka den här också" skickar igen med `skicka_igen`. "Nej,
  behåll den första" stänger dialogen och visar att den första förfrågan, med referensnumret,
  gäller. Utan JavaScript svarar API:t med en egen sida med samma fråga och samma två val, och
  med beskedet att den första förfrågan gäller om besökaren inte svarar ja. Dialogens och sidans
  texter finns i `content/sv/ui.toml`.
- Taket för bekräftelser (revision 11, FR-059, US2-15): när förfrågan är sparad över taket
  visar kvittot, med och utan JavaScript, referensnumret och texten "Förfrågan är skickad,
  men vi kan inte skicka någon bekräftelse via mejl just nu. Spara referensnumret. DJ Piggvar
  svarar som vanligt." i stället för att en bekräftelse kommer via mejl. Texten finns i
  `content/sv/ui.toml`.

## Områdessidor (FR-046, research R26)

Rubrikerna är "DJ i Linköping och Östergötland" och "DJ i Göteborg". Sidan har egen text från CMS:et, ett genererat avsnitt
med resekostnaden och ett prisexempel inklusive moms, omdömen från området, frågor kopplade
till området och en länk till kalkylatorn. Startsidan och sidfoten länkar till båda (FR-046).

## Datering (FR-052)

Varje sida visar "Senast uppdaterad <datum>" nära sidfoten. Datumet finns också i JSON-LD
(`dateModified`) och i `sitemap.xml` (`<lastmod>`).

## Pris och boka: svarstid och villkor (FR-049, FR-048)

Vid formuläret står svarstiden, oftast inom 1–3 dagar (ägarens beslut 2026-12-18, ersätter 48 timmar), och en länk
till Bokningsvillkor. Texten ligger i `content/sv/ui.toml`.

## Kontakt och Integritet (FR-042, FR-043)

- **Kontakt** har ett avsnitt "Företagsuppgifter" som genereras från `config/foretag.toml`:
  bolagsnamn, varumärke, organisationsnummer, momsregistreringsnummer, F-skatt, postadress,
  fakturaadress, e-post, telefon (om det finns) och e-post för fakturafrågor. Texten runt omkring kommer från CMS:et.
- **Integritet** har en redaktionell text från CMS:et. Mallen lägger in uppgifterna om den
  personuppgiftsansvarige, listan över personuppgiftsbiträden från `foretag.toml` och lagringstiderna
  (förfrågningar 12 månader efter eventet, IP-hashar raderas automatiskt inom några dagar: räknarens
  fönster är högst ett dygn och DynamoDB raderar en utgången post med en fördröjning, agentgranskningen av #182). Den har också ett avsnitt om
  rättigheter med länk till IMY. Ett sajttest kontrollerar att alla dessa delar finns.

## Eventtypsidor (US3-4)

Varje sida har en egen text från CMS:et (dokumenttypen `eventtyp`) och en tydlig länk till
`/pris-och-boka/?eventtyp=<id>`. Under texten visas de senaste omdömena för eventtypen, om det
finns några.

## Om oss och DJ-sidor (FR-034, FR-035)

- Om oss visar ett `DJCard` per publicerad DJ i den ordning redigerarna har valt, med länk till
  DJ-sidan.
- En DJ-sida visar namn, foto (eller vinylplatshållaren), presentation, genrer, eventtyper,
  sociala länkar och mixar. Den visar aldrig pris, tillgänglighet eller en boka-knapp för just
  den DJ:n, bara en allmän länk till Pris och boka.

## Musik på DJ-sidorna

Ett kort per mix med titel, tjänstens namn, texten om att tjänstens spelare laddas och kan
sätta cookies, och knappen Spela. Utan JavaScript är knappen en länk till mixen hos tjänsten.
Med JavaScript laddas tjänstens `<iframe>` först vid klick (research R22).

## Omdömen

Text, namn, eventtyp, datum och källa, med länk när den finns. Inga stjärnor och ingen
strukturerad data för omdömen (research R12, R23). Startsidan visar de tre senaste.

## `sitemap.xml` och `robots.txt`

- `sitemap.xml` listar alla indexerbara sidor med `<lastmod>` från bygget. Tack- och
  404-sidan finns inte med.
- `robots.txt` tillåter allt utom `/api/` och pekar på sitemap.
- DJ-sidorna finns med i sitemap och `llms.txt` (FR-021).

## `llms.txt` (US3-3, constitution V)

Genereras vid varje bygge från samma språkfiler och prisregler som sidorna. Det håller filen i
synk. Format enligt llmstxt.org:

```markdown
# DJ Piggvar

> DJ-tjänst från Linköping för bröllop, företagsfester, födelsedagar, studentfester, klubbar
> och privatfester i Östergötland och Göteborgsregionen. Pris direkt på sajten.

## Priser (inkl. 25 % moms)
- Grundpaket: DJ, DJ-bänk och 3 timmar – 4 000 kr
- Extra timme – 1 000 kr (3–12 timmar)
- Tillval: toppar 1 250 kr, baslåda 625 kr (kräver toppar), ...
- Silent disco – pris på förfrågan

## Serviceområde och resa
- Linköpings kommun: ingen resekostnad
- Övriga Östergötland: 1 250 kr
- Göteborgsregionen: ingen resekostnad utan tillval, annars 2 500 kr för frakt av utrustning
- Övriga Sverige: på förfrågan

## Sidor
- [Pris och boka](https://djpiggvar.se/pris-och-boka/): räkna ut pris och skicka förfrågan
- [Bröllop](https://djpiggvar.se/brollop/): ...
...

## DJ:ar
- [Namn](https://djpiggvar.se/dj/namn/): kort presentation, genrer
```

Ett test kontrollerar att varje sida i sitemap finns i `llms.txt` och att beloppen i
`llms.txt` stämmer med prisreglerna.

## Säkerhetshuvuden

Värdena står i `config/sakerhetshuvuden.toml` (research R63, gäller från T447 och T448). Varje sida,
fil och svar från API-Lambdan, också när svaret är ett fel, har:

- `Strict-Transport-Security: max-age=31536000; includeSubDomains`
- `Content-Security-Policy: default-src 'self'; img-src 'self' data:; frame-ancestors 'none';
  form-action 'self'; base-uri 'self'; object-src 'none'` (T129 lägger till `frame-src` för
  `https://w.soundcloud.com`, `https://www.mixcloud.com` och `https://open.spotify.com`)
- `X-Content-Type-Options: nosniff`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `X-Frame-Options: DENY`

Testmiljöns sidor och filer har också `X-Robots-Tag: noindex`. API:ts svar i testmiljön har den inte
längre: de sparas inte (`no-store`), och `robots.txt` stänger ute sökmotorerna.

Undantag: sidan för en adress som inte finns (404) har bara AWS policy `SecurityHeadersPolicy`:
`Strict-Transport-Security: max-age=31536000`, `X-Content-Type-Options: nosniff`,
`Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: SAMEORIGIN` och
`X-XSS-Protection: 1; mode=block`, utan `Content-Security-Policy` och `X-Robots-Tag` (ägarens beslut
2027-01-01). Detsamma gäller ett fel som API-Lambdan inte själv svarar på, till exempel API Gateways
egna fel. Listan gäller inte heller 301 från de gamla namnen och testmiljöns `robots.txt`, som
CloudFront svarar med direkt.
