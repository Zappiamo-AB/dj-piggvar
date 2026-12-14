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
