# Feature Specification: DJ Piggvar webbplats – pris online och bokningsförfrågan

**Feature Branch**: `001-webbplats-pris-bokning`

**Created**: 2026-12-11

**Status**: Approved (2026-12-11)

**Input**: User description: "Webbplats för DJ Piggvar på djpiggvar.zappiamo.se där besökaren får ett
prisförslag direkt utifrån eventtyp, datum, längd, plats och tillval, kan skicka en
bokningsförfrågan med mejlbekräftelse, och där sajten är lätt att hitta för både sökmotorer och
AI-assistenter."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Få ett prisförslag direkt (Priority: P1)

En besökare som planerar en fest anger eventtyp, datum, starttid, antal timmar, postnummer och
önskade tillval. Sajten visar direkt ett specificerat prisförslag inklusive moms: grundpaket,
extra timmar, varje tillval, resekostnad, momsbelopp och totalsumma.

**Why this priority**: Det är sajtens främsta konkurrensfördel och ger värde redan utan
bokningsfunktion. Besökaren kan ringa eller mejla med prisförslaget som underlag.

**Independent Test**: Kan testas helt genom att fylla i kalkylatorn med exemplen i prisreglerna
nedan och jämföra resultatet med förväntade belopp.

**Acceptance Scenarios**:

1. **Given** besökaren väljer 3 timmar, inga tillval och postnummer i Linköpings kommun,
   **When** prisförslaget visas, **Then** totalsumman är 5 000 kr inkl. moms (varav moms 1 000 kr).
2. **Given** 5 timmar, toppar och baslåda, postnummer i Linköpings kommun, **When** prisförslaget
   visas, **Then** raderna är grundpaket 5 000 kr, 2 extra timmar 2 500 kr, toppar 1 250 kr,
   baslåda 625 kr och totalsumman 9 375 kr inkl. moms.
3. **Given** 3 timmar, inga tillval och postnummer i Norrköpings kommun, **When** prisförslaget
   visas, **Then** en reserad "Resa inom Östergötland" på 1 250 kr ingår och totalsumman är
   6 250 kr.
4. **Given** 4 timmar, inga tillval och postnummer i Mölndals kommun (Göteborgsregionen),
   **When** prisförslaget visas, **Then** resekostnaden är 0 kr och totalsumman är 6 250 kr.
5. **Given** 3 timmar, toppar och postnummer i Göteborgs kommun, **When** prisförslaget visas,
   **Then** en reserad "Frakt av utrustning till Göteborgsregionen" på 2 500 kr ingår och
   totalsumman är 8 750 kr.
6. **Given** postnummer i Stockholms kommun, **When** prisförslaget visas, **Then** ingen
   resekostnad anges i kronor, raden visar "Resekostnad lämnas i vårt svar" och totalsumman är
   märkt "exklusive resa".
7. **Given** besökaren väljer silent disco, **When** prisförslaget visas, **Then** raden visar
   "Silent disco – pris lämnas i vårt svar" och totalsumman är märkt "exklusive silent disco".
8. **Given** toppar inte är valda, **When** besökaren försöker välja baslåda, **Then** det går
   inte, och sajten förklarar att baslådan kräver toppar. **Given** toppar och baslåda är valda,
   **When** toppar avmarkeras, **Then** avmarkeras även baslådan.
9. **Given** ett postnummer som inte finns, **When** besökaren anger det, **Then** visas ett
   tydligt felmeddelande och inget prisförslag.
10. **Given** ett datum som har passerat, **When** besökaren anger det, **Then** visas ett
    felmeddelande och inget prisförslag.

---

### User Story 2 - Skicka bokningsförfrågan (Priority: P2)

Besökaren som har fått ett prisförslag fyller i kontaktuppgifter och skickar en bokningsförfrågan.
Besökaren får en bekräftelse på skärmen och via mejl om att förfrågan har tagits emot. DJ Piggvar
får förfrågan med prisförslaget via mejl till djpiggvar@zappiamo.se och svarar själva om de kan
leverera. Sajten kontrollerar inte tillgänglighet.

**Why this priority**: Gör prisförslaget till affär, men förutsätter att prisberäkningen (P1)
finns.

