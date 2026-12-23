# R54. Skiva C av US3: villkor, cachning och omfång (beslut 2026-12-23)

[Tillbaka till indexet](../research.md)

Skiva C av US3 (issue #18) innehåller sidorna Kontakt, Integritet och Bokningsvillkor (T094),
JSON-LD för alla sidor (T095), områdessidorna (T092), sitemap, robots och `llms.txt` (T096)
och cachningen av CSS och JavaScript (T260). Besluten är ägarens (2026-12-23).

1. **En PR för hela skivan.** Det gäller också delarna av T082–T088 som rör sidorna, så att
   us3_s2, us3_s3, us3_s5 och us3_s6 fungerar hela vägen. DJ-sidorna (`ProfilePage` och
   `Person`) hör till US4.
2. **Avbokning.** Avbokning utan kostnad till 14 dagar före eventet (beslutet i T335). Vid
   avbokning senare än så debiteras 50 % av det överenskomna priset. Betalning sker mot
   faktura efter eventet, med 30 dagars betalningstid för både privatpersoner och företag.
3. **Texterna på Integritet och Bokningsvillkor och områdessidornas texter** skrivs som utkast
   till riktiga texter i ögonblicksbilden, och ägaren granskar dem i PR:en, eftersom en merge
   driftsätter (samma arbetssätt som T303 och T335). Bokningsvillkoren granskas juridiskt
   före lansering (spec, *Assumptions*). Svaren om betalning och avbokning i Vanliga frågor
   länkar till Bokningsvillkor (ägarens beslut i #175).
4. **Cachning av CSS och JavaScript (T260): `Cache-Control: no-cache`.** `scripts/synka_sajt.sh`
   laddar upp CSS och JavaScript med `no-cache`, så att webbläsaren frågar CloudFront varje
   gång och får `304` när filen inte har ändrats. Alternativet med en hash i filnamnen
   (`bundle.<hash>.css` med `immutable`) avböjdes: det är snabbare för en återkommande
   besökare men kräver ändringar i bygget och mallarna, och sajten har få och små filer.
   Invalideringen av CloudFront görs som förut. HTML-sidorna får också `no-cache`, så att en ny
   sida och ny JavaScript alltid hör ihop. Utan det kan webbläsaren själv gissa hur länge en
   sida är färsk utifrån `Last-Modified` (förgranskningen av #182). Typsnitt och bilder laddas
   upp som förut.
5. **Prisreglernas datum är git-datumet.** "Senast uppdaterad", `dateModified` och `<lastmod>`
   är sidans `uppdaterad`. För sidor med genererade priser (Pris och boka, Vanliga frågor och
   områdessidorna) är det det senaste av `uppdaterad` och datumet för den senaste commiten som
   ändrade `config/prisregler.toml` (research R26). Bygget läser datumet med git
   (committerdatumet, `git log -1 --format=%cs`), så att det inte går att glömma. Utcheckningen i `.github/workflows/deploy.yml` hämtar därför hela historiken
   (`fetch-depth: 0`). Med bara den senaste commiten skulle varje driftsättning ge dagens datum.
   Alternativet, ett datumfält i prisreglerna som uppdateras för hand, avböjdes.
6. **schema.org-vokabulären låses i repot.** Testskrivaren hämtar den aktuella versionen av
   `schemaorg-current-https.jsonld` en gång från schema.org till `tests/data/`, och versionen
   står i testet (research R12, T083). Inget nytt beroende.
7. **Sidor utan eget datum.** Pris och boka får ett `sida`-dokument `pris-och-boka`, som
   kontraktet redan har (`contracts/innehallsmodell.md`), och dateras som de andra sidorna.
   Bara dokumentets `uppdaterad` används. Sidans texter kommer fortfarande från
   `content/sv/ui.toml`, eftersom API:t renderar samma mall utan CMS (förgranskningen av #182).
   Kontakt, Integritet och områdessidorna dateras från sina dokument och Bokningsvillkor från
   `bokningsvillkor`, som får fältet `text` enligt kontraktet. 404-sidan dateras inte och
   finns inte i sitemap.
8. **Utanför skivan.** `fakta` (FR-051), startsidans prisavsnitt och fakta, och DJ-sidorna
   (US4) ingår inte. Startsidan länkar däremot till de fyra områdessidorna
   (`contracts/sajt.md`, *Områdessidor*). Prisexemplet på en områdessida räknas med de
   allmänna reglerna (inte klubbens) och områdets zon i prisreglerna.
