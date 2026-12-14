# R2. Sajtgenerator och frontend

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: En egen liten byggprocess i Python med **Jinja2** genererar statisk HTML från
mallar, språkfiler och redaktionellt innehåll som hämtas från CMS:et vid bygget (R18, R19). Den interaktiva delen (kalkylator och formulär) skrivs i **TypeScript**
utan ramverk och kompileras med `tsc` till en enda ES-modul. Lint och format med **Biome**.

**Motivering**:
- Samma Jinja2-mallar och språkfiler används av bygget (statiska sidor) och av Lambda (svar utan
  JavaScript och mejl). Då finns en enda källa för text och markup.
- Ett språk (Python) för bygget, logiken och infrastrukturen. TypeScript bara där det behövs.
- Sajten har cirka 12 sidor. Ett fullständigt ramverk tillför mer än det sparar.
- Biome ersätter ESLint och Prettier med ett verktyg. Det ger färre beroenden.

**Alternativ som övervägdes**:
- *Astro*: bra på statiska sidor med "öar" och har i18n och sitemap inbyggt. Men mallarna kan
  inte delas med Python-Lambdan, och projektet får två mallspråk.
- *Eleventy, Hugo*: samma problem med delade mallar. Hugo är dessutom ännu ett språk (Go-mallar).
- *Pelican/MkDocs*: byggda för bloggar och dokumentation. De passar dåligt för formulär och
  strukturerad data per sida.