**Independent Test**: Skicka en förfrågan med testdata och kontrollera att båda mejlen kommer
fram med korrekt innehåll och att förfrågan finns sparad.

**Acceptance Scenarios**:

1. **Given** ett giltigt prisförslag och ifyllda obligatoriska fält, **When** besökaren skickar
   förfrågan, **Then** visas en bekräftelse på skärmen med ett referensnummer, besökaren får ett
   mejl med en sammanfattning, och DJ Piggvar får ett mejl med alla uppgifter och prisraderna.
2. **Given** en förfrågan har skickats, **When** mejlen jämförs med prisförslaget på skärmen,
   **Then** är beloppen identiska, och de har räknats om av systemet, inte tagits från
   webbläsaren.
3. **Given** bekräftelsemejlet till besökaren, **When** det läses, **Then** framgår det att det
   är en förfrågan och inte en bekräftad bokning, och att DJ Piggvar återkommer.
4. **Given** förfrågan innehåller silent disco eller en plats utanför prisområdena, **When** DJ
   Piggvar får mejlet, **Then** är förfrågan tydligt märkt "Kräver kompletterande offert".
5. **Given** ett obligatoriskt fält saknas eller e-postadressen är ogiltig, **When** besökaren
   skickar, **Then** markeras felet vid fältet och inget skickas.
6. **Given** mejlutskicket misslyckas tillfälligt, **When** förfrågan skickas, **Then** är förfrågan
   ändå sparad, besökaren får bekräftelsen på skärmen, och utskicket görs om eller larmar.
7. **Given** ett automatiserat spamutskick, **When** det skickas, **Then** avvisas det utan att
   något mejl skickas.

---

### User Story 3 - Hitta och förstå DJ Piggvar (Priority: P3)

En person som söker "DJ bröllop Linköping" i Google eller frågar en AI-assistent om DJ i
Östergötland eller Göteborg hittar DJ Piggvar. Personen kan läsa om tjänsterna, eventtyperna,
DJ:arna, vanliga frågor och prisbilden.

**Why this priority**: Driver trafik till P1 och P2. Innehållet kan växa stegvis.

**Independent Test**: Granska de publicerade sidorna med verktyg för validering av strukturerad
data och prestandamätning, och kontrollera att `llms.txt` och sitemap listar alla sidor.

**Acceptance Scenarios**:

1. **Given** sajten är publicerad, **When** en sida hämtas utan JavaScript, **Then** är allt
   innehåll läsbart.
2. **Given** vilken sida som helst, **When** den strukturerade datan valideras, **Then** finns
   inga fel. Verksamheten beskrivs med tjänster, serviceområde och priser, och FAQ-sidan som
   frågor och svar.
3. **Given** sajten är publicerad, **When** `/llms.txt` hämtas, **Then** sammanfattar den
   verksamheten, tjänsterna, prisreglerna, serviceområdet och länkar till alla sidor.
4. **Given** varje eventtyp (bröllop, företagsfest, födelsedag, student, klubb, privatfest),
   **When** besökaren navigerar, **Then** finns en egen sida med anpassad text och en länk till
   kalkylatorn med eventtypen förvald.

---

### Edge Cases

- Postnummer vars område spänner över flera kommuner: zonen bestäms av den kommun som
  postnumret främst hör till. Förfrågan innehåller adressen så att DJ Piggvar kan justera.
- Postnummer med mellanslag ("582 22") eller utan ("58222") ska båda accepteras.
- Event som pågår över midnatt: tillåtet. Priset påverkas inte.
- Längd utanför 3–12 timmar: kan inte väljas. Under kalkylatorn står att längre event kan
  beskrivas i förfrågan.
- Datum långt fram i tiden: tillåtet upp till 24 månader framåt.
- Prisreglerna ändras mellan prisförslag och förfrågan: förfrågan räknas med gällande regler,
  och om priset har ändrats visas det nya priset innan förfrågan skickas.
- Besökaren skickar samma förfrågan två gånger, till exempel genom dubbelklick: endast en
  förfrågan registreras.

## Requirements *(mandatory)*

### Functional Requirements

**Prisberäkning**

- **FR-001**: Systemet MÅSTE beräkna ett prisförslag utifrån eventtyp, datum, starttid, antal
  timmar, postnummer och valda tillval.
