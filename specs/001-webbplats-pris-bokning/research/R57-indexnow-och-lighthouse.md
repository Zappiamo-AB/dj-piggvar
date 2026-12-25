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
5. **Implementerarens val i PR:en (2026-12-24).**
   - Alla 16 sidor i sitemapen ligger på 99–100 i Performance, 100 i Accessibility och SEO och
     96 i Best Practices, där `/favicon.ico` som saknas kostar 4 poäng (T356). 404-sidan
     behandlas i punkt 6.
   - `@lhci/cli` 0.15.1, eftersom 0.16 och senare kräver Node 22.19 och den lokala Node är
     äldre. Paketen som verktyget drar in har kända sårbarheter enligt `npm audit` (inga i
     beroendena för produktionen, `npm audit --omit=dev`). Uppgraderingen är T357.
   - Rapporterna sparas i `.lighthouseci/`, inte i Lighthouse CI:s publika lagring, så att
     inget skickas till en annan värd.
   - *Efterskrift 2026-12-25 (T356, T357):* sajten har en favicon ur designsystemet
     (`DJ_Piggvar_Ikon.svg`), och `@lhci/cli` är 0.18.0 sedan ägaren uppgraderade Node lokalt
     till 22.24. CI använder `node-version: 22`, som ger senaste 22.x. `npm audit` hittar inga
     sårbarheter. Alla 16 sidor i sitemapen har 100 i Performance, Accessibility, Best
     Practices och SEO, och 100 i den nya kategorin *Agentic Browsing*, som grinden inte
     kräver.
   - Länktexterna i sidfoten står i `content/sv/ui.toml` och inte i områdenas rubriker, eftersom
     sidfoten också renderas utanför bygget, där områdena inte finns (T351).
   - Varje sida mäts en gång. Den första körningen i CI gav 89 och 91 i Performance på
     `/utrustning/` och `/fodelsedag/`, som lokalt ger 99. Tre mätningar med median gav samma
     värde tre gånger, så det var inte brus. Rapporterna visade Cumulative Layout Shift på 0,22
     och 0,19: på runnern bröts hero-rubriken på tre rader i Linux reservtypsnitt och på två i
     Space Grotesk, så första sektionen flyttades när webbtypsnittet kom. På macOS har
     reservtypsnittet nästan samma bredd, så felet syntes inte lokalt.
   - Rättelsen är reservtypsnitt med webbtypsnittens mått (`Space Grotesk reserv` och
     `IBM Plex Sans reserv` i `static/fonts.css`, Arial eller Liberation Sans med `size-adjust`
     och `ascent-override`), som står i stackarna i designsystemets tokens. Förladdning
     avböjdes, eftersom den bara flyttar tidpunkten och en riktig mobil får skiftet ändå, och
     `font-display: optional` avböjdes, eftersom utseendet då ändras vid första besöket.
   - Rapporterna laddas upp som artefakten `lighthouse-rapporter`, också när steget fallerar,
     så att orsaken till ett fel går att läsa.
   - `frontend/tsconfig.json` har `"types": []`. `@lhci/cli` drar in `@types/node`, som tsc
     annars tar med automatiskt, och då fallerade bygget av frontend (`Cannot find module
     'undici-types'`). Frontend är kod för webbläsaren och behöver inga typer för Node.
6. **404-sidan mäts, men inte i SEO (ägarens beslut 2026-12-25, agentgranskningen av #195).**
   404-sidan har `noindex` med avsikt och står inte i sitemapen, så SEO-granskningen
   `is-crawlable` ger den alltid 66. Implementeraren tog först bort sidan helt ur mätningen,
   men då mättes inte heller Performance, Accessibility och Best Practices, och en 404-sida
   som hoppar eller har för låg kontrast hade passerat grinden (constitution IV, *varje sida*).
   Nu mäts den i de tre kategorierna med minst 95, och bara SEO undantas (`assertMatrix` i
   `lighthouserc.json`). Att behålla undantaget för hela sidan avböjdes.
