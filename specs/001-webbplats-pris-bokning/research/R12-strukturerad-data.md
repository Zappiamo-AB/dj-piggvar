# R12. Strukturerad data och validering i CI

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**:

| Sida | JSON-LD |
|------|---------|
| Alla | `EntertainmentBusiness` (namn, url, logotyp, e-post, `areaServed`, `priceRange`), `BreadcrumbList` utom på Start |
| Start | `WebSite` |
| Pris och boka | `Service` med `offers` (grundpaket, extra timme, tillval) och `PriceSpecification` med `valueAddedTaxIncluded: true`, `priceCurrency: SEK` |
| Eventtypsidor | `Service` med `serviceType` för eventtypen och `provider` |
| Vanliga frågor | `FAQPage` |
| Om oss | `AboutPage` med en lista av `Person` |
| DJ-sida (revision 2) | `ProfilePage` med `mainEntity` av typen `Person`: `name`, `image`, `description`, `sameAs` (sociala länkar), `knowsAbout` (genrer), `worksFor` → `EntertainmentBusiness` |
| Kontakt | `ContactPage` |

`EntertainmentBusiness` får `sameAs` med verksamhetens sociala länkar (FR-036).

**Omdömen** (revision 2) märks inte upp som `Review` eller `AggregateRating`. Enligt Googles
regler räknas omdömen som en verksamhet visar om sig själv på sin egen sajt som
"self-serving". De ger inga utökade sökresultat och kan bedömas som vilseledande. Omdömena
finns som vanlig text, och AI-assistenter kan läsa dem ändå.

Adressen var i revision 1 bara ort och län. I revision 2 är den Zappiamo AB:s postadress från
`config/foretag.toml` (R25). `EntertainmentBusiness` får även `legalName`, `vatID` och
`taxID` (organisationsnummer).

Validering i CI med ett eget Python-test (`tests/sajt/test_strukturerad_data.py`):
1. Varje sida har minst ett JSON-LD-block som går att tolka.
2. Varje `@type` och egenskap finns i schema.org-vokabulären (`schemaorg-current-https.jsonld`,
   versionslåst fil i `tests/data/`).
3. Egenskaper som Google kräver eller rekommenderar för respektive typ finns (egen tabell i
   testet).

"0 fel" i SC-006 betyder att alla tre kontroller går igenom. Inför lansering körs också
Googles Rich Results Test och validator.schema.org manuellt (se quickstart).

**Motivering**: Det finns inget officiellt API för Googles validering. Testet ovan är
deterministiskt, körs utan nätverk och fångar de vanligaste felen (stavfel i typer och
egenskaper, saknade fält).

**Att veta**: Google visar sedan 2023 FAQ-resultat bara för vissa myndighets- och vårdsajter.
`FAQPage` används ändå, eftersom den är giltig och hjälper AI-assistenter att tolka sidan.

**Ändring 2027-01-02** (T459, ägarens beslut efter Googles varningar i T137):
1. `EntertainmentBusiness` får `image`: startsidans bakgrundsbild, eller logotypen när startsidan
   saknar bild.
2. `Person` får `image`, DJ:ns foto i 4:3, när DJ:n har ett foto. Utan foto utelämnas fältet.
   Fältet stod redan i tabellen ovan men var inte byggt.
3. Bilderna anges som hela adresser till den JPEG som `bildkallor` ger som `src`.
4. `dateModified` är sidans datum klockan 00.00 i svensk tid, med tidszon, till exempel
   `2026-12-30T00:00:00+01:00` och `2026-07-01T00:00:00+02:00`. Google godtar inte ett datum utan
   klockslag. Klockslaget är inte tiden för ändringen: innehållet har bara ett datum, och det är
   samma datum som sidan visar (FR-052). `<lastmod>` i sitemap ändras inte.
5. `telephone` saknas med avsikt, eftersom telefonnumret inte visas (beslut 2026-12-12).

**Alternativ som övervägdes**: `LocalBusiness` med gatuadress (verksamheten har ingen publik
adress), npm-verktyget `structured-data-testing-tool` (inte underhållet).
