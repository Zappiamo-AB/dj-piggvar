# R11. Validering av indata

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: **Pydantic v2** vid API-gränsen (förfrågan och prisförslag). Prislogiken tar emot
färdigvaliderade `dataclass`-objekt och har inga beroenden.

**Motivering**: Deklarativa modeller är lätta att granska, ger fel per fält (US2-5), och fungerar
med `mypy --strict` via pluginet. Kärnan förblir ren Python som är enkel att testa.

**Alternativ som övervägdes**: Egna valideringsfunktioner med standardbiblioteket (mer kod att
granska och testa), AWS Lambda Powertools (bra men stort, de flesta delar behövs inte).
