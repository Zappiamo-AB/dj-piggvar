# Calculator

Priskalkylatorn: val till vänster, en sammanfattning med totalpris till höger som uppdateras direkt.

## Delar
- `.dp-calc` (rutnät, staplas under 720 px), `.dp-calc__inputs` (i ett `.dp-card`), `.dp-calc__summary`.
- Val: `.dp-select` för eventtyp (sex typer får inte plats i en `.dp-segment` på mobil), `.dp-input` för datum och postnummer, `.dp-stepper` för speltid (3–12 timmar), `.dp-option` för tillval med pris.
- Tillval som inte kan väljas: `disabled` på checkboxen och en förklaring i `.dp-option__note` ("Kräver toppar").
- Beskrivning av ett tillval: `.dp-option__note` under namnet. Finns ett foto sätts det efter texten i en `<picture class="dp-option__media">` (5 rem bred, 4:3), så att tillvalets namn står först för en skärmläsare. Saknas fotot visas bara texten.
- Tillval utan fast pris: `.dp-option__price` med texten "Pris på förfrågan".
- Sammanfattning: `.dp-calc__row` per prisrad, `.dp-calc__amount` för totalen (Space Grotesk 48 px, green-text, tabular-nums).

## Konsumenten tillhandahåller
Prislogiken och värdena. Komponenten är bara presentation. Sätt `aria-live="polite"` på sammanfattningen så att skärmläsare hör nya totaler.

## Regler
- Visa alltid "inkl. moms" under totalen och momsbeloppet på en egen rad.
- Belopp i hela kronor, mellanslag som tusentalsavgränsare, "kr" efter.
- Saknas ett belopp (resa utanför prisområdet, silent disco) står "Lämnas i vårt svar" på raden, och under totalen "exklusive resa" eller "exklusive silent disco".
- Ogiltigt postnummer eller passerat datum: felet visas vid fältet enligt `Field`, och sammanfattningen visar inget totalpris.
- Under totalen: "Prisförslaget blir bindande först när vi har bekräftat."
- Primärknappen i sammanfattningen tar med valen in i bokningsförfrågan.
- Varje tillval kan länka till sin beskrivning i `Equipment` med en `.dp-link` "Vad ingår?".
