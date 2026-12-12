# Equipment

Kort som beskriver grundpaketet och varje tillval med foto, text och pris inklusive moms.

## Delar
- `.dp-equip`: rutnät med `minmax(240px, 1fr)`.
- `.dp-card.dp-equip__item`: `.dp-equip__media` (foto 4:3), `.dp-equip__name`, `.dp-equip__desc` och `.dp-equip__price`.
- Saknas foto används vinylplatshållaren `.dp-vinyl`.

## Konsumenten tillhandahåller
Beskrivning och foto från redigeringsverktyget, namn och pris från prisreglerna. Priset skrivs aldrig in för hand.

## Regler
- Pris i hela kronor med "inkl. moms". Tillval utan fast pris: "Pris på förfrågan".
- Beroenden skrivs ut: "Kräver toppar".
- Grundpaketet först, sedan tillvalen i samma ordning som i kalkylatorn.
- Kalkylatorns tillval kan länka hit med "Vad ingår?".
