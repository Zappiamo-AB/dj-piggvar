# Header

Sidhuvud med DJ Piggvar-logotypen, huvudmeny och en liten knapp till kalkylatorn.

## Använd
- Logotypen ligger i `.dp-logo` (48 px hög) med två `<img>`: `.dp-logo__klubb` (ljus logga, `DJ_Piggvar_Logotyp_Ljus.svg`) och `.dp-logo__dag` (mörk logga, `DJ_Piggvar_Logotyp_Mork.svg`). CSS visar rätt variant för temat. Länken har `aria-label`.
- Menyn i version 1: Pris och boka, Om oss, Vanliga frågor, Kontakt. Knappen heter "Räkna ut pris".
- Markera aktiv sida med `aria-current="page"`: den får en 2 px green-linje under.
- På mobil: logotypen 40 px hög, dölj `.dp-nav` bakom en menyknapp (`dp-btn--ghost`), behåll Boka-knappen synlig.
- Menyknappen är `<details class="dp-menu">` med en `<summary class="dp-btn dp-btn--ghost dp-btn--sm">Meny</summary>`, direkt före `.dp-nav`, så att menyn öppnas utan JavaScript. Bredare än 720 px döljs knappen och menyn syns som vanligt. Under 720 px visas `.dp-nav` bara när knappen är öppen, som en lista i full bredd under logotypen och knapparna. Sidhuvudet har då padding upptill och nedtill (`--space-3`) i stället för en fast höjd, så att logotypen och knapparna står still när menyn öppnas. `<nav>` behåller sin `aria-label` ("Huvudmeny").
- Visa Zappiamos logotyp i sidfoten ("En del av Zappiamo"), inte i sidhuvudet.
- `.dp-wordmark` (namnet i Space Grotesk med grön punkt) finns kvar som reserv där bilden inte kan användas, till exempel i e-post i ren text.
