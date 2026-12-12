# Facts

Verkliga siffror om verksamheten och logotyper för kunder som har gett tillstånd.

## Delar
- `.dp-facts`: rutnät med siffror. Varje `.dp-fact` har `.dp-fact__value` (Space Grotesk 48 px) och `.dp-fact__label`, med en 2 px green-linje ovanför.
- `.dp-logos`: kundlogotyper i en rad, 32 px höga.

## Konsumenten tillhandahåller
Siffror och logotyper från redigeringsverktyget, med kundens tillstånd för varje logotyp.

## Regler
- Bara verkliga, kontrollerbara siffror, med vad de gäller ("120 bröllop sedan 2015"). Avrunda nedåt.
- Högst fyra siffror. Hellre två sanna än fyra svaga.
- Logotyperna visas i kundens egna färger, oförändrade. En kund som inte har godkänt visas inte.
