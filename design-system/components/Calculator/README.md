# Calculator

Priskalkylatorn: val till vänster, en sammanfattning med totalpris till höger som uppdateras direkt.

## Delar
- `.dp-calc` (rutnät, staplas under 720 px), `.dp-calc__inputs` (i ett `.dp-card`), `.dp-calc__summary`.
- Val: `.dp-segment` för ett-av-flera (typ av fest), `.dp-stepper` för antal (timmar, gäster), `.dp-option` för tillval med pris.
- Sammanfattning: `.dp-calc__row` per prisrad, `.dp-calc__amount` för totalen (Space Grotesk 48 px, green-text, tabular-nums).

## Konsumenten tillhandahåller
Prislogiken och värdena. Komponenten är bara presentation. Sätt `aria-live="polite"` på sammanfattningen så att skärmläsare hör nya totaler.

## Regler
- Visa alltid "inkl. moms" eller "exkl. moms" under totalen.
- Belopp i hela kronor, mellanslag som tusentalsavgränsare, "kr" efter.
- Primärknappen i sammanfattningen tar med valen in i bokningsflödet.
