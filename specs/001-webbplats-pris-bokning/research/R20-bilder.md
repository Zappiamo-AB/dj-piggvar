# R20. Bilder (FR-030, FR-040)

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Bilderna laddas upp i Sanity. Vid bygget hämtas varje bild i några bredder (till
exempel 400, 800 och 1 200 px) i formaten AVIF och WebP via Sanitys bild-API (`?w=800&fm=webp`).
Bilderna sparas i `dist/bilder/` med bildens id och storlek i filnamnet och levereras från
CloudFront med `<picture>`, `srcset`, `width`, `height` och `loading="lazy"` utom för den första
bilden på sidan. En cache i S3 (nyckel: bild-id och storlek) gör att bilder som inte har ändrats
inte hämtas igen.

**Motivering**: Besökarens webbläsare kontaktar aldrig `cdn.sanity.io` (FR-040). Sanity gör
storleksändringen, så inget bildbibliotek behöver läggas till (som Pillow). Rätt storlek och
format krävs för Lighthouse ≥ 95.

**Alternativ som övervägdes**: Sanitys CDN direkt (anrop till tredje part), Pillow i bygget
(ett beroende till och långsammare), Lambda för bildbehandling vid varje anrop (onödigt för
statiska bilder).

**Ändring 2026-12-28** (ägarens beslut, T102, T111): formaten och bredderna följer de statiska
bilderna i `static/bilder/`: AVIF, WebP och JPEG (reserven i `<picture>`) i 640, 1 024, 1 600 och
2 400 px, aldrig bredare än originalet, beskurna till sidans format (16:9 för bakgrundsbilden,
4:3 för DJ-foton och 16:9 för tillvalens foton) med redaktörens hotspot. Filnamnen är
`<bildens namn>-<bredd>.<format>`, där bildens namn är `<bild-id>-16x9` (eller `-4x3`), och
med åtta tecken av cachens nyckel till, `<bild-id>-16x9-<nyckel>`, när redaktören har beskurit
bilden eller satt en hotspot, så att samma tillgång med olika utsnitt inte skriver över sig
själv (förgranskningen av #218). Samma mallar och `bildkallor` används för båda källorna. AVIF
hämtas med `auto=format` om bild-API:t ger det, och väntan på AVIF är gemensam för hela bygget
(högst 40 s), så att flera bilder utan AVIF inte förlänger publiceringen var för sig. Cachen är en katalog som `actions/cache` sparar mellan körningarna av `publicera.yml`,
inte en bucket i S3: bilderna är få, och utan träff hämtas de bara igen, så ingen ny
infrastruktur eller rättighet behövs.
Bygget rensar cachen efter hämtningen (T385, ägarens beslut 2026-12-28): katalogerna
`<namn>/<nyckel>` som ingen bild i bildlistan har tas bort, så att borttagna bilder och gamla
beskärningar försvinner, och `<namn>`-kataloger som blir tomma tas bort. Vad som används räknas
från bildlistan, så att bredder som väntar på AVIF ligger kvar till nästa bygge.
Ett tillfälligt fel från bild-API:t stoppar inte publiceringen (T387, ägarens beslut
2026-12-28): WebP och JPEG hämtas högst tre gånger med 5 s mellan försöken vid HTTP 5xx, 429,
tidsgräns och nätverksfel (också en anslutning som stängs medan svaret läses), medan 404 och andra 4xx fallerar direkt med bildens namn. Ett fel på
en fråga efter AVIF räknas som att AVIF inte är klar än och syns bara i varningen om bredder
utan AVIF.
Kundernas logotyper (`fakta.kunder[].logotyp`) beskärs inte: de hämtas hela med `w` och
`fit=max`, heter `<bild-id>-<bredd>.<format>` och visas med sina egna proportioner
(huvudagentens val inom T111, 2026-12-28). Varningen för en bild smalare än 1 200 px gäller också
logotyper, som kontraktet säger för alla bilder.
