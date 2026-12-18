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
- `.dp-form__required`: förklaringen "Fält med * måste fyllas i" överst i formuläret, under stegindikatorn och före första fältet. Stjärnan efter etiketten (`.dp-required`) beskrivs i `Field`.

## Konsumenten tillhandahåller
Stegens innehåll, validering och vad som händer vid skicka. Priset räknas om av servern vid skicka.

## Regler
- Validera när personen lämnar fältet och vid Fortsätt, inte medan de skriver.
- Sista knappen heter "Skicka bokningsförfrågan". Bekräftelsen efteråt säger att det är en förfrågan som besvaras, inte en bekräftad bokning, och visar referensnumret i `--font-mono`.
- Formuläret ska fungera utan JavaScript: alla steg kan då visas på en sida, och fälten för fakturering visas alltid med texten "Fylls i om du bokar som företag".
- Organisationsnummer skrivs `NNNNNN-NNNN`. Ett fel i kontrollsiffran visas som "Kontrollera organisationsnumret".
- Ett dolt fält mot spam ligger i `.dp-hp` med `tabindex="-1"`, `autocomplete="off"` och `aria-hidden="true"` på omslaget.
- Godkännandet av personuppgifter är en `.dp-option` med kryssruta, aldrig förkryssad.
- Varje obligatoriskt fält har `*` efter etiketten och `required`: eventtyp, datum, starttid, antal timmar, postnummer, eventadress, namn, e-post, telefon, privat eller företag och godkännandet. Antal gäster, fritext, fakturareferens och e-post för faktura är valfria och har ingen markering.
- Företagsfälten (företagsnamn, organisationsnummer, fakturaadress) har alltid `*`. Med JavaScript får de `required` när Företag är valt och tappar det vid Privat. Utan JavaScript står "Fylls i om du bokar som företag" vid dem.
- Inget steg för att välja DJ eller se lediga datum i version 1.
