# R10. Ändrade prisregler mellan prisförslag och inskick

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Klienten skickar med `prisversion` och den totalsumma som visades. Servern räknar
alltid om. Om den omräknade totalsumman skiljer sig från den visade svarar servern
`409 Conflict` med det nya prisförslaget och sparar inget. Sidan visar det nya priset med texten
"Priset har ändrats" och besökaren skickar igen. Den visade summan används bara för att jämföra,
aldrig som pris.
*Förtydligat 2026-12-13 (ägarens beslut, T069)*: bara totalsumman jämförs, inte `prisversion`.
Saknas den visade summan görs ingen jämförelse, och förfrågan tas emot med det omräknade priset.

**Motivering**: Uppfyller kantfallet i specen utan att lita på webbläsarens pris
(constitution II).
