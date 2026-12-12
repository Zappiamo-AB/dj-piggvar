# Benchmark: konkurrerande DJ-sajter i Östergötland

**Datum**: 2026-12-12 | **Spec**: [spec.md](./spec.md) (revision 2)

Syfte: kontrollera att DJ Piggvar har det som konkurrenterna har, och hitta sätt att slå
[Eventzone, DJs i Östergötlands län](https://eventzone.se/djs/oestergoetlands-laen) i sökmotorer
och AI-assistenter (ägarens mål, 2026-12-12).

## Sajter som granskades

| Sajt | Typ | Sidor som lästes |
|------|-----|------------------|
| [GoodWin Creative](https://www.goodwincreative.se/dj-linkoping/) | En DJ i Linköping, även konferencier och voiceover | DJ, Kontakt, Om mig, Referenser |
| [Eventzone](https://eventzone.se/djs/oestergoetlands-laen) | Förmedlingsplattform (Eventzone ApS, Danmark) | Länssidan, `robots.txt`, `llms.txt` |
| [Fest & Event i Östergötland](https://festoevent.se/dj-till-festen/) | DJ och uthyrning av ljud, ljus, tält och catering, Mjölby | DJ-inlägg, Tjänster, Kontakt |
| [Powersound Disco](https://powersound.se/brollop/) | En DJ i Linköping/Vikingstad, inriktad på bröllop | Bröllop, Recensioner, FAQ, Kontakt |

Uppgifterna kommer från sidorna som de såg ut 2026-12-12.

## Jämförelse

| Område | GoodWin | Eventzone | Fest & Event | Powersound | DJ Piggvar (spec rev. 2) |
|--------|---------|-----------|--------------|------------|--------------------------|
| Pris | Från 5 000 kr + moms | Från 3 500 kr på kort, "Budget från 7 000 kr" i en ruta som säger emot korten, moms anges inte | "Runt 6 000 kr" | Inget pris | **Exakt prisförslag direkt, inkl. moms, med alla rader** |
| Resekostnad | Anges inte | Anges inte | Gratis i vissa orter, motstridiga uppgifter om Norrköping | Anges inte | **Exakt per zon** |
| Vad som ingår | Anges inte | Anges inte | Utrustning listad i detalj | 4–5 h speltid, "bara ström behövs" | 3 h, DJ och DJ-bänk. Tillval med pris, men **ingen beskrivning av utrustningen** ⚠ |
| Förfrågan | Namn, e-post, företag, meddelande | Via profil | Formulär | Namn, e-post, ämne, meddelande | **Alla eventuppgifter, prisförslag och bekräftelsemejl** |
| Svarstid | "Snarast möjligt" | "Genomsnittlig svarstid 6 dagar" | "Dagligen" | – | **Saknas** ⚠ |
| Omdömen | 7, med datum | 5,0 av 5 (20), bara 3 av 18 DJ:ar har betyg | Inga | Cirka 150, utan datum | Med källa och datum |
| Vanliga frågor | Inga | Inga | Inga | 8 frågor (uppsättning, speltid, önskemål, preliminärbokning, avbokning, betalning, vad som behövs på plats) | Sidan finns, men **inget krav på vilka frågor** ⚠ |
| Planering | – | – | Förmöte ingår | Musikönskemål före och under kvällen, vad ni INTE vill höra | **Saknas** ⚠ |
| Avbokning och betalning | – | – | – | 20 %, 50 %, 100 %. Kontant eller Swish (privat), faktura (företag) | **Saknas** ⚠ |
| Bevis på erfarenhet | "Över 30/40 bröllop" (motstridigt), kundlogotyper | "1 409+ artister" | Logg över spelningar (inaktuell sedan 2024) | "Mer än 400 bröllop" | DJ-sidor. **Inga verifierbara siffror** ⚠ |
| DJ-presentation | Utförlig om en DJ, mixar på YouTube | Profilkort | – | – | En sida per DJ med mixar |
| Lokala sidor | Titel "Linköping/Östergötland" | Sidor för län, städer och eventtyp × län ("Dj till bröllop i Östergötlands län") | Orter i texten | "i Linköping" i namnet | **Bara eventtypsidor** ⚠ |
| Strukturerad data | Syns inte | Utförlig: ItemList, AggregateRating, BreadcrumbList, Organization | Syns inte | Syns inte | Utförlig (research R12) |
| `llms.txt` | – | På tyska, listar bara tyska regioner, inte länssidan | – | – | **På svenska, alla sidor, priser och område** |
| Företagsuppgifter | Bara ort | ApS-uppgifter i JSON-LD | Bara ort | Adress | Fullständiga (FR-041–FR-044) |

## Eventzones styrkor och svagheter

**Styrkor (därför rankar sidan)**:
- En stor domän med tusentals sidor och mycket intern länkning: län, städer och eventtyp ×
  ort.
- Utförlig strukturerad data med betyg, som kan ge stjärnor i sökresultaten.
- Många träffar på sidan ("44 resultat") och nya omdömen.

**Svagheter (där DJ Piggvar kan vinna)**:
1. **Inte lokalt**: 10 av 18 DJ:ar på länssidan finns utanför Östergötland (Stockholm, Örebro,
   Falköping med flera). Ingen DJ i Norrköping, trots ett eget textavsnitt om staden.
2. **Tunn och allmän text**: cirka 600 ord om länets städer i stil med en resebroschyr. Inga
   vanliga frågor och inga konkreta svar.
3. **Motstridiga priser** och ingen uppgift om moms. En AI-assistent kan inte ge ett säkert
   svar utifrån sidan.
4. **Långsamma svar**: "Genomsnittlig svarstid 6 dagar".
5. **`llms.txt` på tyska** utan svenska sidor, och en sitemap-adress som inte stämmer med
   `robots.txt`.
6. **Betyg på listsidan** (5,0 av 20 omdömen) som inte motsvarar omdömena som syns. Det är en
   risk enligt Googles regler.

## Luckor i DJ Piggvars spec och förslag

| # | Lucka | Förslag | Vem bestämmer |
|---|-------|---------|---------------|
| 1 | Inga lokala sidor | Sidor för de områden där DJ Piggvar har pris: Linköping, Norrköping, Östergötland och Göteborgsregionen. Varje sida ska ha eget innehåll: resekostnad från prisreglerna, prisexempel, omdömen från området och lokala frågor. Inga tunna sidor per kommun, eftersom Google bedömer dem som "doorway pages" | Specen (FR-046) |
| 2 | Inga krav på vanliga frågor | En lista över ämnen som måste besvaras: vad som ingår, uppsättning och vad som behövs på plats, speltid och förlängning, musikönskemål och "spela inte"-lista, förmöte, betalning, avbokning, reservutrustning, hur långt i förväg man bokar, svarstid, resor | Specen (FR-047). Svaren skriver ägaren |
| 3 | Inga bokningsvillkor | En sida med bokningsvillkor (betalning, avbokning, ångerrätt, ansvar), länkad från förfrågan och bekräftelsemejlet | Specen (FR-048). Villkoren beslutar ägaren, och de bör granskas juridiskt |
| 4 | Ingen utlovad svarstid | Visa en utlovad svarstid vid formuläret och i bekräftelsemejlet. Eventzone har 6 dagar, så till exempel "inom 24 timmar" är en tydlig fördel | Specen (FR-049). Tiden beslutar ägaren |
| 5 | Utrustningen beskrivs inte | Beskrivning och foto av grundpaketet och varje tillval (redigeras i CMS:et, pris från prisreglerna) | Specen (FR-050) |
| 6 | Inga verifierbara siffror | Fält för verkliga uppgifter, till exempel "spelar sedan" per DJ och antal spelningar, och kundlogotyper med kundens tillstånd | Specen (FR-034, FR-051) |
| 7 | Ingen datering | "Senast uppdaterad" på sidorna och `dateModified` i den strukturerade datan. AI-assistenter föredrar daterade och aktuella källor | Specen (FR-052) |
| 8 | Ingen anmälan till sökmotorer | Google Search Console och Bing Webmaster Tools, med sitemap. IndexNow vid varje publicering, så att Bing (som många AI-assistenter söker via) hittar ändringar direkt | Specen (FR-053) |
| 9 | Målet mot Eventzone är inte mätbart | SC-008 utökas: ranka över Eventzones sidor för "DJ Östergötland" och "DJ Linköping". Nytt SC-011: DJ Piggvar nämns i svaren på en fast uppsättning frågor till AI-assistenter | Specen (SC-008, SC-011) |
| 10 | Google-företagsprofil | Den viktigaste faktorn för kartträffar på "DJ Linköping". En profil för en verksamhet som åker till kunden kräver ingen publik adress. Den skapas utanför sajten, och sajten länkar till den | Ägaren, utanför sajten (antagande) |
| 11 | Utbud: ljud till vigsel och mingel | Fest & Event erbjuder ljud till vigseln. Det är vanligt vid bröllop och kan vara ett nytt tillval | Ägaren (affärsbeslut) |
| 12 | Utbud: karaoke, musikquiz | Konkurrenterna har det. Utanför specen tills ägaren vill erbjuda det | Ägaren (affärsbeslut) |

## Prisläge

DJ Piggvars grundpaket (3 h) kostar 5 000 kr inkl. moms och 4 timmar kostar 6 250 kr. Det ligger
nära GoodWin (från 6 250 kr inkl. moms), Fest & Event ("runt 6 000 kr") och Eventzones
kortpriser (från 3 500–6 000 kr, troligen exkl. moms). Powersound har 4–5 timmar i sitt pris.
DJ Piggvar skiljer sig genom att priset är exakt och visas direkt, inte genom att vara billigast.

## Källor

- [GoodWin Creative – DJ Linköping](https://www.goodwincreative.se/dj-linkoping/)
- [Eventzone – DJs i Östergötlands län](https://eventzone.se/djs/oestergoetlands-laen)
- [Eventzone – llms.txt](https://eventzone.se/llms.txt)
- [Fest & Event – Dj till bröllop och fest](https://festoevent.se/dj-till-festen/)
- [Powersound – Bröllop](https://powersound.se/brollop/), [Recensioner](https://powersound.se/recensioner/)
