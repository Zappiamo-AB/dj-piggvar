# Kontrakt: mejlen

Två mejl skickas för varje sparad förfrågan (FR-015, FR-016). Båda renderas med Jinja2 från
`templates/mejl/` och texterna i `content/sv/ui.toml`. De skickas som `multipart/alternative`
med en textdel och en enkel HTML-del (inline-stilar, inga bilder utifrån). Den enda bilden,
loggan i bekräftelsen, är inbäddad i mejlet. Bekräftelsen är därför byggd så här, så att
mejlprogrammen visar loggan i texten och inte som en bilaga:

```text
multipart/alternative
├── text/plain                textdelen
└── multipart/related
    ├── text/html             HTML-delen, med <img src="cid:…">
    └── image/png             loggan, Content-ID och Content-Disposition: inline
```

Mejlet till DJ Piggvar har ingen bild och är bara `multipart/alternative`. Testerna i
`tests/integration/test_mejl.py` kontrollerar varje punkt.

Beloppen i båda mejlen kommer från det prisförslag som servern räknade om och sparade, aldrig
från webbläsaren (FR-014, US2-2).

## 1. Till DJ Piggvar

| Huvud | Värde |
|-------|-------|
| From | `DJ Piggvar webbplats <djpiggvar@zappiamo.se>` |
| To | `djpiggvar@zappiamo.se` (konfiguration, inte hårdkodat). I teststeget `success@simulator.amazonses.com` via `DJPIGGVAR_DJ_MOTTAGARE` (T268, research R29) |
| Reply-To | Besökarens namn och e-post. Ett svar går direkt till besökaren |
| Subject | `[Pris kompletteras i svaret] ` (om flaggan är satt, US2-4, ändrat 2026-12-19) + `Förfrågan DP-7K3M9Q – Bröllop lör 12 jun 2027, Norrköping`. Är kommunen okänd står postnumret i stället: `…, 590 10` (ägarens beslut 2026-12-15) |

Mejlet är skrivet så att kunden kan läsa det, eftersom DJ:ns svar citerar det (US2-14,
research R41). Inget i texten är bara för DJ:n.

Innehåll, i den här ordningen:
0. Rubriken `Förfrågan DP-7K3M9Q som den skickades via djpiggvar.zappiamo.se` (US2-14), i
   HTML-delen och i textdelen.
1. Märkningen **Priset är inte komplett. DJ Piggvar sätter pris på det här i svaret:** om resa
   eller tillval saknar pris (US2-4), med en rad per del som saknar pris: "Resa (platsen ligger
   utanför prisområdena)" och namnet på varje tillval utan pris, till exempel "Silent disco"
   och "Rökmaskin".
1a. Raden "Ingen bekräftelse skickades till kunden, eftersom taket för bekräftelsemejl per dygn
   var nått." när `mejl_besokare` är `over_taket` (revision 11, FR-059, US2-15), i HTML-delen
   och i textdelen.
2. Referensnummer och när förfrågan skickades.
3. Kontakt: namn, privat eller företag, e-post, telefon.
4. Fakturering, bara för företag: företagsnamn, organisationsnummer, fakturaadress,
   fakturareferens och e-post för faktura (US2-8).
5. Event: eventtyp, datum med veckodag, starttid och sluttid (till exempel 20:00–01:00, även
   över midnatt), antal timmar, adress, postnummer, kommun, resezonen med etiketten
   "Prisområde" (US2-14), antal gäster.
6. Prisrader som på skärmen, moms och totalsumma inklusive moms, med märkningarna
   "exklusive resa" eller "exklusive silent disco" och "exklusive rökmaskin".
7. Fritext under rubriken "Meddelande" (US2-14).
8. Prisreglernas version, som "Priset räknat enligt prisreglerna version {version}" (US2-14).

## 2. Bekräftelse till besökaren

Skickas inte när `mejl_besokare` är `over_taket` (revision 11, FR-059, US2-15).

| Huvud | Värde |
|-------|-------|
| From | `DJ Piggvar <djpiggvar@zappiamo.se>` |
| To | Besökarens e-post |
| Reply-To | `djpiggvar@zappiamo.se` |
| Subject | `Vi har tagit emot din förfrågan (DP-7K3M9Q)` |

Innehåll:
0. Bara i HTML-delen: DJ Piggvars logotyp överst med alt-texten "DJ Piggvar" (FR-016,
   US2-10). Den bäddas in i mejlet som en bild med Content-ID (strukturen ovan), så att inget
   hämtas utifrån (ägarens beslut 2026-12-15). Bilden är `templates/mejl/logga.png`, en
   nedskalad kopia av `design-system/assets/DJ Piggvar/DJ_Piggvar_Logotyp_Mork.png`: 240 px
   bred och högst 20 kB, och den visas 120 px bred (attributet `width="120"`). Originalet är
   1200 × 1027 px och 206 kB, vilket hade gjort varje bekräftelse ungefär 280 kB större
   (ägarens beslut 2026-12-15). Kopian ligger under `templates/` eftersom
   `scripts/paketera_lambda.sh` bara tar med `content/`, `config/`, `data/` och `templates/`
   i Lambdan. Den mörka loggan kan bli svår att se i mejlprogram med mörkt läge. Det är en
   känd begränsning tills ägaren har bestämt något annat.
1. Tack, och tydligt att det är en **förfrågan och inte en bokning**. DJ Piggvar återkommer
   och bekräftar om de kan (US2-3), oftast inom 1–3 dagar (FR-049, ägarens beslut 2026-12-18).
2. Referensnummer.
3. Sammanfattning av eventet och prisraderna, med märkningarna "exklusive resa" och
   "exklusive <tillval>" för varje tillval utan pris (till exempel "exklusive silent disco") och texten att prisförslaget blir bindande först när DJ Piggvar
   har bekräftat.
4. Hur besökaren ändrar eller tar tillbaka förfrågan: svara på mejlet, eller följ länken
   "Ändra och skicka en ny förfrågan" till Pris och boka med eventets uppgifter ifyllda
   (FR-057, US2-10, frågesträngen i `contracts/sajt.md`, inga personuppgifter i länken).
   Länken finns i både HTML- och textdelen och är absolut, byggd från `bas_url` som
   länkarna till integritetssidan och bokningsvillkoren. En ny förfrågan får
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
- Taket för bekräftelser (FR-059): API-Lambdan loggar `bekraftelsetak_natt` med
  referensnumret för varje förfrågan över taket. Ett mätfilter på loggen ger ett larm till
  larmämnet (research R51). SES rapporterar andelen studsar och klagomål för kontot, och ett
  larm går innan andelarna når de nivåer där AWS granskar kontot (research R51).
- Loggar innehåller referensnummer och SES-meddelande-id, aldrig namn, e-post eller telefon.
- Ett sändningsfel loggas som `mejl_sandningsfel` med AWS felkod (till exempel `AccessDenied`), aldrig SES felmeddelande, eftersom det kan innehålla adresser (T257).
