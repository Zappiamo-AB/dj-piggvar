# DJProfile

Toppen av sidan för en DJ: foto, namn, år som DJ, kort presentation, genrer, eventtyper och länkar till sociala medier.

## Delar
- `.dp-profile`: två kolumner (foto 5/12, text 7/12) som staplas under 720 px.
- `.dp-profile__media`: foto 4:3. Saknas foto används vinylplatshållaren `.dp-vinyl` som i `DJCard`.
- `.dp-profile__name` (`h1`), `.dp-profile__since` ("DJ sedan 2009", gold-text), `.dp-profile__lead` (kort presentation).
- `.dp-profile__facts`: en `<dl>` med Genrer och Eventtyper som `dp-tag`.
- `.dp-links`: länkar till sociala medier och musiktjänster, med tjänstens namn som text.
- Under toppen: den längre presentationen som vanlig text (högst 68 tecken per rad), sedan mixar i `MixCard` och en allmän länk till Pris och boka.

## Konsumenten tillhandahåller
DJ:ns uppgifter från redigeringsverktyget och mixkorten.

## Regler
- Ingen tillgänglighet, inget eget pris och ingen boka-knapp för just den här DJ:n. Länken längst ner går till kalkylatorn: "Räkna ut pris".
- "DJ sedan" visas bara när året är angivet.
- Inga betyg och ingen påhittad statistik.
