# BookingForm

Bokningsförfrågan i tre steg: Event, Kontakt, Granska och skicka. Visar ett steg i taget i ett kort. Kunden kommer hit från kalkylatorn, så eventuppgifter och tillval är redan ifyllda.

## Steg
1. **Event**: datum, starttid, antal timmar, eventadress med postnummer, ungefärligt antal gäster. Förifyllt från kalkylatorn och går att ändra.
2. **Kontakt**: namn, e-post, telefon, privat eller företag och fritext. Vid företag visas även företagsnamn, organisationsnummer, fakturaadress (obligatoriska), fakturareferens och e-post för faktura i en egen grupp under rubriken "Fakturering".
3. **Granska och skicka**: sammanfattning med prisrader som i `Calculator`, när vi svarar senast (i `.dp-note`), godkännande av personuppgiftshantering med länk till Integritet, länk till Bokningsvillkor och knappen "Skicka bokningsförfrågan".

## Delar
- `.dp-steps`: stegindikator. `data-state="done"` (green), `data-state="current"` + `aria-current="step"` (gold), resten neutrala.
- Sammanhangsrad i `.dp-eyebrow` (datum, tid och ort) och en `h2`-rubrik.
- `.dp-form__grid`: fält två och två, en kolumn under 600 px. Fälten är `Field`.
- `.dp-form__actions`: Tillbaka (sekundär) till vänster, Fortsätt/Skicka (primär) till höger.

## Konsumenten tillhandahåller
Stegens innehåll, validering och vad som händer vid skicka. Priset räknas om av servern vid skicka.

## Regler
- Validera när personen lämnar fältet och vid Fortsätt, inte medan de skriver.
- Sista knappen heter "Skicka bokningsförfrågan". Bekräftelsen efteråt säger att det är en förfrågan som besvaras, inte en bekräftad bokning, och visar referensnumret i `--font-mono`.
- Formuläret ska fungera utan JavaScript: alla steg kan då visas på en sida, och fälten för fakturering visas alltid med texten "Fylls i om du bokar som företag".
- Organisationsnummer skrivs `NNNNNN-NNNN`. Ett fel i kontrollsiffran visas som "Kontrollera organisationsnumret".
- Ett dolt fält mot spam ligger i `.dp-hp` med `tabindex="-1"`, `autocomplete="off"` och `aria-hidden="true"` på omslaget.
- Godkännandet av personuppgifter är en `.dp-option` med kryssruta, aldrig förkryssad.
- Inget steg för att välja DJ eller se lediga datum i version 1.
