# R51. Klubb utan tillval (beslut 2026-12-21)

[Tillbaka till indexet](../research.md)

Ägaren beslutade i issue #18 att en bokning av DJ till klubb inte ska ha några tillval,
eftersom klubben har egen utrustning. Besluten gäller spec revision 11 (FR-002, FR-003,
FR-006, FR-007, FR-059, US1-14–US1-18 och US2-15) och uppgift T326.

- **Inga tillval** (ägaren: "boka DJ till klubb ska ta bort alla tillval (klubben kommer ha
  utrustning) och att man bara fyller i övriga saker i prisförfrågan"). Byter besökaren till
  klubb tas valda tillval bort ("Då tas de bort."). Servern räknar alltid om priset och tar
  inte med tillval för klubb, också när formuläret skickas utan JavaScript.
- **Grundpaketet** för klubb har ingen DJ-bänk ("Ingen DJ-bänk för klubb.") och omfattar 4
  timmar ("För klubb ingår 4h för 3200kr ex moms, sedan 800kr/h ex moms."). Det går
  fortfarande att välja 3 timmar, och priset blir då detsamma som för 4 (ägarens ja
  2026-12-21).
- **Resan** för klubb kostar 0 kr i Linköpings, Göteborgs och Mölndals kommun, dit DJ:n kan
  åka kollektivt ("Kungsbacka skulle kosta i ditt exempel, men inte Mölndal dit man kan åka
  spårvagn."), och 500 kr exkl. moms i övriga Östergötland och övriga Göteborgsregionen ("men
  kostnaden blir lägre (500kr ex moms)"). Utanför prisområdena lämnas priset på resan i svaret,
  som för andra eventtyper ("Då gäller också att vi lämnar pris på resan."). Ingen frakt
  tillkommer, eftersom ingen utrustning fraktas.
- **Prisreglerna** får listan `eventtypregler` i `config/prisregler.toml`, så att FR-011
  fortsätter att gälla: priser och zoner ändras i prisreglerna, inte i koden. En post för en
  eventtyp har ett eget grundpaket, `med_tillval` och egna zoner, som ersätter de allmänna.
  Timmarna är gemensamma. Klubbens zoner listar sina kommuner själva, eftersom Göteborg och
  Mölndal skiljs från resten av Göteborgsregionen. Formen står i `data-model.md` §1 och
  `contracts/prisregler.schema.json` (huvudagentens val 2026-12-21: en lista per eventtyp
  i stället för särskilda fält på zonerna, som `pris_klubb`, så att en annan eventtyp kan få
  egna regler utan nya fält).

**Alternativ som valdes bort**:
- Ett lägre pris för klubb utan DJ-bänk: ägaren valde samma pris med en timme mer.
- Att behålla tillvalen och låta klubben avböja dem i svaret: förfrågan skulle då innehålla
  utrustning som aldrig behövs.
