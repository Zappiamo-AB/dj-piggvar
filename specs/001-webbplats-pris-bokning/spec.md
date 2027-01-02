# Feature Specification: DJ Piggvar webbplats – pris online och bokningsförfrågan

**Feature Branch**: `001-webbplats-pris-bokning`

**Created**: 2026-12-11

**Status**: Approved. Revision 17 (2026-12-30) godkänns med merge av PR:en för T420–T422.
Revision 10 2026-12-21 (PR #152).
Revision 9 2026-12-19, revision 8 2026-12-18 (PR #135), revision 7 godkändes 2026-12-18 (PR #132), revision 6 godkändes 2026-12-17 (PR #127), revision 5 2026-12-15 (PR #113), revision 4 2026-12-13 (PR #80), revision 3 2026-12-13, revision 2 2026-12-12 och
revision 1 2026-12-11.

**Input**: User description: "Webbplats för DJ Piggvar på djpiggvar.zappiamo.se där besökaren får ett
prisförslag direkt utifrån eventtyp, datum, längd, plats och tillval, kan skicka en
bokningsförfrågan med mejlbekräftelse, och där sajten är lätt att hitta för både sökmotorer och
AI-assistenter."

**Revision 2**: "Innehållet på sajten ska vara redigerbart på ett enkelt sätt med ett CMS. DJ:arna
ska kunna redigera sina CV-sidor, och det ska vara enkelt att lägga upp och ändra innehåll.
Sajten ska ha integrationer med sociala medier och annat som är intressant för en
DJ-verksamhet."

## Revisionshistorik

| Revision | Datum | Ändring |
|----------|-------|---------|
| 1 | 2026-12-11 | Första godkända versionen: prisförslag, bokningsförfrågan, hittbarhet |
| 2 | 2026-12-12 | Redigerbart innehåll i ett headless CMS (US4), en sida per DJ, musik, omdömen och sociala länkar (US5). Nya krav FR-026–FR-040, SC-009–SC-010. Ändrade FR-020, FR-021, FR-024, SC-007 och antaganden. Instagramflödet (FR-038) skjuts upp eftersom DJ Piggvar inte har något Instagramkonto än. Företagsuppgifter för Zappiamo AB, innehåll på integritetssidan och faktureringsuppgifter för företagskunder (FR-041–FR-045, ändrad FR-012 och FR-016, US2-8, US3-5). Efter en jämförelse med konkurrenterna ([benchmark.md](./benchmark.md)) tillkommer sidor per område, krav på ämnen för vanliga frågor, bokningsvillkor, svarstid, beskrivning av utrustningen, verifierbara siffror, datering och anmälan till sökmotorer (FR-046–FR-053, US3-6–US3-8, ändrade FR-020, FR-034, SC-008, nytt SC-011) |
| 3 | 2026-12-13 | Ägarens beslut i issue #43: grundpaketet kostar 3 200 kr och extra timme 800 kr exkl. moms (ändrade FR-002, FR-003 och beloppen i US1-1–US1-7). Sidfoten länkar bara till områdessidorna för Östergötland och Göteborgsregionen (ändrad FR-046). Prismodellen listar inte tillvalen, eftersom kalkylatorn visar dem med pris (förtydligad FR-022). Knappen heter "Skicka bokningsförfrågan" när förfrågan finns (ny FR-055) |
| 4 | 2026-12-13 | Ägarens beslut om omsändning: en förfrågan som skickas igen inom 10 minuter med samma e-post och samma event ger en fråga om besökaren vill skicka den också, i stället för att tyst registreras som en dubblett. En rättelse av till exempel telefon, kundtyp eller fakturering kunde annars försvinna (ny FR-056 och US2-9, ändrat kantfall om dubbletter) |
| 5 | 2026-12-15 | Ägarens beslut om bekräftelsen: den har DJ Piggvars logotyp och en länk till Pris och boka med eventets uppgifter ifyllda, så att besökaren kan ändra och skicka en ny förfrågan. Pris och boka fyller i kalkylatorn från länken (ändrad FR-016, ny FR-057, US2-10 och US2-11, nytt kantfall om länken) |
| 6 | 2026-12-17 | Ägarens beslut i issue #125: obligatoriska fält i formuläret på Pris och boka märks med * och en förklaring överst, och "(valfritt)" tas bort (ändrad FR-012, ny US2-12). Varje länk på sajten och i mejlen har minst 4,5:1 i kontrast mot sin bakgrund i båda temana (WCAG AA), och länkar i löptext är understrukna. Hopplänken syns när den har fokus (ny FR-058, US3-9 och US3-10) |
| 7 | 2026-12-18 | Ägarens beslut i issue #125: när skriptet flyttar fokus till rubriken i nästa steg eller till kvittot på Pris och boka syns fokusringen där, för en besökare som använder tangentbordet. Hopplänkens mål, sidans innehåll, får ingen ring (ändrad FR-058, ny US3-11) |
| 8 | 2026-12-18 | Ägarens beslut efter demon av bokningen: tillvalet rökmaskin utan pris (ändrad FR-004, ny US1-13), svarstiden "oftast inom 1–3 dagar" (ändrad FR-049), ingen förvald eventtyp på Pris och boka (ny US1-11), text och foto för tillvalen i kalkylatorn (US1-12, FR-050) och webbläsarens bakåtknapp i formulärets steg (ny US2-13). Besluten står i research R40 |
| 9 | 2026-12-19 | Ägarens beslut efter testbokningen i produktion: DJ:ns svar citerar DJ-mejlet, så kunden läser det. Märkningen för pris som saknas skrivs för kunden, i rutan och i ämnet (ändrad US2-4 och FR-015), och DJ-mejlet är ett original att citera, med en rubrik och utan ord som bara är för DJ:n (ny US2-14, ändrad FR-015). Besluten står i research R41 |
| 10 | 2026-12-21 | Ägarens beslut i PR #152: fri text i innehållet får nämna tillvalen och vad grundpaketet innehåller, men inga belopp, antal timmar eller andra uppgifter som räknas fram ur prisreglerna (ändrad FR-032 och kantfallet om pris i fri text). Beslutet står i research R50 |
| 11 | 2026-12-21 | Ägarens beslut om ett tak för bekräftelsemejlen (T311): högst 30 bekräftelser per dygn för hela sajten. En förfrågan över taket sparas och DJ Piggvar får sitt mejl, men besökaren får ingen bekräftelse via mejl och ser det på skärmen. DJ-mejlet säger att bekräftelsen inte skickades, och ett larm går när taket nås (ny FR-059 och US2-15). Beslutet står i research R51 |
| 12 | 2026-12-21 | Ägarens beslut i issue #18: DJ till klubb har inga tillval, eftersom klubben har egen utrustning. Grundpaketet för klubb är DJ och 4 timmars spelning utan DJ-bänk för samma pris, och resan kostar 500 kr exkl. moms utanför Linköpings, Göteborgs och Mölndals kommun inom prisområdena (ändrade FR-002, FR-003, FR-006, FR-007 och FR-022, ny FR-060, US1-14–US1-18 och US2-16). Besluten står i research R52 |
| 13 | 2026-12-22 | Ägarens beslut i dialogen om skiva B (T335, T336, T338): Vanliga frågor besvarar också gästernas önskelåtar, ljus och ljud och hur DJ:n läser av publiken (ändrad FR-047, benchmark mot partystockholm.se). Platshållaren `{pris:timmar}` ger grundpaketets timmar, och ett tillval utan pris ger texten för pris på förfrågan, med liten bokstav mitt i meningen (FR-032, research R26) |
| 14 | 2026-12-22 | Ägarens beslut i dialogen om T142: på en skärm smalare än 720 px ligger huvudmenyn bakom en menyknapp som fungerar utan JavaScript, och knappen till prisräknaren syns hela tiden (ny US3-12). Menyknappens text är "Meny" |
| 15 | 2026-12-23 | Ägarens beslut efter textgranskningen av #182 (research R54 punkt 9–11): Bokningsvillkor tar upp musiklicenser från Stim och SAMI, som kunden eller den som kunden hyr lokalen av ansvarar för och betalar (ändrad FR-048). Områdessidorna blir två, Linköping och Östergötland på en sida och Göteborgsregionen (ändrad FR-046 och US3-6) |
| 16 | 2026-12-23 | Ägarens beslut i dialogen om skivan med startsidan: grundpaketet och tillvalen beskrivs på en egen sida, Utrustning (`/utrustning/`), som huvudmenyn länkar till (ändrade FR-020 och FR-050, ny US3-13). Beslutet står i research R55 |
| 17 | 2026-12-30 | Ägarens beslut i issue #211: sajtens adress blir djpiggvar.se, och www.djpiggvar.se och djpiggvar.zappiamo.se omdirigeras dit. Mejlen skickas från boka@djpiggvar.se, och DJ Piggvars mejl går dit (ny US6 och FR-061, ändrade FR-015, FR-016, FR-025, US2, US2-14 och antagandena om e-post och DNS). Bytet görs i fyra steg, så den gamla adressen gäller tills varje steg är driftsatt. Besluten står i research R62 |
| 18 | 2026-12-31 | Ägarens beslut i issue #260: årtalet i datumfältet har högst fyra siffror, så att besökaren kan skriva hela datumet i en följd. Fältet får den fasta gränsen 9999-12-31, och regeln om högst 24 månader framåt kontrolleras som tidigare (ny US1-19) |
| 19 | 2027-01-01 | Ägarens beslut i issue #241: sajten flyttas till CloudFronts plan med fast pris, nivån Free, så att en attack inte ger en räkning. Budgetlarmet räknas före krediterna, och sidan för en adress som inte finns får AWS färdiga säkerhetshuvuden (ny US7 och FR-062). Besluten står i research R63 |
| 20 | 2027-01-01 | Ägarens beslut i issue #241: den gamla adressen djpiggvar.zappiamo.se läggs ner i stället för att omdirigeras. Det finns inga kunder, sökmotorerna har den nya adressen, och den gamla är inte spridd. www.djpiggvar.se omdirigeras som förut (ändrade US6-2, US6-3, US7-5 och FR-061, research R62 och R63) |
| 21 | 2027-01-01 | Ägarens beslut i issue #241: en trafikvakt larmar vid ovanligt mycket trafik och stänger sajten automatiskt vid en attack. Den ersätter CloudFronts plan med fast pris, som AWS-projektets regler inte tillåter (ändrade US7-4, US7-5 och FR-062, nya US7-6 till US7-10, research R63) |
| 22 | 2027-01-02 | Ägarens beslut efter T137: startsidan har inget prisavsnitt. Prismodellen står på Pris och boka (ändrad FR-022, research R64) |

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
   **When** prisförslaget visas, **Then** totalsumman är 4 000 kr inkl. moms (varav moms 800 kr).
2. **Given** 5 timmar, toppar och baslåda, postnummer i Linköpings kommun, **When** prisförslaget
   visas, **Then** raderna är grundpaket 4 000 kr, 2 extra timmar 2 000 kr, toppar 1 250 kr,
   baslåda 625 kr och totalsumman 7 875 kr inkl. moms.
3. **Given** 3 timmar, inga tillval och postnummer i Norrköpings kommun, **When** prisförslaget
   visas, **Then** en reserad "Resa inom Östergötland" på 1 250 kr ingår och totalsumman är
   5 250 kr.
4. **Given** 4 timmar, inga tillval och postnummer i Mölndals kommun (Göteborgsregionen),
   **When** prisförslaget visas, **Then** resekostnaden är 0 kr och totalsumman är 5 000 kr.
5. **Given** 3 timmar, toppar och postnummer i Göteborgs kommun, **When** prisförslaget visas,
   **Then** en reserad "Frakt av utrustning till Göteborgsregionen" på 2 500 kr ingår och
   totalsumman är 7 750 kr.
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
11. *(Ny i revision 8.)* **Given** besökaren öppnar Pris och boka direkt, utan en eventsida
    eller en länk med eventtyp, **When** kalkylatorn visas, med eller utan JavaScript, **Then**
    är ingen eventtyp vald och listan visar en tom rad. **When** besökaren begär ett prisförslag
    utan att välja eventtyp, **Then** visas ett felmeddelande vid fältet och inget prisförslag.
    Från en eventsida är eventtypen fortfarande förvald (US3).
12. *(Ny i revision 8.)* **Given** ett tillval har en beskrivning och ett foto i
    redigeringsverktyget, **When** kalkylatorn visas, **Then** visas beskrivningen och fotot vid
    tillvalet. Ett tillval utan foto visar bara beskrivningen (FR-050).
13. *(Ny i revision 8.)* **Given** besökaren väljer rökmaskin, **When** prisförslaget visas,
    **Then** raden visar "Rökmaskin – pris lämnas i vårt svar" och totalsumman är märkt
    "exklusive rökmaskin". Väljs också silent disco är totalsumman märkt med båda.
14. *(Ny i revision 12.)* **Given** besökaren väljer eventtypen klubb, 4 timmar och postnummer
    i Linköpings kommun, **When** prisförslaget visas, **Then** visas inga tillval, grundpaketet
    är DJ och 4 timmars spelning utan DJ-bänk, och totalsumman är 4 000 kr inkl. moms (varav
    moms 800 kr) (FR-060).
15. *(Ny i revision 12.)* **Given** klubb, 5 timmar och postnummer i Kungsbacka kommun
    (Göteborgsregionen), **When** prisförslaget visas, **Then** raderna är grundpaket 4 000 kr,
    1 extra timme 1 000 kr och resa 625 kr, och totalsumman är 5 625 kr inkl. moms (FR-060).
16. *(Ny i revision 12.)* **Given** klubb, 3 timmar och postnummer i Mölndals kommun, **When**
    prisförslaget visas, **Then** resekostnaden är 0 kr och totalsumman är 4 000 kr inkl. moms,
    samma som för 4 timmar. Samma sak gäller Göteborgs kommun (FR-060).
17. *(Ny i revision 12.)* **Given** klubb och postnummer i Stockholms kommun, **When**
    prisförslaget visas, **Then** ingen resekostnad anges i kronor, raden visar
    "Resekostnad lämnas i vårt svar" och totalsumman är märkt "exklusive resa", som i US1-6.
18. *(Ny i revision 12.)* **Given** besökaren har valt toppar och discoljus, **When** hen byter
    eventtyp till klubb, **Then** tas tillvalen bort och visas inte, och prisförslaget har inga
    tillvalsrader. Utan JavaScript visas tillvalen i formuläret, men prisförslaget och
    förfrågan räknas utan dem när eventtypen är klubb (FR-060).
19. *(Ny i revision 18.)* **Given** en webbläsare som visar datumet som `åååå-mm-dd` och
    markören på året i datumfältet, **When** besökaren skriver `20270614` siffra för siffra,
    **Then** går markören vidare till månaden efter årtalets fyra siffror och sedan till dagen,
    och datumet blir 2027-06-14.

---

### User Story 2 - Skicka bokningsförfrågan (Priority: P2)

Besökaren som har fått ett prisförslag fyller i kontaktuppgifter och skickar en bokningsförfrågan.
Besökaren får en bekräftelse på skärmen och via mejl om att förfrågan har tagits emot. DJ Piggvar
får förfrågan med prisförslaget via mejl till boka@djpiggvar.se och svarar själva om de kan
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
4. **Given** förfrågan innehåller ett tillval utan pris (silent disco eller rökmaskin) eller en
   plats utanför prisområdena, **When** DJ Piggvar får mejlet, **Then** står det överst i
   mejlet, under rubriken (US2-14), "Priset är inte komplett. DJ Piggvar sätter pris på det här
   i svaret:" med en rad för varje del som saknar pris ("Resa (platsen ligger utanför
   prisområdena)", "Silent disco", "Rökmaskin"), och ämnet börjar med "[Pris kompletteras i svaret]". Texten är skriven så att
   kunden förstår den när DJ:ns svar citerar mejlet. *(Ändrad i revision 9.)*
5. **Given** ett obligatoriskt fält saknas eller e-postadressen är ogiltig, **When** besökaren
   skickar, **Then** markeras felet vid fältet och inget skickas.
6. **Given** mejlutskicket misslyckas tillfälligt, **When** förfrågan skickas, **Then** är förfrågan
   ändå sparad, besökaren får bekräftelsen på skärmen, och utskicket görs om eller larmar.
7. **Given** ett automatiserat spamutskick, **When** det skickas, **Then** avvisas det utan att
   något mejl skickas.
8. **Given** besökaren väljer företag, **When** organisationsnummer eller fakturaadress saknas,
   eller organisationsnumret är ogiltigt, **Then** markeras felet vid fältet och inget skickas.
   **Given** giltiga uppgifter, **When** förfrågan skickas, **Then** innehåller mejlet till DJ
   Piggvar företagsnamn, organisationsnummer, fakturaadress och fakturareferens.
9. *(Ny i revision 4.)* **Given** besökaren har skickat en förfrågan, **When** hen inom 10
   minuter skickar en förfrågan med samma e-post och samma event (datum, starttid, timmar,
   postnummer och tillval), med eller utan ändringar i övriga fält, **Then** sparas inget, och
   besökaren får frågan om hen vill skicka den här förfrågan också, med referensnumret och tiden
   för den första. **When** besökaren svarar ja, **Then** sparas en ny förfrågan med ett nytt
   referensnummer och båda mejlen skickas. **When** besökaren svarar nej, **Then** sparas inget,
   inga mejl skickas och besökaren ser att den första förfrågan gäller. Utan JavaScript är
   sidan med frågan själv beskedet: den säger att den första förfrågan, med referensnummer och
   tid, gäller om besökaren inte svarar ja.
10. *(Ny i revision 5.)* **Given** en förfrågan har skickats, **When** besökaren läser
    bekräftelsemejlet, **Then** visar HTML-delen DJ Piggvars logotyp utan att något hämtas
    utifrån, och båda delarna har länken "Ändra och skicka en ny förfrågan" till Pris och boka
    med eventtyp, datum, starttid, timmar, postnummer och tillval från förfrågan men inga
    personuppgifter.
11. *(Ny i revision 5.)* **Given** länken i bekräftelsemejlet, **When** besökaren öppnar den
    med JavaScript påslaget, **Then** är kalkylatorn ifylld med eventets uppgifter och visar
    samma prisförslag som förfrågan, så länge prisreglerna inte har ändrats. Ett värde i länken
    som inte är giltigt lämnas tomt eller på sitt förval, och övriga värden fylls i.
12. *(Ny i revision 6.)* **Given** formuläret på Pris och boka, **When** det visas, med eller
    utan JavaScript, **Then** har varje obligatoriskt fält i kalkylatorn och i förfrågan, och
    godkännandet av personuppgifter, en * efter etiketten, och överst i formuläret står "Fält
    med * måste fyllas i". De valfria fälten har ingen markering. En skärmläsare säger att
    fältet är obligatoriskt men läser inte upp stjärnan.
13. *(Ny i revision 8.)* **Given** besökaren har gått vidare till ett senare steg i formuläret
    på Pris och boka med JavaScript påslaget, **When** besökaren trycker på webbläsarens
    bakåtknapp, **Then** visas det föregående steget med de ifyllda värdena kvar, som när
    knappen *Tillbaka* används. Webbläsarens framåtknapp går till steget igen. Utan JavaScript
    visas alla steg på samma sida, så där finns inga steg att gå tillbaka mellan.
14. *(Ny i revision 9.)* **Given** DJ Piggvar svarar på DJ-mejlet och svaret citerar det,
    **When** kunden läser svaret, **Then** börjar det citerade mejlet med rubriken "Förfrågan
    DP-7K3M9Q som den skickades via djpiggvar.se", och texten har inga ord som bara är
    för DJ:n: resezonen står som "Prisområde", besökarens meddelande står under "Meddelande"
    och prisreglernas version står som "Priset räknat enligt prisreglerna version X". Rubriken
    visar var förfrågan slutar och dialogen börjar i tråden.
15. *(Ny i revision 11.)* **Given** 30 förfrågningar har sparats under samma dygn, **When**
    ytterligare en giltig förfrågan skickas samma dygn, **Then** sparas den, och besökaren ser
    referensnumret och texten "Förfrågan är skickad, men vi kan inte skicka någon bekräftelse
    via mejl just nu. Spara referensnumret. DJ Piggvar svarar som vanligt." Besökaren får inget
    mejl. DJ Piggvar får sitt mejl, och det har raden "Ingen bekräftelse skickades till kunden,
    eftersom taket för bekräftelsemejl per dygn var nått." Ett larm går till driften. Nästa dygn
    får besökarna bekräftelser igen.
16. *(Ny i revision 12.)* **Given** en förfrågan med eventtypen klubb som ändå innehåller
    tillval, till exempel skickad utan JavaScript eller ändrad i webbläsaren, **When** den tas
    emot, **Then** sparas och mejlas den utan tillval, med priset räknat för klubb på servern,
    och båda mejlen har samma belopp som prisförslaget för klubb (FR-060).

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
   inga fel. Verksamheten beskrivs med tjänster, serviceområde och priser, FAQ-sidan som
   frågor och svar, och varje DJ-sida som en person som är knuten till verksamheten.
3. **Given** sajten är publicerad, **When** `/llms.txt` hämtas, **Then** sammanfattar den
   verksamheten, tjänsterna, prisreglerna, serviceområdet och DJ:arna och länkar till alla sidor.
4. **Given** varje eventtyp (bröllop, företagsfest, födelsedag, student, klubb, privatfest),
   **When** besökaren navigerar, **Then** finns en egen sida med anpassad text och en länk till
   kalkylatorn med eventtypen förvald.
5. **Given** vilken sida som helst, **When** besökaren läser sidfoten, **Then** framgår att DJ
   Piggvar drivs av Zappiamo AB, med organisationsnummer och en länk till Kontakt, där alla
   företags- och faktureringsuppgifter finns.
6. **Given** sidan för ett område (till exempel Linköping och Östergötland), **When** den läses, **Then** visar
   den resekostnaden till området, ett prisexempel inklusive moms som stämmer med kalkylatorn,
   och text och omdömen som gäller området.
7. **Given** sidan Vanliga frågor, **When** den läses, **Then** besvaras varje ämne i FR-047.
8. **Given** en ny eller ändrad sida har publicerats, **When** publiceringen är klar, **Then**
   har sökmotorerna fått besked om ändringen, och sidan visar när den senast uppdaterades.
9. *(Ny i revision 6.)* **Given** vilken sida som helst eller bekräftelsemejlet, **When** en
   länk visas, **Then** har länktexten minst 4,5:1 i kontrast mot bakgrunden den står på, i
   temat sidan eller mejlet visas i, och en länk i löptext är understruken.
10. *(Ny i revision 6.)* **Given** en besökare som använder tangentbordet, **When** besökaren
   trycker Tab första gången på en sida, **Then** syns länken "Hoppa till innehållet" med
   fokusringen, och Enter flyttar fokus till sidans innehåll.
11. *(Ny i revision 7.)* **Given** en besökare som använder tangentbordet på Pris och boka,
   **When** besökaren går till nästa steg med Fortsätt eller skickar förfrågan, **Then** har
   rubriken i det nya steget, eller kvittot, fokus och syns med fokusringen.
12. *(Ny i revision 14.)* **Given** vilken sida som helst på en skärm smalare än 720 px,
   **When** besökaren öppnar menyknappen, även utan JavaScript, **Then** visas länkarna till
   alla sidor i huvudmenyn, och knappen till prisräknaren syns hela tiden.
13. *(Ny i revision 16.)* **Given** sidan Utrustning, **When** den läses, **Then** beskrivs
   grundpaketet och varje tillval med text, foto när det finns, och pris inklusive moms från
   prisreglerna, i samma ordning som i kalkylatorn. Ett tillval utan pris visar att priset
   lämnas på förfrågan.

---

### User Story 4 - Redigera innehållet och DJ-sidorna (Priority: P4)

En redigerare, till exempel ägaren eller en av DJ:arna, loggar in i ett webbaserat
redigeringsverktyg och ändrar texter, bilder, vanliga frågor, omdömen eller en DJ-sida. Hen
sparar utkast och publicerar när det är klart. Ändringen syns på sajten efter några minuter,
utan att någon behöver röra koden.

**Why this priority**: Gör att innehållet kan hållas aktuellt och växa utan utvecklare. Det
förutsätter sidorna i US3, men P1–P3 kan lanseras med innehåll som läggs in vid lanseringen.

**Independent Test**: Logga in som redigerare, ändra en DJ-sida och publicera. Kontrollera att
ändringen syns på sajten inom 10 minuter och att ett utkast inte syns.

**Acceptance Scenarios**:

1. **Given** en inloggad redigerare, **When** hen ändrar texten på en DJ-sida och publicerar,
   **Then** syns ändringen på sajten inom 10 minuter.
2. **Given** en redigerare sparar en ändring som utkast, **When** sajten visas, **Then** syns
   inte ändringen.
3. **Given** en redigerare laddar upp ett foto, **When** hen försöker publicera utan
   alternativtext, **Then** går det inte. Med alternativtext visas fotot i en storlek och ett
   format som är anpassade för snabb visning.
4. **Given** en redigerare lägger till en ny DJ och publicerar, **When** sajten har
   uppdaterats, **Then** finns en ny DJ-sida, och DJ:n finns med på Om oss, i sitemap, i
   `llms.txt` och i den strukturerade datan.
5. **Given** publicerat innehåll som inte klarar sajtens kontroller, till exempel ett tomt
   obligatoriskt fält, **When** sajten ska uppdateras, **Then** ligger den föregående versionen
   kvar, och redigeraren och ägaren får besked om vad som är fel.
6. **Given** en person som inte längre ska redigera, **When** ägaren tar bort personens
   åtkomst, **Then** kan personen inte logga in och ändra något.
7. **Given** en DJ-sida avpubliceras, **When** någon besöker dess adress, **Then** leds
   besökaren till Om oss.
8. **Given** redigeringsverktyget inte går att nå, **When** en besökare använder sajten,
   **Then** fungerar sajten, kalkylatorn och bokningsförfrågan som vanligt.

---

### User Story 5 - Lyssna på DJ:arna och se vad de gör (Priority: P5)

En besökare som vill veta mer om en DJ läser DJ-sidan, lyssnar på en mix, följer länkar till
DJ:ns sociala medier och läser omdömen från tidigare kunder.

**Why this priority**: Bygger förtroende och skiljer DJ Piggvar från konkurrenter, men sajten
fungerar och säljer utan det.

**Independent Test**: Öppna en DJ-sida och startsidan med nätverksövervakning. Kontrollera att
inget anrop görs till en annan tjänst förrän besökaren klickar på Spela, och att omdömen visas.

**Acceptance Scenarios**:

1. **Given** en DJ-sida med länkar till sociala medier, **When** den visas, **Then** finns
   länkarna med tjänstens namn, och de beskrivs också i den strukturerade datan.
2. **Given** en DJ-sida med en mix från SoundCloud, Mixcloud eller Spotify, **When** sidan
   laddas, **Then** visas mixens titel och en Spela-knapp, och sidan har inte kontaktat
   musiktjänsten. **When** besökaren klickar på Spela, **Then** laddas tjänstens spelare och
   mixen spelas. Det framgår före klicket att innehållet kommer från den tjänsten.
3. **Given** vilken sida som helst, **When** den har laddats och besökaren inte har klickat på
   något, **Then** har webbläsaren inte kontaktat någon annan värd än sajten.
4. **Given** ett omdöme med text, namn, eventtyp, datum och källa, **When** det publiceras,
   **Then** visas det på startsidan och på sidan för eventtypen. **Given** ett omdöme utan
   källa eller datum, **When** redigeraren försöker publicera, **Then** går det inte.

---

### User Story 6 - Nå DJ Piggvar på djpiggvar.se (Priority: P4)

En besökare når sajten på djpiggvar.se och får mejl från samma domän. Den som skriver
www.djpiggvar.se kommer till samma sida på djpiggvar.se. Den gamla adressen
djpiggvar.zappiamo.se är nedlagd *(revision 20)*.

**Why this priority**: En egen adress är lättare att minnas och ger mer förtroende än en
underdomän till bolaget. Den är bäst att byta tidigt, innan sökmotorer och kunder har lärt sig
den gamla. Sajten fungerar utan bytet.

**Independent Test**: Öppna en sida på djpiggvar.se och samma sida på www.djpiggvar.se. Skicka
en förfrågan, kontrollera avsändaren i mejlen och svara på bekräftelsen.

**Acceptance Scenarios**:

1. **Given** adressen `https://djpiggvar.se`, **When** besökaren öppnar en sida där, **Then**
   visas sidan från den adressen. **When** besökaren använder HTTP, **Then** leder sajten till
   HTTPS.
2. **Given** en länk till en sida på `www.djpiggvar.se`, med eller utan frågesträng, **When**
   besökaren följer den, **Then** leder en permanent omdirigering (301) till samma sida på
   `https://djpiggvar.se`, med sökvägen och frågesträngen kvar.
3. **Given** ett svar från formuläret utan JavaScript som visas på `www.djpiggvar.se`, **When**
   besökaren räknar ut ett pris eller skickar förfrågan därifrån, **Then** fungerar det som vanligt,
   svaret visas med sidans stil, och ingen förfrågan går förlorad.
4. **Given** den driftsatta sajten efter bytet, **When** en sökmotor eller AI-assistent läser
   den, **Then** har kanoniska adresser, Open Graph, den strukturerade datan, sitemap,
   `robots.txt`, `llms.txt` och anmälan till IndexNow bara adresser på `https://djpiggvar.se`.
5. **Given** en skickad förfrågan, **When** mejlen skickas, **Then** har båda mejlen avsändaren
   `boka@djpiggvar.se`, DJ Piggvars mejl går till samma adress, och länkarna i dem går till
   `https://djpiggvar.se`.
6. **Given** bekräftelsen i besökarens inkorg, **When** besökaren svarar på den, **Then** kommer
   svaret fram till DJ Piggvar, och mejlet har godkänd DKIM och DMARC för djpiggvar.se. Ett svar
   på ett äldre mejl till `djpiggvar@zappiamo.se` kommer också fram. *(Kontrolleras för hand i
   produktion, inget automatiskt test.)*

---

### User Story 7 - Hålla kostnaden nere vid en attack (Priority: P4)

Ägaren får ett mejl när sajten får ovanligt mycket trafik. Blir det så mycket att det bara kan
vara en attack stängs sajten automatiskt, tills ägaren öppnar den igen.

**Why this priority**: Kostnaden för trafiken har inget tak, och en attack på natten kan hinna
förbruka projektets krediter innan någon ser det. Sajten fungerar utan skyddet så länge ingen
attackerar den.

**Independent Test**: Kör trafikvakten med trafik under, vid och över varje gräns och kontrollera
vad som stängs och vad mejlen säger. Pröva i driften att ett larm kommer fram.

Trafiken räknas för produktionen och testmiljön ihop. En gräns är nådd när trafiken är lika med
eller över den.

**Acceptance Scenarios**:

1. **Given** krediter kvar i AWS-projektet, **When** månadens förbrukning passerar 80 % eller 100 %
   av 5 USD, **Then** får ägaren ett mejl, eftersom förbrukningen räknas före krediterna.
2. **Given** en sida eller ett svar från API:t, också ett fel från API:t, **When** besökaren hämtar
   det, **Then** har svaret säkerhetshuvudena i `contracts/sajt.md`. På sidan för en adress som inte
   finns gäller de huvuden som kontraktet anger för den.
3. **Given** en avsändare som har nått gränsen för antal förfrågningar (FR-018), **When** samma
   avsändare skickar en förfrågan till med en påhittad IP-adress i anropets headers, **Then** stoppas
   den också.
4. **Given** färre än 10 000 anrop och mindre än 2 GB den senaste timmen, och färre än 300 000
   anrop och mindre än 30 GB det senaste dygnet, **When** trafikvakten kontrollerar trafiken,
   **Then** fortsätter sajten som vanligt och inget mejl skickas.
5. **Given** minst 10 000 anrop eller minst 2 GB den senaste timmen, men ingen gräns för stopp är
   nådd, **When** trafikvakten kontrollerar trafiken, **Then** får ägaren ett mejl och sajten är
   fortfarande öppen. Fortsätter trafiken på samma nivå kommer inget nytt mejl vid varje kontroll.
6. **Given** minst 50 000 anrop eller minst 20 GB den senaste timmen, **When** trafikvakten
   kontrollerar trafiken, **Then** stängs både produktionen och testmiljön, och ägaren får ett mejl
   som säger vilken gräns som nåddes och hur sajten öppnas igen.
7. **Given** minst 300 000 anrop eller minst 30 GB det senaste dygnet, men ingen gräns för stopp
   den senaste timmen är nådd, **When** trafikvakten kontrollerar trafiken, **Then** stängs sajten
   på samma sätt som i scenario 6.
8. **Given** en sajt som trafikvakten har stängt, **When** ägaren har öppnat den och trafiken
   därefter är normal, **Then** förblir den öppen, även om dygnets trafik före öppnandet var över
   gränsen, och även om den andra sajten fortfarande är stängd.
9. **Given** att den ena av produktionen och testmiljön inte går att stänga, **When** en gräns för
   stopp är nådd, **Then** stängs den andra ändå, och mejlet säger vilken som fortfarande är öppen.
10. **Given** att trafikvakten inte har kontrollerat trafiken på 30 minuter, **When** tiden har
    gått, **Then** får ägaren ett mejl om det.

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
- Besökaren skickar samma förfrågan två gånger, till exempel genom dubbelklick: med JavaScript
  inaktiveras knappen efter första klicket, så bara en förfrågan skickas. En omsändning inom 10
  minuter, till exempel efter att besökaren har backat och rättat något, ger frågan i FR-056.
  *(Ändrat i revision 4: tidigare registrerades bara en förfrågan, utan att besökaren
  tillfrågades, och en rättelse kunde försvinna.)*
- Besökaren dubbelklickar på "Ja, skicka den här också" utan JavaScript: bara en ny förfrågan
  sparas. Det andra klicket får frågan igen, nu om den nyss sparade förfrågan (research R5).
- Besökaren följer länken i bekräftelsen och skickar en ny förfrågan inom 10 minuter: länken
  fyller i just de fält som FR-056 jämför, så med samma e-post får besökaren frågan i FR-056.
  Det är väntat när besökaren bara har ändrat till exempel fritext eller antal gäster.
  *(Ny i revision 5.)*
- Två redigerare ändrar samma innehåll samtidigt: ingen ändring får försvinna utan att
  redigeraren märker det.
- En redigerare skriver ett pris i en fri text som inte stämmer med prisreglerna: sajten kan
  inte upptäcka det. Därför genereras alla prisuppgifter från prisreglerna (FR-032), och
  redigeringsinstruktionen säger att priser inte skrivs i fri text. Detsamma gäller antal
  timmar, till exempel hur många timmar grundpaketet har. Tillvalen och grundpaketets innehåll
  får nämnas, eftersom texten inte blir fel av en prisändring. *(Ändrad i revision 10.)*
- En DJ saknar foto: designsystemets vinylplatshållare visas.
- En mixlänk slutar fungera hos musiktjänsten: sajten visar fortfarande titeln, och felet syns
  först när besökaren klickar på Spela. Det är godtagbart i den här versionen.
- Många publiceringar i snabb följd: sajten uppdateras med den senaste versionen, och ingen
  publicering hoppas över utan att den senare versionen innehåller den.

## Requirements *(mandatory)*

### Functional Requirements

**Prisberäkning**

- **FR-001**: Systemet MÅSTE beräkna ett prisförslag utifrån eventtyp, datum, starttid, antal
  timmar, postnummer och valda tillval.
- **FR-002**: Grundpaketet MÅSTE kosta 3 200 kr exkl. moms och omfatta DJ, DJ-bänk och 3 timmars
  spelning. Kunden väljer inte DJ-bänk. För klubb omfattar grundpaketet DJ och 4 timmars
  spelning, utan DJ-bänk, för samma pris (FR-060). *(Ändrat i revision 12.)*
- **FR-003**: Varje timme utöver de som ingår i grundpaketet (3, för klubb 4) MÅSTE kosta 800 kr exkl. moms. Längden anges i hela timmar,
  minst 3 och högst 12. Önskemål om längre spelning anges i fritextfältet och prissätts i DJ
  Piggvars svar.
- **FR-004**: Följande tillval MÅSTE finnas, med pris exkl. moms: toppar 1 000 kr, baslåda 500 kr,
  discoljus 500 kr, stroboskop 500 kr, trådlös mikrofon och mygga (ett paket) 500 kr,
  fyrkanalsmixer 500 kr, samt silent disco och rökmaskin utan pris. Rökmaskinen hyrs in och
  bekräftas i DJ Piggvars svar. *(Rökmaskin ny i revision 8.)*
- **FR-005**: Baslåda MÅSTE kräva toppar.
- **FR-006**: Eventtyp, veckodag och datum MÅSTE inte påverka priset, utom för klubb (FR-060).
  *(Ändrat i revision 12.)*
- **FR-007**: Resekostnad MÅSTE bestämmas av vilken kommun postnumret tillhör:
  - Linköpings kommun: 0 kr.
  - Övriga kommuner i Östergötlands län: 1 000 kr exkl. moms.
  - Kommuner i Göteborgsregionen (Ale, Alingsås, Göteborg, Härryda, Kungsbacka, Kungälv,
    Lerum, Lilla Edet, Mölndal, Partille, Stenungsund, Tjörn, Öckerö): 0 kr om inga tillval är
    valda, annars 2 000 kr exkl. moms för frakt av utrustning. Extra timmar räknas inte som
    tillval.
  - Alla andra platser: ingen resekostnad anges, och prisförslaget märks "exklusive resa".
  - För klubb gäller resekostnaden i FR-060. *(Revision 12.)*
- **FR-008**: Alla priser MÅSTE visas inklusive 25 % moms, med momsbeloppet specificerat.
  Beloppen avrundas till hela kronor.
- **FR-009**: Prisförslaget MÅSTE visas som rader: grundpaket, extra timmar, varje tillval, resa,
  moms och totalsumma. I Linköpings kommun visas ingen resarad. *(Förtydligat 2026-12-12.)* Det MÅSTE framgå att prisförslaget inte är bindande förrän DJ Piggvar har
  bekräftat.
- **FR-010**: Prisförslaget MÅSTE uppdateras direkt när besökaren ändrar ett val, utan att sidan
  laddas om.
- **FR-011**: Priser, tillval, moms och zoner MÅSTE kunna ändras genom att uppdatera en
  konfiguration, utan ändringar i programlogiken.

**Bokningsförfrågan**

- **FR-012**: Besökaren MÅSTE kunna skicka en bokningsförfrågan från prisförslaget med följande
  uppgifter: namn*, e-post*, telefon*, privat eller företag*, eventtyp*, datum*, starttid*,
  antal timmar*, eventadress* med postnummer*, ungefärligt antal gäster och fritext. Vid
  företag även företagsnamn*, organisationsnummer*, fakturaadress*, fakturareferens och
  e-postadress för faktura. Fält markerade med * är obligatoriska. Organisationsnumret MÅSTE
  kontrolleras så att det har rätt form och kontrollsiffra. *(Ändrad i revision 2:
  faktureringsuppgifter för företag.)* Formuläret MÅSTE visa samma markering för besökaren:
  en * efter etiketten på varje obligatoriskt fält, också kalkylatorns fält och godkännandet i
  FR-013, och texten "Fält med * måste fyllas i" överst i formuläret. Valfria fält får ingen
  markering. Stjärnan läses inte upp av en skärmläsare, som i stället får veta att fältet är
  obligatoriskt från fältet självt. Företagsfälten har alltid *, och med JavaScript blir de
  obligatoriska för skärmläsaren när besökaren väljer Företag. Utan JavaScript står texten
  "Fylls i om du bokar som företag" vid dem. *(Ändrad i revision 6, issue #125.)*
- **FR-013**: Besökaren MÅSTE godkänna hanteringen av personuppgifter innan förfrågan skickas,
  med en länk till integritetsinformationen.
- **FR-014**: Systemet MÅSTE räkna om priset vid inskick och använda det omräknade priset i
  mejlen och i lagringen.
- **FR-015**: Systemet MÅSTE skicka ett mejl till boka@djpiggvar.se med alla uppgifter,
  prisrader, referensnummer och, där det gäller, märkningen för pris som saknas (US2-4).
  Mejlet ska gå att besvara direkt till besökaren. Eftersom svaret citerar mejlet MÅSTE det
  vara skrivet för kunden också: en rubrik som säger att det är förfrågan som den skickades,
  och inga ord som bara är för DJ:n (US2-14). *(Ändrad i revision 9 och 17.)*
- **FR-016**: Systemet MÅSTE skicka ett bekräftelsemejl till besökaren från
  boka@djpiggvar.se med sammanfattning, referensnummer och tydlig information om att det är
  en förfrågan. Mejlet MÅSTE avslutas med företagsuppgifterna enligt FR-041. *(Ändrad i
  revision 2.)* Mejlet MÅSTE ha DJ Piggvars logotyp, inbäddad i mejlet, och en länk till Pris
  och boka med eventets uppgifter ifyllda enligt FR-057, utan personuppgifter i länken.
  *(Ändrad i revision 5 och 17.)*
- **FR-017**: Systemet MÅSTE spara varje förfrågan innan mejlen skickas, så att ingen förfrågan
  går förlorad om ett mejlutskick misslyckas. Misslyckade utskick MÅSTE göras om och, om de
  fortfarande misslyckas, larma.
- **FR-018**: Systemet MÅSTE avvisa automatiserade spamutskick och begränsa antalet förfrågningar
  per avsändare och tidsperiod.
- **FR-019**: Sparade förfrågningar MÅSTE raderas automatiskt 12 månader efter eventdatumet.
- **FR-059** *(ny 2026-12-21, revision 11)*: Systemet MÅSTE skicka högst 30 bekräftelsemejl
  per dygn, räknat för hela sajten. En förfrågan över taket MÅSTE ändå sparas och mejlas till
  DJ Piggvar, med en rad om att bekräftelsen inte skickades, och besökaren MÅSTE se på skärmen
  att ingen bekräftelse kommer via mejl (US2-15). Driften MÅSTE larmas när taket nås. Taket
  räknar bara förfrågningar som sparas, inte de som stoppas av FR-018 eller FR-056.

**Innehåll, hittbarhet och anpassningsbarhet**

- **FR-020**: Sajten MÅSTE ha sidorna Start, Pris och boka, en sida per eventtyp, en sida per
  område (FR-046), Utrustning (FR-050), Om oss och våra DJ:ar, en sida per DJ, Vanliga frågor,
  Bokningsvillkor, Kontakt och Integritet. *(Ändrad i revision 2 och 16.)*
- **FR-021**: Varje sida, även sidor som skapas i redigeringsverktyget, MÅSTE ha relevant
  strukturerad data, unik titel och beskrivning, och finnas med i sitemap och `llms.txt`.
  *(Ändrad i revision 2.)*
- **FR-022**: Serviceområdet (Linköping, Östergötland, Göteborgsregionen, övriga Sverige på
  förfrågan) och prismodellen MÅSTE beskrivas i klartext på sidan Pris och boka. Startsidan
  visar inte prismodellen. *(Revision 22, ägarens beslut 2027-01-02, research R64.)*
  Tillvalen och deras priser står i kalkylatorn och upprepas inte i prismodellen. *(Förtydligat
  2026-12-13.)* Prismodellen MÅSTE också beskriva klubbens villkor (FR-060): grundpaketet med
  dess timmar och innehåll, att inga tillval ingår, och resan per zon, med beloppen från
  prisreglerna. *(Revision 12, ägarens beslut 2026-12-22 i PR #164.)*
- **FR-023**: Sajtens utseende (färger, typsnitt, avstånd med mera) MÅSTE kunna bytas genom att
  ersätta designtokens, utan att sidor eller komponenter ändras.
- **FR-024**: Redaktionellt innehåll (FR-026) MÅSTE lagras med ett fält per språk. Övrig text,
  som knappar, felmeddelanden och mejltexter, MÅSTE ligga i språkfiler. Svenska är det enda
  publicerade språket i den här versionen, men strukturen MÅSTE tillåta att engelska läggs till
  utan omstrukturering. *(Ändrad i revision 2.)*
- **FR-025**: Sajten MÅSTE nås på djpiggvar.se via HTTPS. *(Ändrad i revision 17.)*

**Redigering av innehåll** *(ny i revision 2)*

- **FR-026**: Redaktionellt innehåll MÅSTE kunna skapas, ändras och tas bort i ett webbaserat
  redigeringsverktyg, utan teknisk kunskap och utan ändringar i koden. Redaktionellt innehåll
  är sidornas texter och bilder, eventtypsidorna, vanliga frågor, DJ-sidorna, omdömen och
  verksamhetens länkar till sociala medier.
- **FR-027**: Varje redigerare MÅSTE ha ett eget konto. Alla redigerare får ändra allt
  redaktionellt innehåll. Ägaren MÅSTE kunna lägga till och ta bort redigerare.
- **FR-028**: Ändringar MÅSTE kunna sparas som utkast utan att publiceras. Publicerade ändringar
  MÅSTE synas på sajten inom 10 minuter.
- **FR-029**: Publicerat innehåll MÅSTE klara samma kontroller av sajten som en kodändring
  (till exempel obligatoriska fält, strukturerad data, länkar och prestanda) innan det når
  sajten. Om kontrollerna inte går igenom MÅSTE föregående version ligga kvar, och redigeraren
  och ägaren MÅSTE få besked om vad som är fel. En kodändring MÅSTE kunna driftsättas också när
  det senaste innehållet inte klarar kontrollerna, med det senast fungerande innehållet
  (research R61).
- **FR-030**: Uppladdade bilder MÅSTE automatiskt anpassas i storlek och format för snabb
  visning. Varje bild MÅSTE ha en alternativtext innan den kan publiceras.
- **FR-031**: Sajten, kalkylatorn och bokningsförfrågan MÅSTE fungera även när
  redigeringsverktyget inte går att nå.
- **FR-032**: Priser, tillval, moms och zoner MÅSTE inte redigeras i redigeringsverktyget. De
  ändras enligt FR-011, så att varje prisändring testas. Alla prisuppgifter på sajten och i
  `llms.txt` MÅSTE genereras från prisreglerna. Prisuppgifter är belopp, antal timmar och
  andra värden som räknas fram ur prisreglerna. Fri text FÅR nämna tillvalen och vad
  grundpaketet innehåller (revision 10, research R50). I innehållet skrivs prisuppgifter som
  platshållare. Ett tillval utan pris ger texten "pris på förfrågan", med liten
  bokstav eftersom den står mitt i en mening (revision 13, research R26).
- **FR-033**: Besökarnas personuppgifter, till exempel bokningsförfrågningar, MÅSTE aldrig
  lagras i redigeringsverktyget.

**DJ-sidor** *(ny i revision 2)*

- **FR-034**: Varje DJ MÅSTE ha en egen sida med namn, foto, kort presentation, längre
  presentation (erfarenhet, typer av event och genrer), vilket år DJ:n började spela, länkar
  till sociala medier och mixar.
  Om oss MÅSTE visa alla publicerade DJ:ar med en länk till deras sida.
- **FR-035**: En DJ-sida MÅSTE inte visa tillgänglighet, eget pris eller bokning av en enskild
  DJ. Kunden bokar DJ Piggvar och kan önska en DJ i fritextfältet.

**Integrationer** *(ny i revision 2)*

- **FR-036**: Verksamheten och varje DJ MÅSTE kunna ha länkar till sociala medier och
  musiktjänster (till exempel Instagram, Facebook, TikTok, YouTube, SoundCloud, Mixcloud och
  Spotify). Länkarna visas med tjänstens namn och beskrivs i den strukturerade datan.
- **FR-037**: En DJ-sida MÅSTE kunna visa mixar och spellistor från SoundCloud, Mixcloud eller
  Spotify, som redigeraren anger med en länk. Spelaren MÅSTE laddas först när besökaren klickar
  på Spela. Före klicket MÅSTE det framgå vilken tjänst innehållet kommer från.
- **FR-038**: *Utgår i den här versionen.* Ett automatiskt flöde med inlägg från DJ Piggvars
  Instagramkonto blir en framtida utökning när kontot finns. Fram till dess kan en länk till
  Instagram läggas in enligt FR-036.
- **FR-039**: Omdömen MÅSTE läggas in i redigeringsverktyget med text, kundens namn i den form
  kunden har godkänt, eventtyp, datum och källa (till exempel Google, Facebook eller mejl), med
  länk när det finns en. Ett omdöme utan källa eller datum MÅSTE inte kunna publiceras. Omdömen
  visas på startsidan och på sidan för respektive eventtyp. Automatisk hämtning av omdömen från
  andra tjänster ingår inte i den här versionen.
- **FR-040**: Ingen sida får kontakta en annan värd än sajten innan besökaren aktivt har valt
  det, till exempel genom att klicka på Spela eller på en länk.

**Företagsuppgifter och juridisk information** *(ny i revision 2)*

- **FR-041**: Varje sida MÅSTE i sidfoten visa att DJ Piggvar drivs av Zappiamo AB, med
  organisationsnummer och en länk till Kontakt.
- **FR-042**: Kontakt MÅSTE visa de uppgifter som lagen om elektronisk handel kräver och som en
  företagskund behöver för att lägga upp DJ Piggvar som leverantör: bolagsnamn (Zappiamo AB),
  att DJ Piggvar är ett varumärke hos bolaget, organisationsnummer, momsregistreringsnummer,
  att bolaget är godkänt för F-skatt, postadress, fakturaadress (om den skiljer sig från
  postadressen), e-post, telefon (om ett nummer ska visas) och e-post för fakturafrågor.
  *(Ändrat 2026-12-12: telefon visas inte i den här versionen.)*
- **FR-043**: Integritet MÅSTE ange Zappiamo AB som personuppgiftsansvarig, med kontaktuppgifter.
  Sidan MÅSTE beskriva vilka uppgifter som samlas in, varför, med vilken rättslig grund, hur
  länge de sparas, vilka leverantörer som behandlar dem, och den registrerades rättigheter,
  även rätten att klaga hos Integritetsskyddsmyndigheten (IMY).
- **FR-044**: Företagsuppgifterna MÅSTE finnas på ett enda ställe och visas likadant i sidfoten,
  på Kontakt, på Integritet, i mejlen och i den strukturerade datan. Om en obligatorisk uppgift
  saknas MÅSTE sajten inte kunna publiceras.
- **FR-045**: Faktureringsuppgifter från företagskunder MÅSTE hanteras som övriga uppgifter i
  förfrågan: de skickas i mejlet till DJ Piggvar och raderas enligt FR-019.

**Lokal synlighet och förtroende** *(ny i revision 2, från [benchmark.md](./benchmark.md))*

- **FR-046**: Sajten MÅSTE ha en sida per område där DJ Piggvar har pris: Linköping och
  Östergötland (en sida, eftersom DJ Piggvar har sin hemvist i Linköping och spelar i hela länet)
  och Göteborgsregionen. *(Ändrat 2026-12-23, ägarens beslut och research R54 punkt 10: Linköping
  och Norrköping får inga egna sidor.)* Varje sida MÅSTE ha egen text, resekostnaden
  till området och minst ett prisexempel inklusive moms, båda genererade från prisreglerna,
  samt omdömen från området om sådana finns och en länk till kalkylatorn. Sidor för enskilda
  kommuner utan eget innehåll MÅSTE inte skapas. Sidfoten länkar till båda områdessidorna.
  *(Ändrat 2026-12-13 och 2026-12-23.)*
- **FR-047**: Vanliga frågor MÅSTE minst besvara: vad grundpaketet och varje tillval innehåller,
  när utrustningen ställs upp och tas ner och vad som behövs på plats, speltid och förlängning,
  musikönskemål och låtar som inte ska spelas, om ett förmöte ingår, hur långt i förväg man bör
  höra av sig, hur snabbt DJ Piggvar svarar, betalning för privatpersoner och företag,
  avbokning, vad som händer om utrustning eller DJ fallerar, resor utanför prisområdena,
  gästernas önskelåtar, vad som ingår av ljus och ljud, hur DJ:n läser av publiken (revision 13),
  och att förfrågan inte är en bokning. Svar som innehåller priser MÅSTE genereras från
  prisreglerna (FR-032).
- **FR-048**: Sidan Bokningsvillkor MÅSTE beskriva hur en bokning blir bindande, betalning,
  avbokning, ångerrätt för konsumenter och ansvar. Formuläret för förfrågan och
  bekräftelsemejlet MÅSTE länka till den, och likaså svaren om betalning och avbokning i
  Vanliga frågor. *(Tillägg 2026-12-23, ägarens beslut i #175 och research R54.)* Sidan MÅSTE också säga att kunden, eller den som kunden hyr lokalen av, ansvarar för och betalar de musiklicenser som behövs (Stim och SAMI), och att DJ Piggvars pris inte omfattar dem. *(Tillägg 2026-12-23, ägarens beslut och research R54 punkt 9.)*
- **FR-049**: Den tid inom vilken DJ Piggvar svarar på en förfrågan MÅSTE visas vid formuläret
  och i bekräftelsemejlet. Svarstiden är "oftast inom 1–3 dagar" (ägarens beslut 2026-12-18,
  ersätter 48 timmar).
- **FR-050**: Grundpaketet och varje tillval MÅSTE beskrivas med text och, när det finns, foto.
  Beskrivningarna redigeras i redigeringsverktyget, och priserna kommer från prisreglerna.
  Beskrivningarna visas med priserna på sidan Utrustning (`/utrustning/`), som huvudmenyn
  länkar till. *(Ändrat i revision 16, ägarens beslut 2026-12-23, research R55.)*
- **FR-051**: Verifierbara uppgifter om verksamheten, till exempel antal spelningar och kunder
  som har gett tillstånd att visas med logotyp, MÅSTE kunna läggas in i redigeringsverktyget och
  visas på Start och Om oss. Uppgifterna MÅSTE vara verkliga.
- **FR-052**: Varje sida MÅSTE visa när innehållet senast uppdaterades. Samma datum MÅSTE finnas i
  den strukturerade datan och i sitemap.
- **FR-053**: Sajten MÅSTE vara verifierad i Google Search Console och Bing Webmaster Tools med
  sitemap inskickad. Sökmotorer som stöder det MÅSTE få besked om ändrade sidor vid varje
  publicering.
- **FR-054** *(ny 2026-12-12)*: Varje sida MÅSTE fungera på skärmar från 320 px bredd i de
  vanligaste mobilwebbläsarna (Safari på iPhone och Chrome på Android), i båda temana: inget
  element hamnar utanför skärmen och sidan går inte att rulla i sidled.
- **FR-055** *(ny 2026-12-13)*: När bokningsförfrågan finns (US2) MÅSTE knappen i formuläret på
  Pris och boka heta "Skicka bokningsförfrågan" och skicka förfrågan. Priset räknas ut direkt när
  besökaren ändrar ett val (FR-010), så formuläret har ingen egen knapp för att räkna ut priset
  med JavaScript påslaget.
- **FR-056** *(ny 2026-12-13, revision 4)*: Om en förfrågan med samma e-postadress och samma
  event (datum, starttid, timmar, postnummer och tillval) har skickats inom 10 minuter MÅSTE
  besökaren få frågan om hen vill skicka den här förfrågan också, med referensnumret och tiden för
  den första, innan något sparas. Frågan ställs även när innehållet är exakt detsamma. Svarar
  besökaren ja sparas en ny förfrågan. Svarar besökaren nej sparas inget och inga mejl skickas.
  Frågan MÅSTE fungera utan JavaScript, och den räknas inte mot begränsningarna i FR-018.
- **FR-057** *(ny 2026-12-15, revision 5)*: Pris och boka MÅSTE fylla i kalkylatorn från
  frågesträngen i länken i bekräftelsemejlet (eventtyp, datum, starttid, timmar, postnummer och
  tillval) när JavaScript är påslaget, och MÅSTE ignorera ett värde som inte är giltigt. Utan
  JavaScript visas formuläret som vanligt, utan ifyllda värden, som för `?eventtyp=` i US3-4.
- **FR-058** *(ny 2026-12-17, revision 6, issue #125)*: Varje länk på sajten och i mejlen MÅSTE
  ha minst 4,5:1 i kontrast mot varje bakgrund den kan stå på (WCAG 2.1 AA, kriterium 1.4.3),
  i båda temana. En länk i löptext kan stå på `bg`, `surface` och `surface-raised`. Menyn och
  sidfoten står bara på `bg`. Ingen länk får visas med webbläsarens förvalda färger.
  En länk i löptext MÅSTE vara understruken, så att den inte skiljs ut bara med färg
  (kriterium 1.4.1). Länkar som ser ut som knappar, menyn och sidfoten följer sina komponenter i
  designsystemet men har samma krav på kontrast. Hopplänken MÅSTE synas när den har fokus
  (WCAG 2.1 AA, kriterium 2.4.7). Ett element som skriptet flyttar fokus till, som rubriken i
  ett nytt steg och kvittot på Pris och boka, MÅSTE visa fokusringen när besökaren använder
  tangentbordet *(revision 7)*. Sidans innehåll, hopplänkens mål, får ingen ring.
- **FR-061** *(ny 2026-12-30, revision 17, issue #211)*: `www.djpiggvar.se`
  MÅSTE leda till samma sida på `https://djpiggvar.se` med en permanent
  omdirigering som behåller sökvägen och frågesträngen. Anrop till `/api/` omdirigeras inte,
  eftersom en förfrågan då kan gå förlorad, och inte heller sidornas stilmallar, skript, typsnitt
  och bilder, eftersom svaret på förfrågan då visas utan stil. Den som läser sajten maskinellt MÅSTE bara få
  adresser på `https://djpiggvar.se`. Sajten och mejlen MÅSTE fungera under hela bytet.
  Testmiljön behåller sin adress. `djpiggvar.zappiamo.se` är nedlagd *(revision 20)*.
- **FR-060** *(ny 2026-12-21, revision 12, issue #18)*: DJ till klubb MÅSTE bokas utan tillval,
  eftersom klubben har egen utrustning. När eventtypen är klubb visas inga tillval, tillval
  som redan är valda tas bort, och servern räknar priset och sparar förfrågan utan tillval även
  om sådana skickas. Grundpaketet är DJ och 4 timmars spelning utan DJ-bänk för 3 200 kr exkl.
  moms, och varje timme utöver 4 kostar 800 kr exkl. moms. Besökaren kan välja 3–12 timmar.
  Resekostnaden för klubb MÅSTE vara:
  - Linköpings, Göteborgs och Mölndals kommun: 0 kr.
  - Övriga kommuner i Östergötlands län och i Göteborgsregionen: 500 kr exkl. moms.
  - Alla andra platser: ingen resekostnad anges, och prisförslaget märks "exklusive resa".

- **FR-062** *(ny 2027-01-01, revision 19, ändrad i revision 21, issue #241)*: Trafiken till sajten
  MÅSTE kontrolleras minst var femte minut. Ägaren MÅSTE få ett mejl vid ovanligt mycket trafik, och
  sajten MÅSTE stängas automatiskt när en gräns för stopp är nådd. Nivåerna står i US7. Bara ägaren
  öppnar sajten igen. Ägaren MÅSTE också få ett mejl om kontrollen slutar fungera, och när månadens
  förbrukning före krediter passerar 80 % och 100 % av 5 USD.

### Key Entities

- **Prisregler**: grundpris, ingående timmar, pris per extra timme, momssats, tillval (namn,
  pris eller "på förfrågan", beroenden, om det utlöser frakt) och resezoner (namn, kommuner,
  pris, villkor).
- **Prisförfrågan**: indata från besökaren (eventtyp, datum, starttid, timmar, postnummer,
  tillval).
- **Prisförslag**: beräknade rader, moms, totalsumma och flaggor ("exklusive resa", "exklusive
  silent disco", "kräver kompletterande offert").
- **Bokningsförfrågan**: referensnummer, tidpunkt, kontaktuppgifter, faktureringsuppgifter
  (företag), eventuppgifter, prisförslag, status för mejlutskick och raderingsdatum.
- **Område** *(ny)*: namn, resezon i prisreglerna, text, lokala frågor och omdömen.
- **Bokningsvillkor** *(ny)*: villkorstext med datum och version.
- **Företagsuppgifter** *(ny)*: bolagsnamn, varumärke, organisationsnummer,
  momsregistreringsnummer, F-skatt, postadress, fakturaadress, e-post, telefon och e-post för
  fakturafrågor.
- **Kommunkoppling**: postnummer till kommun, och kommun till resezon.
- **Sida** *(ny)*: redaktionellt innehåll för en sida: titel, beskrivning, rubriker, texter och
  bilder, per språk.
- **DJ-profil** *(ny)*: namn, adress på sajten, foto med alternativtext, kort och lång
  presentation, typer av event, genrer, länkar till sociala medier, mixar och publiceringsstatus.
- **Mix** *(ny)*: titel, musiktjänst och länk.
- **Omdöme** *(ny)*: text, kundens namn, eventtyp, datum, källa, länk och publiceringsstatus.
- **Redigerare** *(ny)*: personligt konto i redigeringsverktyget.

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
- **SC-007**: Den löpande driftskostnaden, inklusive redigeringsverktyget, är under 50 kr i
  månaden vid upp till 1 000 besök, 50 förfrågningar och 10 redigerare per månad.
  *(Ändrad i revision 2.)*
- **SC-008**: Inom 3 månader efter lansering hittas sajten på förstasidan i Google för minst
  en av sökningarna "DJ Linköping", "bröllops-DJ Linköping" eller "DJ Östergötland". Inom 6
  månader rankar sajten högre än eventzone.se/djs/oestergoetlands-laen för "DJ Östergötland"
  och högre än eventzone.se/djs/linkoeping för "DJ Linköping". *(Ändrad i revision 2.)*
- **SC-009** *(ny)*: En DJ utan teknisk bakgrund kan, efter en instruktion på högst en sida,
  ändra sin DJ-sida (text, foto och en mix) och publicera den på under 10 minuter.
- **SC-010** *(ny)*: En automatisk mätning av alla sidor visar 0 anrop till andra värdar än
  sajten innan besökaren har klickat på något.
- **SC-011** *(ny)*: Inom 6 månader efter lansering nämns DJ Piggvar i minst hälften av svaren när
  en fast uppsättning med 10 frågor (till exempel "Vilken DJ kan jag boka till ett bröllop i
  Linköping, och vad kostar det?") ställs till ChatGPT, Claude, Gemini och Perplexity. När
  priset nämns stämmer det med prisreglerna. Mätningen görs varje månad.
- **SC-012** *(ny 2026-12-12)*: Ett automatiskt test öppnar varje sida i WebKit och Chromium i
  bredderna 320 och 390 px och hittar 0 element utanför skärmen (FR-054).

## Assumptions

- Prisförslaget är vägledande. Bindande bokning, handpenning och onlinebetalning ingår inte i
  den här versionen.
- Sajten visar ingen tillgänglighet och kopplas inte till DJ:arnas kalendrar. Det är en
  framtida utökning.
- Kunden bokar "DJ Piggvar". Fördelningen mellan DJ:ar görs manuellt. DJ-sidorna presenterar
  DJ:arna, men en DJ kan inte bokas för sig.
- Alla tillval, även silent disco, räknas som utrustning som utlöser frakt till
  Göteborgsregionen.
- Kopplingen mellan postnummer och kommun bygger på en öppen datakälla som uppdateras manuellt
  vid behov.
- Redaktionellt innehåll redigeras i ett externt redigeringsverktyg (headless CMS). Ingen egen
  administrationsvy byggs. Bokningsförfrågningar hanteras via mejl. *(Ändrad i revision 2:
  ersätter "Ingen inloggning eller administrationsvy behövs".)*
- Redigerarna är få (under 10) och betrodda. Därför behövs inga roller som begränsar en DJ till
  sin egen sida.
- Varje DJ har gett sitt samtycke till att namn, foto och presentation publiceras och kan be att
  tas bort.
- DJ Piggvar har inget Instagramkonto i dag. Ett automatiskt Instagramflöde är en framtida
  utökning (FR-038).
- Omdömen läggs bara in om de är verkliga och kunden har godkänt att de visas.
- Designsystem och logotyp finns i `design-system/`. Texter och foton från spelningar saknas än
  så länge. Platshållare används tills de finns, för foton designsystemets vinylplatshållare.
  Designsystemet har komponenter för DJ-sida, mixspelare, omdömen, vanliga frågor, utrustning,
  fakta och sidfot (sedan 2026-12-12).
- Ägaren skapar en Google-företagsprofil för DJ Piggvar som verksamhet som åker till kunden.
  Den behövs för lokala sökträffar (SC-008) men ligger utanför sajten.
- Svarstiden är oftast inom 1–3 dagar (FR-049, revision 8). Bokningsvillkor (FR-048) och svaren i
  vanliga frågor (FR-047) beslutas av ägaren före lansering. Bokningsvillkoren granskas juridiskt.
- Ljud till vigsel och mingel, karaoke och musikquiz erbjuds konkurrenter men ingår inte i den
  här versionen. De kan läggas till som tillval genom prisreglerna (FR-011).
- DJ Piggvar är ett varumärke hos Zappiamo AB, som är juridisk person, personuppgiftsansvarig
  och leverantör. Bolagets uppgifter fylls i före lansering.
- E-post för zappiamo.se och djpiggvar.se finns i Google Workspace. Kunden skriver till
  boka@djpiggvar.se. Larm går till djpiggvar@zappiamo.se och fakturafrågor till
  ekonomi@zappiamo.se. *(Ändrat i revision 17.)*
- DNS för zappiamo.se hanteras hos GoDaddy, där poster läggs in manuellt enligt dokumenterade
  steg. djpiggvar.se är registrerad hos Loopia, och dess DNS-zon ligger i Route 53 och sköts
  som kod. *(Ändrat i revision 17.)*
- Lagringstiden 12 månader efter eventet räcker för uppföljning. Fakturering sker i ett annat
  system.
