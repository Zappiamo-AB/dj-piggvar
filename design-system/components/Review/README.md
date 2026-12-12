# Review

Ett verkligt omdöme från en kund, med namn, eventtyp, datum och källa.

## Delar
- `.dp-card.dp-review`: kortet. `.dp-review__text` (en `<blockquote>`) får ett stort citattecken i green-text.
- `.dp-review__meta`: namn i `.dp-review__who`, eventtyp, datum och källa med länk när den finns, i IBM Plex Mono.
- `.dp-reviews`: rutnät med `minmax(300px, 1fr)`.

## Konsumenten tillhandahåller
Omdömen från redigeringsverktyget. Varje omdöme har kundens godkännande, ett datum och en källa (Google, Facebook, mejl).

## Regler
- Inga stjärnor, inga betyg och inga genomsnitt. Sajten märker inte upp omdömen som strukturerad data.
- Visa aldrig ett omdöme utan datum och källa. Hitta aldrig på eller skriv om ett omdöme, korta det bara med "…".
- Kundens namn i den form kunden har godkänt, till exempel "Anna och Erik".
- Högst 600 tecken. Startsidan visar tre, en eventtyps- eller områdessida de senaste för just den.
