# Calendar

Månadskalender där kunden väljer datum. Visar vilka dagar som är lediga, nästan fulla eller bokade.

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
