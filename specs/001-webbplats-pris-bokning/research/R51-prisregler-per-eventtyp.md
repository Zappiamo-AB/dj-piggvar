# R51. Prisregler per eventtyp och klubb utan tillval (beslut 2026-12-22)

[Tillbaka till indexet](../research.md)

**Bakgrund**: T326. Ägaren beslutade 2026-12-21: "boka DJ till klubb ska ta bort alla tillval
(klubben kommer ha utrustning) och att man bara fyller i övriga saker i prisförfrågan". T326
lämnade två frågor till ägaren: om grundpaketets DJ-bänk och frakten i resekostnaden gäller
för klubb. Besluten gäller spec revision 11 (FR-002, FR-006, FR-011, FR-059, US1-14, US1-15
och US2-15).

**Beslut** (ägaren 2026-12-22):

1. **Prisreglerna kan skilja sig mellan eventtyper.** Ägaren ordagrant: "Prisreglerna kommer
   kunna skilja sig mellan eventtyper och här gör det det." Reglerna per eventtyp står i
   `config/prisregler.toml`, inte i koden (FR-011). En eventtyp utan egna regler följer de
   gemensamma.
2. **Klubb har inga tillval.** Kalkylatorn, formuläret, prisförslaget, förfrågan och mejlen
   visar inga tillval för klubb. Servern ignorerar tillval som ändå skickas och räknar priset
   utan dem, eftersom priset alltid räknas om på servern. Utan JavaScript visar prisförslaget
   att tillval inte ingår för klubb.
3. **Grundpaketet för klubb är utan DJ-bänk, till samma pris.** Ägaren: "Klubben har i
   princip alltid en dj-bänk." och "Det ska fortfarande kosta 3200 ex moms utan DJ-bänk."
   Grundpaketet omfattar då DJ och 3 timmars spelning.
4. **Resekostnaden för klubb är zonens, utan frakt.** Ägaren: "Milersättning/resekostnader."
   Frakten till Göteborgsregionen utlöses bara av tillval (`utloser_frakt`), så den uppstår
   inte för klubb. Det följer redan av prisreglerna och behöver ingen egen regel.

**Alternativ som övervägdes**: att behålla tillvalen för klubb men märka dem "brukar inte
behövas" valdes bort, eftersom ägaren vill att förfrågan bara har de övriga fälten. Att sänka
grundpaketets pris för klubb utan DJ-bänk valdes bort av ägaren. Att lägga regeln för klubb
i koden valdes bort, eftersom FR-011 kräver att prisreglerna ändras i konfigurationen.
