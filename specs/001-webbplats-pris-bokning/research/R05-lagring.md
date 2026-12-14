# R5. Lagring, retention och dubbletter

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: En DynamoDB-tabell (on-demand) med tre sorters poster: förfrågningar,
anropsräknare för begränsning och dubblettnycklar. Allt rensas med DynamoDB TTL.

- Förfrågan: TTL = eventdatum + 12 månader (FR-019).
- Anropsräknare: TTL = slutet av tidsfönstret.
- Dubblettnyckel: SHA-256 av normaliserat innehåll (e-post, datum, starttid, timmar,
  postnummer, tillval), med referensen och tiden (`skapad`) för förfrågan och TTL 10 minuter.
  **En nyckel gäller bara om `skapad` är högst 10 minuter gammal.** TTL raderar oftast först
  inom ett par dygn, och `GetItem` och villkor ser en utgången post som om den fanns, så koden
  jämför själv med klockan (förgranskningen av #80).
- **Möjlig dubblett** *(ändrat 2026-12-13, revision 4, ägarens beslut)*: finns en gällande
  nyckel sparas inget. API:t svarar 409 med orsaken `mojlig_dubblett`, den första förfrågans
  referens och tid, och besökaren får frågan om hen vill skicka den här också (FR-056, US2-9).
  Frågan ställs även när innehållet är exakt detsamma. Svarar besökaren ja skickas formuläret
  igen med `skicka_igen` = referensen i frågan. Svarar besökaren nej skickas inget mer.
- **När nyckeln läses och skrivs**: `ta_emot` läser nyckeln tidigt (steg 3 nedan) för att kunna
  svara med frågan. Nyckeln skrivs först när förfrågan sparas, i samma transaktion
  (`TransactWriteItems`) som posten `FORFRAGAN#`. Ett 429 eller 409 `pris_andrat` lämnar alltså
  ingen nyckel efter sig. Villkoret för nyckeln är:
  - utan `skicka_igen`: `attribute_not_exists(pk) OR skapad < :nu_minus_10_minuter`
  - med `skicka_igen`: samma, `OR referens = :skicka_igen`, alltså bara om nyckeln fortfarande
    pekar på den förfrågan som besökaren svarade ja om.

  Slår villkoret fel sparas inget, och svaret blir 409 `mojlig_dubblett` med den förfrågan som
  nyckeln nu pekar på. Två samtidiga inskick, till exempel ett dubbelklick utan JavaScript,
  ger därför bara en förfrågan. Samma sak gäller ett dubbelklick på "Ja": det andra klicket
  får en ny fråga om den nyss sparade förfrågan.
- Ordningen i `ta_emot`: (1) omräkning av priset, där ett ogiltigt event ger `OgiltigtEvent`
  (422), (2) honeypot, (3) läsning av dubblettnyckeln, (4) begränsningarna (R7), (5) jämförelse
  med visad summa (R10) och (6) sparande med nyckeln. Priset räknas en gång. Att det räknas
  före honeypot är ägarens beslut 2026-12-13 (T223): ett spaminskick med ett ogiltigt event får
  422 och inte ett falskt kvitto, och det falska kvittot visar det uträknade priset. En
  möjlig dubblett räknas alltså inte mot gränserna, så att några omladdningar utan JavaScript
  inte förbrukar gränsen på 3 per e-postadress och dygn. Ett ja med `skicka_igen` räknas.
  Begränsningarna prövas i ordningen `ip_timme`, `ip_dygn`, `epost_dygn`, och räkningen slutar
  vid den första som stoppar (`overskriden_regel`, T067). Stoppar timgränsen för IP-adressen
  räknas alltså inte dygnet och e-posten. Stoppar gränsen för e-post har IP-räknarna redan
  ökats (granskningen av #79).
  *Tidigare beslut*: samma referens returnerades utan fråga. Det gjorde att en rättelse av
  fält utanför nyckeln (namn, telefon, kundtyp, fakturering, fritext) försvann utan att
  besökaren märkte det (förgranskningen av #79).

**Motivering**: Inget som körs hela tiden, kostar nästan inget vid den här volymen, och TTL ger
radering utan schemalagt jobb. Dubblettnyckeln på innehåll fungerar både med och utan
JavaScript, så ingen nyckel behöver skapas i webbläsaren.

**Att veta**: TTL raderar oftast inom ett par dygn efter utgångstiden, inte på sekunden. Det
uppfyller FR-019 ("automatiskt") och dokumenteras på integritetssidan.

**Alternativ som övervägdes**: S3 med livscykelregler (klumpigt för villkorade skrivningar),
Aurora Serverless eller RDS (kostar även när den står still), dubblettnyckel från klienten
(fungerar inte utan JavaScript).
