# Tag

Genretaggar (`dp-tag`) och statusbrickor (`dp-badge`) i IBM Plex Mono med versaler.

## Använd
- `dp-tag`: genre, eventtyp eller filter. Lägg till `dp-tag--active` för valt filter (använd då `<button aria-pressed="true">`).
- Statusbrickorna nedan används inte i version 1, eftersom sajten inte visar tillgänglighet.
- `dp-badge--free`: DJ:n eller datumet är ledigt (green).
- `dp-badge--few`: få datum kvar (gold). Sparsamt, högst en per kort.
- `dp-badge--booked`: fullbokad (neutral). Använd aldrig danger för upptaget, det är inget fel.

## Konsumenten tillhandahåller
Texten, kort (1–2 ord). CSS sätter versaler, skriv texten i vanlig skiftläge.
