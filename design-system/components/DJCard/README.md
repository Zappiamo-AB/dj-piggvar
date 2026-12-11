# DJCard

Kort som presenterar en DJ på Om oss: bild, namn, kort beskrivning och genrer.

## Version 1
Kunden bokar DJ Piggvar och inte en enskild DJ, och priset är detsamma oavsett DJ. Därför används korten utan statusbricka, frånpris och boka-knapp. `.dp-dj__foot` får visa var DJ:n utgår från ("Utgår från Göteborg"). Delarna nedan som rör status, pris och bokning gäller en framtida version.

## Konsumenten tillhandahåller
- Foto i `.dp-dj__media` som `<img>` (4:3, beskuren med object-fit). Saknas foto: `<div class="dp-vinyl"><span></span></div>` som platshållare.
- Valfri statusbricka (`dp-badge--free` / `--few` / `--booked`) uppe till vänster.
- Namn (`h3.dp-dj__name`), bio på högst två meningar, 1–3 genretaggar, frånpris i hela kronor med mellanslag som tusentalsavgränsare ("6 500 kr").
- En knapp: primär "Boka" när DJ:n är ledig, annars sekundär "Läs mer".

## Layout
Rutnät med `minmax(280px, 1fr)` och gap `space-5`. Hela kortet får gärna vara klickbart, men knappen ska finnas kvar.

## Gör inte
Lägg inte till betyg, stjärnor eller påhittad statistik. Inga färgade vänsterkanter på korten.
