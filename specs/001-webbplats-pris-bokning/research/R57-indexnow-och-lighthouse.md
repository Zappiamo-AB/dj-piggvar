# R57. IndexNow och Lighthouse-grinden (beslut 2026-12-24)

[Tillbaka till indexet](../research.md)

PR:en för T099 (IndexNow, US3-8), T097 (Lighthouse CI) och T351 (sidfotens länkar till
områdessidorna) i US3 (issue #18). Besluten är ägarens (2026-12-24) och kompletterar R26
(*Anmälan till sökmotorer*) och R15.

1. **Ändrade adresser bestäms med sitemapen.** Före synken hämtar driftsättningen den
   driftsatta `/sitemap.xml` och jämför den med den nya i `dist/`. Adresser som är nya eller
   har ett annat `<lastmod>` skickas till IndexNow. Dateringen (FR-052, R26) avgör alltså vad
   som har ändrats. Att skicka alla adresser varje gång avböjdes, eftersom IndexNow avråder
   från att skicka oförändrade sidor. Synkens utdata avböjdes, eftersom en fil kan laddas upp
   igen utan att sidan har ändrats. Saknas den driftsatta sitemapen, till exempel vid den
   första driftsättningen, räknas alla adresser som nya.
2. **Nyckeln står i `config/` i repot.** IndexNow-nyckeln är offentlig, eftersom sökmotorn
   hämtar den från sajten (`/<nyckel>.txt`), så den är ingen hemlighet (CLAUDE.md regel 11).
   Bygget lägger nyckelfilen i `dist/`, och sajttesterna prövar den. En GitHub-variabel
   avböjdes, eftersom lokala byggen då saknar nyckelfilen.
3. **Lighthouse stoppar redan nu.** Lighthouse CI körs på alla sidor i mobilprofilen och
   fallerar under 95 i någon av de fyra kategorierna (constitution IV, SC-005). Ligger en sida
   under 95 rättas orsaken i samma PR. Blir rättelsen stor får den en egen uppgift, och
   ägaren tillfrågas igen. Att bara varna tills T135 avböjdes.
4. **Lighthouse CI är låst i `package.json`.** `@lhci/cli` blir ett utvecklingsberoende med
   exakt version, låst med kontrollsumma i `package-lock.json`, och körs med
   `npx --no-install lhci`, som Biome, tsc och CDK-klienten (T228, T313, R46 punkt 2). Förut
   hämtade `make lighthouse` paketet från registret med `npx --yes`, vilket gick så länge det
   bara kördes lokalt. När CI kör det vid varje PR är det samma risk som T313 tog bort.
   - *Motivering av beroendet* (konstitutionen, *Beroenden*): Lighthouse CI fanns redan i R17
     som verktyg för grinden i constitution IV. Det körs bara lokalt och i CI, aldrig i
     produktionen. Nackdelen är att `npm ci` blir tyngre i alla jobb.
