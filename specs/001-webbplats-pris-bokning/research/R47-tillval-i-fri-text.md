# R47. Tillval och timmar i fri text (beslut 2026-12-21)

[Tillbaka till indexet](../research.md)

Agentgranskningen av PR #152 (US3 skiva A, eventtypsidorna) påpekade att texterna på
eventtypsidorna nämnde "tre timmars spelning", "upp till tolv timmar" och tillvalen. Det
stämde med prisreglerna, men kantfallet om pris i fri text (spec.md, *Edge Cases*) säger att
sajten inte kan upptäcka när en sådan text blir fel. Besluten gäller spec revision 10 (FR-032).

- **Antal timmar** räknas som en prisuppgift och skrivs inte i fri text. Hur många timmar
  grundpaketet har och hur länge man kan boka visas i prisräknaren och genereras från
  prisreglerna. Testet `tests/innehall/test_eventtyp_texter.py` stoppar antal timmar i
  eventtypstexterna, också andra värden än dagens.
- **Tillvalen och grundpaketets innehåll** får nämnas i fri text, till exempel "mikrofon till
  talen" eller "DJ och DJ-bänk" (ägarens beslut 2026-12-21: "Jag tycker det är ok att nämna
  tillval på event-sidorna. Gäller även DJ-bänk." och "Ändra också kravbilden så att det
  generellt är ok att nämna tillval."). En sådan text blir inte fel när ett pris ändras. Tas
  ett tillval bort ur prisreglerna följer en omnämning i fri text inte med, och det godtas.
  Redigeraren ser det när tillvalet försvinner ur prisräknaren.

**Alternativ som valdes bort**:
- Att stoppa varje omnämning av ett tillval i fri text: säkrare mot inaktuella texter, men
  sidorna kan då inte beskriva vad som passar till eventet, till exempel mikrofon till talen.
- Att generera timmarna med en platshållare redan nu: platshållarna kommer i T089 och gäller
  belopp. Texterna hänvisar till prisräknaren tills dess.
