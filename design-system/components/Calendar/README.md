# Calendar

Månadskalender där kunden väljer datum.

## Version 1: datumväljare utan tillgänglighet
Sajten visar inte lediga eller bokade datum i version 1. Använd bara `dp-cal__day` och `dp-cal__day--selected`. Passerade dagar och dagar mer än 24 månader fram får `disabled` och visas i ink-muted. Visa ingen förklaring under kalendern. Ett vanligt `<input type="date">` i `.dp-input` är ett godtagbart alternativ, och är reservläget utan JavaScript.

## Framtida version: tillgänglighet
Lägena nedan används först när sajten är kopplad till DJ:arnas kalendrar.

## Lägen per dag
- `dp-cal__day--free`: ledig (grön prick).
- `dp-cal__day--few`: bara en eller ett par DJ:s kvar (guldprick).
- `dp-cal__day--booked`: fullbokad, genomstruken text, `disabled` och `aria-disabled="true"`.
- `dp-cal__day--selected`: valt datum (green-yta) med `aria-selected="true"`.
- `dp-cal__day--out`: tom cell före den 1:a.

## Konsumenten tillhandahåller
Månadens dagar och tillgängligheten per dag. Veckan börjar på måndag. Pilarna byter månad.

## Regler
Färgen är aldrig ensam bärare: bokade dagar är genomstrukna, och förklaringen under kalendern ska alltid visas.
