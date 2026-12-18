# Field

Etikett, fält och hjälp- eller feltext för boknings- och kontaktformulär.

## Använd
- Wrappa i `.dp-field`. Etiketten `.dp-label` (mono, versaler) ovanför, aldrig bara placeholder.
- Fält: `.dp-input`, `.dp-select` eller `.dp-textarea`. Höjd `control-height` (48 px).
- Hjälptext: `.dp-hint` under fältet.
- Fel: lägg `.dp-field--error` på wrappern, `aria-invalid="true"` på fältet och en `.dp-error` kopplad med `aria-describedby`. Kanten blir danger, texten danger-text. Skriv vad personen ska göra, inte vad som gick fel.
- Fältstorlek 16 px så att iOS inte zoomar in.

## Obligatoriska fält
- Ett obligatoriskt fält får en `*` efter etiketten: `<span class="dp-required" aria-hidden="true">*</span>` sist i `.dp-label`, i `ink` med vikt 600 och `space-1` före.
- Stjärnan läses inte upp (`aria-hidden="true"`). Fältet säger själv att det är obligatoriskt med `required`, så skärmläsaren får veta det från fältet.
- En kryssruta i `.dp-option` får stjärnan sist i texten.
- Valfria fält får ingen markering, inte heller "(valfritt)".
- Formuläret förklarar stjärnan överst, före första fältet: `<p class="dp-form__required">Fält med * måste fyllas i</p>`, i `ink-muted` och 14 px.