- **FR-002**: Grundpaketet MÅSTE kosta 4 000 kr exkl. moms och omfatta DJ, DJ-bänk och 3 timmars
  spelning. Kunden väljer inte DJ-bänk.
- **FR-003**: Varje timme utöver 3 MÅSTE kosta 1 000 kr exkl. moms. Längden anges i hela timmar,
  minst 3 och högst 12. Önskemål om längre spelning anges i fritextfältet och prissätts i DJ
  Piggvars svar.
- **FR-004**: Följande tillval MÅSTE finnas, med pris exkl. moms: toppar 1 000 kr, baslåda 500 kr,
  discoljus 500 kr, stroboskop 500 kr, trådlös mikrofon och mygga (ett paket) 500 kr,
  fyrkanalsmixer 500 kr, samt silent disco utan pris.
- **FR-005**: Baslåda MÅSTE kräva toppar.
- **FR-006**: Eventtyp, veckodag och datum MÅSTE inte påverka priset.
- **FR-007**: Resekostnad MÅSTE bestämmas av vilken kommun postnumret tillhör:
  - Linköpings kommun: 0 kr.
  - Övriga kommuner i Östergötlands län: 1 000 kr exkl. moms.
  - Kommuner i Göteborgsregionen (Ale, Alingsås, Göteborg, Härryda, Kungsbacka, Kungälv,
    Lerum, Lilla Edet, Mölndal, Partille, Stenungsund, Tjörn, Öckerö): 0 kr om inga tillval är
    valda, annars 2 000 kr exkl. moms för frakt av utrustning. Extra timmar räknas inte som
    tillval.
  - Alla andra platser: ingen resekostnad anges, och prisförslaget märks "exklusive resa".
- **FR-008**: Alla priser MÅSTE visas inklusive 25 % moms, med momsbeloppet specificerat.
  Beloppen avrundas till hela kronor.
- **FR-009**: Prisförslaget MÅSTE visas som rader: grundpaket, extra timmar, varje tillval, resa,
  moms och totalsumma. Det MÅSTE framgå att prisförslaget inte är bindande förrän DJ Piggvar har
  bekräftat.
- **FR-010**: Prisförslaget MÅSTE uppdateras direkt när besökaren ändrar ett val, utan att sidan
  laddas om.
- **FR-011**: Priser, tillval, moms och zoner MÅSTE kunna ändras genom att uppdatera en
  konfiguration, utan ändringar i programlogiken.

**Bokningsförfrågan**

- **FR-012**: Besökaren MÅSTE kunna skicka en bokningsförfrågan från prisförslaget med följande
  uppgifter: namn*, e-post*, telefon*, privat eller företag* (vid företag även företagsnamn),
  eventtyp*, datum*, starttid*, antal timmar*, eventadress* med postnummer*, ungefärligt antal
  gäster och fritext. Fält markerade med * är obligatoriska.
- **FR-013**: Besökaren MÅSTE godkänna hanteringen av personuppgifter innan förfrågan skickas,
  med en länk till integritetsinformationen.
- **FR-014**: Systemet MÅSTE räkna om priset vid inskick och använda det omräknade priset i
  mejlen och i lagringen.
- **FR-015**: Systemet MÅSTE skicka ett mejl till djpiggvar@zappiamo.se med alla uppgifter,
  prisrader, referensnummer och, där det gäller, märkningen "Kräver kompletterande offert".
  Mejlet ska gå att besvara direkt till besökaren.
- **FR-016**: Systemet MÅSTE skicka ett bekräftelsemejl till besökaren från
  djpiggvar@zappiamo.se med sammanfattning, referensnummer och tydlig information om att det är
  en förfrågan.
- **FR-017**: Systemet MÅSTE spara varje förfrågan innan mejlen skickas, så att ingen förfrågan
  går förlorad om ett mejlutskick misslyckas. Misslyckade utskick MÅSTE göras om och, om de
  fortfarande misslyckas, larma.
- **FR-018**: Systemet MÅSTE avvisa automatiserade spamutskick och begränsa antalet förfrågningar
  per avsändare och tidsperiod.
- **FR-019**: Sparade förfrågningar MÅSTE raderas automatiskt 12 månader efter eventdatumet.

**Innehåll, hittbarhet och anpassningsbarhet**

