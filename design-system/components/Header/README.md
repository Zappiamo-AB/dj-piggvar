# Header

Sidhuvud med DJ Piggvar-logotypen, huvudmeny och en liten knapp till kalkylatorn.

## Använd
- Logotypen ligger i `.dp-logo` (48 px hög) med två `<img>`: `.dp-logo__klubb` (ljus logga, `DJ_Piggvar_Logotyp_Ljus.svg`) och `.dp-logo__dag` (mörk logga, `DJ_Piggvar_Logotyp_Mork.svg`). CSS visar rätt variant för temat. Länken har `aria-label`.
- Menyn i version 1: Pris och boka, Om oss, Vanliga frågor, Kontakt. Knappen heter "Räkna ut pris".
- Markera aktiv sida med `aria-current="page"`: den får en 2 px green-linje under.
- På mobil: logotypen 40 px hög, dölj `.dp-nav` bakom en menyknapp (`dp-btn--ghost`), behåll Boka-knappen synlig.
- Visa Zappiamos logotyp i sidfoten ("En del av Zappiamo"), inte i sidhuvudet.
- `.dp-wordmark` (namnet i Space Grotesk med grön punkt) finns kvar som reserv där bilden inte kan användas, till exempel i e-post i ren text.
