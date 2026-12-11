# DJCard

Kort som presenterar en DJ i listan och på startsidan: bild, status, namn, kort beskrivning, genrer, frånpris och handling.

## Konsumenten tillhandahåller
- Foto i `.dp-dj__media` som `<img>` (4:3, beskuren med object-fit). Saknas foto: `<div class="dp-vinyl"><span></span></div>` som platshållare.
- Valfri statusbricka (`dp-badge--free` / `--few` / `--booked`) uppe till vänster.
- Namn (`h3.dp-dj__name`), bio på högst två meningar, 1–3 genretaggar, frånpris i hela kronor med mellanslag som tusentalsavgränsare ("6 500 kr").
- En knapp: primär "Boka" när DJ:n är ledig, annars sekundär "Läs mer".

## Layout
Rutnät med `minmax(280px, 1fr)` och gap `space-5`. Hela kortet får gärna vara klickbart, men knappen ska finnas kvar.

## Gör inte
Lägg inte till betyg, stjärnor eller påhittad statistik. Inga färgade vänsterkanter på korten.
