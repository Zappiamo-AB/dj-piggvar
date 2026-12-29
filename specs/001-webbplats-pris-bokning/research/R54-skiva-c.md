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
   (US4) ingår inte. Startsidan länkar däremot till områdessidorna (två sedan punkt 10)
   (`contracts/sajt.md`, *Områdessidor*). Prisexemplet på en områdessida räknas med de
   allmänna reglerna (inte klubbens) och områdets zon i prisreglerna.
9. **Musiklicenser i bokningsvillkoren** (ägarens beslut 2026-12-23, efter förgranskningen och
   agentgranskningen av #182). Kunden, eller den som kunden hyr lokalen av, ansvarar för och betalar
   de musiklicenser som behövs. DJ Piggvars pris omfattar dem inte. Källor, lästa 2026-12-23:
   - Stim, *Vem är ansvarig arrangör för ett evenemang?*
     (https://www.stim.se/kund/live-och-scenkonst/anordna-liveevenemang/ansvarig-arrangor).
     Ansvarig arrangör ska skaffa licensen. Vid ett entréfritt evenemang är det "den som står för
     merparten av kostnaderna". Lokalägaren "kan hållas ansvarig för musikanvändningen" om
     hyresgästen inte skaffar tillstånd. Därför nämner texten också den som kunden hyr lokalen av.
   - Stim, *Musik i event* (https://www.stim.se/om-oss/villkor-och-avtal/licensvillkor/event):
     när en DJ spelar eller det är dans behövs licensen för diskotek och bar-DJ.
   - SAMI, *Varför ska man betala?*
     (https://www.sami.se/sv/musik-i-verksamhet/spela-musik/varfoer-ska-man-betala): den som spelar
     inspelad musik för kunder, gäster eller anställda betalar musikavgift till SAMI, som
     samarbetar med Ifpi Sverige.
   - Upphovsrättslagen (1960:729) 2 § fjärde stycket (https://lagen.nu/1960:729): framföranden som
     anordnas i förvärvsverksamhet för en större sluten krets räknas som offentliga.
   Vilka privata fester som slipper licens framgår inte entydigt av källorna. Texten säger därför
   inte att en privat fest är undantagen. Den hänvisar i stället till Stim och SAMI. Den
   juridiska granskningen före lanseringen (punkt 3) omfattar också den här texten.
10. **Två områdessidor i stället för fyra** (ägarens beslut 2026-12-23, efter textgranskningen i
    #182). DJ Piggvar har sin hemvist i Linköping och spelar i hela Östergötland, och därför
    räcker en sida, "DJ i Linköping och Östergötland" på `/dj-linkoping-och-ostergotland/`. Ordet
    Linköping står i slug:en så att sidan hittas för "DJ Linköping". Sidorna `/dj-linkoping/`,
    `/dj-norrkoping/` och `/dj-ostergotland/` utgår. De var publicerade några timmar
    2026-12-23, efter mergen av #182, och ger 404 efter nästa driftsättning (`s3 sync --delete`).
    404 räcker, och ingen omdirigering behövs (ägarens beslut 2026-12-23), eftersom sajten är ny
    och sidorna inte har hunnit få länkar utifrån. Sidan för Göteborgsregionen, `/dj-goteborg/`,
    är kvar. Prisexemplet visar att resan i Linköping ingår och vad resan till övriga Östergötland
    kostar (zonen `ostergotland` med undantaget `linkoping`, punkt 8). Startsidan och sidfoten länkar
    till båda sidorna. Ägaren rättade också sakuppgifter i texterna:
    - DJ-bänken har inga egna högtalare. Grundpaketet är DJ och DJ-bänk, utom för klubb.
    - Toppar och baslåda räcker för upp till 150 gäster. Blir gästerna fler hyrs mer
      ljudutrustning in efter överenskommelse.
    - DJ Piggvar spelar på alla födelsedagsfester, inte bara 40- och 50-årsfester. Det gäller
      också Om oss.
    - Texten säger att DJ Piggvar har bra koll på Linköpings nöjesliv ur ett discoperspektiv, inte
      att vi känner alla festlokaler.
    Ägaren har godkänt texterna för de två områdessidorna så som de stod i dialogen 2026-12-23.
11. **Bokningsvillkoren gäller från 2026-12-23** (förgranskningen av #189). Stycket om
    musiklicenser (punkt 9) är ett nytt villkor, och därför ändras `galler_fran` från 2026-11-02 till
    2026-12-23. Det är dagen då ägaren godkände villkoren. Då kan en kund se att villkoren i
    bekräftelsemejlet har ändrats.

**Ändring 2026-12-29** (ägarens beslut, T411): sajttesterna kräver fortfarande villkoren i FR-048,
till exempel "14 dagar" och "50 %", i det publicerade innehållet. En publicering där de saknas
stoppas alltså. Villkoren är avtalstext, och alla redigerare är administratörer. Ändras villkoren
görs det i en PR, där testerna och texten ändras ihop.
