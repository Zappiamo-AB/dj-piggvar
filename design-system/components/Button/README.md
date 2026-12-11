# Button

Knappar för handlingar: boka, räkna ut pris, gå vidare i bokningen.

## Använd
- `dp-btn dp-btn--primary`: EN per vy, den viktigaste handlingen (Boka DJ, Skicka bokning). Grön yta, text i `on-green`.
- `dp-btn dp-btn--secondary`: alternativ handling bredvid primär (Räkna ut pris, Tillbaka).
- `dp-btn dp-btn--ghost`: lågmälda länkar i kort och listor (Läs mer).
- Modifierare: `dp-btn--sm` (36 px, i kort och tabeller), `dp-btn--block` (full bredd på mobil).
- Inaktiv: attributet `disabled` på `<button>`, eller `aria-disabled="true"` på `<a>`. Skriv varför i texten ("Välj datum först").

## Konsumenten tillhandahåller
Ett `<button>` eller `<a>` med klasserna ovan och en kort text i imperativ. Ikoner valfria, 20 px, före texten.

## Gör / gör inte
- Gör: verb först, max tre ord ("Boka DJ", "Skicka förfrågan").
- Gör inte: två primärknappar bredvid varandra, eller grön text på grön yta.
