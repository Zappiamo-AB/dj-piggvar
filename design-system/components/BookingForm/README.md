# BookingForm

Bokningsflödet i fyra steg: välj DJ, välj datum, uppgifter, bekräfta. Visar ett steg i taget i ett kort.

## Delar
- `.dp-steps`: stegindikator. `data-state="done"` (green), `data-state="current"` + `aria-current="step"` (gold), resten neutrala.
- Sammanhangsrad i `.dp-eyebrow` (valt datum och DJ) och en `h2`-rubrik som en fråga.
- `.dp-form__grid`: fält två och två, en kolumn under 600 px. Fälten är `Field`.
- `.dp-form__actions`: Tillbaka (sekundär) till vänster, Fortsätt/Skicka (primär) till höger.

## Konsumenten tillhandahåller
Stegens innehåll, validering och vad som händer vid skicka. Steg 2 använder `Calendar`, steg 4 en sammanfattning som i `Calculator`.

## Regler
- Validera när personen lämnar fältet och vid Fortsätt, inte medan de skriver.
- Sista knappen heter "Skicka bokningsförfrågan" om bokningen ska bekräftas manuellt.
