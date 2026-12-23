# R26. Lokal synlighet och AI-synlighet (FR-046–FR-053, SC-008, SC-011)

Del av [research för 001-webbplats-pris-bokning](../research.md).

Underlag: [benchmark.md](../benchmark.md).

**Beslut**:
- **Områdessidor** *(ersatt 2026-12-23 av research R54 punkt 10: `/dj-linkoping-och-ostergotland/` och `/dj-goteborg/`)*: `/dj-linkoping/`, `/dj-norrkoping/`, `/dj-ostergotland/` och
  `/dj-goteborg/`, med sökordet i adressen och rubriken. De mappas mot zonerna i prisreglerna
  och genereras från dokumenttypen `omrade` i CMS:et. Mallen lägger in resekostnad och ett
  prisexempel (grundpaket och 4 timmar, plus resa) från prisreglerna, omdömen märkta med
  området och lokala frågor. JSON-LD: `Service` med `areaServed` (`City` eller
  `AdministrativeArea`) och `offers`. Bygget stoppas om en områdessida har mindre än 250 ord
  egen text. Det skyddar mot tunna "doorway pages".
- **Vanliga frågor**: dokumenttypen `fraga` får fältet `amne` med de obligatoriska ämnena i
  FR-047. Bygget stoppas om ett ämne saknar en publicerad fråga. Svar om priser använder
  platshållare som mallen fyller i från prisreglerna, till exempel `{pris:grundpaket}` och
  `{pris:tillval.toppar}`, och `{pris:timmar}` för grundpaketets timmar. Ett tillval utan pris
  ger texten för pris på förfrågan (ägarens beslut 2026-12-22, spec revision 13). Okända
  platshållare stoppar bygget. Svarstiden och F-skatten skrivs också som platshållare,
  `{kontakt:svarstid}` och `{foretag:f_skatt}`, så att de kommer från språkfilen och
  företagsuppgifterna och inte kan bli inaktuella i fri text (T339, ägarens beslut 2026-12-22).
  Platshållarna får stå i frågor, svar och sidornas alla textfält, och något som liknar en
  platshållare men står kvar efter ifyllningen stoppar bygget (T340, `contracts/innehallsmodell.md`).
  Frågorna kopplas till områden
  och eventtyper och visas också där. `FAQPage` på sidan Vanliga frågor.
- **Datering**: "Senast uppdaterad" kommer från dokumentets `_updatedAt` i Sanity. För sidor
  med genererade priser används det senaste av det datumet och datumet för den senaste ändringen
  av `prisregler.toml`. Samma datum skrivs i `dateModified` och i sitemapens `<lastmod>`.
- **Anmälan till sökmotorer**: domänen verifieras i Google Search Console och Bing Webmaster
  Tools med en TXT-post i DNS (engångssteg hos GoDaddy). `publicera.yml` och `deploy.yml`
  skickar ändrade adresser till **IndexNow** (Bing, Yandex med flera). Nyckelfilen ligger i
  `dist/`. Google har inget motsvarande API för vanliga sidor, så Google läser sitemapen.
- **Mätning av AI-synlighet (SC-011)**: en fast fil, `docs/ai-fragor.md`, med 10 frågor. De
  ställs manuellt en gång per månad till fyra assistenter, och resultatet loggas i
  `docs/ai-matning.md` (nämns DJ Piggvar, med rätt pris, vilka källor citeras). Det görs manuellt
  eftersom svaren beror på konto, plats och tid, och en automatisk mätning via API:er ger inte
  samma svar som besökarna får.
- **Rankning (SC-008)**: Search Console ger position per sökord för DJ Piggvar. Eventzones
  position kontrolleras manuellt en gång per månad i ett inkognitofönster med svensk plats.
- **Ingen spårning av besökare**: inga analysverktyg med cookies. Search Console, Bing
  Webmaster Tools och CloudFronts standardstatistik räcker för målen. Det håller FR-040 och
  slipper en cookiebanner.

**Motivering**: Eventzone vinner på storlek och intern länkning. DJ Piggvar kan vinna på det
Eventzone saknar: lokala DJ:ar, exakta priser med moms, konkreta svar på vanliga frågor,
snabba sidor, en svensk `llms.txt` och aktuell datering. Det är just det AI-assistenter och
Googles riktlinjer för hjälpsamt innehåll belönar.

**Alternativ som övervägdes**: En sida per kommun i länet (tunna sidor som riskerar
nedgradering), stjärnbetyg i den strukturerade datan som Eventzone (strider mot Googles regler
för omdömen om den egna verksamheten, R12), automatisk AI-mätning med API:er (ger inte samma svar
som besökarna får), Google Analytics (cookies och tredjepartsanrop).
