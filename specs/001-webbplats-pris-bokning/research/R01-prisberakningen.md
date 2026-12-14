# R1. Var prisberäkningen körs

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Prislogiken finns bara på ett ställe, i Python på serversidan. Kalkylatorn i
webbläsaren anropar `POST /api/prisforslag` (med 250 ms debounce) och visar svaret. Utan
JavaScript skickas samma formulär som vanlig HTML-post och servern svarar med en renderad sida.

**Motivering**:
- Constitution II kräver att priset alltid räknas om på servern. Med en enda implementation kan
  priset på skärmen och priset i mejlet aldrig skilja sig åt (US2-2).
- Postnummertabellen (cirka 19 000 rader) behöver inte skickas till webbläsaren.
- Ägaren granskar en implementation och en testtabell, inte två.
- SC-001 (under 1 s) klaras: en varm Lambda svarar på cirka 50–150 ms och en kall start med små
  beroenden på cirka 0,5–0,8 s. Kall start mäts i slutet av skiva 2 (se plan.md).

**Alternativ som övervägdes**:
- *Dubbel implementation (TypeScript i webbläsaren och Python på servern) med gemensam testtabell*:
  ger omedelbar respons, men två implementationer att hålla i synk, och postnummerdata måste
  skickas till klienten.
- *Python i webbläsaren via Pyodide*: flera megabyte JavaScript och WebAssembly. Lighthouse-målet
  blir omöjligt.
- *Allt i TypeScript (Node-Lambda)*: går emot projektets val av Python och ägarens lärandemål.
