# Kontrakt: mejlen

Två mejl skickas för varje sparad förfrågan (FR-015, FR-016). Båda renderas med Jinja2 från
`templates/mejl/` och texterna i `content/sv/ui.toml`. De skickas som `multipart/alternative`
med en textdel och en enkel HTML-del (inline-stilar, inga bilder utifrån). Den enda bilden,
loggan i bekräftelsen, är inbäddad i mejlet. Testerna i
`tests/integration/test_mejl.py` kontrollerar varje punkt.

Beloppen i båda mejlen kommer från det prisförslag som servern räknade om och sparade, aldrig
från webbläsaren (FR-014, US2-2).

## 1. Till DJ Piggvar

| Huvud | Värde |
|-------|-------|
| From | `DJ Piggvar webbplats <djpiggvar@zappiamo.se>` |
| To | `djpiggvar@zappiamo.se` (konfiguration, inte hårdkodat) |
| Reply-To | Besökarens namn och e-post. Ett svar går direkt till besökaren |
| Subject | `[Kräver kompletterande offert] ` (om flaggan är satt) + `Förfrågan DP-7K3M9Q – Bröllop lör 12 jun 2027, Norrköping`. Är kommunen okänd står postnumret i stället: `…, 590 10` (ägarens beslut 2026-12-15) |

Innehåll, i den här ordningen:
1. Märkningen **Kräver kompletterande offert** överst om resa eller tillval saknar pris
   (US2-4), med orsaken ("Plats utanför prisområdena", "Silent disco").
2. Referensnummer och när förfrågan skickades.
3. Kontakt: namn, privat eller företag, e-post, telefon.
4. Fakturering, bara för företag: företagsnamn, organisationsnummer, fakturaadress,
   fakturareferens och e-post för faktura (US2-8).
5. Event: eventtyp, datum med veckodag, starttid och sluttid (till exempel 20:00–01:00, även
   över midnatt), antal timmar, adress, postnummer, kommun och zon, antal gäster.
6. Prisrader som på skärmen, moms och totalsumma inklusive moms, med märkningarna
   "exklusive resa" eller "exklusive silent disco".
7. Fritext.
8. Prisreglernas version.

## 2. Bekräftelse till besökaren

| Huvud | Värde |
|-------|-------|
| From | `DJ Piggvar <djpiggvar@zappiamo.se>` |
| To | Besökarens e-post |
| Reply-To | `djpiggvar@zappiamo.se` |
| Subject | `Vi har tagit emot din förfrågan (DP-7K3M9Q)` |

Innehåll:
0. Bara i HTML-delen: DJ Piggvars logotyp överst, `design-system/assets/DJ Piggvar/DJ_Piggvar_Logotyp_Mork.png`
   med alt-texten "DJ Piggvar". Den bäddas in i mejlet som en bild med Content-ID
   (`multipart/related`), så att inget hämtas utifrån (ägarens beslut 2026-12-15).
1. Tack, och tydligt att det är en **förfrågan och inte en bokning**. DJ Piggvar återkommer
   och bekräftar om de kan (US2-3), inom 48 timmar (FR-049, ägarens beslut 2026-12-12).
2. Referensnummer.
3. Sammanfattning av eventet och prisraderna, med märkningarna "exklusive resa" eller
   "exklusive silent disco" och texten att prisförslaget blir bindande först när DJ Piggvar
   har bekräftat.
4. Hur besökaren ändrar eller tar tillbaka förfrågan: svara på mejlet, eller följ länken
   "Ändra och skicka en ny förfrågan" till Pris och boka med eventets uppgifter ifyllda
   (frågesträngen i `contracts/sajt.md`, inga personuppgifter i länken). En ny förfrågan får
   ett eget referensnummer, och den första gäller tills besökaren svarar på mejlet (ägarens
   beslut 2026-12-15). När DJ Piggvar svarar senast (FR-049), och en länk till
   bokningsvillkoren med datumet de gäller från (FR-048).
5. Länk till integritetssidan och information om att uppgifterna raderas 12 månader efter
   eventet.
6. Sidfot med företagsuppgifterna från `config/foretag.toml`: "DJ Piggvar är ett varumärke hos
   Zappiamo AB", organisationsnummer, momsregistreringsnummer, postadress, e-post och telefon
   om det finns (FR-016, FR-041).

## Leverans

- SES i eu-north-1, identiteten `zappiamo.se` med DKIM, MAIL FROM `bounce.zappiamo.se`.
- Varje mejl har ett eget statusfält och skickas högst en gång (data-model avsnitt 5).
- Loggar innehåller referensnummer och SES-meddelande-id, aldrig namn, e-post eller telefon.
