# R9. Prisregler som konfiguration och avrundning

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Prisreglerna ligger i `config/prisregler.toml` (läses med `tomllib` i
standardbiblioteket). Filen valideras mot kontraktet i
[contracts/prisregler.schema.json](../contracts/prisregler.schema.json) i CI och när Lambdan
startar. Alla belopp är heltal i kronor exklusive moms. Momsen anges i procent som heltal.

Avrundningsregel: varje rad räknas om till inklusive moms. Valideringen kräver att
`pris × (100 + moms) / 100` blir ett heltal för varje pris i filen, annars underkänns filen.
Totalsumman är summan av raderna inklusive moms, och momsbeloppet är totalsumma inklusive moms
minus totalsumma exklusive moms. Då stämmer raderna alltid med summan, och momsen är exakt 25 %.

Prisreglerna får en version, de första 12 tecknen av SHA-256 av filinnehållet. Den skickas med
i prisförslaget och används för att upptäcka att reglerna har ändrats (se R10).

**Motivering**: FR-008 och FR-011. Med heltal och regeln ovan finns inga öresavrundningar att
diskutera, och alla nuvarande priser (3 200, 1 000, 800, 500, 2 000) uppfyller den. Regeln kan lättas
upp i en senare spec om ett pris behöver det.

**Alternativ som övervägdes**: YAML (kräver ett beroende), JSON (inga kommentarer, svårare att
redigera för hand), `Decimal` med avrundning per rad (raderna och summan kan skilja sig med en
krona).
