# FAQ

Vanliga frågor som en lista med frågor som fälls ut, byggd på `<details>` så att den fungerar utan JavaScript.

## Delar
- `.dp-faq`: listan. Varje fråga är `<details class="dp-faq__item">` med `<summary class="dp-faq__q">` och svaret i `.dp-faq__a`.
- Plustecknet till höger blir ett minustecken i green-text när frågan är öppen.

## Konsumenten tillhandahåller
Frågor och svar från redigeringsverktyget. Priser i svaren kommer från prisreglerna, aldrig som fri text. Gruppera gärna frågorna under `h2`-rubriker per ämne (Bokning, Utrustning, Betalning och avbokning).

## Regler
- Frågan skrivs som kunden skulle fråga: "Vad behöver vi ha på plats?"
- Svaret börjar med svaret, inte med en upprepning av frågan. Högst tre korta stycken.
- Alla frågor är stängda från början, utom när sidan öppnas med en länk till en viss fråga (`#id`).
- Svarstexten ska finnas i HTML:en även när frågan är stängd, så att sökmotorer och AI-assistenter kan läsa den.
