# Field

Etikett, fält och hjälp- eller feltext för boknings- och kontaktformulär.

## Använd
- Wrappa i `.dp-field`. Etiketten `.dp-label` (mono, versaler) ovanför, aldrig bara placeholder.
- Fält: `.dp-input`, `.dp-select` eller `.dp-textarea`. Höjd `control-height` (48 px).
- Hjälptext: `.dp-hint` under fältet.
- Fel: lägg `.dp-field--error` på wrappern, `aria-invalid="true"` på fältet och en `.dp-error` kopplad med `aria-describedby`. Kanten blir danger, texten danger-text. Skriv vad personen ska göra, inte vad som gick fel.
- Fältstorlek 16 px så att iOS inte zoomar in.