- **FR-020**: Sajten MÅSTE ha sidorna Start, Pris och boka, en sida per eventtyp, Om oss och våra
  DJ:ar, Vanliga frågor, Kontakt och Integritet.
- **FR-021**: Varje sida MÅSTE ha relevant strukturerad data, unik titel och beskrivning, och
  finnas med i sitemap och `llms.txt`.
- **FR-022**: Serviceområdet (Linköping, Östergötland, Göteborgsregionen, övriga Sverige på
  förfrågan) och prismodellen MÅSTE beskrivas i klartext på sajten.
- **FR-023**: Sajtens utseende (färger, typsnitt, avstånd med mera) MÅSTE kunna bytas genom att
  ersätta designtokens, utan att sidor eller komponenter ändras.
- **FR-024**: All text MÅSTE ligga i språkfiler. Svenska är det enda publicerade språket i den
  här versionen, men strukturen MÅSTE tillåta att engelska läggs till utan omstrukturering.
- **FR-025**: Sajten MÅSTE nås på djpiggvar.zappiamo.se via HTTPS.

### Key Entities

- **Prisregler**: grundpris, ingående timmar, pris per extra timme, momssats, tillval (namn,
  pris eller "på förfrågan", beroenden, om det utlöser frakt) och resezoner (namn, kommuner,
  pris, villkor).
- **Prisförfrågan**: indata från besökaren (eventtyp, datum, starttid, timmar, postnummer,
  tillval).
- **Prisförslag**: beräknade rader, moms, totalsumma och flaggor ("exklusive resa", "exklusive
  silent disco", "kräver kompletterande offert").
- **Bokningsförfrågan**: referensnummer, tidpunkt, kontaktuppgifter, eventuppgifter,
  prisförslag, status för mejlutskick och raderingsdatum.
- **Kommunkoppling**: postnummer till kommun, och kommun till resezon.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Besökaren ser ett uppdaterat prisförslag inom 1 sekund efter varje ändring.
- **SC-002**: Alla prisexempel i acceptansscenarierna och en fullständig tabell över
  kombinationer av regler ger exakt förväntat belopp (100 %).
- **SC-003**: En besökare kan gå från startsidan till skickad förfrågan på under 3 minuter.
- **SC-004**: 99 % av bekräftelsemejlen kommer fram inom 5 minuter. Ingen förfrågan går
  förlorad.
- **SC-005**: Varje sida laddas färdigt på under 2 sekunder på en mobil med 4G, och når minst
  95/100 i oberoende mätningar av prestanda, tillgänglighet och sökoptimering.
- **SC-006**: Validering av den strukturerade datan ger 0 fel på alla sidor.
- **SC-007**: Den löpande driftskostnaden är under 50 kr i månaden vid upp till 1 000 besök och
  50 förfrågningar per månad.
- **SC-008**: Inom 3 månader efter lansering hittas sajten på förstasidan i Google för minst
  en av sökningarna "DJ Linköping", "bröllops-DJ Linköping" eller "DJ Östergötland".

## Assumptions

- Prisförslaget är vägledande. Bindande bokning, handpenning och onlinebetalning ingår inte i
  den här versionen.
- Sajten visar ingen tillgänglighet och kopplas inte till DJ:arnas kalendrar. Det är en
  framtida utökning.
- Kunden bokar "DJ Piggvar". Fördelningen mellan DJ:ar görs manuellt och syns inte på sajten.
- Alla tillval, även silent disco, räknas som utrustning som utlöser frakt till
  Göteborgsregionen.
- Kopplingen mellan postnummer och kommun bygger på en öppen datakälla som uppdateras manuellt
  vid behov.
- Ingen inloggning eller administrationsvy behövs. DJ Piggvar hanterar förfrågningarna via mejl.
- Designsystem och logotyp finns i `design-system/`. Texter och foton från spelningar saknas än
  så länge. Platshållare används tills de finns, för foton designsystemets vinylplatshållare.
- DNS för zappiamo.se hanteras hos GoDaddy. Poster för subdomänen, certifikatet och
  mejlverifiering läggs in där manuellt enligt dokumenterade steg.
- Lagringstiden 12 månader efter eventet räcker för uppföljning. Fakturering sker i ett annat
  system.
